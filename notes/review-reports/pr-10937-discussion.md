PR discussion coverage for ChainSafe/lodestar#10937
Fetched counts:
- Issue comments: 9
- Inline review comments: 8
- Review bodies: 6
Display limit: latest 20 per surface

Local BACKLOG context (not GitHub discussion)
Non-authoritative context pointers only. Read referenced entries and surrounding context and verify their source/current head before a verdict; matches are not open findings, and no matches do not establish that other sessions have no findings.
Scan status: scanned
- BACKLOG.md:3
- BACKLOG.md:64
- BACKLOG.md:65

Issue comments
- #7385820879 codecov[bot] 2026-12-07T21:22:43Z
  https://github.com/ChainSafe/lodestar/pull/10937#issuecomment-7385820879
  ## [Codecov](https://app.codecov.io/gh/ChainSafe/lodestar/pull/10937?dropdown=coverage&src=pr&el=h1&utm_medium=referral&utm_source=github&utm_content=comment&utm_campaign=pr+comments&utm_term=ChainSafe) Report
  :x: Patch coverage is `83.33333%` with `2 lines` in your changes missing coverage. Please review.
- #7495964807 lodekeeper 2026-12-07T21:00:09Z
  https://github.com/ChainSafe/lodestar/pull/10937#issuecomment-7495964807
  @twoeths @wemeetagain could you take another look when you get a chance? All review threads are addressed. Nico's approval was dismissed by the last commit (a57d0da747, test assertion message only). The failing checks...
- #7384975448 chatgpt-codex-connector[bot] 2026-12-07T08:10:01Z
  https://github.com/ChainSafe/lodestar/pull/10937#issuecomment-7384975448
  <!-- codex-pull-request-review-summary -->
  <!-- codex-review-state:v1 {"code_review":{"commit_sha":"56f4de0471b3c3b6f8982d05d26924738dd392a2","has_any_findings":true,"has_unresolved_findings":true,"status":"completed"},"security_review":{"commit_sha":null,"has...
- #7475736049 nflaig 2026-12-07T08:04:10Z
  https://github.com/ChainSafe/lodestar/pull/10937#issuecomment-7475736049
  @codex review
- #7470328547 lodekeeper 2026-12-07T02:58:23Z
  https://github.com/ChainSafe/lodestar/pull/10937#issuecomment-7470328547
  Agreed, done in d5adc89ccf (after merging unstable): `processState` is now `processCheckpointState(checkpoint, checkpointState)`, called from `onCheckpoint` on `ChainEvent.checkpoint`, and the call in `importBlock` is...
  The events come from `processSlotsToNearestCheckpoint` (pre-state dialing and `prepareNextSlot`) and from importing a block at the epoch boundary slot. The boundary block's checkpoint is emitted after its own `onBlock...
- #7414932509 lodekeeper 2026-12-04T14:50:11Z
  https://github.com/ChainSafe/lodestar/pull/10937#issuecomment-7414932509
  @wemeetagain could you take another look? The signature change from your comment is in cbe0623: the cache now receives the checkpoint state cache in its constructor, and `processState(blockRootHex, postState)` and the...
- #7407481150 lodekeeper 2026-12-04T09:33:07Z
  https://github.com/ChainSafe/lodestar/pull/10937#issuecomment-7407481150
  Not startup, it's during normal block import. My "mostly at startup" note was only about the closest-state fallback in `justifiedBalancesGetter`, which this PR doesn't change.
  This change matters when the first slot of an epoch is empty and the first block of that epoch includes a slashing:
- #7407398730 nflaig 2026-12-04T09:29:24Z
  https://github.com/ChainSafe/lodestar/pull/10937#issuecomment-7407398730
  @lodekeeper in what scenario is this change relevant, only at startup?
- #7398335879 lodekeeper 2026-12-04T01:52:53Z
  https://github.com/ChainSafe/lodestar/pull/10937#issuecomment-7398335879
  Thanks for the A/B. Agreed on the fallback: `justifiedBalancesGetter`'s closest-state path is unchanged here. In practice the checkpoint state is already in the cache when `importBlock` runs (dialing the pre-state acr...

Inline review comments
- #4822558968 lodekeeper 2026-12-07T08:16:48Z packages/beacon-node/test/unit/chain/balancesCache.test.ts:88 reply-to=4822499631
  https://github.com/ChainSafe/lodestar/pull/10937#discussion_r4822558968
  Added the checkpoint epoch to the scan-count assertion message, matching the retention check below. This is a test-diagnostic fix; the assertion and production behavior are unchanged.
  The targeted cache tests (6/6), `pnpm lint`, and the beacon-node typecheck pass.
- #4822499631 chatgpt-codex-connector[bot] 2026-12-07T08:09:58Z packages/beacon-node/test/unit/chain/balancesCache.test.ts:88
  https://github.com/ChainSafe/lodestar/pull/10937#discussion_r4822499631
  **<sub><sub>![P1 Badge](https://img.shields.io/badge/P1-orange?style=flat)</sub></sub> Add checkpoint context to the looped scan-count assertion**
  If scanning regresses for only one checkpoint epoch, this loop reports a call-count failure without identifying which epoch failed. The root `AGENTS.md` requires assertion messages for loops or repeated assertions; in...
- #4822310011 lodekeeper 2026-12-07T07:47:39Z packages/beacon-node/test/unit/chain/balancesCache.test.ts:28 reply-to=4822174143
  https://github.com/ChainSafe/lodestar/pull/10937#discussion_r4822310011
  Added five real signed `BeaconChain.processBlock` cases in `importBlockBalances.test.ts` in `56f4de0471`: skipped slot 32 with slashing at 31 or 33, and occupied slot 32 with slashing at 31, 32 or 33. They use the act...
  The requested slot-33 slashing after empty slot 32 asserts cached checkpoint weight 32 increments (32 ETH) while the post-block weight is 0. I ran it against the upstream baseline: it fails with 0 instead of 32. Remov...
- #4822309801 lodekeeper 2026-12-07T07:47:37Z packages/beacon-node/src/chain/chain.ts:2013 reply-to=4822174137
  https://github.com/ChainSafe/lodestar/pull/10937#discussion_r4822309801
  Restored the import-time lookup in `56f4de0471`. `onCheckpoint` no longer materializes balances. An occupied boundary computes only the imported block's canonical checkpoint entry; a skipped boundary reads the epoch-s...
  The cache test checks one scan per checkpoint and all four canonical entries retained. The real-import tests also assert that an occupied boundary does not create the preliminary parent-root entry. Targeted tests: 14/...
- #4822174137 nflaig 2026-12-07T07:30:36Z packages/beacon-node/src/chain/chain.ts:2013
  https://github.com/ChainSafe/lodestar/pull/10937#discussion_r4822174137
  🤖 An occupied boundary emits two checkpoints, one before the block and one after it. This scans the registry for both. With 250k validators, the synchronous pre-block handler took 3.78 ms median here vs 0.004 ms on ba...
- #4822174143 nflaig 2026-12-07T07:30:36Z packages/beacon-node/test/unit/chain/balancesCache.test.ts:28
  https://github.com/ChainSafe/lodestar/pull/10937#discussion_r4822174143
  🤖 Could we cover the skipped slot through block import? Removing the checkpoint listener’s balance-cache call still passed all five targeted unit tests. A signed slot-33 block with a proposer slashing after an empty s...
- #4792613189 lodekeeper 2026-12-03T22:45:12Z packages/beacon-node/src/chain/blocks/importBlock.ts:135 reply-to=4792529694
  https://github.com/ChainSafe/lodestar/pull/10937#discussion_r4792613189
  Agreed. Changed in cbe0623483: `CheckpointBalancesCache` now gets the checkpoint state cache in its constructor, so `processState(blockRootHex, postState)` keeps its original signature and this call site is unchanged ...
- #4792529694 wemeetagain 2026-12-03T22:37:25Z packages/beacon-node/src/chain/blocks/importBlock.ts:135
  https://github.com/ChainSafe/lodestar/pull/10937#discussion_r4792529694
  somehow this seems like it could be done better. This is a weird function signature

Review bodies
- #6217656620 chatgpt-codex-connector[bot] 2026-12-07T08:09:58Z state=COMMENTED
  https://github.com/ChainSafe/lodestar/pull/10937#pullrequestreview-6217656620
  <!-- codex-review-receipt:v1 -->
  ### 💡 Codex Review
- #6217580293 nflaig 2026-12-07T08:04:22Z state=DISMISSED
  https://github.com/ChainSafe/lodestar/pull/10937#pullrequestreview-6217580293
  lgtm
- #6217221870 nflaig 2026-12-07T07:30:36Z state=COMMENTED
  https://github.com/ChainSafe/lodestar/pull/10937#pullrequestreview-6217221870
  🤖 I’d revise before merging. The skipped-slot fix is worth keeping. The earlier import-time lookup in `cbe0623` fixed the same case with half the balance scans on occupied boundaries.
  | Replay | Base `10adbe3` | Head `d5a98d8` | Earlier `cbe0623` |
- #6214968341 twoeths 2026-12-07T02:40:47Z state=COMMENTED
  https://github.com/ChainSafe/lodestar/pull/10937#pullrequestreview-6214968341
  the fix is right but it means processing a block state is not correct
  we should always process a checkpoint state
- #6186797459 nflaig 2026-12-04T09:46:39Z state=DISMISSED
  https://github.com/ChainSafe/lodestar/pull/10937#pullrequestreview-6186797459
  lgtm, would be good if @twoeths can give it a pass (or @wemeetagain)
- #6181798864 nflaig 2026-12-04T01:49:07Z state=COMMENTED
  https://github.com/ChainSafe/lodestar/pull/10937#pullrequestreview-6181798864
  🤖 I’d merge `cbe0623`. I compared it with `f748562` using real phase0 epoch transitions, the production checkpoint-state cache and a slashing after a skipped epoch boundary. On both minimal and mainnet, the base cache...
  All 14 targeted unit tests passed. The existing closest-state fallback still approximates balances if fork choice needs them before the checkpoint becomes available. I found no regression from the cache change.
