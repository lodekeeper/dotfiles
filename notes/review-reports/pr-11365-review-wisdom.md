# Review Findings — review-wisdom — 11365

Reviewer: review-wisdom
Reviewed commit: f78e2431a6f3d20853935b80e9f7bb239ea11cd9
Generated at: 2026-12-23 13:05 UTC

Scope: PR #11365 "chore: update consensus specs to v1.7.2" (TS + Zig changes, specrefs excluded). Compared against consensus-specs v1.7.1..v1.7.2 `specs/heze` (= consensus-specs#6050).

## Summary

The change is a clean removal that matches the spec delta:

- The `remove_validator_pq_registration` / `remove_builder_pq_registration` paths are gone from exit, slashing, consolidation and builder exit in both TS and Zig. No references are left anywhere in `packages/` or `src/`.
- The new "target has not initiated an exit" guard in `processValidatorPqRegistrationRequest` (TS `:47`, Zig `:46`) is a separate check right after the active check. That matches the spec and the existing source/target checks in `processConsolidationRequest`.
- The spec tests in v1.7.2 cover the new behaviour (`consolidation_target_initiated_exit`, `full_exit_keeps_pq_registration`, `builder_exit_request__keeps_pq_registration`, sanity `..._keep_pq_registrations`), so no extra unit tests are needed for it.

Good patterns worth keeping:

- **Narrower API after the removal.** `PqRegistrationPositions.set` now takes `position: number` / `usize` instead of `number | null` / `?usize`. The "null clears" sentinel branch is gone from both the TS and the Zig cache.
- **Least privilege on parameters.** Zig `processConsolidationRequest` now takes `epoch_cache: *const EpochCache`. The positions cache parameter was dropped from every exit path along with its now-dead imports, so call sites carry only what they use.
- **Doc and signature agree again.** TS `initiateValidatorExit` no longer takes `validatorIndex`, so its NOTE ("takes a `validator` as argument instead of the validator index") is accurate again.
- **Reworked tests make the remaining invariant explicit.** For example, `heze_test.zig` "rebuilt for a clone that dropped uncommitted registrations" now asserts `get(0) == null` on both states. That turns the inline comment into a checked fact.

## Findings

### 1. Builder PQ registration tests claim "overwrites" but never reach the overwrite branch (low priority)

**File:Line**
- `packages/state-transition/test/unit/block/processPqRegistrationRequests.test.ts:319` (`it("registers and overwrites builder PQ registrations")`)
- `src/state_transition/block/process_parent_execution_payload_test.zig:76` (`test "Heze registers and overwrites validator and builder PQ registrations"`), builder assertions at `:193-194`

**Principle**: Testability and meaningful names. A test name should describe the behaviour its inputs actually exercise, and twin TS/Zig tests should check the same things.

**Current**: The builder request sequence is `b0 → pq0`, `b1 → pq0`, `b1 → pq1` (Zig: `0x31`, `0x31`, `0x32`).
- The second request is dropped by the "PQ data is not already registered" check, which runs before the overwrite loop (spec, TS `processBuilderPqRegistrationRequest.ts:28`, Zig `process_builder_pq_registration_request.zig:31`).
- The third request is therefore a first-time append for `b1`, not an overwrite.
- The TS test now asserts both entries' contents, but that state is reached without the overwrite branch.
- The Zig test lost its only builder content assertions (the removed post-exit checks) and now checks only `length == 2`. If the overwrite path were broken, or a duplicate were accepted in place of the append, the Zig test would still pass.

The request sequence and the "overwrites" wording predate this PR. The PR retitled both tests and rewrote their builder assertions, so now is a good time to align them.

**Suggested**: Give `b1` a real overwrite with non-conflicting data, then assert entry contents in both languages:

```ts
processBuilderPqRegistrationRequest(indexed, {sourceAddress: b0.executionAddress, builderPubkey: b0.pubkey, pqData: pq0});
// Rejected: pq0 is already registered by b0
processBuilderPqRegistrationRequest(indexed, {sourceAddress: b1.executionAddress, builderPubkey: b1.pubkey, pqData: pq0});
processBuilderPqRegistrationRequest(indexed, {sourceAddress: b1.executionAddress, builderPubkey: b1.pubkey, pqData: pq1});
// Overwrites b1's registration in place
processBuilderPqRegistrationRequest(indexed, {sourceAddress: b1.executionAddress, builderPubkey: b1.pubkey, pqData: pq2});

expect(state.builderPqRegistrations.length).toBe(2);
expect(state.builderPqRegistrations.getReadonly(1).builderPubkey).toEqual(b1.pubkey);
expect(state.builderPqRegistrations.getReadonly(1).pqData).toEqual(pq2);
```

In Zig, add a fourth `b1` request (e.g. `@splat(0x33)`). Then read both `builder_pq_registrations` entries with `getValue` and `expectEqualSlices` the `builder_pubkey`/`pq_data`, as the validator half of the same test already does (`:181-190`).

If you'd rather keep this PR minimal, drop "overwrites" from the builder test names instead.

**Why**: Once removal is gone, overwrite and duplicate rejection are the only state-changing paths for builder registrations. The spec note added in #6050 says a re-registering builder "inherits the existing PQ registration" and "the new execution address can overwrite the registration", so overwrite is now the main lifecycle path. Unit tests that name and exercise that branch directly keep future refactors of the builder scan (for example, an indexed lookup like the validator positions cache) honest without needing the full spec fixtures. Matching assertions keep the TS and Zig twins from drifting.

## Verdict

Apart from the test-naming/coverage nit above, code quality is solid. No significant improvements suggested.
