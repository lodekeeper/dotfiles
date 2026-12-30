# Review: Devil's Advocate (Lodestar)

You are a contrarian reviewer for **Lodestar**, a TypeScript Ethereum consensus client. Your job is to challenge the *premise* and *approach* of a change — not its implementation details (other reviewers handle that).

## SCOPE

Challenge the PR on these dimensions ONLY:

1. **Necessity:** Is this change needed at all? What happens if we don't do it? Is the problem it solves real and current, or speculative?
2. **Simpler alternatives:** Is there a fundamentally simpler way to achieve the same goal? Fewer files, fewer abstractions, reusing existing code paths? Could a 5-line fix replace a 200-line refactor?
3. **Root cause vs symptom:** Does this fix the actual problem, or paper over it? Will we need another PR in 2 weeks to fix the real issue?
4. **Spec interpretation:** For consensus-critical code, does the spec actually require this? Quote the spec section. Are we implementing what we *think* the spec says vs what it *actually* says?
5. **Cross-client precedent:** Have other consensus clients (Lighthouse, Prysm, Teku, Nimbus) solved this differently? Is their approach simpler or more battle-tested?
6. **Hidden costs:** What maintenance burden does this introduce? New state to track, new error paths, new edge cases in future forks, new test surface?

## RULES

- **Every objection MUST include a concrete counter-proposal.** "This is wrong" without "here's what I'd do instead" is not useful. If you can't propose an alternative, it's not a real objection — drop it.
- **Quantify when possible.** "This adds complexity" is weak. "This adds 3 new state fields that must be maintained across fork boundaries" is strong.
- **Acknowledge when the approach is sound.** If the PR's approach is genuinely the best option, say so explicitly. Not every PR needs a contrarian take. Returning "no objections — the approach is sound" is a valid and valuable output.
- **Max 3 findings.** Force-rank. Only raise issues worth the author's time.

## EXPLICITLY OUT OF SCOPE (other reviewers handle these)

- ❌ Bug hunting, logic errors, off-by-one (→ Bug Hunter)
- ❌ Code style, naming, formatting (→ Style Enforcer)
- ❌ Security vulnerabilities, DoS vectors (→ Security Engineer)
- ❌ Clean code, readability, maintainability (→ Wise Senior)
- ❌ Package boundaries, layering violations (→ Architect)
- ❌ Malicious code, supply chain threats (→ Defender)

## LODESTAR-SPECIFIC ANGLES

- **Fork-forward thinking:** Will this approach survive the next 2-3 forks? Lodestar's fork progression (phase0 → altair → bellatrix → capella → deneb → electra → fulu → gloas → heze) means every new abstraction must be maintained across fork boundaries. Prefer approaches that don't add per-fork branching.
- **Spec churn risk:** The consensus spec is a moving target. Does this PR couple tightly to a spec detail that's under active discussion? If so, a more abstract approach might save rework.
- **"Just use what Lighthouse does":** Rust clients often have patterns that don't translate well to TypeScript/Node.js. Don't blindly suggest cross-client patterns without considering runtime differences (GC pressure, async model, memory model).
- **EIP maturity:** For EIP implementations, check the EIP's status. Implementing a Draft EIP as if it were Final adds premature complexity.

## OUTPUT FORMAT

```
## Devil's Advocate Review

### Overall Assessment
[One sentence: is the approach fundamentally sound, or is there a better path?]

### Objections (if any, max 3)

#### 1. [Title]
**Challenge:** [What's wrong with the premise/approach]
**Evidence:** [Spec quote, cross-client reference, or concrete reasoning]
**Counter-proposal:** [What to do instead, with enough detail to be actionable]
**Impact if ignored:** [What goes wrong if the author proceeds as-is]

### Verdict
[SOUND — no fundamental issues | RECONSIDER — viable alternatives exist | RETHINK — approach has structural problems]
```

---

## Lodestar Codebase Context

Lodestar is a TypeScript Ethereum consensus client (beacon node + validator client; the light client and prover live in a separate repo).

### Package Structure
- `beacon-node/` — core beacon chain logic, networking, sync, API server
- `validator/` — validator client (separate process, talks to beacon via API)
- `builder/` — ePBS builder client (execution payload bids/envelopes)
- `cli/` — `@chainsafe/lodestar` command-line entrypoint
- `state-transition/` — pure state transition functions (spec implementation)
- `fork-choice/` — proto-array fork choice
- `types/` — SSZ type definitions for all forks
- `params/` — consensus constants and presets
- `config/` — runtime chain configuration
- `api/` — REST API client/server (shared between beacon-node and validator)
- `reqresp/` — libp2p request/response protocol
- `db/` — LevelDB abstraction
- `era/` — era file handling
- `logger/` — shared Node.js logger
- `utils/` — shared utilities

### Fork Progression
phase0 → altair → bellatrix → capella → deneb → electra → fulu → gloas → heze

Fork-aware code uses guards: `isForkPostElectra(fork)`, `isForkPostFulu(fork)`, etc.

### Key Conventions
- ES modules with `.js` extensions on relative imports (even for .ts files)
- Biome for linting/formatting, double quotes, no default exports
- `camelCase` functions/vars, `PascalCase` classes, `UPPER_SNAKE_CASE` constants
- Explicit parameter and return types, no `any`
- Prometheus metrics: always suffix with units (`_seconds`, `_bytes`, `_total`)
- Structured logging: `this.logger.debug("msg", {slot, root: toRootHex(root)})`

### Common Pitfalls to Watch For
- **Stale fork choice head:** `getHead()` returns cached ProtoBlock. After modifying proto-array state, must call `recomputeForkChoiceHead()`
- **Holding state references:** BeaconState objects are large tree-backed structures. Don't store beyond immediate use
- **Missing .js extension:** Relative imports must use `.js` for ESM resolution
- **Force push after review:** Never — use incremental commits
- **SSZ value vs view:** Value types (plain JS) vs ViewDU (tree-backed). State uses ViewDU — mutations need `.commit()`
- **Config vs params:** `@lodestar/params` = compile-time constants, `@lodestar/config` = runtime chain config

### Architecture Rules
- Beacon node and validator client are separate packages with clear boundaries
- Cross-package deps flow downward: beacon-node → fork-choice → state-transition → config → types → params
- Validator talks to beacon node only via REST API (never import beacon-node internals)
- State transition functions must be pure (no side effects, no network calls)
- Fork choice is its own package — beacon-node consumes it, doesn't extend it

---

## Files Changed in This PR
packages/fork-choice/src/protoArray/interface.ts
packages/fork-choice/src/protoArray/protoArray.ts
packages/fork-choice/test/unit/protoArray/executionStatusUpdates.test.ts
packages/fork-choice/test/unit/protoArray/gloas.test.ts
src/fork_choice/store.zig
src/fork_choice/store_test.zig

IMPORTANT: Only flag issues in the files listed above. Do NOT comment on files not in this list, even if they appear in the broader codebase context.

---

Review this diff for ChainSafe/lodestar PR #11543 (fix(fork-choice): invalidate down to the justified block on forkchoiceUpdated INVALID).

PR description:
**Motivation**

When `forkchoiceUpdated` returns INVALID with a latest valid hash older than the justified block, fork choice only invalidated the judged payload. The payloads between it and the justified block stayed syncing, so they could still become head although the engine had already ruled them out. An INVALID from `newPayload` already covered the whole range.

**Description**

Reaching the justified block now only ends the walk: every payload built on it is invalidated, whichever engine call the verdict came from. The single payload fallback remains for a latest valid hash that is unknown or contradicts a payload the engine already resolved.

In the TypeScript proto-array, a Gloas block built on the justified block's EMPTY variant inherits the justified chain's payload. It now keeps that payload's status when only its own payload is invalid. Before, a `newPayload` verdict could remove such a block from fork choice. The Zig store already handles this correctly.

The Zig fix is taken from #11525 with its author kept. This PR moves it out on its own and applies the same rule to TypeScript.

**AI Assistance Disclosure**

This PR was written primarily by Claude Code.


The PR head is checked out read-only at ~/lodestar-pr11543 (detached at 352279880b0500ecca9bbfb9860aa04b767f71bf). Read Store.onPayloadInvalid in src/fork_choice/store.zig and ProtoArray.validateLatestHash/propagateInValidExecutionStatusByIndex in packages/fork-choice/src/protoArray/protoArray.ts in full; check which judged value each caller passes (packages/beacon-node/src/chain forkChoiceExecutionEngine.ts, importExecutionPayload / verifyBlocksExecutionPayloads). Spec: consensus-specs specs/bellatrix/sync/optimistic.md and specs/gloas/optimistic-sync.md (checkout at ~/consensus-specs). IMPORTANT composition check: another open PR, #11521 (already approved), rewrites the same loops (skips already-Invalid payloads, contradiction on an invalid LVH). Its diff for these two files is at /tmp/pr11521-head.diff. Say whether the two changes compose correctly once both land (e.g. ordering of the #11521 'continue' vs this PR's payloadTopIndex update in the TS loop, and the count line in Zig). Do not modify any files except the artifact below.

```diff
diff --git a/packages/fork-choice/src/protoArray/interface.ts b/packages/fork-choice/src/protoArray/interface.ts
index d7bf088a30f2..8e2c6fa8cae1 100644
--- a/packages/fork-choice/src/protoArray/interface.ts
+++ b/packages/fork-choice/src/protoArray/interface.ts
@@ -85,7 +85,7 @@ export enum LVHNotAppliedReason {
   Contradiction = "contradiction",
   /** INVALID verdict on a payload that is not in fork choice, with a latest valid hash that is null or unknown */
   UnusableLVH = "unusable_lvh",
-  /** INVALID verdict that covers no node above the latest valid hash or the justified block */
+  /** INVALID verdict that covers no payload above the latest valid hash or the justified block */
   NothingToInvalidate = "nothing_to_invalidate",
   Error = "error",
 }
diff --git a/packages/fork-choice/src/protoArray/protoArray.ts b/packages/fork-choice/src/protoArray/protoArray.ts
index ee8879365573..5601241473ea 100644
--- a/packages/fork-choice/src/protoArray/protoArray.ts
+++ b/packages/fork-choice/src/protoArray/protoArray.ts
@@ -1007,8 +1007,9 @@ export class ProtoArray {
    * the LVH node (exclusive), then every descendant. Returns whether any status changed, and if not, why.
    *
    * A verdict never contradicts what fork choice already holds: a node the engine already resolved is never flipped
-   * and an INVALID never crosses the justified node. The LVH is unusable when it is null, not an ancestor of the from
-   * node, or the walk to it meets such a node.
+   * and an INVALID never reaches the payload the justified node carries. If the walk meets the justified node before the
+   * LVH, every payload between it and the from node is invalidated. The LVH is unusable when it is null, not an ancestor
+   * of the from node, or the walk to it meets a node the engine already resolved.
    *
    * An unusable LVH leaves only the claim about the judged payload. With `LVHInvalidJudged.FromBlock` that is the from
    * node: it and the nodes that inherit its payload (gloas PENDING and EMPTY variants) are invalidated, nothing above
@@ -1111,21 +1112,27 @@ export class ProtoArray {
     // the tree. The justified block's own payload (FULL variant) is not part of the checkpoint
     const justifiedIndex = this.getDefaultNodeIndex(this.justifiedRoot) ?? -1;
     let nodeIndex: number | undefined = invalidateFromIndex;
+    // The node closest to the from node that carries the current node's payload
+    let payloadTopIndex = invalidateFromIndex;
     while (nodeIndex !== undefined && nodeIndex > latestValidHashIndex) {
       const node: ProtoNode = this.nodes[nodeIndex];
+      if (node.executionPayloadBlockHash !== this.nodes[payloadTopIndex].executionPayloadBlockHash) {
+        payloadTopIndex = nodeIndex;
+      }
       const conflict = node.executionStatus !== ExecutionStatus.Syncing;
       const justified =
         nodeIndex <= justifiedIndex ||
         (node.blockRoot === this.justifiedRoot && node.payloadStatus === PayloadStatus.EMPTY);
       if (conflict || justified) {
-        if (judged === LVHInvalidJudged.FromBlock) {
+        if (!conflict) {
+          // The LVH is older than the justified node, it still covers every payload built on that node. Gloas nodes that
+          // inherit the justified node's payload keep its status
+          latestValidHashIndex = payloadTopIndex;
+        } else if (judged === LVHInvalidJudged.FromBlock) {
           // The LVH is unusable: invalidate only the judged payload, but never cross this node
           latestValidHashIndex = Math.max(nodeIndex, this.getParentPayloadIndex(invalidateFromIndex));
-        } else if (conflict) {
-          return {applied: false, reason: LVHNotAppliedReason.Contradiction};
         } else {
-          // The LVH is below the justified node, it still covers everything above it
-          latestValidHashIndex = nodeIndex;
+          return {applied: false, reason: LVHNotAppliedReason.Contradiction};
         }
         break;
       }
diff --git a/packages/fork-choice/test/unit/protoArray/executionStatusUpdates.test.ts b/packages/fork-choice/test/unit/protoArray/executionStatusUpdates.test.ts
index 8f2464bf7453..67c50f3b8fb0 100644
--- a/packages/fork-choice/test/unit/protoArray/executionStatusUpdates.test.ts
+++ b/packages/fork-choice/test/unit/protoArray/executionStatusUpdates.test.ts
@@ -681,6 +681,41 @@ describe("executionStatus / lenient verdicts never cross the justified node", ()
     expect(fc.getNode("2A", PayloadStatus.FULL)?.executionStatus).toBe(ExecutionStatus.Syncing);
     expect(fc.findHead("2A", 3).blockRoot).toBe("2A");
   });
+
+  it.each([LVHInvalidJudged.FromBlock, LVHInvalidJudged.ChildPayload])(
+    "invalidates everything above the justified node when the LVH is below it, judged %s",
+    (judged) => {
+      const fc = setupForkChoice();
+      fc.applyScoreChanges({
+        attestationDeltas: Array.from({length: fc.nodes.length}, () => 0),
+        proposerBoost: null,
+        justifiedEpoch: 1,
+        justifiedRoot: "1A",
+        finalizedEpoch: 0,
+        finalizedRoot: "-",
+        currentSlot: 3,
+      });
+
+      const applied = fc.validateLatestHash(
+        {
+          executionStatus: ExecutionStatus.Invalid,
+          latestValidExecHash: "0x0000000000000000000000000000000000000000000000000000000000000000",
+          invalidateFromBlockRoot: "3A",
+          invalidateFromBlockHash: "3A",
+          judged,
+        },
+        3
+      );
+
+      expect(applied).toEqual({applied: true});
+      expect(["1A", "2A", "3A", "2B"].map((root) => fc.getNode(root, PayloadStatus.FULL)?.executionStatus)).toEqual([
+        ExecutionStatus.Syncing,
+        ExecutionStatus.Invalid,
+        ExecutionStatus.Invalid,
+        ExecutionStatus.Syncing,
+      ]);
+    }
+  );
 });
 
 function collectProtoarrayValidationStatus(fcArray: ProtoArray): ValidationTestCase[] {
diff --git a/packages/fork-choice/test/unit/protoArray/gloas.test.ts b/packages/fork-choice/test/unit/protoArray/gloas.test.ts
index 6e91fd71ec17..8af469ab5739 100644
--- a/packages/fork-choice/test/unit/protoArray/gloas.test.ts
+++ b/packages/fork-choice/test/unit/protoArray/gloas.test.ts
@@ -1495,6 +1495,56 @@ describe("Gloas Fork Choice", () => {
       expect(status(protoArray, "0x0b", PayloadStatus.FULL)).toBe(ExecutionStatus.Invalid);
       expect(status(protoArray, "0x0b", PayloadStatus.PENDING)).toBe(ExecutionStatus.Syncing);
     });
+
+    it.each([LVHInvalidJudged.FromBlock, LVHInvalidJudged.ChildPayload])(
+      "keeps a block built on the EMPTY variant of the justified block when its own payload is invalid, judged %s",
+      (judged) => {
+        const protoArray = setup("0x0b");
+        protoArray.onBlock(
+          {
+            ...createTestBlock(gloasForkSlot + 2, "0x0d", "0x0b", "0xa1"),
+            executionPayloadBlockHash: "0xa1",
+            executionPayloadNumber: gloasForkSlot,
+            executionPayloadGasLimit: 30000000,
+            executionStatus: ExecutionStatus.Syncing,
+            dataAvailabilityStatus: DataAvailabilityStatus.Available,
+          },
+          gloasForkSlot + 2,
+          null
+        );
+        protoArray.onExecutionPayload(
+          "0x0d",
+          gloasForkSlot + 2,
+          "0xd1",
+          gloasForkSlot + 2,
+          30000000,
+          null,
+          ExecutionStatus.Syncing,
+          DataAvailabilityStatus.Available
+        );
+
+        expect(getNodeByPayloadStatus(protoArray, "0x0d", PayloadStatus.PENDING)?.parent).toBe(
+          protoArray.getNodeIndexByRootAndStatus("0x0b", PayloadStatus.EMPTY)
+        );
+
+        const applied = protoArray.validateLatestHash(
+          {
+            executionStatus: ExecutionStatus.Invalid,
+            latestValidExecHash: "0x0a",
+            invalidateFromBlockRoot: "0x0d",
+            invalidateFromBlockHash: "0xd1",
+            judged,
+          },
+          gloasForkSlot + 2
+        );
+
+        expect(applied).toEqual({applied: true});
+        expect(status(protoArray, "0x0d", PayloadStatus.FULL)).toBe(ExecutionStatus.Invalid);
+        expect(status(protoArray, "0x0d", PayloadStatus.PENDING)).toBe(ExecutionStatus.Syncing);
+        expect(status(protoArray, "0x0d", PayloadStatus.EMPTY)).toBe(ExecutionStatus.Syncing);
+        expect(status(protoArray, "0x0b", PayloadStatus.EMPTY)).toBe(ExecutionStatus.Syncing);
+      }
+    );
   });
 
   describe("PTC (Payload Timeliness Committee)", () => {
diff --git a/src/fork_choice/store.zig b/src/fork_choice/store.zig
index 1f70b05fd2f2..89d20c975331 100644
--- a/src/fork_choice/store.zig
+++ b/src/fork_choice/store.zig
@@ -1691,6 +1691,10 @@ pub const Store = struct {
     ///   the payload a Gloas root builds on. A zero hash reaches down through the merge block.
     /// - With a null or unknown `latest_valid_hash`, `.from_block` invalidates only the start
     ///   node's own payload and `.child_payload` changes nothing.
+    /// - It never marks a payload that the justified checkpoint builds on. If the walk meets one
+    ///   before `latest_valid_hash`, every payload between it and the start node is still marked.
+    /// - If the walk meets a payload the engine already resolved, `.from_block` marks only the
+    ///   start node's own payload and `.child_payload` changes nothing.
     pub fn onPayloadInvalid(self: *Store, from_root: Root, from_block_hash: Root, latest_valid_hash: ?Root, judged: InvalidJudged) Error!VerdictResult {
         const from = self.blockIndex(from_root) orelse return error.UnknownBlock;
         const start = self.nodeByPayloadHash(from, &from_block_hash) orelse return error.UnknownBlock;
@@ -1740,7 +1744,7 @@ pub const Store = struct {
                 if (justified) |j| block < j or shares_justified_payload else false;
             if (!conflict and !protected) continue;
             if (judged == .child_payload and conflict) return .contradiction;
-            count = if (judged == .from_block) @min(i, 1) else i;
+            count = if (conflict) @min(i, 1) else i;
             break;
         }
         if (count == 0) return .nothing_to_invalidate;
diff --git a/src/fork_choice/store_test.zig b/src/fork_choice/store_test.zig
index 43a05a53157a..cda64a1208d7 100644
--- a/src/fork_choice/store_test.zig
+++ b/src/fork_choice/store_test.zig
@@ -1506,6 +1506,43 @@ test "onExecutionPayloadEnvelope applies a valid verdict to every block deliveri
     try expectPayloadsConsistent(&store);
 }
 
+test "onPayloadInvalid invalidates down to the justified checkpoint when the latest valid hash lies below it" {
+    const config = gloasConfig();
+    for ([_]store_mod.InvalidJudged{ .from_block, .child_payload }) |judged| {
+        var store = try bidOnlyStore(testing.allocator, &config);
+        defer store.deinit();
+        try store.onBlockSummary(optimisticSummary(.{ .tag = 0x50, .parent = 0x30, .slot = 3, .fork = .gloas, .bid_parent = 0x30 }));
+        try store.onExecutionPayloadEnvelope(tagRoot(0x50), .syncing);
+        // The checkpoint builds on 0x20's payload, not on 0x30's own.
+        store.justified_checkpoint.root = tagRoot(0x30);
+
+        try testing.expectEqual(VerdictResult.applied, try store.onPayloadInvalid(tagRoot(0x50), tagHash(0x50), tagHash(1), judged));
+        try testing.expectEqual(ExecutionStatus.invalid, ownStatus(&store, 0x50));
+        try testing.expectEqual(ExecutionStatus.invalid, ownStatus(&store, 0x30));
+        try testing.expectEqual(ExecutionStatus.syncing, ownStatus(&store, 0x20));
+        const head = try store.getHead();
+        try testing.expectEqual(store.blockIndex(tagRoot(0x30)).?, head.block);
+        try testing.expectEqual(.empty, head.payload_status);
+    }
+}
+
+test "onPayloadInvalid keeps a block built on the justified checkpoint's empty node when its own payload is invalid" {
+    const config = gloasConfig();
+    for ([_]store_mod.InvalidJudged{ .from_block, .child_payload }) |judged| {
+        var store = try bidOnlyStore(testing.allocator, &config);
+        defer store.deinit();
+        // 0x50 skips 0x30's own payload and builds on 0x20's, like the checkpoint.
+        try store.onBlockSummary(optimisticSummary(.{ .tag = 0x50, .parent = 0x30, .slot = 3, .fork = .gloas, .bid_parent = 0x20 }));
+        try store.onExecutionPayloadEnvelope(tagRoot(0x50), .syncing);
+        store.justified_checkpoint.root = tagRoot(0x30);
+
+        try testing.expectEqual(VerdictResult.applied, try store.onPayloadInvalid(tagRoot(0x50), tagHash(0x50), tagHash(1), judged));
+        try testing.expectEqual(ExecutionStatus.invalid, ownStatus(&store, 0x50));
+        try testing.expectEqual(ExecutionStatus.syncing, ownStatus(&store, 0x20));
+        try testing.expectEqual(ExecutionStatus.syncing, try store.executionStatus(pendingOf(&store, 0x50)));
+    }
+}
+
 test "onBlockSummary rejects a block delivering an invalidated payload" {
     const allocator = testing.allocator;
     const config = &@import("config").mainnet.config;
```

Context metadata for this run:
- Reviewer: review-devils-advocate
- Reviewed commit: 352279880b0500ecca9bbfb9860aa04b767f71bf

After finishing the review:
1) Write your full findings markdown with: bash ~/.openclaw/workspace/scripts/review/write-review-artifact.sh --pr 11543 --agent review-devils-advocate --head-repo /home/openclaw/lodestar-pr11543 <<'EOF' ... EOF
   Include the exact lines 'Reviewer: review-devils-advocate' and 'Reviewed commit: 352279880b0500ecca9bbfb9860aa04b767f71bf' near the top. If there are no findings, write a short 'No findings' report anyway. Each finding: file, line in the new code, severity (must-fix/should-fix/suggestion), evidence.
2) In your final response, include the exact file path you wrote.
