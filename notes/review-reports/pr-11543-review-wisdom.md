# Review Findings — review-wisdom — 11543

Reviewer: review-wisdom
Reviewed commit: 352279880b0500ecca9bbfb9860aa04b767f71bf
Generated at: 2026-12-30 09:39 UTC

Reviewer: review-wisdom
Reviewed commit: 352279880b0500ecca9bbfb9860aa04b767f71bf

## Summary

The fix is small and the two implementations stay in step. The TS and Zig tests mirror each other (fcU INVALID with
an LVH below the justified block, and a Gloas block built on the justified EMPTY variant). The fixture-shape
assertion in the new gloas test (`PENDING(0x0d).parent === EMPTY(0x0b)`) is a good habit. No must-fix items. One
should-fix about how to resolve the textual conflict with #11521, plus four readability suggestions.

Verification (scratch copies under /tmp only, the checkout was not modified):
- PR head: fork-choice `test/unit/protoArray/**`: 199/199 pass.
- PR head with the suggested guard-clause loop (finding 2): 199/199 pass.
- Zig `test:fork_choice` on the PR head plus #11521's `store.zig`: 66/66 pass. That count includes the PR's two
  new tests and two composition tests I added.

## Composition with #11521

**Zig (`src/fork_choice/store.zig`): merges cleanly and composes correctly.**
- #11521's `if (status == .invalid) continue;` comes before `const conflict`. So in the merged code `conflict`
  only means valid or pre_merge. The new `count = if (conflict) @min(i, 1) else i;` then reads as: a
  validated payload keeps only the judged payload, and a protected (justified) payload stops the range just
  above it.
- #11521's later `lowest` / `validWalk` check still runs over the larger range. It returns `.already_applied`
  only when a payload at or below the range bottom is invalid, which is the right answer.
- Tested on the composed copy:
  - An already-invalid start (0x50) with an LVH below justified 0x30 gives `.applied`: 0x30 becomes invalid,
    0x20 stays syncing, for both `judged` values.
  - An invalid payload (0x30) inside the range gives `.already_applied` and nothing is written.
- Control: with #11521 alone, the first test fails with `expected .applied, found .already_applied`. Under
  `.from_block` the count is still `@min(i, 1)`, so `lowest` is the invalid start. Both PRs are needed.

**TS (`protoArray.ts`): two textual conflicts. Behavior is correct under either resolution.**
- `git merge-file` (PR head vs #11521, base bc91d45559) conflicts in:
  1. the JSDoc paragraph;
  2. the loop head, where this PR's `payloadTopIndex` update and #11521's `if (Invalid) { continue }` are both
     inserted right after `const node = this.nodes[nodeIndex]`.
- I built both resolutions:
  - A: `continue` first, then the `payloadTopIndex` update;
  - B: the update first, then `continue`.
- Both pass the existing 199 tests plus 4 composition scenarios with identical results. For example, an
  already-invalid FULL(0x0e) with LVH "0x0a" below justified 0x0b gives `{applied: true}`: FULL(0x0d) and
  0x0e's variants become Invalid, while PENDING/EMPTY(0x0d) and 0x0b stay Syncing, for both judged values.
- Why the order does not matter today: Pass 2 of `propagateInValidExecutionStatusByIndex` makes every
  descendant of an Invalid node Invalid. So the nodes #11521 skips are always a contiguous prefix of the walk
  starting at the from node. Ordering only decides whether `payloadTopIndex` can land on an already-Invalid
  node. The extra nodes in the range are then already Invalid, and #11521's "lowest node decides" check
  returns `AlreadyApplied` either way.
- Control: with #11521 alone, `FromBlock` returns `already_applied` and leaves FULL(0x0d) Syncing (the fcU
  gap). `ChildPayload` invalidates PENDING/EMPTY(0x0d), which carry the justified payload (the Gloas gap).
- Merged JSDoc: keep this PR's "never reaches the payload the justified node carries" sentence and #11521's
  "already invalid" sentence. Also see the doc note under finding 1.

## Findings

### 1. Resolve the #11521 conflict with the `payloadTopIndex` update before the `continue` (should-fix, merge resolution)
- **File:Line**: `packages/fork-choice/src/protoArray/protoArray.ts:1118-1121`
- **Principle**: keep an invariant true where it is stated. Don't make a local variable depend on an
  invariant enforced somewhere else.
- **Current**: the comment says `payloadTopIndex` is "the node closest to the from node that carries the
  current node's payload". If whoever lands second places #11521's `continue` above the update (resolution A),
  that stops being true for the first node after a skipped Invalid prefix. It stays correct only because of
  the Pass 2 invariant described above.
- **Suggested**: when resolving, update `payloadTopIndex` first, then skip Invalid nodes:
  ```ts
  const node: ProtoNode = this.nodes[nodeIndex];
  if (node.executionPayloadBlockHash !== this.nodes[payloadTopIndex].executionPayloadBlockHash) {
    payloadTopIndex = nodeIndex;
  }
  if (node.executionStatus === ExecutionStatus.Invalid) {
    nodeIndex = node.parent;
    continue;
  }
  ```
  Also update the merged JSDoc: "the walk to it meets a node the engine already resolved" should say
  VALID/pre-merge, because Invalid nodes are skipped once #11521 lands. The Zig bullet "If the walk meets a
  payload the engine already resolved" (`store.zig:1696`) has the same drift.
- **Why**: the tracker then follows the hash structure of the walk and does not depend on payload status.
  A later change to how Invalid statuses propagate cannot silently shift the invalidation boundary.

### 2. Use two positive guard clauses instead of `!conflict` inside `conflict || justified` (suggestion)
- **File:Line**: `packages/fork-choice/src/protoArray/protoArray.ts:1126-1138`
- **Principle**: guard clauses over nested conditionals, and avoid a negated first branch.
- **Current**: `if (conflict || justified) { if (!conflict) {...} else if (judged === FromBlock) {...} else
  { return Contradiction } break; }`. To find the justified case, the reader has to work out that `!conflict`
  inside the disjunction means "justified and not conflict".
- **Suggested** (same behavior; 199/199 pass on a scratch copy):
  ```ts
  if (conflict) {
    if (judged === LVHInvalidJudged.ChildPayload) {
      return {applied: false, reason: LVHNotAppliedReason.Contradiction};
    }
    // The LVH is unusable: invalidate only the judged payload, but never cross this node
    latestValidHashIndex = Math.max(nodeIndex, this.getParentPayloadIndex(invalidateFromIndex));
    break;
  }
  if (justified) {
    // The LVH is older than the justified node, it still covers every payload built on that node. Gloas nodes that
    // inherit the justified node's payload keep its status
    latestValidHashIndex = payloadTopIndex;
    break;
  }
  ```
- **Why**: each outcome sits under its own positive condition. The order matches Zig
  (`if (judged == .child_payload and conflict) return .contradiction; count = if (conflict) ... else ...`),
  so the twin implementations are easier to diff. With #11521 the loop reads as three guards in a row:
  skip Invalid, then conflict, then justified.

### 3. Pick a name for `payloadTopIndex` that doesn't need its comment (suggestion)
- **File:Line**: `packages/fork-choice/src/protoArray/protoArray.ts:1115-1116`
- **Principle**: a clearer name over an explanatory comment (AGENTS.md "Comments").
- **Current**: "top" is ambiguous in a tree, since it can mean root-side or leaf-side. The one-line comment
  is there to say it means the node nearest the from node.
- **Suggested**: a name that says where the walk entered the current payload, for example
  `currentPayloadFirstIndex` or `payloadEntryIndex`. Then drop the comment, or shorten it to the non-obvious
  part ("Gloas PENDING/EMPTY nodes share their parent payload's hash").
- **Why**: the variable is read again at the justified branch about ten lines later. A name that describes
  itself means the reader doesn't need to look back.

### 4. Share the "justify at root X" test setup (suggestion)
- **File:Line**: `packages/fork-choice/test/unit/protoArray/executionStatusUpdates.test.ts:689-697`
- **Principle**: DRY test setup and test isolation.
- **Current**: the new test copies the 8-line `applyScoreChanges({... justifiedEpoch: 1, justifiedRoot ...})`
  block used by the describe-level `fc` at line 655. Only the root differs ("1A" vs "2A"). The describe-level
  instance is also shared by the older test in that block.
- **Suggested**: add a small `setupJustifiedForkChoice(justifiedRoot: RootHex): ProtoArray` next to
  `setupForkChoice()`, and use it in both places so every test gets a fresh instance.
- **Why**: the next lenient-policy test is then one line of setup. Each test's verdict is independent of
  the others, which keeps failures local.

### 5. Name the returned `VerdictResult` instead of "changes nothing" (suggestion)
- **File:Line**: `src/fork_choice/store.zig:1692-1697`
- **Principle**: explicit over implicit, and document an API's outcomes next to it.
- **Current**: two bullets end in "`.child_payload` changes nothing", but they map to different results:
  - `.unusable_lvh` for a null or unknown LVH;
  - `.contradiction` for a resolved payload in the walk.
  The new justified bullet also doesn't mention that a protected start gives `.nothing_to_invalidate`.
- **Suggested**: e.g. "`.child_payload` returns `.contradiction`" and "`.child_payload` returns
  `.unusable_lvh`". In the justified bullet, add "returns `.nothing_to_invalidate` if the start node's own
  payload is protected".
- **Why**: callers map these results to logs and metrics (`LVHNotAppliedReason`). A doc that names the enum
  members stays checkable against the `return` statements.

## Not flagged (follow-up, outside this bug fix)
- `latestValidHashIndex` (`protoArray.ts:1102`, reassigned at lines 1130/1133) ends up holding the
  invalidation boundary, not the LVH's index. This PR adds one more such reassignment. Renaming it (for example
  `invalidateDownToIndex`) would help but belongs in a separate refactor.
- The repeated `onExecutionPayload(..., 30000000, null, Syncing, Available)` calls in the gloas lenient-policy
  describe are an existing pattern there (8 call sites). A helper would help but is out of scope here.
