# PR #11031 follow-up review: 685db8cad40 (delta from d762d75ff2)

Scope: `git diff d762d75ff2 685db8cad40`. I read the full source around each change, not just the hunks.

Verification run at 685db8cad40 (no files edited):

- `pnpm vitest run --project unit` on snapshot.test.ts, loadPersistedForkChoice.test.ts, restoreForkChoice.test.ts, dbCPStateDatastore.test.ts, fileCPStateDatastore.test.ts, blockArchiver.test.ts, regen/queued.test.ts and cli beacon.test.ts: 8 files, 85 tests pass.
- `pnpm vitest run --project unit-minimal` on persistentCheckpointsCache.test.ts: 51 tests pass.
- `pnpm --filter @lodestar/beacon-node check-types`: passes.

## Review points

### 1. `--forceCheckpointSync` discards the persisted fork choice: FIXED

- `packages/cli/src/cmds/beacon/handler.ts:219-222` sets `chain.ignorePersistedForkChoice = true` when `args.forceCheckpointSync` is set.
- `packages/beacon-node/src/node/nodejs.ts:245`: that option is the only consumer, and it clears the snapshot store without calling `loadPersistedForkChoice()`. So `restoredStateKeys` is `[]` and `regen.init([])` removes every checkpoint state from the last run.
- The help text at `packages/cli/src/cmds/beacon/options.ts:79` is updated, and the test at `packages/cli/test/unit/cmds/beacon.test.ts` covers the flag being on and off.
- `beaconHandlerInit` is the only options path for the `beacon` command. `initBeaconState.ts:54` already rejects `forceCheckpointSync` without a checkpoint source, so no new combination is opened.

### 2. The head can no longer move between validation and `chain.init()`: FIXED (3 nits below)

What I checked:

- **Constructor.** `chain.ts:510-532` and `forkChoice/index.ts:136-145` advance to `clock.currentSlot` and recompute the head. Any `blockRoot`/`stateRoot` difference throws and falls back to the anchor.
  - Gloas EMPTY/FULL variants share the block `stateRoot` (`protoArray.ts` `onExecutionPayload` copies the PENDING node). The replay also ignores `payloadStatus` for ancestry. So a variant flip on the same block does not trigger a false fallback.
  - Justified pull-up at epoch ticks uses the stored `unrealizedJustified.balances` (`forkChoice.ts` `onTick`). So seeding the caches after `initializeForkChoiceFromSnapshot` is safe.
- **Fallback cleanliness.** Caches are seeded only inside `if (restored)` (`chain.ts:535-544`). `restoredStateKeys = []` (`chain.ts:563`), so `init()` removes all last-run files. `restoredFinalizedEpoch` is null, so the anchor fork choice persists normally. The checkpoint events from the discarded fork choice reach only `SeenBlockInput.onFinalized` (`seenGossipBlockInput.ts:142`), which prunes an empty cache at that point. One gap: the restored states are not released (nit N3).
- **Skipped ticks.** Only `onClockSlot` is gated (`chain.ts:2217`). Its per-slot work is pruning keyed on the passed slot, so the next tick prunes everything older and nothing is lost. The skipped `metrics.clockSlot`, `validatorMonitor.onceEveryEndOfEpoch` and fork choice `updateTime` are caught up at the next tick.
  - `onClockEpoch` is not gated (`chain.ts:2311-2329`). Its side effects use the clock epoch. The non-finality persist is blocked by `restoredFinalizedEpoch` (`chain.ts:883`), since the constructor advance cannot finalize past `snapshot.unrealizedFinalized`. `lastCatchUpFcuEpoch` is null at start.
  - `PrepareNextSlotScheduler` is not gated. It calls `recomputeForkChoiceHead` with the same fork choice inputs, so the head does not change. It only sends fcU with a fee recipient, and no proposer can be registered before the REST API starts (`nodejs.ts:427+`).
- **Head movement during `init()`.**
  - `regen.init` and `archiveStore.init` (pruneHistory, historical regen) do not touch fork choice.
  - The re-emitted `forkChoiceFinalized` (`chain.ts:742`) leads to `onForkChoiceFinalized` and the archive job, which prune only.
  - `loadFromDisk` only reads the head state.
  - The fcU runs after `isInitialized = true` (`chain.ts:745-756`), so an INVALID verdict arrives after `init()` resolves.
  - `Network.init` reads the head state synchronously right after `await chain.init()` (`nodejs.ts:372-376`, `network.ts:169`), before any clock macrotask can run.
- **Regen in `init()` removed.** The head state is added and pinned in the constructor (`chain.ts:542-543`), so `getHeadState()` cannot miss before the first post-init tick.

### 3. State root in the checkpoint datastore key: FIXED (residual gaps are nits N1 and N2)

- **Key format.** `db.ts:11-59`: `toDatastoreKey` is 40 + 32 bytes. `datastoreKeyToCheckpoint` reads `subarray(0, 40)`, so both formats parse. `datastoreKeyToStateRoot` returns null for old 40-byte keys.
- **Migration, file store.** `file.ts:12,64-68` accepts 82- and 146-character names. Old names parse to a checkpoint with a null root, `getUsablePersistedStates` rejects them (`loadPersistedForkChoice.ts:287`), and `PersistentCheckpointStateCache.init` removes them because they are not in `keep` (`persistentCheckpointsCache.ts:226-230`). `remove(oldKey)` maps back to the 82-character name.
- **Migration, DB store.** `readKeys` returns raw keys, with the same handling as above. `dbCPStateDatastore.test.ts` covers both formats.
- **Restore check.** `loadPersistedForkChoice.ts:289-291` compares against `block.stateRoot` only when the checkpoint block is at the epoch start. I confirmed the CRCS is the block post-state (`importBlock.ts:441-445`), Gloas payload import adds no checkpoint state, and the FULL node shares the PENDING `stateRoot`, so the last-node-wins map is safe. Loaded bytes are hashed against the key root (`loadPersistedForkChoice.ts:322-326`), and a mismatch is released and dropped from `persistedStateKeys`, then removed by `init()`.
- **`init()`.** A kept key whose checkpoint already has a different in-memory state, or a second key for the same checkpoint, is removed (`persistentCheckpointsCache.ts:233-240`). Every kept key is marked unverified, including ones matched to an in-memory state, whose file bytes are hashed on first reload.
- **Reload.** `getOrReload` checks `hasStateRoot` for every reload (`:313-318`). An unverified item whose read fails, throws or mismatches goes to `removeCorrupt` (`:271-276, 334-335`). `removeCorrupt` keeps a state added during the read without its key (`:971-985`). `untrack`, `deleteAllEpochItems` and successful reloads clear `unverifiedKeys`, and tiers stay in sync.
- **Archive raw-bytes path.** `getStateOrBytes` routes unverified items through `getOrReload` (`:345`). `frequencyStateArchiveStrategy.ts:113-115` falls back to `regenCheckpointState` when that returns null. Every other reader goes through `getStateOrBytes`: `getStateOrBytesByCheckpoint`, the voluntary-exit pruning in `onForkChoiceFinalized`, and custody.
- **Persist.** The root is hashed from the same in-memory state that gets serialized (`persistentCheckpointsCache.ts:895,913`).
- **Gap.** `chain.getPersistedCheckpointState` and the `readLatestSafe` path still serve raw, unverified last-run bytes (N1).

### 4. Use-once price documented: FIXED (wording nit N6)

- `packages/cli/src/options/beaconNodeOptions/chain.ts:367` and the `loadPersistedForkChoice` JSDoc match the behavior:
  - the snapshot is cleared before validation (`loadPersistedForkChoice.ts:97-98`);
  - the restored chain does not persist until finality passes `restoredFinalizedEpoch` (`chain.ts:883-890`);
  - the next run starts from the anchor and persists again, so restarts alternate while finality stalls.

### 5. Invalid nodes left out of the snapshot: FIXED

- **Remap.** `protoArray.ts:258-290` does a single forward pass. Parents always have lower indices: prune keeps order, `onBlock` appends, and `onExecutionPayload` appends FULL after PENDING. So `snapshotIndices[node.parent]` is always resolved, and every descendant of a dropped node is dropped, including a FULL node created later under an Invalid PENDING. The remapped `parent` fits the `fromSnapshot` check `node.parent < i && parent.blockRoot === expected` (`protoArray.ts:186-193`).
- **Gloas.** An Invalid FULL node drops only itself and its descendants. PENDING and EMPTY stay, which satisfies `fromSnapshot`'s PENDING+EMPTY requirement (`protoArray.ts:229-235`). PTC votes are dropped only when the block (PENDING or pre-Gloas node) is dropped (`:271,282`), so a FULL-only drop keeps them. Invalidation flips PENDING and EMPTY together (`invalidateNodeByIndex`), so a lone Invalid EMPTY, which `fromSnapshot` would reject as malformed, is not produced today.
- **Votes.** `forkChoice.ts:257-266` maps `voteNextIndices` through `snapshotIndices` and skips `NULL_VOTE_INDEX`. A vote on a dropped node becomes NULL with `INIT_VOTE_SLOT`, and `addLatestMessage` (`forkChoice.ts:2351`) then accepts the next vote. This matches live weighting, where `applyScoreChanges` already zeroes weight on Invalid nodes. `fromSnapshot` copies the arrays unchanged (`forkChoice.ts:240-243`).
- **Justified checks.** `loadPersistedForkChoice.ts:181-186` rejects a snapshot whose justified or unrealized-justified root has no node. A Gloas justified block with only its FULL node dropped still passes, as intended.

### 6. Storage probe reads each block once: FIXED

- `db.block.has()` is a full `getBinary` (`packages/db/src/abstractRepository.ts:114-116`). It is now cached per root (`loadPersistedForkChoice.ts:208-216`).
- The archive fallback `getSlotByRoot` is an index lookup. `executionPayloadEnvelope.has` runs only for the single FULL node of a block.

### Other changes

- **Orphan deletion helper** (`archiveBlocks.ts:426-434`). The order is unchanged: columns, then envelopes, then blocks. Columns are now deleted for orphan blocks without a stored envelope (deduped by root). Envelope deletes are filtered to Gloas slots, and envelopes only exist post-Gloas. The `archiveStore.ts:313-316` log context is correct. No regression.
- **`removePartFiles`** (`atomicWrite.ts:37-42`). The snapshot dir is its own folder, and its writes are serialized by the persister (`snapshotStore.ts:53`). The checkpoint dir cleanup runs at the start of `chain.init()` (`file.ts:29`), before any persist can start. Errors there are now swallowed, which is fine.
- **`RestoreRejected` as `LodestarError`** (`loadPersistedForkChoice.ts:79-83,127-136`). `code` wins over `detail`, the message is the code, and type-check passes.
- **Drain-timeout log** (`chain.ts:876-879`). It is accurate: `hotDbWritePoisoned` is set on a drain timeout (`chain.ts:821`) and on a failed write (`writeBlockInputToDb.ts:93`).

## New issues

No must-fix or should-fix issues found.

### N1 (nit) Last-run checkpoint bytes are still served unverified through the lodestar API

- **Where:** `packages/beacon-node/src/chain/chain.ts:1092-1110`; `packages/beacon-node/src/api/impl/lodestar/index.ts:245-247`.
- **Scenario:** after a restore, `GET /eth/v1/lodestar/persisted_checkpoint_state?checkpoint_id=<root>:<epoch>` does `readKeys().find(...)` and then `cpStateDatastore.read(key)`. Without `checkpoint_id` it calls `readLatestSafe()`. Neither consults `unverifiedKeys` or hashes against the key root, so a kept last-run file with a flipped byte is served as is. The commit message says a last-run state "is never served or archived before that". That holds for the archive and debug-state APIs, but not this endpoint.
- **Fix:** for a given checkpoint, go through `regen.getCheckpointStateOrBytes()` (verified) and serialize if it returns a state. Or compare `hashTreeRoot` of the loaded bytes with `datastoreKeyToStateRoot(key)` before returning. Otherwise, narrow the wording in the commit message.

### N2 (nit) Downgrade with the DB datastore breaks `readLatestSafe` on older versions

- **Where:** `packages/beacon-node/src/chain/stateCache/datastore/db.ts:55-59` (new 72-byte keys).
- **Scenario:** older versions parse keys with `ssz.phase0.Checkpoint.deserialize(key)`. I checked that this throws `Checkpoint size 72 not equal fixed size 40`. With `--chain.nHistoricalStatesFileDataStore false`, a downgraded node run with `--lastPersistedCheckpointState`, or calling the persisted checkpoint API, fails in `getLatestSafeDatastoreKey`.
  - A plain downgraded start is fine: the old `init()` removes all keys without parsing them (merge-base `persistentCheckpointsCache.ts:215-228`).
  - The commit message only covers the file store ("leaves those files on disk"). For the DB store the old version removes them at init.
- **Fix:** mention the DB-store behavior in the commit/PR notes. No code change needed.

### N3 (nit) The constructor fallback does not release the restored states

- **Where:** `packages/beacon-node/src/chain/chain.ts:522-532`.
- **Scenario:** when `initializeForkChoiceFromSnapshot` throws (now expected whenever an epoch boundary moves the head during the restore), `restored.headState` and every `restored.checkpointStates[i].state` are dropped without `release()`. That includes the base state loaded from disk. Native state transition is the default (cli test "uses the native state transition by default"), so several full native states stay allocated until GC runs the zapi finalizer (`class_runtime.zig` calls `deinit`). `validateSnapshot` releases them on its own error paths.
- **Fix:** in the catch, release `restored.headState` and each checkpoint state that is not `anchorState`, then set `restored = null`.

### N4 (nit) Fork choice time lags by up to one slot if `init()` crosses an epoch

- **Where:** `packages/beacon-node/src/chain/chain.ts:747-752`; `packages/fork-choice/src/forkChoice/forkChoice.ts:869-877`.
- **Scenario:** `archiveStore.init()` with `--pruneHistory` can take 30s+ ("Still pruning historical data"). If the clock enters a new epoch meanwhile, `init()` skips the catch-up by design, and fork choice stays at the constructor slot until the next `ClockEvent.slot`. A block of the new epoch reaching `forkChoice.onBlock` in that window fails with `INVALID_BLOCK/FUTURE_SLOT`, although the clock-based sanity check passed. Network and sync start after `init()`, so the window is at most one slot and hard to hit.
- **Fix:** none needed. Ticking into the new epoch at the end of `init()` would bring back the problem this commit removes, since `Network.init()` reads the head state synchronously right after. At most, note the one-slot window next to the existing comment.

### N5 (nit) A same-epoch Gloas head change now also falls back to the anchor

- **Where:** `packages/beacon-node/src/chain/forkChoice/index.ts:136-145`, with `protoArray.ts:1795-1806` (EMPTY/FULL effective weight zeroed when `slot + 1 == currentSlot`) and `protoArray.ts:1099-1102` (`shouldExtendPayload` is true without a proposer boost, and the snapshot keeps none).
- **Scenario:** the snapshot is captured in slot S and the dry run also runs in S. It holds block B at S-1 with both variants, and block C at S built on B's EMPTY. In the dry run the variant weights are zeroed and the tiebreak picks FULL, so the head is B and B's state is replayed. The replay then outlasts the slot, and at S+1 the constructor uses real weights. If B-EMPTY (C plus its votes) outweighs B-FULL, the head becomes C, the check throws, and the node starts from the anchor with the snapshot already consumed.
  - Before this commit the constructor used the dry-run slot, and `init()` regenerated the moved head.
  - The outcome is the safe fallback. It needs a restart within the slot of the last import, so it is rare. The JSDoc "e.g. after an epoch passed" covers it loosely.
- **Fix:** none required. If wanted, advance the constructor instance to the dry-run slot first, compare there, then tick to the current slot without recomputing the head, which `init()` already does within the epoch.

### N6 (nit) The `ignorePersistedForkChoice` help says "before finality has advanced"

- **Where:** `packages/cli/src/options/beaconNodeOptions/chain.ts:367`.
- **Scenario:** the actual threshold is `snapshot.unrealizedFinalized.epoch` (`chain.ts:563,883`). If finality advances only to what the restored votes already imply, the restored run still does not persist. An operator who sees the finalized epoch advance once after a restore may expect the next restart to resume.
- **Fix:** "before new votes advance finality past the restored fork choice" (the wording of the log at `chain.ts:885`).

VERDICT: CLEAN
