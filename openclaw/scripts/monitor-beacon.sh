#!/bin/bash
# Monitor mainnet-consensus-1 logs for anomalies
# Called by cron job, outputs findings or nothing

CONTAINER="mainnet-consensus-1"
SINCE="24h"

# Container absent (not just stopped/exited) = the stack was taken down on purpose
# with `docker compose down` (Nico 2026-12-06). A crash leaves the container in place,
# so this does not mask real outages. Stay silent instead of alerting "REST unreachable".
if ! docker inspect "$CONTAINER" >/dev/null 2>&1; then
  exit 0
fi
# Same for a manual `docker stop` of just the node (Nico 2026-12-07): status exited with
# code 0 and not OOM-killed is a clean, intentional stop. Crashes exit non-zero or are
# OOM-killed, and the unless-stopped restart policy brings those back, so they still alert.
read -r C_STATUS C_EXIT C_OOM < <(docker inspect "$CONTAINER" --format '{{.State.Status}} {{.State.ExitCode}} {{.State.OOMKilled}}' 2>/dev/null)
if [ "$C_STATUS" = "exited" ] && [ "$C_EXIT" = "0" ] && [ "$C_OOM" = "false" ]; then
  exit 0
fi

# Grab recent logs, strip ANSI codes
LOGS=$(docker logs "$CONTAINER" --since "$SINCE" 2>&1 | sed 's/\x1b\[[0-9;]*m//g')

ALERTS=""

# 1. Check for errors (exclude known noisy getBlockV2 warnings)
ALL_ERRORS=$(echo "$LOGS" | grep -E '\berror\b|\bwarn\b' | grep -v 'getBlockV2 failed reason=Block not found' | grep -v 'getBlockV2 failed reason=No block' | grep -v 'getBlockHeader failed reason=Block not found' | grep -v 'Route GET:/ not found')
if [ -n "$ALL_ERRORS" ]; then
  COUNT=$(echo "$ALL_ERRORS" | wc -l)
  # The REST API is public (Traefik), so internet scanners produce bursts of "Route <METHOD>:/<path> not found".
  # Count them but keep them out of the sample, so a burst can't push real warn/error lines out of view.
  # Real API-route 404s (/eth/*, /lodestar/*) are NOT scanner noise and stay in the sample.
  SCAN_RE='\[rest\]\s+warn: Route [A-Z]+:/(?!eth/|lodestar/).* not found'
  SCANNER=$(echo "$ALL_ERRORS" | grep -cP "$SCAN_RE")
  SCANNER=${SCANNER:-0}
  SAMPLE=$(echo "$ALL_ERRORS" | grep -vP "$SCAN_RE" | tail -5)
  ALERTS+="⚠️ **$COUNT error/warn lines in last $SINCE** ($SCANNER public-REST scanner 404s, $((COUNT - SCANNER)) other) — newest non-scanner lines:\n"
  ALERTS+='```\n'
  ALERTS+="${SAMPLE:-(none)}\n"
  ALERTS+='```\n\n'
fi

# 2. Sync + liveness via the REST API — authoritative source of truth.
#    (This container logs to a FILE, not docker stdout: `docker logs` is empty and the
#    info-level "Synced" line never reaches stdout, so the old grep always false-fired.)
BN_IP=$(docker inspect "$CONTAINER" --format '{{range .NetworkSettings.Networks}}{{.IPAddress}} {{end}}' 2>/dev/null | awk '{print $1}')
SYNCING=$(curl -s --max-time 8 "http://${BN_IP}:5052/eth/v1/node/syncing" 2>/dev/null)
if [ -z "$SYNCING" ] || ! echo "$SYNCING" | grep -q '"head_slot"'; then
  # REST unreachable = the real "node down / unresponsive" signal
  ALERTS+="🔴 **Beacon REST API unreachable** (http://${BN_IP}:5052) — node may be down or unresponsive\n\n"
else
  SYNC_DIST=$(echo "$SYNCING" | python3 -c "import sys,json;print(json.load(sys.stdin)['data']['sync_distance'])" 2>/dev/null || echo "")
  IS_SYNCING=$(echo "$SYNCING" | python3 -c "import sys,json;print(json.load(sys.stdin)['data']['is_syncing'])" 2>/dev/null || echo "?")
  EL_OFFLINE=$(echo "$SYNCING" | python3 -c "import sys,json;print(json.load(sys.stdin)['data'].get('el_offline',False))" 2>/dev/null || echo "?")
  if [ -n "$SYNC_DIST" ] && [ "$SYNC_DIST" -gt 10 ] 2>/dev/null; then
    ALERTS+="🔴 **Node behind head: sync_distance=$SYNC_DIST slots** (is_syncing=$IS_SYNCING) — may be stuck/struggling\n\n"
  fi
  if [ "$EL_OFFLINE" = "True" ]; then
    ALERTS+="🔴 **Execution client offline** (el_offline=true)\n\n"
  fi
  # Peer count via REST
  PEERS=$(curl -s --max-time 8 "http://${BN_IP}:5052/eth/v1/node/peer_count" 2>/dev/null | python3 -c "import sys,json;print(json.load(sys.stdin)['data']['connected'])" 2>/dev/null || echo "")
  if [ -n "$PEERS" ] && [ "$PEERS" -lt 50 ] 2>/dev/null; then
    ALERTS+="🟡 **Low peer count: $PEERS** (expected ~200)\n\n"
  fi
fi

# 3. Check for crash/OOM signals
# Exclude REST request-log lines: request IDs are random short strings (req-oom, req-fatal, etc.)
# that can coincidentally word-match a crash keyword without any real crash/OOM occurring.
CRASH=$(echo "$LOGS" | grep -iE '\bfatal\b|SIGTERM|SIGKILL|\bOOM\b|heap out|JavaScript heap|Allocation failed|v8::' | grep -v 'Req req-' | head -3)
if [ -n "$CRASH" ]; then
  ALERTS+="🔴 **Crash/OOM signal detected:**\n"
  ALERTS+='```\n'
  ALERTS+="$(echo "$CRASH")\n"
  ALERTS+='```\n\n'
fi

# 4. Check for EL communication errors
EL_ERR=$(echo "$LOGS" | grep -iE 'EXECUTION_ERROR|engine.*error|newPayload.*error|forkchoiceUpdate.*error|Execution client.*not.*respond' | grep -v 'getBlockV2' | head -3)
if [ -n "$EL_ERR" ]; then
  ALERTS+="🟡 **EL communication issues:**\n"
  ALERTS+='```\n'
  ALERTS+="$(echo "$EL_ERR")\n"
  ALERTS+='```\n\n'
fi

# 5. Check for finalization issues (comparing finalized epoch to expected)
# Just flag if we see "not finalized" or similar
FINALITY=$(echo "$LOGS" | grep -iE 'not finaliz|finality.*issue|checkpoint.*behind' | head -2)
if [ -n "$FINALITY" ]; then
  ALERTS+="🟡 **Finality concerns:**\n"
  ALERTS+="$(echo "$FINALITY")\n\n"
fi

if [ -n "$ALERTS" ]; then
  echo -e "$ALERTS"
else
  echo ""
fi
