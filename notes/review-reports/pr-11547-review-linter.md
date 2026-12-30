# Review Findings — review-linter — 11547

Reviewer: review-linter
Reviewed commit: fbb93588e00205335d132338cba212580093814b
Generated at: 2026-12-30 11:55 UTC

# Style review: PR #11547 (review-linter)

Reviewer: review-linter
Reviewed commit: fbb93588e00205335d132338cba212580093814b

Scope: style only. Biome binary is not installed in this worktree, so formatting and import order were checked by eye, not by tooling. No `any`, default exports, underscore-prefixed fields, string-concatenated logs or missing `.js` extensions in the added code. Metrics are untouched.

## Findings

### 1. suggestion: comment restates the code
- File: `packages/fork-choice/src/forkChoice/fastConfirmation/utils.ts:460` (new code, line above `if (msg.executionStatus === ExecutionStatus.Invalid) continue;`)
- Convention: AGENTS.md "Comments": default is zero. Keep a comment only for a non-obvious protocol rule, ideally with a spec link.
- Deviation: "Optimistic sync: the weight of an invalidated node must not be applied to its ancestors" mostly restates the guard on the next line. Only the "why" (optimistic-sync spec) is non-obvious, and it carries no reference.
- Suggestion: delete it, or shorten it to one line with the reference, e.g. `// Votes for invalid payloads are dropped, matching head computation (bellatrix/optimistic-sync.md)`. Note that this guard is only in `ensureVoteMaps`. The other `getLatestMessage` users (`utils.ts:509`, `utils.ts:764`) intentionally keep invalid votes per the PR description. A comment saying so near those sites would help future readers more than this one.

### 2. suggestion: vague JSDoc on `getLatestMessage`
- File: `packages/fork-choice/src/forkChoice/fastConfirmation/types.ts:151`
- Convention: JSDoc on public API should state a precondition or semantics the signature does not (compare the other `FastConfirmationContext` members, which mostly have none).
- Deviation: "The statuses are those of the node the message supports" is ambiguous. `root` is a block root, while `payloadStatus` and `executionStatus` belong to the (root, payloadStatus) node. A reader can't tell this from the sentence.
- Suggestion: `/** executionStatus is that of the (root, payloadStatus) node the message supports */`.

### 3. suggestion: Zig doc comment narrates and cross-references
- File: `src/fork_choice/fast_confirmation.zig:274` (the added sentence in the `blockScores` doc comment)
- Convention: the doc comment above it states the spec function and the algorithm. Behavioural notes are fine, but "As in `head.zig`" points at a sibling file whose comment can drift.
- Deviation: minor. It is accurate (`head.zig:12` says the same) but not self-contained.
- Suggestion: `a vote for a node whose payload chain is invalid counts for no block.` and drop the "As in `head.zig`" prefix.

### 4. suggestion: test fixture style (Zig)
- File: `src/fork_choice/store_test.zig:351`, `:371`, `:359`
- Convention: neighbouring tests in this file build `Store.initFromSummary` with local `const config`/`const allocator = testing.allocator` bindings (see `onPayloadValid validates down...` just below: `const allocator = testing.allocator; const config = &@import("config").mainnet.config;`).
- Deviation: the first new test inlines `&@import("config").mainnet.config` and the provider struct literal in a 200+ char line, and the second uses `gloasConfig()` with a local. The two tests are inconsistent with each other and with the neighbour. Magic tags (`0x20`, `0x30`, `1`) are used without names.
- Suggestion: bind `const config = &@import("config").mainnet.config;` and a shared `const provider: StateProvider = .{...}` once per test so the `initFromSummary` call fits on one line. Optionally name the tags (`const block_a = 0x20`).

### 5. suggestion: Zig loop assertions lack context
- File: `src/fork_choice/store_test.zig:363` and `:385`
- Convention: repo rule "add assertion messages for loops or repeated assertions".
- Deviation: both `testing.expectEqual` calls run inside a `for` over cases (`invalidated`, `payload_index`) with no case label. A failure won't say which iteration failed. `std.testing.expectEqual` has no message parameter, so this is a limitation of the API.
- Suggestion: either print the case with `std.debug.print` on failure via `errdefer`, e.g. `errdefer std.debug.print("invalidated={}\n", .{invalidated});` at the top of the loop body, or split into separate tests.

### 6. nit: test file reuses helpers across two utility modules
- File: `packages/fork-choice/test/unit/forkChoice/fastConfirmationInvalidVotes.test.ts:195-204`
- Convention: `fastConfirmation*.test.ts` files import fixtures from `fastConfirmationTestUtils.js`. `proposerHeadTestUtils.js` is used by the proposer-head tests.
- Deviation: this test imports `makeState` from the first and `makeStore`, `toProtoBlock`, `gloasConfig`, etc. from the second. That is workable, but `makeStore` also exists in `fastConfirmationTestUtils.ts:123`, which makes it easy to pick the wrong one.
- Suggestion: leave as is, or add a one-line comment/alias naming why the proposerHead store is needed (Gloas config). Not worth blocking.

### 7. nit: `as unknown as Logger` cast
- File: `packages/fork-choice/test/unit/forkChoice/fastConfirmationInvalidVotes.test.ts:238`
- Convention: AGENTS.md prefers real types over casts. Check `fastConfirmationPause.test.ts` (imports `vi`, same logger need) and reuse its logger helper if it has one.
- Deviation: ad hoc double cast to build a partial Logger.
- Suggestion: reuse the existing helper if present. Otherwise acceptable for a test.

## Comment / code contradictions
None found. The new comments are consistent with the code.

## Summary
No must-fix or should-fix style issues. Seven suggestion/nit items, mostly comment trimming and Zig test tidiness. Functional and parity questions (invalid votes still counted in the FFG support estimate and in the `utils.ts:509`/`:764` sums) are out of scope for this style pass.
