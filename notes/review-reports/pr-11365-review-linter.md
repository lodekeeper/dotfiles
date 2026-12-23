# Review Findings — review-linter — 11365

Reviewer: review-linter
Reviewed commit: f78e2431a6f3d20853935b80e9f7bb239ea11cd9
Generated at: 2026-12-23 13:02 UTC

# PR #11365 style review (review-linter)

Reviewer: review-linter
Reviewed commit: f78e2431a6f3d20853935b80e9f7bb239ea11cd9

Overall: code style is consistent with the codebase. The PR is mostly deletions plus signature cleanups. No new `any`, default exports, string-concatenated logging, or untyped errors. Added comments are 1 line and carry rationale. I found one nit.

## Findings

### 1. (nit) Drive-by signature change in `processConsolidationRequest.zig`
1. **File:Line**: `src/state_transition/block/process_consolidation_request.zig:27`
2. **Convention**: Sibling operation processors take `epoch_cache: *EpochCache`. Examples are `processWithdrawalRequest`, `processVoluntaryExit`, `initiateValidatorExit` and `processRegistryUpdates`. The repo asks for one concern per commit and for following existing patterns.
3. **Deviation**: The PR changes this parameter to `*const EpochCache`. The change is unrelated to the PQ-removal cleanup. It is not mentioned in the PR description. It makes this one function the odd one out among the process* functions. Callers still compile because `*EpochCache` coerces to `*const EpochCache`.
4. **Suggestion**: Revert to `*EpochCache` to keep the diff to one concern. Alternatively, say in the PR description that the const-ness is intentional.

## Checked, no issues
- **TS import cleanup:** unused `ForkSeq`, `CachedBeaconStateHeze`, `BLSPubkey` and `ValidatorIndex` imports were removed. `.js` extensions are intact.
- **`processVoluntaryExit.ts`:** inlining `validatorIndex` matches the "prefer inline logic over single-use variables" learning.
- **Comments:**
  - `// Izar is not implemented yet` in `specTestIterator.ts` is one line of rationale and acceptable. The wording differs slightly from the `// Izar is not implemented.` in `ensure-config-is-synced.test.ts`. That is not worth a change.
  - The Zig doc comment in `pq_registration_cache.zig` was updated to drop the "exits" mention.
  - The perf test header comment was updated.
  - I found no stale references to removal, exit or swap-and-pop in `pqRegistrationCache.ts`, `util/heze.ts`, `utils/heze.zig` or `pq_registration_cache.zig`.
- **Spec-faithful comment-free checks:** the new `exitEpoch !== FAR_FUTURE_EPOCH` guards in TS and Zig have no added comments and match the surrounding style. The TS version uses a named `targetValidator` local, and the Zig version uses an inline `get`. Both are fine.
- **Test names:** renamed to match the new behaviour ("registers and overwrites ...").
- **Test assertions:** no new loops without assertion messages.
