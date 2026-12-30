# Review Findings — review-bugs — 11543

Reviewer: review-bugs
Reviewed commit: 352279880b0500ecca9bbfb9860aa04b767f71bf
Generated at: 2026-12-30 09:37 UTC

## Must-fix · TypeScript can select the same invalid payload under another beacon root

**File and line** `packages/fork-choice/src/protoArray/protoArray.ts:1130` (severity `must-fix`)

**Bug** The new `FromBlock` bound widens invalidation along one beacon branch. `payloadTopIndex` groups adjacent copies of a payload on that path. The second pass at lines 1235-1245 follows invalid parents only, so a sibling with the same execution hash escapes. The branch-based propagation predates this PR. The wider range now gives the same payload two different statuses when the latest valid hash (LVH) is older than justification.

**Evidence and impact** I reproduced this with the TypeScript proto-array and the native store on the minimal preset. I also passed a simulated INVALID response through the actual `forkchoiceUpdated` wrapper.

1. Start with valid R, then syncing justified J. Import B and C at the same slot on J, both carrying nonzero payload hash X. H extends C and is head. All payloads after R are syncing.
2. Return INVALID for H with the hash of R as LVH (`FromBlock`). On base `bc91d45559`, only H turns invalid and C becomes head. On this PR, H and C turn invalid, B stays syncing, and `findHead(J)` returns **B with the same X just invalidated on C**. Zig invalidates both copies and returns J.
3. The same issue affects protection. In a separate run, R → P → B/C share the same topology, with B and C carrying X and H extending C. Insert B before C. While the reply for H is pending, justify B. The walk misses B, stops at syncing P by index, and now invalidates C's copy of X. B stays syncing. Base and Zig keep both copies syncing and invalidate only H.

**Fix** Protect nonzero hashes on the justified payload chain before widening the range, as in `src/fork_choice/store.zig:1722-1747`. For each newly invalid payload, invalidate every syncing carrier of that hash and propagate to descendants before recomputing scores. Preserve the Gloas distinction between a block's own FULL payload and the payload inherited by PENDING and EMPTY. Cover both sibling cases in the TypeScript tests.

## Composition with [#11521](<https://github.com/ChainSafe/lodestar/pull/11521>)

The two loop changes compose after resolving the TypeScript conflict. The shared-payload finding above persists with both patches.

- **TypeScript** Keep the hash comparison and `payloadTopIndex` update before the Invalid-node `continue` so tracking includes every visited node. Advance to the parent before continuing. Retain the invalid-LVH contradiction and the check for an already-applied range. Both orderings passed 72 in-memory cases each covering inherited Gloas payloads, both judged values and repeated verdicts. Neither ordering fixes the sibling split.
- **Zig** The automatic merge keeps the invalid-payload skip and `count = if (conflict) @min(i, 1) else i` at `src/fork_choice/store.zig:1747`. The loop index still counts skipped entries. A protected syncing payload ends the range at `i` for both callers. A resolved conflict limits `.from_block` to one payload and returns contradiction for `.child_payload`. The trial merge's fork-choice test run passed.

I checked the Bellatrix and Gloas optimistic-sync rules in the local consensus-specs revision `6d0669e6a`. Both files there are named `optimistic-sync.md`. The block and envelope `newPayload` paths use `ChildPayload` starting at the rejected payload's parent. The stored head in `forkchoiceUpdated` uses `FromBlock`.
