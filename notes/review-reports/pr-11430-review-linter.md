# PR #11430 style review

Reviewer: review-linter
Reviewed commit: 89d4ee688cb7740541dc94faf3110a70f0ca4f23

## Findings

### 1. Comment wording (nit)
**File:Line** `packages/beacon-node/src/api/impl/beacon/state/index.ts:326`
**Convention:** AGENTS.md allows a comment only for rationale the code can't carry. The sentence is allowed on that basis, but it is one comma splice and the second clause doesn't say why the fallback is needed.
**Deviation:** `// The cache only keeps the shufflings of the latest epochs, the state can be older`
**Suggestion:** Keep it to one line and name the reason, or delete it:
```suggestion
      // shufflingCache only keeps the latest epochs, older states need the shuffling from the state itself
```

## Checked, consistent
- Double quotes, `.js` extensions, named exports, no `any`. No new `Error`s. The removed 500 `ApiError` is not replaced.
- The new line is about 113 chars. Biome `lineWidth` is 80 in `biome.jsonc` but the file's existing lines (e.g. the `ApiError(400, ...)` lines) exceed it too, so Biome's formatter handles it. Run `pnpm lint` to confirm.
- Test: the `vi.spyOn(stateUtils, "getStateResponseWithRegen")` plus `afterEach(vi.restoreAllMocks)` pattern matches `getStatePtc.test.ts` and `attester.test.ts`. The test has no loops, so no assertion-message rule applies. Naming and imports follow existing tests. The test file name and `describe` name match the endpoint.
- No em dashes.

Otherwise, code style is consistent with the codebase.
