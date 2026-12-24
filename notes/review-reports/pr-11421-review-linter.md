# PR #11421 style review (review-linter)

Reviewer: review-linter
Reviewed commit: 11b5a949fc1ed6e88f5b880381ee7ea29694a157

Scope: style and convention only. No comment contradicts the code. No `any`, default exports, underscore-prefixed private fields or string-concatenated logs were added. Imports use `.js` extensions. Overall the style is close to the codebase, with the nits below.

## 1. Single-use helper for a simple check
**File:Line** `packages/beacon-node/src/sync/unknownBlock.ts:1511-1516` (`isValidProposerSignature`), called once at `:1485`
- **Convention:** AGENTS.md "Style learnings": prefer inline logic over single-use helper functions for simple checks.
- **Deviation:** The 3-line helper has exactly one caller. The code that works around it is `wrapError` plus `res.err === null && res.result`.
- **Suggestion:** Inline it in the `case` body, or keep it and drop the JSDoc. The one-line JSDoc only restates the boolean return, and `/** */` is meant for public APIs while this method is private.

## 2. Comment length and style in the new `case` block
**File:Line** `packages/beacon-node/src/sync/unknownBlock.ts:1480-1492`
- **Convention:** A kept comment is 1-2 lines and states what the code can't. The sibling `EXECUTION_ENGINE_INVALID` case has a 3-line comment with a `master` spec link.
- **Deviation:**
  - There are two comments, 2 and 3 lines, plus a link pinned to `v1.7.2`. The repo was bumped to `v1.7.3` in `0afbd58a0b`, and the sibling uses `master`, so the pin is stale and inconsistent.
  - The second comment ("peers may serve a block as soon as it passes gossip validation... others only referenced the root") is longer than the single line it explains.
- **Suggestion:**
  ```ts
  // Another copy may be valid: the root does not commit to the proposer signature, which range sync may not have verified
  ...
  // Ban without downscoring: peers may serve blocks before running the state transition
  ```
  Use the same link form as the sibling case (`master`) or drop it.

## 3. Constant name does not match its contents
**File:Line** `packages/beacon-node/src/chain/blocks/verifyBlocksStateTransitionOnly.ts:17-18`
- **Convention:** `UPPER_SNAKE_CASE` constants should name what they hold.
- **Deviation:**
  - `NATIVE_ALLOCATION_ERRORS` holds error code strings, and it is checked against `.code`.
  - The JSDoc "Depend on the memory available to this node, not on the block, so they must not mark the block as invalid" has no subject (it refers to the errors implicitly). It also explains the behavior at the declaration instead of at the use site, which is a minor point.
- **Suggestion:** Rename to `NATIVE_ALLOCATION_ERROR_CODES`. Make the comment one line: `// Local memory pressure, not a property of the block`.
- **Related nit** (line 72): `(e as {code?: string}).code ?? ""` matches the existing cast in `network/metadata.ts:183`, so it is acceptable. Passing `""` only to satisfy `Set<string>.has` is slightly awkward. `typeof code === "string" && ...has(code)` reads more clearly.

## 4. Doc block on a private helper restates the code
**File:Line** `packages/beacon-node/src/chain/blocks/verifyBlocksSignatures.ts:177-180`
- **Convention:** `//` for implementation comments, `/** */` only for public API. Comments should not restate code.
- **Deviation:** `hasInvalidEmptySyncAggregate` is not exported. Its JSDoc's first sentence restates the function body. Only "`getBlockSignatureSets()` throws a generic error otherwise, and the state transition does not check it" carries information.
- **Suggestion:** Replace with a single `//` line: `// getBlockSignatureSets() throws a generic error for this case and the state transition does not check it`.

## 5. Control-flow assertion in a test and moved comment with em dashes
**File:Line** `packages/beacon-node/test/unit/chain/blocks/verifyBlocksSignatures.test.ts:396-400`
- **Convention:** `it.each` tables with one assertion shape. AGENTS.md "Communication style" says no em dashes (`—`).
- **Deviation:**
  - The `it.each` mixes a resolve case and a reject case, so it needs an `if (isValid) ... else ...` branch inside the test.
  - `verifyBlocksStateTransitionOnly.test.ts:446-449` re-adds an existing 4-line comment (moved by the diff) that contains `—`. It is also longer than the code it describes.
- **Suggestion:**
  - Split into two `it` cases, or put the expectation in the table (for example an `expectation` function).
  - Shorten the moved comment to 1-2 lines without the dash, for example `// A plain state-transition Error must surface as a peer-attributable PER_BLOCK_PROCESSING_ERROR with the block root`.

## 6. Comment now sits above a block that does more than the comment says
**File:Line** `packages/beacon-node/src/chain/blocks/verifyBlock.ts:177-179`
- **Convention:** Comments should describe the code next to them.
- **Deviation:** "All signatures at once. Must be called before verifyBlocksStateTransitionOnly()..." was moved onto an async IIFE. The IIFE now also builds the shufflings and indexed attestations, and it fills the outer `indexedAttestationsByBlock` by mutation. The ordering constraint is still correct.
- **Suggestion:** Keep the ordering sentence. Say that the IIFE also builds the indexed attestations, or move the "Store indexed attestations..." comment (line ~126) next to where they are now filled. That comment still sits on the empty declaration.

## Not flagged
- The `.catch(async (e) => ...)` comment (`verifyBlock.ts:115-116`) is 2 lines and explains non-obvious ordering, so it meets the bar.
- The test `it.each` names, the `for (let i = 0; i < 2; i++)` loops (no assertion inside) and the assertion messages are fine.
- Logging at `unknownBlock.ts:1479` uses structured `errorData`, consistent with the sibling cases.
