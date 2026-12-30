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
bindings/napi/ForkChoice.zig
bindings/src/fork-choice.d.ts
bindings/test/forkChoice.test.ts
packages/beacon-node/test/unit/chain/forkChoice/nativeUnfinalizedAnchor.test.ts
packages/fork-choice/src/forkChoice/interface.ts
packages/fork-choice/src/forkChoice/nativeForkChoice.ts
packages/fork-choice/test/unit/forkChoice/nativeNonAncestors.test.ts
src/fork_choice/store.zig
src/fork_choice/store_test.zig
test/spec/runner/fork_choice.zig

IMPORTANT: Only flag issues in the files listed above. Do NOT comment on files not in this list, even if they appear in the broader codebase context.

---

Review this diff for ChainSafe/lodestar PR #11538 (fix(fork-choice): prune the native store when the archiver lags).

PR description:
**Motivation**

With `--chain.nativeForkChoice`, fork choice stops pruning whenever the archiver falls behind finality, for example while syncing. The native store could only prune to the current finalized block, which would drop blocks the archiver had not reached yet, so the prune was skipped entirely. The store then keeps growing until the archiver catches up. This is item P1 in #11041.

**Description**

The archive job now passes its own finalized root down to the native store, which prunes to that block. A lagging job removes what it has archived and leaves later blocks for the next job, as the TypeScript fork choice already does. The store rejects a root that is not on the finalized chain.

**AI Assistance Disclosure**

Claude Code wrote the fix and tests.

The PR head is checked out read-only at ~/lodestar-pr11538 (detached at 3c73129c1ea6a7b8228ffd67a1d3a8afd6e9d6ee). Read Store.prune in src/fork_choice/store.zig in full (everything it does with finalized/justified checkpoints, anchor_ancestor_count, root_base_status, head cache, votes), NativeForkChoice.prune, and the caller packages/beacon-node/src/chain/archiveStore/archiveStore.ts + archiveBlocks (how a lagging job's finalized root relates to fork choice's finalized checkpoint, what archiveBlocks reads from fork choice). Context: the removed TS guard came with the original native store (#10564) because the store could only prune to the current finalized block. Do not modify any files except the artifact below.

```diff
diff --git a/bindings/napi/ForkChoice.zig b/bindings/napi/ForkChoice.zig
index 492353021ac5..e8e3c8dad81d 100644
--- a/bindings/napi/ForkChoice.zig
+++ b/bindings/napi/ForkChoice.zig
@@ -518,13 +518,13 @@ pub fn onPayloadInvalid(
     return js.String.from(@tagName(result));
 }
 
-pub fn prune(self: *ForkChoice) !?js.Uint32Array {
+pub fn prune(self: *ForkChoice, finalized_root: js.Uint8Array) !?js.Uint32Array {
     try self.enter();
     const store = &self.inner.store;
     const old_count = store.blockCount();
     const old_roots = try allocator.dupe(Root, store.blocks.items(.root));
     defer allocator.free(old_roots);
-    if (try store.prune() == 0) return null;
+    if (try store.prune(try rootArg(finalized_root)) == 0) return null;
     const remap = try js.Uint32Array.alloc(old_count);
     for (old_roots, try remap.toSlice()) |root, *target| target.* = store.blockIndex(root) orelse NO_INDEX;
     return remap;
diff --git a/bindings/src/fork-choice.d.ts b/bindings/src/fork-choice.d.ts
index 09217ffa76bf..148fe16630d2 100644
--- a/bindings/src/fork-choice.d.ts
+++ b/bindings/src/fork-choice.d.ts
@@ -224,8 +224,12 @@ export declare class ForkChoice {
     latestValidHash: Uint8Array | undefined,
     judged: InvalidJudged
   ): VerdictResult;
-  /** New index of each old block index (`NO_BLOCK` when dropped), `undefined` when nothing was dropped */
-  prune(): Uint32Array | undefined;
+  /**
+   * Drops every block other than `finalizedRoot` and its descendants. `finalizedRoot` is the current finalized block
+   * or an ancestor of it.
+   * Returns the new index of each old block index (`NO_BLOCK` when dropped), `undefined` when nothing was dropped.
+   */
+  prune(finalizedRoot: Uint8Array): Uint32Array | undefined;
 
   /** Spec `get_head` as a node id */
   getHead(): number;
diff --git a/bindings/test/forkChoice.test.ts b/bindings/test/forkChoice.test.ts
index f42fd6b280e6..f70aa88ba656 100644
--- a/bindings/test/forkChoice.test.ts
+++ b/bindings/test/forkChoice.test.ts
@@ -287,7 +287,7 @@ describe("ForkChoice", () => {
     const forkChoice: ForkChoice = createForkChoice({
       slotCommitteeMembers: () => {
         try {
-          forkChoice.prune();
+          forkChoice.prune(ANCHOR);
         } catch (e) {
           reentry = e;
         }
@@ -321,7 +321,8 @@ describe("ForkChoice", () => {
 
   it("prunes to the finalized block and reports where blocks moved", () => {
     const forkChoice = createForkChoice();
-    expect(forkChoice.prune()).toBeUndefined();
+    expect(forkChoice.prune(ANCHOR)).toBeUndefined();
+    expect(() => forkChoice.prune(root(0x77))).toThrow("UnknownBlock");
 
     forkChoice.onTick(forkChoice.timeAtSlotMs(SLOTS_PER_EPOCH));
     forkChoice.onBlock(summary(0x0a, ANCHOR, 1));
@@ -335,7 +336,7 @@ describe("ForkChoice", () => {
     expect(forkChoice.isFinalizedDescendant(1)).toBe(false);
     expect(forkChoice.isFinalizedDescendant(3)).toBe(true);
 
-    const remap = forkChoice.prune();
+    const remap = forkChoice.prune(finalized.root);
     expect(Array.from(remap ?? [])).toEqual([NO_BLOCK, NO_BLOCK, 0, 1]);
     expect(forkChoice.blockCount).toBe(2);
     expect(forkChoice.blockIndex(root(0x0c))).toBe(1);
diff --git a/packages/beacon-node/test/unit/chain/forkChoice/nativeUnfinalizedAnchor.test.ts b/packages/beacon-node/test/unit/chain/forkChoice/nativeUnfinalizedAnchor.test.ts
index 7b9cb50dbc33..e384741a1515 100644
--- a/packages/beacon-node/test/unit/chain/forkChoice/nativeUnfinalizedAnchor.test.ts
+++ b/packages/beacon-node/test/unit/chain/forkChoice/nativeUnfinalizedAnchor.test.ts
@@ -92,8 +92,7 @@ describe("native fork choice from an unfinalized state", () => {
       ).toEqual([]);
     }
     expect(forkChoice.prune(toRootHex(finalizedCheckpoint.root))).toEqual([]);
-    // A lagging archive job's root
-    expect(forkChoice.prune(toRootHex(justifiedCheckpoint.root))).toEqual([]);
+    expect(() => forkChoice.prune(toRootHex(justifiedCheckpoint.root))).toThrow("NotFinalized");
   });
 
   it("starts from a genesis state advanced through an empty epoch", () => {
diff --git a/packages/fork-choice/src/forkChoice/interface.ts b/packages/fork-choice/src/forkChoice/interface.ts
index f7c27f8d28d1..5ffbb1502538 100644
--- a/packages/fork-choice/src/forkChoice/interface.ts
+++ b/packages/fork-choice/src/forkChoice/interface.ts
@@ -303,7 +303,7 @@ export interface IForkChoice {
     descendantPayloadStatus: PayloadStatus
   ): boolean;
   /**
-   * Prune items up to a finalized root.
+   * Prune items up to a finalized root, which is older than the finalized checkpoint while the archiver lags.
    */
   prune(finalizedRoot: RootHex): ProtoBlock[];
   setPruneThreshold(threshold: number): void;
diff --git a/packages/fork-choice/src/forkChoice/nativeForkChoice.ts b/packages/fork-choice/src/forkChoice/nativeForkChoice.ts
index 1a5ca80d7461..667b90880860 100644
--- a/packages/fork-choice/src/forkChoice/nativeForkChoice.ts
+++ b/packages/fork-choice/src/forkChoice/nativeForkChoice.ts
@@ -154,7 +154,7 @@ type NativeScores = {weights: BigUint64Array; attestationScores: BigUint64Array;
  *
  * Behaviour that follows the spec the store is written against:
  * - a finalized anchor is both the justified and the finalized checkpoint
- * - `prune` drops every block that does not descend from the finalized block
+ * - `prune` drops every block that does not descend from the given finalized block
  * - the store always applies the proposer boost, so `proposerBoost: false` is rejected
  * - an unfinalized anchor's ancestors are stand-ins known by root and slot only, with no payload:
  *   the safe and finalized block hashes stay zero until the store has imported those blocks
@@ -1203,16 +1203,12 @@ export class NativeForkChoice implements IForkChoice {
     if (finalizedIndex === undefined) {
       throw new ProtoArrayError({code: ProtoArrayErrorCode.FINALIZED_NODE_UNKNOWN, root: finalizedRoot});
     }
-    // A lagging archive job; the job for the current root prunes once its sweep has listed what prune drops
-    if (finalizedRoot !== this.fcStore.finalizedCheckpoint.rootHex) {
-      return [];
-    }
     if (finalizedIndex < this.pruneThreshold) {
       return [];
     }
 
     this.mutated();
-    const remap = this.store.prune();
+    const remap = this.store.prune(fromHex(finalizedRoot));
     if (remap === undefined) {
       return [];
     }
diff --git a/packages/fork-choice/test/unit/forkChoice/nativeNonAncestors.test.ts b/packages/fork-choice/test/unit/forkChoice/nativeNonAncestors.test.ts
index 360335ec0032..b79deae48140 100644
--- a/packages/fork-choice/test/unit/forkChoice/nativeNonAncestors.test.ts
+++ b/packages/fork-choice/test/unit/forkChoice/nativeNonAncestors.test.ts
@@ -146,4 +146,30 @@ describe("NativeForkChoice non-ancestors", () => {
     const {nonAncestors} = forkChoice.getAllAncestorAndNonAncestorBlocksDefaultStatus(nextFinalizedRoot);
     expect(nonAncestors.map((b) => [b.blockRoot, b.payloadStatus])).toEqual([[finalizedRoot, PayloadStatus.FULL]]);
   });
+
+  it("still lists the blocks of a later finalization after pruning for a lagging archive job", () => {
+    const forkChoice = newForkChoice();
+    forkChoice.setPruneThreshold(0);
+    forkChoice.updateTime(3 * SLOTS_PER_EPOCH);
+    const first = importBlock(forkChoice, SLOTS_PER_EPOCH, genesisRoot);
+    const orphan = importBlock(forkChoice, SLOTS_PER_EPOCH + 1, fromHexString(first));
+    const firstFinalized = {epoch: 1, root: fromHexString(first)};
+    const second = importBlock(
+      forkChoice,
+      2 * SLOTS_PER_EPOCH,
+      fromHexString(first),
+      stateWith(firstFinalized, firstFinalized)
+    );
+    const secondFinalized = {epoch: 2, root: fromHexString(second)};
+    importBlock(forkChoice, 3 * SLOTS_PER_EPOCH, fromHexString(second), stateWith(secondFinalized, secondFinalized));
+    expect(forkChoice.getFinalizedCheckpoint().rootHex).toBe(second);
+
+    const pruneRoots = (root: RootHex) => new Set(forkChoice.prune(root).map((b) => b.blockRoot));
+    expect(pruneRoots(first)).toEqual(new Set([getBlockRoot(genesisSlot)]));
+    const {ancestors, nonAncestors} = forkChoice.getAllAncestorAndNonAncestorBlocksDefaultStatus(second);
+    expect(ancestors.map((b) => b.blockRoot)).toEqual([second, first]);
+    expect(nonAncestors.map((b) => b.blockRoot)).toEqual([orphan]);
+
+    expect(pruneRoots(second)).toEqual(new Set([first, orphan]));
+  });
 });
diff --git a/src/fork_choice/store.zig b/src/fork_choice/store.zig
index 1f70b05fd2f2..b7cfbc2fdfe0 100644
--- a/src/fork_choice/store.zig
+++ b/src/fork_choice/store.zig
@@ -1852,11 +1852,14 @@ pub const Store = struct {
 
     // --- prune ------------------------------------------------------------------------
 
-    /// Drops every block other than the finalized block and its descendants and returns how many
-    /// it dropped. Block indices held by callers are invalid afterwards. Latest messages for
-    /// dropped blocks keep their slot but lose their block.
-    pub fn prune(self: *Store) !usize {
-        const finalized = self.blockIndex(self.finalized_checkpoint.root) orelse return error.UnknownBlock;
+    /// Drops every block other than `finalized_root` and its descendants and returns how many it
+    /// dropped. `finalized_root` is the current finalized block or an ancestor of it. Block indices
+    /// held by callers are invalid afterwards. Latest messages for dropped blocks keep their slot
+    /// but lose their block.
+    pub fn prune(self: *Store, finalized_root: Root) !usize {
+        const finalized = self.blockIndex(finalized_root) orelse return error.UnknownBlock;
+        const latest_finalized = self.blockIndex(self.finalized_checkpoint.root) orelse return error.UnknownBlock;
+        if (!self.isAncestor(pendingNode(latest_finalized), pendingNode(finalized))) return error.NotFinalized;
         if (finalized == 0) return 0;
         try head_mod.ensureComputed(self);
         const n = self.blocks.len;
diff --git a/src/fork_choice/store_test.zig b/src/fork_choice/store_test.zig
index 43a05a53157a..31b96c8c3dd4 100644
--- a/src/fork_choice/store_test.zig
+++ b/src/fork_choice/store_test.zig
@@ -261,10 +261,10 @@ test "store tracks blocks, votes, equivocations and pruning on a two-branch chai
     try testing.expectError(error.NotSlashableAttestationData, store.onAttesterSlashing(.{ .electra = &not_slashable }));
 
     // Pruning at the anchor does nothing; finalizing `a` drops the anchor and the sibling.
-    try testing.expectEqual(@as(usize, 0), try store.prune());
+    try testing.expectEqual(@as(usize, 0), try store.prune(store.finalized_checkpoint.root));
     store.finalized_checkpoint = .{ .epoch = target.epoch, .root = a.root };
     store.justified_checkpoint = store.finalized_checkpoint;
-    try testing.expectEqual(@as(usize, 2), try store.prune());
+    try testing.expectEqual(@as(usize, 2), try store.prune(store.finalized_checkpoint.root));
     try testing.expectEqual(@as(usize, 2), store.blockCount());
     try testing.expectEqual(@as(?u32, 0), store.blockIndex(a.root));
     try testing.expectEqual(@as(?u32, 1), store.blockIndex(b.root));
@@ -464,7 +464,7 @@ test "getHead keeps incremental vote weights equal to a full recount" {
             finalized_root[8] = 1;
             const finalized: Checkpoint = .{ .epoch = 1, .root = finalized_root };
             try store.updateCheckpoints(.{ .epoch = epoch + 2, .root = finalized_root }, finalized);
-            try testing.expect(try store.prune() > 0);
+            try testing.expect(try store.prune(store.finalized_checkpoint.root) > 0);
             branches = 1;
             try expectVoteWeightsMatchRecount(&store);
 
@@ -1555,7 +1555,7 @@ test "onPayloadValid stops at a pre-merge block and leaves the root's base" {
     try store.onBlockSummary(optimisticSummary(.{ .tag = 0x20, .parent = 1, .slot = 1 }));
     store.finalized_checkpoint = .{ .epoch = 1, .root = tagRoot(0x20) };
     store.justified_checkpoint = store.finalized_checkpoint;
-    try testing.expectEqual(@as(usize, 1), try store.prune());
+    try testing.expectEqual(@as(usize, 1), try store.prune(store.finalized_checkpoint.root));
     try testing.expectEqual(ExecutionStatus.syncing, store.root_base_status);
 
     try store.onTick(store.slotStartMs(preset.SLOTS_PER_EPOCH + 2));
@@ -1637,7 +1637,7 @@ test "onPayloadInvalid finds a latest valid hash at the payload the root builds
     try pruned.onBlockSummary(optimisticSummary(.{ .tag = 0x30, .parent = 0x20, .slot = 2, .fork = .gloas, .bid_parent = 0x20 }));
     pruned.finalized_checkpoint = .{ .epoch = 1, .root = tagRoot(0x30) };
     pruned.justified_checkpoint = pruned.finalized_checkpoint;
-    try testing.expectEqual(@as(usize, 2), try pruned.prune());
+    try testing.expectEqual(@as(usize, 2), try pruned.prune(pruned.finalized_checkpoint.root));
     try pruned.onBlockSummary(optimisticSummary(.{ .tag = 0x40, .parent = 0x30, .slot = preset.SLOTS_PER_EPOCH + 1, .fork = .gloas, .bid_parent = 0x20 }));
     try pruned.onExecutionPayloadEnvelope(tagRoot(0x40), .syncing);
     try testing.expectEqual(VerdictResult.applied, try pruned.onPayloadInvalid(tagRoot(0x40), tagHash(0x40), tagHash(0x20), .child_payload));
@@ -1645,6 +1645,28 @@ test "onPayloadInvalid finds a latest valid hash at the payload the root builds
     try testing.expectEqual(ExecutionStatus.syncing, try pruned.executionStatus(pendingOf(&pruned, 0x40)));
 }
 
+test "prune to an older finalized block keeps the later ones" {
+    const config = gloasConfig();
+    const anchor = optimisticSummary(.{ .tag = 1, .parent = 0, .slot = 0, .fork = .gloas });
+    var store = try Store.initFromSummary(testing.allocator, &config, 0, anchor, 0, Provider.stateProvider());
+    defer store.deinit();
+    try store.onTick(store.slotStartMs(4 * preset.SLOTS_PER_EPOCH));
+    try store.onBlockSummary(optimisticSummary(.{ .tag = 2, .parent = 1, .slot = preset.SLOTS_PER_EPOCH, .fork = .gloas }));
+    try store.onBlockSummary(optimisticSummary(.{ .tag = 3, .parent = 2, .slot = 2 * preset.SLOTS_PER_EPOCH, .fork = .gloas }));
+    try store.onBlockSummary(optimisticSummary(.{ .tag = 4, .parent = 3, .slot = 2 * preset.SLOTS_PER_EPOCH + 1, .fork = .gloas }));
+    const finalized: Checkpoint = .{ .epoch = 2, .root = tagRoot(3) };
+    try store.updateCheckpoints(finalized, finalized);
+
+    try testing.expectError(error.UnknownBlock, store.prune(tagRoot(9)));
+    try testing.expectError(error.NotFinalized, store.prune(tagRoot(4)));
+    try testing.expectEqual(@as(usize, 1), try store.prune(tagRoot(2)));
+    try testing.expectEqual(@as(?store_mod.BlockIndex, 0), store.blockIndex(tagRoot(2)));
+    try testing.expect(store.hasBlock(tagRoot(3)));
+    try testing.expectEqual(@as(usize, 1), try store.prune(tagRoot(3)));
+    try testing.expectEqual(@as(?store_mod.BlockIndex, 0), store.blockIndex(tagRoot(3)));
+    try testing.expect(store.hasBlock(tagRoot(4)));
+}
+
 test "prune drops payloads no kept block delivers" {
     const config = gloasConfig();
     var store = try bidOnlyStore(testing.allocator, &config);
@@ -1653,7 +1675,7 @@ test "prune drops payloads no kept block delivers" {
 
     store.finalized_checkpoint = .{ .epoch = 1, .root = tagRoot(0x20) };
     store.justified_checkpoint = store.finalized_checkpoint;
-    try testing.expectEqual(@as(usize, 3), try store.prune());
+    try testing.expectEqual(@as(usize, 3), try store.prune(store.finalized_checkpoint.root));
     try testing.expectEqual(@as(usize, 2), store.payloads.len);
     try expectPayloadsConsistent(&store);
     try testing.expectEqual(VerdictResult.unknown_lvh, store.onPayloadValid(tagHash(1)));
@@ -1776,7 +1798,7 @@ test "onTick applies queued votes once their slot is past" {
     try store.onAttestation(.{ .electra = &vote_3 }, false);
     store.finalized_checkpoint = .{ .epoch = 0, .root = tagRoot(0x30) };
     store.justified_checkpoint = store.finalized_checkpoint;
-    try testing.expectEqual(@as(usize, 2), try store.prune());
+    try testing.expectEqual(@as(usize, 2), try store.prune(store.finalized_checkpoint.root));
     try store.onTick(store.slotStartMs(7));
     try testing.expectEqual(NO_BLOCK, store.latestMessage(3).?.block);
     try testing.expectEqual(@as(u64, 6), store.latestMessage(3).?.slot);
@@ -1807,7 +1829,7 @@ test "a queued vote for a block pruned before the drain takes the weight off the
     try store.onAttestation(.{ .electra = &vote_epoch_1 }, false);
     store.finalized_checkpoint = .{ .epoch = 0, .root = tagRoot(0x30) };
     store.justified_checkpoint = store.finalized_checkpoint;
-    try testing.expectEqual(@as(usize, 2), try store.prune());
+    try testing.expectEqual(@as(usize, 2), try store.prune(store.finalized_checkpoint.root));
     try testing.expectEqual(store.blockIndex(tagRoot(0x40)).?, (try store.getHead()).block);
 
     try store.onTick(store.slotStartMs(preset.SLOTS_PER_EPOCH + 1));
@@ -1929,7 +1951,7 @@ test "prune keeps the status a Gloas root inherited from dropped ancestors" {
 
     store.finalized_checkpoint = .{ .epoch = 0, .root = tagRoot(0x30) };
     store.justified_checkpoint = store.finalized_checkpoint;
-    try testing.expectEqual(@as(usize, 2), try store.prune());
+    try testing.expectEqual(@as(usize, 2), try store.prune(store.finalized_checkpoint.root));
     try testing.expectEqual(ExecutionStatus.syncing, try store.executionStatus(pendingOf(&store, 0x30)));
     try testing.expectEqual(ExecutionStatus.syncing, try store.executionStatus(pendingOf(&store, 0x40)));
     try testing.expect(try store.isOptimistic(pendingOf(&store, 0x40)));
@@ -1971,7 +1993,7 @@ test "initFromUnfinalizedSummary keeps the state's checkpoints and lets the anch
     try testing.expectEqual(unfinalized_finalized, store.finalized_checkpoint);
     try testing.expectEqual(unfinalized_anchor_slot, store.currentSlot());
     try testing.expectEqual(pendingOf(&store, 1), try store.getHead());
-    try testing.expectEqual(@as(usize, 0), try store.prune());
+    try testing.expectEqual(@as(usize, 0), try store.prune(store.finalized_checkpoint.root));
 
     // A sibling of the anchor takes the head once it has the votes: the anchor is not final.
     try store.onTick(store.slotStartMs(unfinalized_anchor_slot + 2));
@@ -1996,7 +2018,7 @@ test "initFromUnfinalizedSummary keeps the state's checkpoints and lets the anch
     finalizing.unrealized_finalized_checkpoint = finalizing.finalized_checkpoint;
     try store.onBlockSummary(finalizing);
     try testing.expectEqual(unfinalized_justified, store.finalized_checkpoint);
-    try testing.expectEqual(@as(usize, 1), try store.prune());
+    try testing.expectEqual(@as(usize, 1), try store.prune(store.finalized_checkpoint.root));
     try testing.expectEqual(@as(?store_mod.BlockIndex, 0), store.blockIndex(unfinalized_justified.root));
     try testing.expectEqual(pendingOf(&store, 0x22), try store.getHead());
 }
@@ -2120,7 +2142,7 @@ test "onPayloadInvalid does not reach an unfinalized anchor's ancestors when the
     finalizing.finalized_checkpoint = unfinalized_justified;
     finalizing.unrealized_finalized_checkpoint = unfinalized_justified;
     try store.onBlockSummary(finalizing);
-    try testing.expectEqual(@as(usize, 1), try store.prune());
+    try testing.expectEqual(@as(usize, 1), try store.prune(store.finalized_checkpoint.root));
     try testing.expectEqual(VerdictResult.unusable_lvh, try store.onPayloadInvalid(tagRoot(0x21), tagHash(0x21), ZERO, .child_payload));
     try testing.expectEqual(pendingOf(&store, 0x21), try store.getHead());
 }
@@ -2160,7 +2182,7 @@ test "onPayloadValid validates the payload an unfinalized Gloas anchor builds on
     finalizing.finalized_checkpoint = unfinalized_justified;
     finalizing.unrealized_finalized_checkpoint = unfinalized_justified;
     try pruned.onBlockSummary(finalizing);
-    try testing.expectEqual(@as(usize, 1), try pruned.prune());
+    try testing.expectEqual(@as(usize, 1), try pruned.prune(pruned.finalized_checkpoint.root));
     try testing.expectEqual(ExecutionStatus.syncing, try pruned.executionStatus(pendingOf(&pruned, 0x20)));
     try testing.expectEqual(VerdictResult.applied, pruned.onPayloadValid(tagHash(0x0b)));
     try testing.expectEqual(ExecutionStatus.valid, try pruned.executionStatus(pendingOf(&pruned, 0x20)));
diff --git a/test/spec/runner/fork_choice.zig b/test/spec/runner/fork_choice.zig
index ff3ebc7985c9..fa63fa89a5ff 100644
--- a/test/spec/runner/fork_choice.zig
+++ b/test/spec/runner/fork_choice.zig
@@ -336,7 +336,7 @@ pub fn TestCase(comptime fork: ForkSeq) type {
         fn checkPruneKeepsHead(self: *Self) !void {
             const before = try self.store.getHead();
             const before_root = self.store.blockRoot(before.block);
-            _ = try self.store.prune();
+            _ = try self.store.prune(self.store.finalized_checkpoint.root);
             const after = try self.store.getHead();
             try expectRoot(before_root, self.store.blockRoot(after.block), "head after prune");
             try expectEqual(u8, @backingInt(before.payload_status), @backingInt(after.payload_status), "head payload status after prune");
```

Context metadata for this run:
- Reviewer: review-devils-advocate
- Reviewed commit: 3c73129c1ea6a7b8228ffd67a1d3a8afd6e9d6ee

After finishing the review:
1) Write your full findings markdown with: bash ~/.openclaw/workspace/scripts/review/write-review-artifact.sh --pr 11538 --agent review-devils-advocate --head-repo /home/openclaw/lodestar-pr11538 <<'EOF' ... EOF
   Include the exact lines 'Reviewer: review-devils-advocate' and 'Reviewed commit: 3c73129c1ea6a7b8228ffd67a1d3a8afd6e9d6ee' near the top. If there are no findings, write a short 'No findings' report anyway. Each finding: file, line in the new code, severity (must-fix/should-fix/suggestion), evidence.
2) In your final response, include the exact file path you wrote.
