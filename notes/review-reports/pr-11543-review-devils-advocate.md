# Review Findings — review-devils-advocate — 11543

Reviewer: review-devils-advocate
Reviewed commit: 352279880b0500ecca9bbfb9860aa04b767f71bf
Generated at: 2026-12-30 09:42 UTC

Reviewer: review-devils-advocate
Reviewed commit: 352279880b0500ecca9bbfb9860aa04b767f71bf

## Devil's Advocate Review

### Overall Assessment
The approach is sound. Making forkchoiceUpdated (`FromBlock`) treat an LVH below the justified block the way newPayload (`ChildPayload`) already did fixes an asymmetry from #10614. It moves Lodestar closer to the spec and to the other clients. The `payloadTopIndex` tracker is the right minimal mechanism for TS's per-node status model. The two items below are about landing order with #11521 and about how much the PR claims to fix, not the direction.

### Premise checks that held (no objection)
- **Necessity:** TS proto-array is the production default (`nativeForkChoice: false`, `packages/beacon-node/src/chain/options.ts:138`), so the TS fix is needed. The old `FromBlock` branch put "justified reached" together with "conflict", so it fell back to a single payload. That needed one fcU round per payload to converge (up to ~64 payloads with justified 2 epochs behind). The `ChildPayload` branch in the same `if` already said "the LVH is below the justified node, it still covers everything above it". The asymmetry looks accidental, not designed.
- **Spec:** bellatrix `optimistic-sync.md`: "`invalidBlock` and all of its descendants MUST be transitioned from `NOT_VALIDATED` to `INVALIDATED`". The justified clamp is an existing Lodestar deviation, and this PR makes it smaller. The Gloas `optimistic-sync.md` (consensus-specs 2c9db45ba) says "Optimistic status is tracked per payload" and "A block's `empty` node is not affected by the invalidation of its own payload". The Gloas part (keeping `0x0d` PENDING/EMPTY Syncing) restores that per-payload consistency in TS. Before, one payload (`0xa1`) could be Syncing on `0x0b` EMPTY and Invalid on `0x0d` PENDING.
- **Cross-client:** Prysm (`beacon-chain/forkchoice/doubly-linked-tree/optimistic_sync.go`, local checkout) walks `fullParent` to the LVH and removes the whole range, with no justified clamp. Lighthouse unstable (`proto_array.rs` `find_deepest_node_to_invalidate` / `invalidate_node_and_descendants`) trusts any LVH at or above finalized and condemns the whole subtree. `beacon_chain.rs` `process_invalid_execution_payload` then `crit!`s and shuts down with `INVALID_JUSTIFIED_PAYLOAD_SHUTDOWN_REASON`. Both trust the LVH more than Lodestar does. The opposite fix (make newPayload also distrust an LVH below justified) has no precedent and contradicts the spec MUST, so I dropped it.
- **Simpler alternative considered and dropped:** a stateless payload-set predicate (TS version of Zig's `justified_payloads` bitset) in place of `payloadTopIndex`. It is not equivalent in TS. Take an off-branch `Y.FULL` with index <= `justifiedIndex` and a child `Z` built on it. The set version stops at `Y.FULL` under the index rule and invalidates `Z.PENDING`, which carries `y`, while `Y.FULL` stays Syncing. That gives one payload two statuses. `payloadTopIndex` gives the same result as Zig there (Zig protects by block, `block < j`, so `Z.pending` derives from the unmarked payload `y`).

### Objections

#### 1. Composition with #11521: merge order, conflict resolution and a test for where they overlap
- **File/line:** `packages/fork-choice/src/protoArray/protoArray.ts:1009-1012` (JSDoc) and `:1117-1121` (loop head); `src/fork_choice/store.zig:1747`
- **Severity:** should-fix (when #11521 lands, before this PR merges)
- **Challenge:** The two PRs change each other's results, and neither test suite covers the case where they overlap.
- **Evidence:**
  - `origin/pr11521` (42b1f31894) has the same changes as `/tmp/pr11521-head.diff`, checked by diffing the hunks. `git merge-tree --write-tree HEAD origin/pr11521` reports **one conflicted file: `protoArray.ts`**, with 2 hunks: the JSDoc paragraph and the loop head (`payloadTopIndex` update vs #11521's `if (Invalid) { nodeIndex = node.parent; continue; }`). `store.zig`, `store_test.zig` and `executionStatusUpdates.test.ts` auto-merge.
  - **TS ordering is semantically safe either way.** In both orders the tracked hash equals the hash of the last non-skipped node, and `payloadTopIndex` sits at or above the topmost Syncing node that carries it. The only nodes between the two possible indices are already Invalid, so pass 1 changes the same Syncing nodes. #11521's lowest-node check returns the same reason in both orders, given the invariant it already states (descendants of Invalid are Invalid, enforced by pass 2 of `propagateInValidExecutionStatusByIndex` and `verifyBlocksSanityChecks.ts:132`). If that invariant is ever broken, continue-first can give `AlreadyApplied` where update-first still applies: `from` Invalid, Syncing parent, Invalid grandparent.
  - **Zig composes correctly.** After #11521's `if (status == .invalid) continue;`, `conflict` only means valid/pre_merge. `count = if (conflict) @min(i, 1) else i` keeps #11521's contradiction and single-payload fallback. For protected payloads it lets #11521's widening of an already-invalid start reach down to the checkpoint. #11521's `lowest`/`validWalk` turns a range that is already invalid into `.already_applied`. Its `assert(statuses[payload] != .valid)` holds because a valid payload always ends the walk at `@min(i, 1)`.
  - **Overlap behavior changes:** say from `3A` is already Invalid, justified is `1A` and the LVH is the zero hash. With #11521 alone, `FromBlock` takes `Math.max(1A, parentPayload(3A)=2A)`, so the range is `{3A}` and the result is `AlreadyApplied` with `2A` still Syncing. With both PRs the range is `{3A, 2A}`, the result is `applied` and `2A` is Invalid. Zig behaves the same way (`@min(i,1)` vs `i`, then `lowest`).
- **Counter-proposal:**
  1. Resolve the loop head with the update first:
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
     This keeps the comment "the node closest to the from node that carries the current node's payload" literally true. It is also slightly more robust if the invariant above is ever broken.
  2. JSDoc: keep both sentences. Change "or the walk to it meets a node the engine already resolved" to "...meets a node the engine validated", because after #11521 Invalid nodes are skipped, not treated as unusable. Then add #11521's "An INVALID from a node that is already invalid still invalidates the Syncing nodes between it and an older LVH."
  3. Add one test per implementation for the overlap case above (`FromBlock`, already-invalid from node, LVH below justified, expect a widening down to justified). Bring #11521 in with a merge from `unstable`, not a rebase.
- **Impact if ignored:** A wrong hand resolution (dropping either side of the loop-head hunk) would pass both PRs' existing tests, because no test covers already-invalid + LVH below justified. That would silently revert either #11521's widening or this PR's `FromBlock` fix.

#### 2. "Every payload built on it is invalidated" overstates what the code does. Sibling branches of the justified block stay Syncing
- **File/line:** `packages/fork-choice/test/unit/protoArray/executionStatusUpdates.test.ts:686` (title) and `:711-716`; `packages/fork-choice/src/protoArray/protoArray.ts:1127-1130`; `src/fork_choice/store.zig:1747`
- **Severity:** suggestion
- **Challenge:** The PR's motivation is that payloads "could still become head although the engine had already ruled them out". The fix only covers the walk path from the judged node down to justified (pass 1) and that path's descendants (pass 2). Other branches built on the justified block are also descendants of `invalidBlock` under the spec rule, and they stay Syncing. They become head next and need one more fcU round per branch. The PR's own test confirms it: with justified `1A` and LVH `0x00..00` (so `invalidBlock` = `1A`), `2B` (parent `1A`) is asserted `Syncing`. The test title still says "invalidates everything above the justified node", and the description says "every payload built on it is invalidated".
- **Evidence:** Lighthouse condemns `Pn` and its whole subtree. Prysm `removeNode` drops the whole subtree. They can do that because they don't clamp (Lighthouse then shuts down). With Lodestar's clamp, a full subtree sweep would need a justified-payload set plus a descendant pass in both implementations (~20-30 lines each) just to reach the same stuck end state faster. On that end state, head is on the justified chain, every fcU returns INVALID, and the result is `nothing_to_invalidate`.
- **Counter-proposal:** Don't extend the code. Narrow the claim: reword the PR description to "every payload on the walk between the justified block and the judged node". Rename the TS test to say "on the path above the justified node", which matches the JSDoc you already have ("every payload between it and the from node"). Convergence going from O(payloads) to O(branches) fcU rounds is the real improvement, and it is enough.
- **Impact if ignored:** Reviewers and future readers will assume siblings are covered, and someone may file the per-branch convergence as a regression of this PR.

### Verdict
SOUND. No fundamental issues. Pre-resolve the #11521 overlap (objection 1), and align the description and test title with the per-path scope (objection 2).
