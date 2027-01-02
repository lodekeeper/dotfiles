# Review Findings — review-bugs — 11031

Reviewer: review-bugs
Reviewed commit: d762d75ff2c81568c72f3adbdb8806266f19b78b
Generated at: 2027-01-02 03:11 UTC

# PR #11031 review: bug hunter

Reviewer: review-bugs
Reviewed commit: d762d75ff2c81568c72f3adbdb8806266f19b78b

## Findings

### 1. Restored start fails instead of falling back when the head moves during restore (should-fix)

- **File:Line**: `packages/beacon-node/src/chain/chain.ts:744-746` (with `packages/beacon-node/src/chain/regen/queued.ts:259-270` and `packages/beacon-node/src/chain/regen/regen.ts:133-195`)
- **Bug**: `init()` advances the restored fork choice from `restored.slot` (the clock slot when validation *started*) to the current clock slot. If the head changes, it calls `await this.regen.getState(head.stateRoot, RegenCaller.restoreForkChoice)` with no error handling. The queued `getState` calls `StateRegenerator.getState(stateRoot, caller)` with `allowDiskReload = false`. It can only seed from in-memory states, and it throws `TOO_MANY_BLOCK_PROCESSED` above 160 blocks. The restore only put the head chain's states in memory (base → head). The kept persisted checkpoint states on disk can't be used on this path.
- **Evidence**:
  - `validateSnapshot` computes the dry-run head at `currentSlot` captured before the replay.
  - `replayToFinalizedState` can replay up to `MAX_BLOCKS_TO_REPLAY_FROM_ANCHOR` = 2048 blocks from an older anchor after a crash. Add the head replay and startup regularly runs past one or more epoch boundaries before `init()`.
  - At an epoch boundary, `onTick` pulls up justification and `updateHead` re-filters viability. That can move the head to another branch.
  - Nothing catches the rejection: `BeaconNode.init` runs `await chain.init()` at `nodejs.ts:372` without a catch.
- **Scenario**: long non-finality with two competing branches that forked more than 5 epochs back. The head is more than 5 epochs past finality, so `base` is the newest persisted checkpoint state on the head chain (`loadNewestHeadCheckpointState`). Restore crosses an epoch boundary, the pull-up or viability change moves the head to the other branch, and `getClosestHeadState(newHead)` is null. Regen walks the other branch back past the fork point. The only in-memory states there are the anchor/finalized ones, more than 160 blocks away, so it throws `NO_SEED_STATE` or `TOO_MANY_BLOCK_PROCESSED`. `chain.init()` rejects and the node exits during startup. The snapshot was already consumed, so the next start is from the anchor. The node needs an extra crash and restart, in exactly the incident conditions operators restart in. The PR says "if anything does not match, the node starts from the finalized state", which doesn't hold on this path.
- **Fix**: wrap the regen in a try/catch. On failure, either:
  - call `this.regen.updateHeadState(head)` without a state, which uses `allowDiskReload = true`, logs on error and does not throw, or
  - regen with disk reload allowed, so the kept persisted checkpoint states can serve as seeds.
  
  Add a `restoreForkChoice.test.ts` case where the clock passes an epoch boundary between `loadPersistedForkChoice` and `init()` and the head changes. No current test moves the head between validation and `init()`.

## Checked, no functional bug found

- **Codec / ProtoArray.fromSnapshot**:
  - All `ProtoBlock` fields round-trip, including the Gloas `parentBlockHash` and payload fields.
  - Gloas variant indices and pruned late FULL variants match live `maybePrune` behavior.
  - Vote indices survive prune adjustment, and NULL votes keep their slot.
  - `computeDeltas` with NULL current votes adds the full justified balance to each next vote, so weights equal the live tree after its next `updateHead`.
  - Equivocators are skipped.
  - Dry run and real restore use the same inputs: `updateTime` pulls up with `unrealizedJustified.balances`, not the getter. So the head-equality check in `initializeForkChoiceFromSnapshot` is deterministic.
- **Head-state replay** (`replayToHeadState`, `replayToFinalizedState`):
  - The epoch-boundary checkpoint states are correct.
  - The state root is checked at the head.
  - Source release is idempotent on error paths: TS `release()` is a no-op, and native `deinit` nulls its fields.
  - Gloas replay matches regen: deferred parent payload, and the FULL node shares the block's `stateRoot`.
- **DB vs snapshot ordering**:
  - `persist()` captures first and drains writes after. Every block in fork choice had its write pushed before `onBlock`, and the same holds for envelopes.
  - The archive awaits its own post-prune snapshot before `deleteOrphanedBlocks`.
  - Races I found (a skipped finalized persist, a shutdown persist racing an archive run) only leave an older snapshot whose missing blocks, or whose finalized epoch below the anchor, are caught by `validateSnapshot`, so the result is a fallback, not a bad restore.
- **Use-once and write gating**:
  - Both slot files are cleared before validation.
  - `isForkChoiceProven` blocks writes until finality passes `snapshot.unrealizedFinalized.epoch` and the head is Valid.
  - `chainInitFailed` falls back cleanly and drops `persistedCheckpoints`.
- **EL verdicts**: every post-merge node is restored as Syncing. The fcU in `init()` goes through `applyForkchoiceUpdatedResult`, so VALID validates the head and its ancestors, and INVALID invalidates and recomputes the head.
- **Kept checkpoint states** (`PersistentCheckpointStateCache.init(keep)`): the tier eviction order with unsorted `readKeys` gives the same final tiers. `deleteAllEpochItems` goes by `epochIndex`, so no files are orphaned.
- **Orphan cleanup** (`sweepUnknownHotBlocks`): canonical detection through the `canonicalParents` chain plus the archive parent index is sound. Blocks only reach the DB after `onBlock`, so the sweep can't delete a block fork choice is about to learn.
- **fcU once per epoch during sync**: the skip applies only when `fromRangeSync`, the head is Valid and more than one epoch behind the clock. `onClockEpoch` flushes the last head. Finality changes always send.
- **`JobItemQueue`**:
  - `drain()` only waits on jobs pushed before the call.
  - `dropAllJobs` now rejects jobs with `QUEUE_ABORTED`, which both write-queue callers already ignore.
  - The LIFO reject path is unused by `JobItemQueue` users.
- **Perf note, not a bug**: while range syncing with the EL returning VALID, every finalization now also drains the write queues and writes a full snapshot (capture, zstd, fsync). That is extra I/O, with no correctness impact.
