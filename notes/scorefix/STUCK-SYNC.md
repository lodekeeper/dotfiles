# orb-devnet-0: lodestar-geth-3/4/8 stuck in range sync after the 4a8a3b8 rollout (2026-12-17)

## Symptom (12:07Z)
47/50 nodes at head. lodestar-geth-3/4/8 in SyncingFinalized, 0.00 slots/s since the 11:45–11:49Z rollout restart (head 120–190 slots back). Peers looked fine on Dora (38–50). Epoch 111 participation 93%.

## Not the cause (local engineMock syncs, image 4a8a3b8, non-supernode)
- Not 4a8a3b8: local restart-from-DB at head-80 recovered in ~2 min.
- Not supernode: geth-5/6/7/9/10 are non-supernodes and fine.
- Not our download bandwidth: fresh checkpoint sync reached head in <100s both unshaped and tc-shaped to 100/50 Mbit (holder container `orb0-sync-capped-net`). Genesis sync stable (~6 slots/s, 1 chain add, 0 removes).

## Mechanism (devnet Prometheus `devnets`, job=consensus_node)
1. Whole-response RESP_TIMEOUT 10s (`reqresp/src/request/index.ts`: "Maximum time for complete response transfer"). Orb blocks ~586 KB → ~19 MB per 1-epoch batch (EPOCHS_PER_BATCH=1, BATCH_BUFFER_SIZE=10). brakebear caps: 40/50 nodes upload 50 Mbit, only each client's -1/-2 at 1000/1000 (brakebear-limits.tsv). Local genesis sync: blocks_by_range p50 0.82s from 1000 Mbit peers vs p50 3.52s / p90 7.19s from 50 Mbit peers (+6 RESP_TIMEOUT). Silver aborts 22/23 blocks_by_range (SSZ_SNAPPY_ERROR_SOURCE_ABORTED).
2. `network/reqresp/score.ts`: RESP_TIMEOUT on BeaconBlocksByRange/ByRoot/ByHead/Envelopes → PeerAction.MidToleranceError. geth-3, 45m: 476 RESP_TIMEOUT reports, 522 goodbyes "Peer score too low", 54 "Peer banned this node" sent (geth-7: 190 / 95 / 9).
3. Peer starvation: lodestar_peers_by_client_count geth-3 = Lodestar 4 + Unknown 9 (0 LH/Prysm/Teku); geth-4 16 (LH1 Prysm1 Teku2 Lodestar3 Unknown9); geth-8 20 (LH1 Lodestar9 Unknown10). Recovered nodes ~49–53 (~10/client).
4. Chain churn: lodestar_sync_chains_events_total 30m geth-3 add 258/remove 259, geth-8 191, geth-4 189, geth-7 18; sync_range_chain_batch_processing_seconds_count absent (0 batches processed). Batch errors after >MAX_BATCH_DOWNLOAD_ATTEMPTS (5) non-rate-limit failures (`chain.ts` sendBatch → `batch.downloadingError`); peerBalancer retries prefer fewest active requests (`utils/peerBalancer.ts`), so instantly-failing (unpenalized) Silver peers get picked first. Chain Error → `range.ts update()` removes, peers re-statused, chain re-added from local finalized → ~7s loop.
Reqresp 15m on geth-3: beacon_blocks_by_range 1482 req / 1299 err; reasons RESP_TIMEOUT 489, SELF_RATE_LIMITED 148, RATE_LIMITED 96, DIAL_ERROR 48.

## Fix options (Nico's call)
(a) by-range RESP_TIMEOUT → HighToleranceError/none (same reasoning as #9562 for dial errors). (b) per-chunk timeout / byte-sized batches for PQ blocks. (c) don't prefer instantly-failing peers in the balancer. Unblock: restart geth-3/4/8 (fresh peers).

## Gaps
No debug logs from the devnet boxes (SSH: lodekeeper not in orb inventory team_cl). Local single-node repro did not spiral (orb0-sync-capped restart was only ~2 min down, my timing slip; recovered with 1 chain add/remove, 0 goodbyes).
