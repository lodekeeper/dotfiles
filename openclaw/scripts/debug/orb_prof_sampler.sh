#!/usr/bin/env bash
# Samples a dockerized Lodestar beacon node's memory every INTERVAL seconds into a CSV.
# Usage: orb_prof_sampler.sh <container> <metrics_url> <rest_url> <out_dir> [interval_s]
set -u
C=$1; M=$2; REST=$3; OUT=$4; INT=${5:-300}
mkdir -p "$OUT"; CSV=$OUT/samples.csv
[ -s "$CSV" ] || echo "ts,pid,rss_mb,anon_mb,heap_used_mb,heap_total_mb,external_mb,array_buffers_mb,peers,head_slot,sync_distance,maps" > "$CSV"
metric(){ awk -v n="$1" '$1==n {print $2; exit}' <<<"$MET"; }
while docker inspect -f '{{.State.Running}}' "$C" 2>/dev/null | grep -q true; do
  PID=$(docker inspect -f '{{.State.Pid}}' "$C")
  RSS=$(awk '/^VmRSS/{printf "%.1f",$2/1024}' /proc/$PID/status 2>/dev/null)
  ANON=$(awk '/^Anonymous:/{printf "%.1f",$2/1024}' /proc/$PID/smaps_rollup 2>/dev/null)
  MAPS=$(wc -l < /proc/$PID/maps 2>/dev/null)
  MET=$(curl -s -m 10 "$M" | grep -E '^(nodejs_heap_size_used_bytes|nodejs_heap_size_total_bytes|nodejs_external_memory_bytes|nodejs_array_buffers_bytes|libp2p_peers) ')
  mb(){ local v; v=$(metric "$1"); [ -n "$v" ] && awk -v x="$v" 'BEGIN{printf "%.1f", x/1048576}'; }
  SY=$(curl -s -m 10 "$REST/eth/v1/node/syncing")
  HS=$(sed -n 's/.*"head_slot":"\([0-9]*\)".*/\1/p' <<<"$SY"); SD=$(sed -n 's/.*"sync_distance":"\([0-9]*\)".*/\1/p' <<<"$SY")
  echo "$(date -u +%FT%TZ),$PID,$RSS,$ANON,$(mb nodejs_heap_size_used_bytes),$(mb nodejs_heap_size_total_bytes),$(mb nodejs_external_memory_bytes),$(mb nodejs_array_buffers_bytes),$(metric libp2p_peers),$HS,$SD,$MAPS" >> "$CSV"
  # hourly: top anonymous mappings by RSS, to see whether growth is many small arenas or a few big regions
  if [ "$(date -u +%M)" -lt $(( INT/60 )) ]; then
    { echo "== $(date -u +%FT%TZ)"; awk '/^[0-9a-f]+-[0-9a-f]+ /{name=$6; range=$1} /^Rss:/{if(name=="")print $2, range}' /proc/$PID/smaps | sort -rn | head -15; } >> "$OUT/top-anon-maps.txt" 2>/dev/null
  fi
  sleep "$INT"
done
echo "$(date -u +%FT%TZ),container stopped" >> "$CSV"
