# Review Findings — review-linter — 11477

Reviewer: review-linter
Reviewed commit: 855bb38c44f5412b5999c3dcff8f8a3df0d353a0
Generated at: 2026-12-30 06:40 UTC

# PR #11477 style review (review-linter)

Reviewer: review-linter
Reviewed commit: 855bb38c44f5412b5999c3dcff8f8a3df0d353a0

## Verdict

Code style is consistent with the codebase. No must-fix or should-fix findings.

## Checked

- `bindings/napi/ForkChoice.zig:597-603`: `executionStatuses` matches the neighbouring getters (`self.enter()`, `&self.inner.store`). `js.Uint8Array.alloc(...)` plus `try out.toSlice()` is the same pattern as `BeaconStateView.zig:280`.
- `src/fork_choice/head.zig:154-173`: new function names are camelCase, the doc comment is one line and states a non-obvious guarantee (ordering, no head computation). `writeBlockExecutionStatuses` keeps the moved comment, so it is not new comment slop. `compute()` now calls the helper, so the logic is not duplicated.
- Ordering: `writeExecutionStatuses` iterates in index order, which is the same parent-first assumption `compute()` already made (loop over `0..n`). Nothing new is introduced. I did not verify prune or compaction keeps this order beyond that.
- `bindings/src/fork-choice.d.ts:247`: the JSDoc is accurate and short. It dropped the "Still returned when ... no head" sentence, which no longer applies. No stale comment. The `head.zig:297` comment ("`execution` is complete here, so callers can still read it after this error") is still true, since `store.zig:1141` reads the cache after `InvalidJustifiedPayload`.
- `bindings/test/forkChoice.test.ts`: double quotes, `.js` import extension, named imports, no `any`. `throw Error(...)` matches the existing line 154 style. There are no loops, so no assertion-message rule applies. There are no new comments.
- Call sites in `nativeForkChoice.ts` (lines 1031, 1148, 1178) only use the returned array in `refreshExecutionStatuses`. I found no place that relied on the status read leaving the head computed. The follow-up `updateHead()` / `storeHead()` computes it on demand.

## Findings

None.

## Suggestions (optional, non-blocking)

- `bindings/test/forkChoice.test.ts:~286`: the test name is long. It is fine as is.
