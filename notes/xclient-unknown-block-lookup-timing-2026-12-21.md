# Cross-client unknown-block by-root lookup timing (2026-12-21)
Refs: lighthouse unstable e619d062b (2026-12-19), prysm develop a3b1f1b14f (2026-12-21), teku master 83082d61 (2026-12-21), nimbus-eth2 unstable eb5ab72e6 (2026-12-21), grandine develop be38314 (2026-12-21)
- Lighthouse: no timer; quorum of 3 distinct peers within 30s (manager.rs:1036-1086, lighthouse_network config.rs:25); NotValidated still re-downloads (network_context.rs:743-761); atts reprocess 12s.
- Prysm: immediate on first verified att, to its sender (pending_attestations_queue.go:127-184); incoming check = pending queue/forkchoice/BlockBeingSynced; atts kept 32 slots.
- Teku: immediate via PendingPool subscriber -> RecentBlocksFetchService (max 3 concurrent); RPCFetchDelayProvider only pre-Fulu blobs; skip if block already in pools; cancel on import (flag only).
- Nimbus: MissingTable + event loop -> per-peer doRootSyncStep; idle synced peers sleep to next slot start (sync_overseer2.nim:1551-1579); no att queue; MissingTable.add fires event only on re-add.
- Grandine: immediate BlockNeeded per delayed item; up to 3 parallel per root (range_and_root_requests.rs:12-14,105-119); skip if received_block_roots.
