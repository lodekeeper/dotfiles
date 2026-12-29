# Review Findings — review-linter — 11522

Reviewer: review-linter
Reviewed commit: 397a9ae56e6ac322d3becc07cab5094344f12b28
Generated at: 2026-12-29 10:55 UTC

# review-linter: PR #11522

Reviewer: review-linter
Reviewed commit: 397a9ae56e6ac322d3becc07cab5094344f12b28

Scope: style and convention only. Read all of `onExecutionPayloadEnvelope`, `validWalk`, `markChainValid`, `nearestPayload`, `checkRedelivery`, `reservePayload` and `importBlock`'s parent check.

## Findings

### 1. should-fix: stale doc comment on `onExecutionPayloadEnvelope`
- **File:Line:** `src/fork_choice/store.zig:1520-1522`. The new behavior is at line 1541.
- **Convention:** a public API doc comment lists the errors the caller must handle (AGENTS.md: document enduring preconditions beside the owning API). It currently says only "`error.PayloadInvalidToValid` means the engine contradicted an earlier verdict."
- **Deviation:** the function now also returns `error.ParentPayloadInvalid` for a `.syncing` envelope. The doc says nothing about it, and still reads as if the Store only checks the envelope and DA. The PR description itself calls out that this doc comment is what led callers to skip the check.
- **Suggestion:** add one line, e.g. "`error.ParentPayloadInvalid` means the payload the block builds on is invalidated." The line is not in the diff, so it needs an edit to the existing comment.

### 2. suggestion: the same condition yields different errors for `.valid` and `.syncing`
- **File:Line:** `src/fork_choice/store.zig:1536` vs `1541`.
- **Convention:** `importBlock` (line 1144) maps an invalid parent to `error.ParentPayloadInvalid`. A `.valid` envelope with an invalidated parent payload goes through `markChainValid` and returns `error.PayloadInvalidToValid`.
- **Deviation:** the PR text says "a syncing envelope now walks the parent chain like a valid one". The walk is the same, but an invalidated parent payload gives `ParentPayloadInvalid` for `.syncing` and `PayloadInvalidToValid` for `.valid`. Tests at store_test.zig:1470 and the existing one at 1455-1456 pin each behavior separately.
- **Suggestion:** this may be intended, because `.valid` really is the engine contradicting an earlier verdict. If so, say that in the doc comment from finding 1 so the split is not read as an accident. Do not unify silently.

### 3. suggestion: `_ = self.validWalk(...) catch return ...` discards the result
- **File:Line:** `src/fork_choice/store.zig:1541`.
- **Convention:** the file uses `try`/`catch unreachable` with a used result, or calls a purpose-named check. Examples are `checkRedelivery` (1598) and `try self.markChainValid(...)` (1536). `validWalk` is a counting function, and `catch` maps its `PayloadInvalidToValid` onto an unrelated name.
- **Deviation:** the call reads as a counting walk used as a boolean check. The error rewrite hides that `validWalk` also fails when `root_base_status == .invalid`.
- **Suggestion:** this is minor. Either add a small `checkParentPayload`-style helper next to `checkRedelivery`, or keep it inline, which matches the AGENTS.md "prefer inline logic for simple checks" note. The inline form is acceptable.

### 4. should-fix (cost, outside pure style): the new walk is O(chain length) per syncing envelope
- **File:Line:** `src/fork_choice/store.zig:1541`, via `validWalk` at 1658-1671.
- **Evidence:** `validWalk` stops only at the first `.valid`/`.pre_merge` payload. During a long optimistic sync every payload is `.syncing`, so each `.syncing` envelope walks back through all earlier syncing payloads. N envelopes cost O(N²). `onBlockSummary` avoids this: it checks only `head_mod.execution(self, parent_node) == .invalid` (line 1144), so it does not walk the chain. The `.valid` path pays the walk once, but it also writes and clears the syncing prefix, so the cost amortizes. The `.syncing` path never shrinks the chain.
- **Suggestion:** check the parent's derived execution status the same way `importBlock` does (`head_mod.execution(self, parent_node) == .invalid`). This stays O(1) per call, assuming the derived status is cached or propagated on invalidation. If it is not, say why a full walk is needed.

### 5. no finding: new test
- `store_test.zig:1461-1475`: the name follows the neighbouring "onExecutionPayloadEnvelope rejects ..." pattern. The one comment ("0x50 builds on 0x30's full node, 0x51 on its empty node") states a non-obvious setup fact and is 1 line, so keep it. There are no loops, so no assertion messages are needed. Double quotes, `.js`-free Zig, and no `any`/default-export concerns apply.

## Summary
Code style is otherwise consistent with the codebase. Fix the stale doc comment (1) and consider the per-envelope walk cost (4).
