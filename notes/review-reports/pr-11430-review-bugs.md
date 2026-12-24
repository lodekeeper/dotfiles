# PR #11430 review: bug hunter

Reviewer: review-bugs
Reviewed commit: 89d4ee688cb7740541dc94faf3110a70f0ca4f23

PR: fix: serve epoch committees of older states (ChainSafe/lodestar#11430)
Files: `packages/beacon-node/src/api/impl/beacon/state/index.ts`, `packages/beacon-node/test/unit/api/impl/beacon/state/getEpochCommittees.test.ts`

## Result

No functional bugs found.

## What was verified

### Epoch window vs shufflings the state holds
- `getEpochCommittees` rejects `|epoch - stateEpoch| > 1` with a 400 before the lookup (`index.ts:317`). So `epoch` is always previous, current or next relative to `computeEpochAtSlot(state.slot)`.
- JS `BeaconStateView.getShufflingAtEpoch` -> `EpochCache.getShufflingAtEpochOrNull` (`epochCache.ts:986`) covers `epoch - 1`, `epoch` and `nextEpoch`. `previousShuffling`, `currentShuffling` and `nextShuffling` are all non-null fields (`epochCache.ts:157-161`, always set in `createFromState` and `afterProcessEpoch`), so the throwing branch can't be reached from this endpoint.
- Native `NativeBeaconStateView.getShufflingAtEpoch` -> `BeaconStateView.zig:1673` -> `epoch_cache.zig:915` covers `computePreviousEpoch(epoch)`, `epoch` and `epoch + 1`. The `NO_SHUFFLING` throw is outside the allowed window.
- State bytes from the historical path or a persisted checkpoint go through `loadOtherState`. Both the JS path (`createCachedBeaconState`) and the native path (`initCachedState`, `BeaconStateView.zig:1302`) build a full epoch cache with all three shufflings.

### Genesis / epoch 0
- With `stateEpoch = 0`, the API only allows epochs 0 and 1, since epoch is unsigned and -1 can't be requested.
- JS: epoch 0 -> `currentShuffling`. At genesis `previousShuffling` is set to `currentShuffling` (`epochCache.ts:417-420`). Epoch 1 -> `nextShuffling`.
- Native: `computePreviousEpoch(0) == 0`, so epoch 0 returns `previous_shuffling`. That one is built with `initEpochShufflingRc(..., previous_epoch = 0)` from the same active set as current, so it is the epoch 0 shuffling. Epoch 1 -> `next_shuffling`.
- Decision root at slot 0 is the anchor root in both implementations (`epochShuffling.ts:123`, `epoch_shuffling.zig:156`). At slot > 0, pivot `max(0, start(epoch-1) - 1)` is always `< state.slot` for epochs inside the window. `getShufflingDecisionRoot` can't throw here either (and this is unchanged from unstable).

### Cached shuffling vs state shuffling
- Both lookups use the same `state.getShufflingDecisionRoot(epoch)`. A cache hit keyed by `(epoch, decisionRoot)` is the same shuffling the state holds. The seed comes from the randao mix at `epoch - MIN_SEED_LOOKAHEAD - 1`, and changes to the active set land at least `MAX_SEED_LOOKAHEAD` epochs ahead, so both are fixed by the decision block. Gloas/ePBS execution requests processed in the envelope only touch exit/activation epochs `>= current + 1 + MAX_SEED_LOOKAHEAD`, and committee shuffling doesn't depend on balances. So FULL and EMPTY variants with the same decision root can't diverge for the requested epoch.
- For native views, `getShufflingDecisionRoot` recomputes from block roots, while `ShufflingCache.processState` keys on the stored `previous/current/nextDecisionRoot`. If those ever differed, the old code returned 500. The new fallback serves the state's own shuffling, which is correct for that state.
- `importBlock.ts:660` and `verifyBlock.ts:134` already use the same `cache ?? state.getShufflingAtEpoch(epoch)` pattern, and `lodestar/index.ts:335` reads the shuffling straight from the state.
- If a pending cache promise is cancelled it resolves to `null`, and the `??` fallback handles that correctly.

### Memoization / retention
- JS view returns the `epochCtx` shuffling by reference. The handler only reads it (`flatMap`, `Array.from(committee)`), so shared state is never mutated.
- Native view memoizes a JS copy of the shuffling in `cachedShufflingAtEpoch` (`nativeBeaconStateView.ts:319`). On a long-lived cached native view (for example the finalized checkpoint state, when the cache misses) this keeps at most 3 shufflings until the view is dropped from its cache. That is bounded memory, not a correctness bug. The native view is opt-in (`nativeStateTransition`), and the cache is still tried first. The block import path does the same.

### New unit test
- Uses the existing pattern from `getStatePtc.test.ts`: `vi.spyOn` on the `utils.js` namespace, and the auto-mocked `ShufflingCache` with `get.mockResolvedValue(null)`.
- The state is a 16-validator Electra genesis state at slot 0, so the committees are non-empty. On unstable the test fails (the cache miss threw a 500), and it passes with the fallback. It covers the genesis/epoch 0 JS path. It doesn't cover the native view or `epoch = stateEpoch +/- 1`. That's a coverage gap, not a bug.
- I didn't run the test. This worktree has no `node_modules`, and installing is out of scope for this review. It was checked by reading the code only.
