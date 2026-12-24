# PR #11421 review: bug hunter

Reviewer: review-bugs
Reviewed commit: 11b5a949fc1ed6e88f5b880381ee7ea29694a157

PR: ChainSafe/lodestar#11421 "fix: do not download invalid blocks by root again" (base unstable 2af25086c2)

## Verdict

No functional bugs found.

I could not find a path where a valid block gets its root banned in `knownBadBlocks` for a reason local to this node. I also found no attestation shape where the signature-set path and the state transition disagree in a way that bans a valid block. Every disagreement I found ends either in a correct ban (the block is invalid) or in a generic error that is not banned.

Tests: I did not run them locally because the checkout has no `node_modules` and I was told not to install. On the head commit, `gh pr checks` reports all 57 checks passing, including Unit Tests, Type Checks, Lint and the spec tests.

## Extra case: attestations the signature-set path and the state transition classify differently

How each layer classifies a block:

- **Signature-set path** (`signaturesPromise`): it ends one of three ways.
  - A generic `Error`, either thrown while building the sets in the IIFE or thrown by the native verifier in the worker and turned into a job rejection.
  - `BlockError INVALID_SIGNATURE`, either from the BLS verifier returning `false` or from the new empty sync aggregate pre-check.
  - Success.
- **Native `verifySignatureSets`** (`bindings/napi/bls_verifier.zig:61`): it returns `false` only for a malformed or invalid signature, or an invalid pubkey in a single set. Cache, length and interface problems throw instead: `EmptyIndices`, `PubkeyIndexNotFound`, `TooManyIndices`, `CommitteeParticipantsMismatch`, `InvalidBitLength`, `ThreadPoolNotInitialized` and others.
- **State transition** (batch mode, `verifySignatures: false`): this is the default because `disableBlsBatchVerify` is false. The TS and native implementations behave the same here.

| Attestation in block | Signature-set path | State transition | Outcome in BlockInputSync |
| --- | --- | --- | --- |
| Committee index >= committees per slot (pre-Electra `data.index` or an Electra committee bit) | `getBeaconCommittees` throws a generic error in the IIFE | Rejects (`validateAttestation` committee count) | `PER_BLOCK_PROCESSING_ERROR`, banned. Correct |
| `aggregation_bits` length != committee size | `BitArray.intersectValues` throws a generic error (ssz 1.9.4) | Rejects (length assert) | Banned. Correct |
| `data.slot` epoch outside the shuffling window | `getShufflingAtEpoch` throws a generic error | Rejects (target epoch check) | Banned. Correct |
| All-zero aggregation bits, Electra+ | Native `EmptyIndices`: the committee path returns `participants == 0`, the fallback `aggregateIndices` returns `InvalidLength`. Generic job rejection | Rejects ("Every committee in aggregation bits must have at least one attester") | Banned. Correct |
| All-zero aggregation bits, phase0 | Generic (`EmptyIndices`) | Rejects through `isValidIndexedAttestation` (`indices.length > 0`) | Banned. Correct |
| **All-zero aggregation bits, Altair to Deneb** | Generic (`EmptyIndices`) | **Accepts.** `processAttestationsAltair` (`block/processAttestationsAltair.ts:60-72`) and `process_attestation_altair.zig:88-110` skip `isValidIndexedAttestation` when `verifySignature` is false, and pre-Electra `validateAttestation` has no non-empty check | The generic error is rethrown after the state transition resolves: `BEACON_CHAIN_ERROR`, default branch, dropped and **not banned**. This is the "generic error with a passing state transition" case. The block is invalid under the spec (`is_valid_indexed_attestation` requires `len(indices) > 0`), so it is never imported. Not banning it is the conservative side. Same behavior as before the PR, and the gap is in `@lodestar/state-transition`, outside this PR |
| Electra, one of several committees has zero attesters | Set built over the remaining participants, BLS may pass | Rejects | Banned. Correct |
| Gloas payload attestation with zero bits | Native `EmptyIndices` (generic) | Rejects (`isValidIndexedPayloadAttestation`, `indices.length === 0`) | Banned. Correct |
| Attester slashing with empty, unsorted or out-of-range indices | Generic error or a BLS verdict | Rejects | Banned. Correct |

The reverse case, where the state transition passes but the signature path returns `INVALID_SIGNATURE` for a valid block, needs BLS to return `false` on a correct set. I found no way to get there:

- **Shuffling:** it comes from `shufflingCache.getSync(epoch, decisionRoot) ?? preState0.getShufflingAtEpoch(epoch)`, keyed by decision root.
- **Committee pubkeys:** `committeePubkeysId` is read from the same `EpochShuffling` object. Native ids increase monotonically (`committee_pubkeys.zig` `publish`), so a stale id cannot alias another shuffling's aggregates.
- **Pubkey set:** committees are disjoint and aggregation is commutative. For any attestation the state transition accepts, the pubkey set equals the spec's indexed attestation.

Answer: no valid block is banned through this path. The only "fine, not banned" outcome is the Altair to Deneb zero-bits case above, plus any local failure in the signature path while the state transition passes.

## Maintainer questions, checked against the code

### Can a valid block reach `PER_BLOCK_PROCESSING_ERROR` / `INVALID_STATE_ROOT` / `INVALID_SIGNATURE` / `BLACKLISTED_BLOCK` for local reasons?

- **BLS pool:** native verify returns `false` only for cryptographic failures. Pool, cache and initialization problems reject the job with a generic `Error`, and closing the pool rejects with `QueueError QUEUE_ABORTED`. With this PR, a generic error waits for the state transition and is rethrown if the state transition passes (`BEACON_CHAIN_ERROR`, not banned). An abort is rethrown immediately, and `processBlocks` returns `emptyResult` for it.
- **Abort:** `ErrorAborted` in `verifyBlocksStateTransitionOnly.ts:107` is raised outside the `try` that wraps errors as `PER_BLOCK_PROCESSING_ERROR`. The signal is only aborted in `finally`, after `Promise.all` settles.
- **Native errors:** `PoolExhausted` and `OutOfMemory` are now rethrown raw and become `BEACON_CHAIN_ERROR`. The codes match: `throwStfError` uses `@errorName(err)` as the N-API error code (`BeaconStateView.zig:2211-2222`). `postState.hashTreeRoot()` is outside the `try`, so an allocation failure there is not blamed on the block either. I looked through the other native STF errors for local ones:
  - `InvalidState` and `StateCallDepthExceeded` come from `acquireState`. They are not reachable because beacon-node never calls `release()` on state views.
  - Thread-pool errors only occur with `disableBlsBatchVerify`, and only at init or shutdown.
  - Pubkey-cache and committee-pubkey errors happen in the BLS path, not the STF.

  I found none that a valid block can reach.
- **Regen:** failures become `PRESTATE_MISSING`, which is retried.
- **Gloas parent payload variants:** a missing FULL parent fails in sanity checks with `PARENT_PAYLOAD_UNKNOWN`, which is retried. The STF reads `parentExecutionRequests` from the block body (`processParentExecutionPayload.ts:26`), so the result depends only on the block and the parent state.
- **EL/DA:** these produce `EXECUTION_ENGINE_ERROR`, `EXECUTION_ENGINE_INVALID` and `DATA_UNAVAILABLE`, none of which are in the new ban list. The state transition runs with `executionPayloadStatus: valid` and `Available`, which only makes it more permissive.
- **`BLACKLISTED_BLOCK`:** this is local by operator choice. The list comes only from the CLI (`chain.ts:367`) and cannot change at runtime, so banning matches it.
- **Race guard:** `removeAndBanAllDescendants` skips roots that fork choice has already imported.

### `signaturesPromise.catch` + `stateTransitionPromise` inside `Promise.all`

- **Unhandled rejections:** none. Every promise gets its handler in the same synchronous run: `signaturesPromise` through `.catch`, and the rest as `Promise.all` elements. The state transition promise is awaited a second time inside the catch handler, and that is handled too.
  - Side effect: base `2af25086c2` built the indexed attestations synchronously after creating `verifyExecutionPayloadsPromise`. If `getAttestingIndices` threw there, `finally` aborted the signal and that promise was left without a handler. It throws `ErrorAborted` on its next loop iteration (`verifyBlocksExecutionPayloads.ts:98`), which was an unhandled rejection for segments with more than one block. Moving the build into the IIFE removes this.
- **Which error wins, single block (the BlockInputSync case):** `verifyBlocksStateTransitionOnly` runs the STF synchronously, so its promise is already rejected when `Promise.all` subscribes. Its rejection settles first, ahead of any signature-path error.
  - This includes the pre-check `INVALID_SIGNATURE`. That error goes through `return verifyBlocksSignatures(...)` from an async IIFE, which adds thenable-resolution ticks.
  - Both outcomes are banned codes.
- **Which error wins, multi-block segment:** a `BlockError` rejects at once. A generic error waits, then surfaces as the STF error if the STF fails, or as itself if it passes. Blame lands on the right block because the IIFE builds indices for every block before any BLS submission, and the STF reports the first failing block.
- **Behavior change (not a bug):** a generic signature error in range sync now runs the full segment STF instead of stopping at the next block through the abort signal.

### Empty sync aggregate pre-check vs the spec

- **Matches the spec:** `eth_fast_aggregate_verify` returns true only for empty pubkeys with `G2_POINT_AT_INFINITY`. Empty pubkeys with any other signature fall through to `FastAggregateVerify([])`, which is invalid. So "all bits zero and signature != infinity" means the block is invalid.
- **Same condition as the old throw:** `syncCommitteeBits.uint8Array.every(b => b === 0)` is equivalent to `intersectValues(committeeIndices).length === 0`, because `Bitvector[512]` has no padding and the committee has `SYNC_COMMITTEE_SIZE` entries. That is exactly when `getSyncCommitteeSignatureSet` used to throw a generic error.
- **The doc comment holds:** TS `processSyncAggregate` and native `process_sync_committee.zig:44-81` check this only under `verifySignatures`. With `disableBlsBatchVerify`, both STFs reject the block themselves, again with a banned code.
- **Block production is unaffected:** Lodestar produces `G2_POINT_AT_INFINITY` for empty aggregates (`syncContributionAndProofPool.ts:140`, `:240`), so locally built blocks do not trip the check.

### Proposer signature re-check in `unknownBlock.ts`

- **Sound reasoning:** the block root commits to everything except the outer proposer signature, randao and the bid signature included. If that signature is valid, every copy with this root carries the same invalid message.
- **Errors do not ban:** `wrapError` turns verifier errors (closing pool, `PubkeyIndexNotFound`) into "drop without ban".
- **Cached copy is cleared:** `removeAllDescendants` prunes `seenBlockInputCache`, so the next reference re-downloads instead of reusing the bad cached copy.
- **No unhandled rejection:** `getBlockProposerSignatureSet` needs no state and does not throw for a well-formed block. Both `processReadyBlock` call sites have `.catch`.
- **The await gap is safe:** while the re-check runs, the status stays `processing`, so `processReadyBlock` returns early for the same item, and `addByBlockInput` does not replace an existing block input.

## Residual notes (not bugs)

- **Allow-list:** `NATIVE_ALLOCATION_ERRORS` only covers known codes. Any future local, non-block exception inside `preState.stateTransition()` would be classified `PER_BLOCK_PROCESSING_ERROR`, and that is now a ban rather than a drop. A TS STF `RangeError: Array buffer allocation failed` is one example, but the TS STF is not the default (`nativeStateTransition: true`). I found no such error a valid block can reach today.
- **Not cached as bad:** a block whose `proposerIndex` is outside the pubkey cache is dropped, not banned, because the re-check throws. That is conservative, and the download path already rejects these blocks before processing.
