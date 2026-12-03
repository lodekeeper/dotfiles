# PR #10745 landed-merge response QA

## Verdict

**Approved with one wording precision:** say detaching the retry avoids delaying *subsequent slot callbacks/pruning*. The current `onSlot()` already runs its pruning calls before awaiting HTTP, so the current callback's pruning is not waiting on that poll.

## Exact source evidence

- Inspected remote head fetched as `FETCH_HEAD`: `8aa5acd86f45bca8875b8d538498e2e180936e80`.
- Local worktree remains at earlier merge `147d5089dd4b1b189790ec062f9f6f206af8461a`.
- `git diff 147d5089dd4b1b189790ec062f9f6f206af8461a 8aa5acd86f45bca8875b8d538498e2e180936e80 -- packages/builder` is empty. This includes the corrected boolean poll mock.
- At the fetched head, `onSlot()` prunes first, then awaits a stale status retry. The real clock catches rejected callback promises, ignores abort errors and logs other failures. With its default serialized slot loop it awaits the callback before scheduling the next tick, so a long HTTP retry delays subsequent slot work.
- `pollBuilderStatus()` has a `finally` that clears the in-flight flag, not a catch that consumes rejections. Ordinary status/payment API failures are generally converted to null/false in the tracker/helpers, but that is not a promise-wide guarantee against rejection. A detached call must retain the guard and attach rejection handling, preserving the current clock's abort-aware error handling.
- Repository-wide `git grep` at the fetched head found all `mockPendingPayments` calls in `builder.test.ts` and `builderStatusTracker.test.ts`. Calls either use defaults or two-item payment tuples. None supplies the optional third position item. Removing this unused helper option is non-blocking; removing it coherently includes its tuple types, index override and comment.

No source/test/dependency/tracking/external mutations or tests were performed. Only this report was written. Nico's reported 391 builder + 41 CLI passes are his local evidence, not this reviewer's rerun. No current-head CI or renewed PR approval claim is made. The earlier published merge branch should not be applied to the now-updated PR.

## Approved response

Verified `8aa5acd`: the builder files match `147d5089dd`, including the boolean poll mock, so the merge-conflict blocker is cleared. Thanks for applying it.

Both nits are non-blocking. Detaching the retry would avoid delaying subsequent slot callbacks/pruning on HTTP; I would retain the in-flight guard and handle rejection at the detached call site (the clock currently catches awaited callback failures). No current `mockPendingPayments` caller supplies the third position item, so it can be removed.
