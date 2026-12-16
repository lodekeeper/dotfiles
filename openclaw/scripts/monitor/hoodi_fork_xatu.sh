#!/usr/bin/env bash
# Compare Hoodi head events per Xatu sentry against the per-slot majority head root since a slot (read-only).
# Usage: hoodi_fork_xatu.sh <from_slot>
set -euo pipefail
FROM=${1:?from_slot}
cd /tmp
timeout 120 panda clickhouse query clickhouse-raw "
WITH h AS (
  SELECT slot, meta_client_name n, meta_consensus_implementation impl, any(block) b, min(propagation_slot_start_diff) d
  FROM default.beacon_api_eth_v1_events_head
  WHERE meta_network_name='hoodi' AND slot >= ${FROM} AND slot_start_date_time > now() - INTERVAL 3 HOUR
  GROUP BY slot, n, impl),
m AS (SELECT slot, topK(1)(b)[1] mb, count() voters FROM h GROUP BY slot)
SELECT impl, n, count() slots, countIf(h.b != m.mb) mismatched, max(h.slot) max_slot, round(avg(d)) avg_ms
FROM h JOIN m USING slot
GROUP BY impl, n ORDER BY impl='lodestar' DESC, mismatched DESC, impl"
