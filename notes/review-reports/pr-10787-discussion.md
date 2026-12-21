PR discussion coverage for ChainSafe/lodestar#10787
Fetched counts:
- Issue comments: 15
- Inline review comments: 16
- Review bodies: 8
Display limit: latest 20 per surface

Local BACKLOG context (not GitHub discussion)
Non-authoritative context pointers only. Read referenced entries and surrounding context and verify their source/current head before a verdict; matches are not open findings, and no matches do not establish that other sessions have no findings.
Scan status: scanned
- BACKLOG.md:3

Issue comments
- #7226244654 codecov[bot] 2026-12-20T17:55:19Z
  https://github.com/ChainSafe/lodestar/pull/10787#issuecomment-7226244654
  ## [Codecov](https://app.codecov.io/gh/ChainSafe/lodestar/pull/10787?dropdown=coverage&src=pr&el=h1&utm_medium=referral&utm_source=github&utm_content=comment&utm_campaign=pr+comments&utm_term=ChainSafe) Report
  :x: Patch coverage is `93.93939%` with `2 lines` in your changes missing coverage. Please review.
- #7889148539 erkancamli 2026-12-20T15:14:14Z
  https://github.com/ChainSafe/lodestar/pull/10787#issuecomment-7889148539
  @lodekeeper thanks, reproduced. With the by-slot fallback, `getDebugDataColumnSidecars` and `getBlobs` reach a strict finalized Gloas ancestor before archival, and both took payload finality from the checkpoint root a...
  In d8bcfd3 the matching-root canonical EMPTY check is one helper, `isOrphanedFinalizedPayload` in `api/impl/beacon/blocks/utils.ts`, used by `getSignedExecutionPayloadEnvelope`, `getBlobs` and `getDebugDataColumnSidec...
- #7863884413 erkancamli 2026-12-19T08:28:30Z
  https://github.com/ChainSafe/lodestar/pull/10787#issuecomment-7863884413
  @lodekeeper thanks, reproduced. With the archive-first fallback a strict finalized Gloas ancestor that is not archived yet reaches `getSignedExecutionPayloadEnvelope` with `payloadFinalized = true`, so the FULL check ...
  The handler now also returns 404 when `payloadFinalized` and fork choice's canonical variant at that slot is EMPTY for this block root. The finalized checkpoint block keeps its existing path (`payloadFinalized` is fal...
- #7848710401 nflaig 2026-12-18T17:48:40Z
  https://github.com/ChainSafe/lodestar/pull/10787#issuecomment-7848710401
  @lodekeeper please review
- #7848578751 lodekeeper 2026-12-18T17:43:44Z
  https://github.com/ChainSafe/lodestar/pull/10787#issuecomment-7848578751
  **Yes, I’d merge this once CI passes.** On unstable, a by-slot request right after finalization can still get a 404: the block is in the hot DB but the lookup only checks the archive.
  I checked 4a9f3b2efd. It reads the archive first, falls back on a miss and checks the actual slot for both cached and hot DB blocks. The old Gloas guard is gone; upstream already handles the checkpoint payload separat...
- #7848451500 nflaig 2026-12-18T17:38:54Z
  https://github.com/ChainSafe/lodestar/pull/10787#issuecomment-7848451500
  @lodekeeper what are we doing with this pr, do we still wanna merge it?
- #7619252107 CLAassistant 2026-12-11T17:17:41Z
  https://github.com/ChainSafe/lodestar/pull/10787#issuecomment-7619252107
  [![CLA assistant check](https://cla-assistant.io/pull/badge/signed)](https://cla-assistant.io/ChainSafe/lodestar?pullRequest=10787) <br/>All committers have signed the CLA.
- #7628551717 erkancamli 2026-12-11T17:16:29Z
  https://github.com/ChainSafe/lodestar/pull/10787#issuecomment-7628551717
  Rebased onto current unstable and resolved the conflicts in `blocks/index.ts` and `debug/index.ts`.
  In the meantime unstable grew its own treatment of gloas payload finality: `payloadFinalized = finalized && blockRootHex !== forkChoice.getFinalizedCheckpoint().rootHex`, applied across the envelope, blob and data-col...
- #7320674008 erkancamli 2026-12-01T18:16:23Z
  https://github.com/ChainSafe/lodestar/pull/10787#issuecomment-7320674008
  I merged the current `unstable` into the branch (9ed68b8); it went in without conflicts. Since the earlier approval the branch also picked up 092e823 (the block input cache result now goes through the same slot check)...
  This comment was drafted with AI assistance (Claude).
- #7168463308 chatgpt-codex-connector[bot] 2026-11-27T08:42:40Z
  https://github.com/ChainSafe/lodestar/pull/10787#issuecomment-7168463308
  <!-- codex-pull-request-review-summary -->
  <!-- codex-review-state:v1 {"code_review":{"commit_sha":"cf132c2c51b9c8e10f03be2fa437e6289a63ce73","has_any_findings":true,"has_unresolved_findings":true,"status":"completed"},"security_review":{"commit_sha":null,"has...
- #7213710155 nflaig 2026-11-27T08:35:58Z
  https://github.com/ChainSafe/lodestar/pull/10787#issuecomment-7213710155
  @codex review
- #7207676447 nflaig 2026-11-27T01:54:45Z
  https://github.com/ChainSafe/lodestar/pull/10787#issuecomment-7207676447
  @codex review
- #7197983451 erkancamli 2026-11-26T16:41:59Z
  https://github.com/ChainSafe/lodestar/pull/10787#issuecomment-7197983451
  @nazarhussain on the by-root point: yes, I'll cover it in the by-root follow-up. `getBlockByRoot` returns `finalized: false` from both the block input cache and the hot db branch, and `getSerializedBlockByRoot` has th...
  > This reply was drafted with AI assistance (Claude).
- #7181669363 erkancamli 2026-11-26T03:22:58Z
  https://github.com/ChainSafe/lodestar/pull/10787#issuecomment-7181669363
  Thanks, all three are addressed in two commits on top of the branch (no force push).
  1. cbdb56f7a0f0 reads `db.blockArchive` first for `slot <= finalizedSlot` and walks fork choice only when the archive misses. The unit tests now assert that the walk is skipped for archived slots. A slot below the fin...
- #7170910214 nflaig 2026-11-25T18:26:27Z
  https://github.com/ChainSafe/lodestar/pull/10787#issuecomment-7170910214
  🤖 *AI-generated reply*
  Needs changes. The fix is right, but three things should change before merge:

Inline review comments
- #4996629954 erkancamli 2026-12-21T03:18:54Z packages/beacon-node/src/api/impl/beacon/blocks/index.ts:1243 reply-to=4994294531
  https://github.com/ChainSafe/lodestar/pull/10787#discussion_r4996629954
  Done in 9e0b99b. `getBlobs` and `getDebugDataColumnSidecars` now reject a retained EMPTY node inside their `blobCount > 0` branches, before reading columns, so a block without commitments returns `[]` with `finalized:...
  Checks on Node 22.23.5: `executionOptimistic.test.ts` 22 passed; with `getCanonicalBlockAtSlot.test.ts`, `test/unit/api/impl/beacon`, `debug` and `validator`, 28 files, 275 passed, 2 skipped. `check-types` and `biome ...
- #4996627059 erkancamli 2026-12-21T03:18:18Z packages/beacon-node/src/api/impl/beacon/blocks/utils.ts:83 reply-to=4994294527
  https://github.com/ChainSafe/lodestar/pull/10787#discussion_r4996627059
  Thanks, reproduced. In 9e0b99b the helper is `getRetainedCanonicalNode` and returns the matching canonical node instead of a boolean. All three handlers still reject a retained EMPTY node, and for a retained FULL node...
  `executionOptimistic.test.ts` has a by-slot case with a retained FULL/Syncing node: the envelope, blobs and columns all report `finalized: true, executionOptimistic: true`. It fails without the change. The FULL/Valid ...
- #4994294527 lodekeeper 2026-12-20T18:05:43Z packages/beacon-node/src/api/impl/beacon/blocks/utils.ts:83
  https://github.com/ChainSafe/lodestar/pull/10787#discussion_r4994294527
  🔴 **Keep the matching FULL node's execution status.** The boolean here discards it. All three callers then treat a finalized payload as non-optimistic. [The API](https://github.com/ethereum/beacon-APIs/blob/f181312900...
  I ran the real handlers and chain lookup methods with mocked fork choice and DB: slot 32, finalized block at 64, archive miss, hot block and envelope, PENDING/Valid and canonical FULL/Syncing. Previously the slot look...
- #4994294531 lodekeeper 2026-12-20T18:05:43Z packages/beacon-node/src/api/impl/beacon/blocks/index.ts:1243
  https://github.com/ChainSafe/lodestar/pull/10787#discussion_r4994294531
  🟡 **Zero commitments:** I also tried an archived block with no blob commitments and sufficient custody. With a matching canonical EMPTY ancestor retained, both `getBlobs` and `getDebugDataColumnSidecars` returned 404....
- #4994149606 erkancamli 2026-12-20T17:29:27Z packages/beacon-node/src/api/impl/beacon/blocks/utils.ts:81 reply-to=4993620486
  https://github.com/ChainSafe/lodestar/pull/10787#discussion_r4994149606
  Applied in e4f67bd, thanks. The comment now keeps just the precondition and why the guard is needed.
  AI disclosure: I used Claude to help with analysis, code and tests, and reviewed all changes myself.
- #4993620486 lodekeeper 2026-12-20T15:19:43Z packages/beacon-node/src/api/impl/beacon/blocks/utils.ts:81
  https://github.com/ChainSafe/lodestar/pull/10787#discussion_r4993620486
  Optional: the predicate already says which variant matches. I'd keep just the precondition and why the guard is needed.
  ```suggestion
- #4987029881 lodekeeper 2026-12-19T08:35:17Z packages/beacon-node/src/chain/chain.ts:918
  https://github.com/ChainSafe/lodestar/pull/10787#discussion_r4987029881
  **The beacon block is finalized, but its orphaned columns and blobs aren't.**
  This return now lets numeric-slot requests reach [getDebugDataColumnSidecars](https://github.com/ChainSafe/lodestar/blob/da9632de74c80f8dd34a10d654d55a94eceb60f5/packages/beacon-node/src/api/impl/debug/index.ts#L181-L...
- #4981243660 lodekeeper 2026-12-18T17:55:03Z packages/beacon-node/src/chain/chain.ts:918
  https://github.com/ChainSafe/lodestar/pull/10787#discussion_r4981243660
  🔴 **A finalized beacon block can have an orphaned FULL envelope**
  For a Gloas block strictly before the finalized checkpoint, let the canonical variant be EMPTY while its FULL envelope is still in the hot DB. The new fallback correctly returns the beacon block here. But `getSignedEx...
- #4981243678 lodekeeper 2026-12-18T17:55:03Z packages/beacon-node/src/chain/chain.ts:915
  https://github.com/ChainSafe/lodestar/pull/10787#discussion_r4981243678
  🟢 The reason to check the cache is useful; the code already shows the lookup order.
  ```suggestion
- #4981243719 lodekeeper 2026-12-18T17:55:03Z packages/beacon-node/src/chain/chain.ts:925
  https://github.com/ChainSafe/lodestar/pull/10787#discussion_r4981243719
  🟢 I'd keep the reason for the second archive read and drop the speculative lock TODO.
  ```suggestion
- #4721005566 erkancamli 2026-11-27T15:11:38Z packages/beacon-node/src/chain/chain.ts:888 reply-to=4714934746
  https://github.com/ChainSafe/lodestar/pull/10787#discussion_r4721005566
  Addressed by @nflaig in 092e8231ff: the block input cache result now goes through the same `message.slot === slot` check as the hot db read.
  > This reply was drafted with AI assistance (Claude).
- #4721002673 erkancamli 2026-11-27T15:11:21Z packages/beacon-node/src/api/impl/beacon/blocks/utils.ts:87 reply-to=4717271853
  https://github.com/ChainSafe/lodestar/pull/10787#discussion_r4721002673
  Agreed, the finalized block's own payload is still open, `migrateExecutionPayloadEnvelopesFromHotToColdDb` defers it to the next run for the same reason. Fixed in 3ddd2721295c: `isFinalizedPayloadOrphaned` returns fal...
  > This reply was drafted with AI assistance (Claude).
- #4717271853 chatgpt-codex-connector[bot] 2026-11-27T08:42:37Z packages/beacon-node/src/api/impl/beacon/blocks/utils.ts:87
  https://github.com/ChainSafe/lodestar/pull/10787#discussion_r4717271853
  **<sub><sub>![P2 Badge](https://img.shields.io/badge/P2-yellow?style=flat)</sub></sub> Exempt the latest checkpoint's still-unfinalized payload**
  When `slot === chain.forkChoice.getFinalizedBlock().slot` on Gloas, the beacon block is finalized but its own payload is not; `migrateExecutionPayloadEnvelopesFromHotToColdDb()` deliberately defers that payload until ...
- #4714934746 chatgpt-codex-connector[bot] 2026-11-27T01:59:09Z packages/beacon-node/src/chain/chain.ts:888
  https://github.com/ChainSafe/lodestar/pull/10787#discussion_r4714934746
  **<sub><sub>![P2 Badge](https://img.shields.io/badge/P2-yellow?style=flat)</sub></sub> Validate the slot before returning a cached block**
  When resuming from an unfinalized state whose finalized epoch-start slot was skipped, fork choice's dummy node can have slot N while its root belongs to N-1. If that real block is present in `seenBlockInputCache` (for...
- #4711243949 erkancamli 2026-11-26T16:41:47Z packages/beacon-node/src/api/impl/debug/index.ts:179 reply-to=4709751471
  https://github.com/ChainSafe/lodestar/pull/10787#discussion_r4711243949
  Done in 90a350828d39: `blockRootHex` is computed once in `getDebugDataColumnSidecars` and used everywhere the hex root was recomputed, including the two existing uses.
  > This reply was drafted with AI assistance (Claude).
- #4709751471 nazarhussain 2026-11-26T14:28:49Z packages/beacon-node/src/api/impl/debug/index.ts:179
  https://github.com/ChainSafe/lodestar/pull/10787#discussion_r4709751471
  🤖 Nit: `toRootHex(blockRoot)` is now computed twice in this block and again at lines 189 and 206. A `blockRootHex` local, like the one in `blocks/index.ts`, would remove the repeats.

Review bodies
- #6431687749 lodekeeper 2026-12-20T18:05:43Z state=CHANGES_REQUESTED
  https://github.com/ChainSafe/lodestar/pull/10787#pullrequestreview-6431687749
  I missed a FULL/Syncing case in my approval of d8bcfd3. The JSDoc change is fine and the EMPTY guard fixes my earlier repro. The new by-slot path can still return an unverified payload as non-optimistic before archiva...
- #6430934001 lodekeeper 2026-12-20T15:19:43Z state=APPROVED
  https://github.com/ChainSafe/lodestar/pull/10787#pullrequestreview-6430934001
  Thanks @erkancamli, d8bcfd301b addresses my change request. I reran the numeric-slot probe with the real handlers and chain lookup methods, mocked fork choice and storage, and a canonical EMPTY ancestor with hot FULL ...
  The FULL control still returns the columns and blob as finalized. The checkpoint and pruned-ancestor cases passed too. Locally: 30 tests across the two changed suites plus four probe cases passed. CI is still running.
- #6422564316 lodekeeper 2026-12-19T08:35:17Z state=CHANGES_REQUESTED
  https://github.com/ChainSafe/lodestar/pull/10787#pullrequestreview-6422564316
  Thanks @erkancamli, the envelope guard fixes my original repro. The by-slot request went from 200 with the orphan marked finalized on 7f60aa807d to 404 on da9632de74. Both comment suggestions are in too. The two targe...
  I missed two other consumers of the same fallback in my first review. I reproduced incorrect finality there too, details inline. Please also refresh the Description and Cost paragraphs: finalized slots read the archiv...
- #6415504492 lodekeeper 2026-12-18T17:55:03Z state=CHANGES_REQUESTED
  https://github.com/ChainSafe/lodestar/pull/10787#pullrequestreview-6415504492
  @nflaig I’m correcting my earlier recommendation: **don’t merge as-is**. The archive-first fallback fixes the beacon block lookup, but I reproduced a Gloas regression in the by-slot envelope handler. The existing chec...
  The 24 tests in the slot lookup and execution metadata suites passed. The additional case below passes on the base and fails on this head.
- #6085523509 chatgpt-codex-connector[bot] 2026-11-27T08:42:36Z state=COMMENTED
  https://github.com/ChainSafe/lodestar/pull/10787#pullrequestreview-6085523509
  <!-- codex-review-receipt:v1 -->
  ### 💡 Codex Review
- #6082512815 chatgpt-codex-connector[bot] 2026-11-27T01:59:08Z state=COMMENTED
  https://github.com/ChainSafe/lodestar/pull/10787#pullrequestreview-6082512815
  <!-- codex-review-receipt:v1 -->
  ### 💡 Codex Review
- #6075841482 nazarhussain 2026-11-26T14:29:33Z state=DISMISSED
  https://github.com/ChainSafe/lodestar/pull/10787#pullrequestreview-6075841482
  LGTM, few small non blocking comments.
- #6075831295 nazarhussain 2026-11-26T14:28:49Z state=COMMENTED
  https://github.com/ChainSafe/lodestar/pull/10787#pullrequestreview-6075831295
  🤖 **By-root still reports the finalized block as unfinalized** (`packages/beacon-node/src/chain/chain.ts:915-917`, outside the diff)
  ```ts
