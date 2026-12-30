# Review Findings — review-linter — 11538

Reviewer: review-linter
Reviewed commit: 3c73129c1ea6a7b8228ffd67a1d3a8afd6e9d6ee
Generated at: 2026-12-30 04:45 UTC

# Style review: PR #11538 (review-linter)

Reviewer: review-linter
Reviewed commit: 3c73129c1ea6a7b8228ffd67a1d3a8afd6e9d6ee

Scope: style/convention only. I read `Store.prune` in `src/fork_choice/store.zig` in full, `NativeForkChoice.prune`, `archiveStore.processFinalizedCheckpoint` and `archiveBlocks`. Lagging-job semantics looked consistent with the change: `archiveBlocks` reads ancestors and non-ancestors for the job's own root, and `prune` is called with that same root. No functional findings were raised, since those are out of scope.

Biome-type issues (quotes, `.js` imports, named exports, no `any`) are clean in the TS files. Added comments are short and carry real information, so there is no comment slop.

## Findings

### 1. packages/fork-choice/src/forkChoice/interface.ts:306 (suggestion)
- **Convention:** the JSDoc on an interface method states the contract. It should be accurate for every call, not only the lagging case.
- **Deviation:** "Prune items up to a finalized root, which is older than the finalized checkpoint while the archiver lags." The clause reads as if the root is always older than the checkpoint. It is equal to it when the archiver is caught up. The TS fork choice implementation and the native one both accept the equal case. This makes the comment slightly wrong against the code.
- **Suggestion:** `Prune items up to a finalized root. It may be older than the finalized checkpoint while the archiver lags.` Or reuse the wording from `bindings/src/fork-choice.d.ts`: "the current finalized block or an ancestor of it".

### 2. bindings/src/fork-choice.d.ts:225-231 (suggestion)
- **Convention:** other methods in this declaration file document their throw behaviour where it is caller-visible (see the neighbouring `onPayloadInvalid` and `VerdictResult` docs).
- **Deviation:** the new JSDoc describes the precondition ("current finalized block or an ancestor of it") but not what happens when it is violated. The new tests assert `UnknownBlock` and `NotFinalized`, and neither is mentioned in the declaration. The doc is also three lines wrapped at an odd point, with the "Returns" sentence glued to the precondition.
- **Suggestion:** add one line, e.g. `Throws UnknownBlock if the root is not in the store, NotFinalized if it is not on the finalized chain.` Keep the existing `Returns` line as is.

### 3. packages/fork-choice/test/unit/forkChoice/nativeNonAncestors.test.ts:286 (suggestion)
- **Convention:** repo style asks for explicit types on complex functions. Local helpers in this file take typed parameters.
- **Deviation:** `pruneRoots` has no return type. This is minor, since it is a local test helper and the return type is inferred as `Set<string>`.
- **Suggestion:** optional `(root: RootHex): Set<RootHex> =>`. Skip if you prefer inference for test-local helpers.

### 4. packages/fork-choice/test/unit/forkChoice/nativeNonAncestors.test.ts:269 (suggestion)
- **Convention:** test names in this file describe the observable behaviour (see the nearby `it(...)` titles above it).
- **Deviation:** the title is long ("still lists the blocks of a later finalization after pruning for a lagging archive job"). It is accurate, but it is the longest title in the file. The test also has two independent behaviours: the prune result, and the later listing plus a second prune.
- **Suggestion:** no change needed. Optionally shorten to "lists a later finalization's blocks after pruning for a lagging job".

## Consistent with the codebase
- `store.zig`: the doc comment on `prune` is accurate and in the same style as the neighbouring Zig doc comments. The error names `UnknownBlock` and `NotFinalized` match the existing error-set naming.
- `store_test.zig`: the new test sits next to the related prune tests and follows `tagRoot`/`optimisticSummary` usage. The spec runner change is mechanical.
- `NativeForkChoice.prune`: the stale-guard comment was removed along with the guard. The class-level doc bullet was updated ("given finalized block"), so there is no stale text.
- Test imports in `nativeNonAncestors.test.ts` use `fromHexString` from `@chainsafe/ssz`, matching the rest of that file. The source uses `fromHex` from `@lodestar/utils`, matching its own file.

No must-fix or should-fix items. Four suggestions, of which #1 is the only one that is a (small) comment accuracy issue.
