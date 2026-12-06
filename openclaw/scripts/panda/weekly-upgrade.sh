#!/usr/bin/env bash
# Weekly panda upgrade (Nico 2026-12-05: "keep your panda up to date, at least once a week").
# Backs up panda config, runs `panda upgrade -y`, verifies CLI/server/datasources.
# Always exits 0; the result is the final PANDA_UPGRADE_STATUS line:
#   unchanged | upgraded | failed
# Usage: weekly-upgrade.sh            (no flags; any argument prints this header and exits)
set -u

if [ $# -gt 0 ]; then
  sed -n '2,7p' "$0"
  exit 0
fi

CFG="$HOME/.config/panda"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
BACKUP="$CFG/backups/$STAMP"
LOG="$CFG/backups/upgrade-$STAMP.log"
mkdir -p "$BACKUP"
cd /tmp || exit 0

ver() { panda version 2>/dev/null | sed -n 's/^panda version \([^ ]*\).*/\1/p' | head -1; }

finish() {
  echo "PANDA_UPGRADE_STATUS=$1 OLD=${OLD:-?} NEW=${NEW:-?} LOG=$LOG BACKUP=$BACKUP"
  [ -n "${2:-}" ] && echo "DETAIL=$2"
  exit 0
}

OLD="$(ver)"
[ -n "$OLD" ] || finish failed "panda version returned nothing (CLI missing?)"

cp -a "$CFG"/config.yaml "$CFG"/config.user.yaml "$CFG"/docker-compose.yaml "$BACKUP"/ 2>/dev/null

timeout 900 panda upgrade -y >"$LOG" 2>&1
RC=$?
NEW="$(ver)"

if [ "$RC" -ne 0 ]; then
  finish failed "panda upgrade exit=$RC; tail: $(tail -5 "$LOG" | tr '\n' ' ')"
fi

if grep -q "Already up to date" "$LOG" && [ "$OLD" = "$NEW" ]; then
  finish unchanged
fi

# Upgraded: verify server container and a real datasource listing.
STATE="$(docker ps --filter name=panda-server --format '{{.Image}} {{.Status}}' 2>&1)"
DS="$(timeout 120 panda datasources 2>&1)"
if ! echo "$DS" | grep -q "clickhouse-raw"; then
  finish failed "upgraded to $NEW but datasources check failed; server: $STATE; output: $(echo "$DS" | head -5 | tr '\n' ' ')"
fi
if diff -q "$BACKUP/docker-compose.yaml" "$CFG/docker-compose.yaml" >/dev/null 2>&1; then
  COMPOSE="compose unchanged"
else
  COMPOSE="compose changed (backup in $BACKUP)"
fi
finish upgraded "server: $STATE; datasources OK; $COMPOSE"
