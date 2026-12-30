# Review Findings — review-linter — 11543

Reviewer: review-linter
Reviewed commit: 352279880b0500ecca9bbfb9860aa04b767f71bf
Generated at: 2026-12-30 09:30 UTC

# PR #11543 style review (review-linter)

Reviewer: review-linter
Reviewed commit: 352279880b0500ecca9bbfb9860aa04b767f71bf

## Summary

Code style is consistent with the codebase. Two optional comment suggestions, no must-fix or should-fix items. No `any`, default exports, import problems, string-concat logging or bare `Error` were added. Test names are descriptive, and the `it.each` and Zig `for` loops are over two verdict kinds with no per-iteration data to label.

## Findings

1. **suggestion** `packages/fork-choice/src/protoArray/protoArray.ts:1115` (new `// The node closest to the from node that carries the current node's payload`)
   - Convention: AGENTS.md#comments says to comment only what the name can't carry.
   - Deviation: the comment is accurate (the highest-index node of the payload group the walk is in), but "closest to the from node" is easy to misread. It sits beside a name that already says "payload top".
   - Suggestion: delete it, or reword to "Highest-index node sharing the payload of the node being walked". The invariant that matters is the one at the use site (lines 1179-1181).

2. **suggestion** `packages/fork-choice/src/protoArray/protoArray.ts:1179-1180` (rewritten comment in the `!conflict` branch)
   - Convention: kept comments are 1-2 lines and state a non-obvious rule.
   - Deviation: it is 2 lines, which is fine, but "The LVH is older than the justified node, it still covers every payload built on that node" partly restates the JSDoc added at lines 1010-1012. The second sentence ("Gloas nodes that inherit the justified node's payload keep its status") is the useful part.
   - Suggestion: keep only that sentence, or trim the first. Optional.

No comment contradicts the code:
- `interface.ts` `NothingToInvalidate` wording ("payload") matches the new semantics.
- The TS JSDoc ("never reaches the payload the justified node carries, ... every payload between it and the from node is invalidated") matches the loop.
- The Zig doc bullets match `count = if (conflict) @min(i, 1) else i`.
- The test comments ("checkpoint builds on 0x20's payload, not on 0x30's own", "0x50 skips 0x30's own payload and builds on 0x20's") match the `bid_parent` values in the fixtures.

## Composition with #11521 (/tmp/pr11521-head.diff)

Both PRs edit the same spots in `validateLatestHash`. Expect a textual conflict in the JSDoc and at the top of the TS loop body, and in the Zig loop. Semantically they compose correctly.

**TS loop ordering.**
- #11521 inserts `if (node.executionStatus === Invalid) { nodeIndex = node.parent; continue; }` at the top of the loop body. This PR inserts the `payloadTopIndex` update at the same spot.
- The order does not matter if the `continue` goes first, which is the natural resolution, so an Invalid node is skipped before the update. `payloadTopIndex` is only read when the walk stops at a Syncing justified node, where `!conflict` holds.
- It is updated by comparing against the stale top hash, so the first Syncing node of a new payload group always becomes the top. Invalid groups are contiguous because INVALID propagates to descendants and the PENDING/EMPTY variants share the status. An Invalid skipped node therefore never needs to be the top.
- Putting the update before the `continue` would also be harmless. It would only move the top onto an Invalid node, and the next Syncing group with a different hash overrides it.
- After #11521, `conflict` is true only for Valid or PreMerge. This PR's `!conflict` / `FromBlock` / `ChildPayload` split is unchanged by that.
- Because #11521 skips Invalid nodes, an Invalid justified node no longer stops the walk. It continues below, and the next Syncing node at or below `justifiedIndex` takes the `!conflict` branch. `payloadTopIndex` is still correct there, since the node's hash differs from the stale top.
- #11521's `fromInvalid` post-loop check ("lowest node of the range is Invalid, so AlreadyApplied") runs after the loop. It therefore sees this PR's updated `latestValidHashIndex = payloadTopIndex`, so the range is measured against the justified-group top, as intended.
- The early `LVH node is Invalid, so Contradiction` check precedes the loop and is independent.
- Suggested merge resolution, in order: the #11521 `continue`, then this PR's `payloadTopIndex` update, then `conflict` / `justified`.

**Zig count line.**
- #11521 adds `if (status == .invalid) continue;` before `conflict`. After that, `conflict` means valid or pre_merge only, so `count = if (conflict) @min(i, 1) else i` from this PR is consistent.
- For `.from_block` with a Valid conflict, `min(i, 1)` marks only the start payload, and `.child_payload` returns `.contradiction` first.
- With skipped Invalid blocks, `i` includes them. A protected stop with `count = i` then re-marks already-invalid payloads, which is harmless. The new `std.debug.assert(statuses[payload] != .valid)` holds, because Valid payloads stop the walk as conflicts.
- #11521's `lowest` computation (`for (1..count)`) and `validWalk(lowest)` use the final `count`, so they pick up this PR's value.
- One caveat: when the start is already `.invalid` and `conflict` clamps to `count = 1`, `lowest` is the start payload. `validWalk` then returns `.already_applied` only if that payload or an ancestor is invalid, which it is. The result is that a repeated INVALID from an invalid start is not re-reported as applied. This matches #11521's intent.

I did not trace the beacon-node callers (`forkChoiceExecutionEngine.ts`, `verifyBlocksExecutionPayloads`) or the consensus-specs sync docs. Those are outside the style scope, and the judged values were not verified.
