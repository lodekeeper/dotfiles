# PR #11430 security review: fix: serve epoch committees of older states

Reviewer: review-security
Reviewed commit: 89d4ee688cb7740541dc94faf3110a70f0ca4f23

Scope: `packages/beacon-node/src/api/impl/beacon/state/index.ts`, `packages/beacon-node/test/unit/api/impl/beacon/state/getEpochCommittees.test.ts`

Summary: one Low finding (memory retention on cached native state views). No validation bypass, cache poisoning, or consensus-affecting issue. The fallback can't return a shuffling that disagrees with the cache.

## Findings

### 1. Fallback memoizes a full JS copy of the shuffling on long-lived `NativeBeaconStateView` instances

1. **File:Line**: `packages/beacon-node/src/api/impl/beacon/state/index.ts:327`
2. **Vulnerability**: Uncontrolled resource consumption / memory retention (CWE-400, CWE-401-like retention, not a true leak)
3. **Attack vector**:
   - `nativeStateTransition` defaults to `true` (`packages/beacon-node/src/chain/options.ts:137`), so production states are `NativeBeaconStateView`.
   - `NativeBeaconStateView.getShufflingAtEpoch` (`packages/state-transition/src/stateView/nativeBeaconStateView.ts:319-325`) stores the result in `cachedShufflingAtEpoch`. Nothing clears that map, so it lives as long as the view.
   - The binding (`bindings/napi/BeaconStateView.zig:1603-1629`, `to_napi_value.zig:156-176`) copies data into new ArrayBuffers: `activeIndices`, `shuffling` and about 2048 separate committee arrays. That's about 12 bytes per active validator, roughly 12 MB per epoch on mainnet (about 1M active validators). Native state views share their epoch-cache shufflings through refcounts, but these JS copies are made once per view and never shared.
   - `getStateResponseWithRegen` returns the cached view object itself: `regen.getStateSync` gives back the `FIFOBlockStateCache` entry, `getBlockSlotState` returns `preState` unchanged when there are no slots to process, and finalized/justified return the in-memory checkpoint state.
   - The fallback runs only on a shuffling-cache miss. The cache keeps the 4 highest epochs, which is `{E+1..E-2}` during most of head epoch `E`. So `GET /eth/v1/beacon/states/{root|slot}/committees?epoch={stateEpoch-1}` misses for every cached block state in epoch `E-2` and for older in-memory checkpoint states (finalized, justified, non-finality periods). Forked states with other decision roots miss for all three epochs.
   - With the default `maxBlockStates=64`, that is up to about 31 block states at the start of each epoch, plus checkpoint states. Each one keeps its own extra copy of about 12 MB (up to 3 epochs per view on forks), until FIFO or checkpoint pruning drops the view. That's a peak of roughly 300 to 400 MB extra RSS, and a caller can trigger it again every epoch. A node with a raised `--chain.maxBlockStates` or a non-finality period with forks retains more.
   - This is exactly the cost the codebase already avoids on the import path: the `ShufflingCache.has()` doc says it exists to avoid memoizing heavy shufflings in `NativeBeaconStateView` (#9579, used at `importBlock.ts:484-487`). The in-thread argument ("the state already holds the shufflings") holds for the JS `BeaconStateView`, which returns epochCtx references. It does not fully hold for the native view, which allocates and keeps a copy.
   - Exposure: the beacon API has no authentication and binds `127.0.0.1` by default. It is often exposed to remote VCs, explorers and indexers, and an indexer polling committees for finalized or older states would trigger this with no bad intent at all. The default `debug` namespace already allows much heavier one-off allocations (full state SSZ), which is why this is rated Low.
4. **Severity**: Low
5. **Mitigation**: Don't memoize on the fallback path. Options, in order of preference:
   - Add a non-memoizing accessor to `IBeaconStateView` (for example `computeShufflingAtEpoch(epoch)`, or `getShufflingAtEpoch(epoch, {memoize: false})`). The native version calls `this.binding.getShufflingAtEpoch(epoch)` without storing it in `cachedShufflingAtEpoch`. The JS version keeps returning the epochCtx reference.
   - Or, when `filters.slot` and/or `filters.index` are set, build only those committees with `getBeaconCommitteeCountPerSlot` and `getBeaconCommittee`, so the full-epoch copy isn't needed for the common filtered queries. Note that these also memoize per key, but they are much smaller.
   - Keep the current behaviour of not inserting the fallback shuffling into `chain.shufflingCache` (see verified item 4).

## Verified, no issue

1. **Epoch window vs. shufflings held by the state.** The handler allows `|epoch - stateEpoch| <= 1` and the query is `Schema.Uint` (`packages/api/src/beacon/routes/beacon/state.ts:449`). That matches exactly the previous/current/next shufflings in the JS view (`epochCache.ts:986-997`) and the native view (`epoch_cache.zig:915-925`). All three are always populated: JS `nextShuffling: EpochShuffling` is non-nullable, and native uses non-optional RC fields. So `getShufflingAtEpoch` can't throw for an epoch that passes the check. `getShufflingDecisionRoot(epoch)` was already called for the same epochs before this change.
2. **Genesis / epoch 0.** `Schema.Uint` rules out epoch -1, so `stateEpoch = 0` allows only `{0, 1}`.
   - JS: at genesis `previousShuffling = currentShuffling` and `case this.epoch - 1` (-1) can't be reached.
   - Native: `computePreviousEpoch(0) = 0`, so epoch 0 hits `previous_shuffling`, which is computed for epoch 0 from the same active set and so equals current.
   - Decision roots match between JS and native: the anchor block root at slot 0, otherwise the pivot clamped to slot 0, which is the genesis block root.
3. **Can the cached and state shufflings disagree?** No. The cache key `(epoch, decisionRoot)` comes from the same state.
   - The shuffling depends on the seed, which is the RANDAO mix at the end of epoch N-2, set by beacon blocks up to the pivot block. It also depends on the active set, which is fixed at least `MAX_SEED_LOOKAHEAD + 1` epochs ahead.
   - Gloas FULL and EMPTY variants share `block_roots`, so they get the same decision root.
   - Payload-envelope execution requests (exits, consolidations, deposits) schedule through `compute_activation_exit_epoch`, which is at least current+5, so they can't change the active set within the ±1 window.
   - Builders are not part of the validator shuffling.
   - On a miss the state's own shuffling is the authoritative answer. The cache-hit path is unchanged.
4. **No shared-cache poisoning or eviction.** The fallback reads from the state and never writes to `chain.shufflingCache`. An API caller therefore can't insert old-epoch or forked shufflings into the cache that gossip validation and block import depend on.
5. **No mutation of shared data.** For the JS view the returned `EpochShuffling` is the epochCtx object, which may also be in the shuffling cache. The handler only reads it (`flatMap`, `Array.from(committee)`).
6. **CPU / regen cost.** Same as the in-thread conclusion. For transient views from `loadOtherState` (historical or persisted checkpoint bytes), the native copy is negligible next to the load itself, and the view is garbage-collected after the response.

## Unit test (non-security notes)

- The test only covers the JS `BeaconStateView` (`new BeaconStateView(generateCachedElectraState())`). Production defaults to `NativeBeaconStateView`, which is where the copy and memoization happen.
- It only checks `epoch = stateEpoch`. The production failure in the PR body (finalized near the end of an epoch) is the `stateEpoch - 1` case, and neither `±1` epoch is tested.
- It doesn't assert that a cache hit still wins over the state, for example by giving `shufflingCache.get` a sentinel shuffling.
- Not run: the worktree has no `node_modules`, and installing is outside this review's permissions. The `vi.spyOn` on the `utils.js` module namespace follows existing precedent (`getStatePtc.test.ts`).
