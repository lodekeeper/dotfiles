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
src/fork_choice/store.zig
src/fork_choice/store_test.zig

IMPORTANT: Only flag issues in the files listed above. Do NOT comment on files not in this list, even if they appear in the broader codebase context.

---

Review this diff for ChainSafe/lodestar PR #11524 (fix(fork_choice): accept a vote for a pruned block imported after the finalized block), Zig fork choice.

PR description:
**Problem:** fork choice can keep counting a validator's old vote after the validator has voted for another block.

It happens when the new vote is for a block that `prune` already deleted. The Store no longer knows the block and refuses the vote ([store.zig#L1291-L1292](https://github.com/ChainSafe/lodestar/blob/3b3cafb902a400f76273e406147989206f8627bb/src/fork_choice/store.zig#L1291-L1292)), so the old vote keeps its weight. The spec never deletes blocks, so there the new vote is valid and replaces the old one ([fork-choice.md#L931-L933](https://github.com/ethereum/consensus-specs/blob/dbc6c68e3607c217009fcec8ef56db3461978ff7/specs/gloas/fork-choice.md#L931-L933)).

The TS fork choice handles one case correctly because its prune deletes fewer blocks. It keeps a dead-branch block that arrived after the finalized block ([protoArray.ts#L1469-L1492](https://github.com/ChainSafe/lodestar/blob/3b3cafb902a400f76273e406147989206f8627bb/packages/fork-choice/src/protoArray/protoArray.ts#L1469-L1492)), and the Zig prune deletes it ([store.zig#L1876](https://github.com/ChainSafe/lodestar/blob/3b3cafb902a400f76273e406147989206f8627bb/src/fork_choice/store.zig#L1876)).

**Fix:** `prune` now remembers the root, slot and target of the blocks that TS would have kept. A vote for one of them is accepted and replaces the validator's old vote. The Store forgets such a block at the point where TS deletes it.

Not changed here: a vote for a block that TS also deletes is still refused. Following the spec there would mean remembering every deleted block for ever.

Impact is small. Such a vote can only arrive inside a block, because gossip validation drops it.

> This PR was written primarily by Claude Code.


The full PR head is checked out read-only at ~/lodestar-pr11524 (detached at dc580f94998bb112ef4008c3b67cc2db52c75748). Read validateOnAttestation, validatePrunedVote, onAttestationData, the distinct_votes/latest-message handling of NO_BLOCK, prune and rememberPruned in src/fork_choice/store.zig in full, not only the hunks. The TS reference is packages/fork-choice/src/protoArray/protoArray.ts (maybeUpdateBestChildAndDescendant / prune / the lines the PR links). Spec: consensus-specs specs/gloas/fork-choice.md (checkout at ~/consensus-specs). Do not modify any files except the artifact below.

```diff
diff --git a/src/fork_choice/store.zig b/src/fork_choice/store.zig
index 1f70b05fd2f2..89a9808a0a02 100644
--- a/src/fork_choice/store.zig
+++ b/src/fork_choice/store.zig
@@ -477,6 +477,19 @@ pub const RootContext = struct {
 pub const RootIndexMap = std.HashMapUnmanaged(Root, BlockIndex, RootContext, 80);
 pub const PayloadIndexMap = std.HashMapUnmanaged(Root, PayloadIndex, RootContext, 80);
 
+/// A block that `prune` dropped, remembered so that a later vote for it is not refused as
+/// unknown. Only blocks imported after the finalized block are remembered, as in the TS store.
+pub const PrunedBlock = struct {
+    slot: Slot,
+    /// The target a vote in the block's own epoch must name. Null if that block was already dropped.
+    target_root: ?Root,
+    payload_known: bool,
+    /// Number of live blocks imported before this one. `prune` uses it to forget the block.
+    kept_before: BlockIndex,
+};
+
+pub const PrunedBlockMap = std.HashMapUnmanaged(Root, PrunedBlock, RootContext, 80);
+
 pub const Store = struct {
     allocator: Allocator,
     config: *const BeaconConfig,
@@ -491,6 +504,7 @@ pub const Store = struct {
     equivocating_indices: std.bit_set.Dynamic,
     blocks: std.MultiArrayList(Block),
     index_by_root: RootIndexMap,
+    pruned_blocks: PrunedBlockMap,
     /// Delivered payloads in delivery order, so a payload's parent has a smaller index.
     payloads: std.MultiArrayList(Payload),
     /// Every payload with a non-zero hash. A zero hash names no payload, so a payload delivered
@@ -643,6 +657,7 @@ pub const Store = struct {
             .equivocating_indices = .{},
             .blocks = .empty,
             .index_by_root = .empty,
+            .pruned_blocks = .empty,
             .payloads = .empty,
             .payload_by_hash = .empty,
             .ptc_votes = .empty,
@@ -748,6 +763,7 @@ pub const Store = struct {
         self.payload_by_hash.deinit(self.allocator);
         self.payloads.deinit(self.allocator);
         self.index_by_root.deinit(self.allocator);
+        self.pruned_blocks.deinit(self.allocator);
         self.blocks.deinit(self.allocator);
         self.equivocating_indices.deinit(self.allocator);
         self.* = undefined;
@@ -1288,8 +1304,13 @@ pub const Store = struct {
             }
         }
         if (target.epoch != computeEpochAtSlot(data.slot)) return error.AttestationTargetEpochSlotMismatch;
+        const block = self.blockIndex(data.beacon_block_root) orelse {
+            const pruned = self.pruned_blocks.get(data.beacon_block_root) orelse {
+                return if (self.hasBlock(target.root)) error.UnknownAttestationBlock else error.UnknownAttestationTarget;
+            };
+            return self.validatePrunedVote(pruned, data);
+        };
         if (!self.hasBlock(target.root)) return error.UnknownAttestationTarget;
-        const block = self.blockIndex(data.beacon_block_root) orelse return error.UnknownAttestationBlock;
         const block_slot = self.blockSlot(block);
         if (block_slot > data.slot) return error.AttestationForFutureBlock;
         if (self.config.forkSeq(data.slot).gte(.gloas)) {
@@ -1303,6 +1324,23 @@ pub const Store = struct {
         if (!std.mem.eql(u8, &self.blockRoot(checkpoint_block), &target.root)) return error.AttestationTargetNotInChain;
     }
 
+    /// `validateOnAttestation` for a vote on a block in `pruned_blocks`.
+    fn validatePrunedVote(self: *const Store, pruned: PrunedBlock, data: *const AttestationData) Error!void {
+        const target = data.target;
+        if (!self.hasBlock(target.root) and !self.pruned_blocks.contains(target.root)) return error.UnknownAttestationTarget;
+        if (pruned.slot > data.slot) return error.AttestationForFutureBlock;
+        if (self.config.forkSeq(data.slot).gte(.gloas)) {
+            if (data.index != 0 and data.index != 1) return error.InvalidAttestationIndex;
+            if (pruned.slot == data.slot and data.index != 0) return error.SameSlotFullVote;
+            if (data.index == 1 and !pruned.payload_known) return error.AttestationPayloadNotVerified;
+        }
+        const expected_target = if (target.epoch > computeEpochAtSlot(pruned.slot))
+            data.beacon_block_root
+        else
+            pruned.target_root orelse return error.AttestationTargetNotInChain;
+        if (!std.mem.eql(u8, &expected_target, &target.root)) return error.AttestationTargetNotInChain;
+    }
+
     /// Spec `on_attestation` for an attestation the caller already indexed and verified against
     /// the target checkpoint state.
     pub fn onAttestation(self: *Store, attestation: AnyIndexedAttestation, is_from_block: bool) !void {
@@ -1312,7 +1350,7 @@ pub const Store = struct {
 
     pub fn onAttestationData(self: *Store, data: *const AttestationData, indices: []const ValidatorIndex, is_from_block: bool) !void {
         try self.validateOnAttestation(data, is_from_block);
-        const block = self.blockIndex(data.beacon_block_root).?;
+        const block = self.blockIndex(data.beacon_block_root) orelse NO_BLOCK;
         const message: LatestMessage = .{
             .slot = data.slot,
             .block = block,
@@ -1341,7 +1379,8 @@ pub const Store = struct {
         if (self.distinct_votes.needsCompaction()) {
             try self.distinct_votes.compact(self.allocator, &.{ self.latest_votes.items, self.queued_votes.items, self.head_cache.applied_votes.items });
         }
-        return self.distinct_votes.getOrInsert(self.allocator, message, nodeId(head_mod.supportedNode(self, message)));
+        const node = if (message.block == NO_BLOCK) NO_NODE else nodeId(head_mod.supportedNode(self, message));
+        return self.distinct_votes.getOrInsert(self.allocator, message, node);
     }
 
     /// Spec `update_latest_messages` for one validator. Before Gloas the epoch of `message.slot`
@@ -1854,7 +1893,8 @@ pub const Store = struct {
 
     /// Drops every block other than the finalized block and its descendants and returns how many
     /// it dropped. Block indices held by callers are invalid afterwards. Latest messages for
-    /// dropped blocks keep their slot but lose their block.
+    /// dropped blocks keep their slot but lose their block. `pruned_blocks` remembers the dropped
+    /// blocks imported after the finalized block.
     pub fn prune(self: *Store) !usize {
         const finalized = self.blockIndex(self.finalized_checkpoint.root) orelse return error.UnknownBlock;
         if (finalized == 0) return 0;
@@ -1885,6 +1925,7 @@ pub const Store = struct {
             target.* = if (block == NO_BLOCK) NO_PAYLOAD else kept_payloads;
             if (block != NO_BLOCK) kept_payloads += 1;
         }
+        try self.rememberPruned(remap, finalized, kept);
         // Votes are ids into `distinct_votes`, so remapping its entries carries every vote over.
         self.distinct_votes.remap(remap);
         self.head_cache.remapVoteWeight(remap, kept);
@@ -1930,6 +1971,43 @@ pub const Store = struct {
         return n - kept;
     }
 
+    /// Called by `prune` before it drops blocks. Remembers the dropped blocks imported after
+    /// `finalized` and forgets the remembered ones imported before it. Only the first step allocates.
+    fn rememberPruned(self: *Store, remap: []const BlockIndex, finalized: BlockIndex, kept: BlockIndex) !void {
+        var dropped: u32 = 0;
+        for (remap[finalized..]) |target| dropped += @intFromBool(target == NO_BLOCK);
+        try self.pruned_blocks.ensureUnusedCapacity(self.allocator, dropped);
+        var entries = self.pruned_blocks.iterator();
+        while (entries.next()) |entry| {
+            const pruned = entry.value_ptr;
+            if (pruned.kept_before <= finalized) {
+                self.pruned_blocks.removeByPtr(entry.key_ptr);
+                continue;
+            }
+            // The new index of the next live block is the number of live blocks before it.
+            const first_kept = std.mem.findNone(BlockIndex, remap[pruned.kept_before..], &.{NO_BLOCK});
+            pruned.kept_before = if (first_kept) |offset| remap[pruned.kept_before + offset] else kept;
+        }
+        const roots = self.blocks.items(.root);
+        const slots = self.blocks.items(.slot);
+        const forks = self.blocks.items(.fork);
+        var kept_before: BlockIndex = 0;
+        for (remap[finalized..], finalized..) |target, i| {
+            if (target != NO_BLOCK) {
+                kept_before += 1;
+                continue;
+            }
+            const block: BlockIndex = @intCast(i);
+            const checkpoint_block = self.getCheckpointBlock(block, computeEpochAtSlot(slots[i]));
+            self.pruned_blocks.putAssumeCapacity(roots[i], .{
+                .slot = slots[i],
+                .target_root = if (checkpoint_block) |index| roots[index] else null,
+                .payload_known = forks[i].lt(.gloas) or self.isPayloadVerified(block),
+                .kept_before = kept_before,
+            });
+        }
+    }
+
     // --- head -------------------------------------------------------------------------
 
     /// Spec `get_head`. Results are cached until the next store mutation.
diff --git a/src/fork_choice/store_test.zig b/src/fork_choice/store_test.zig
index 43a05a53157a..0f707a1d7081 100644
--- a/src/fork_choice/store_test.zig
+++ b/src/fork_choice/store_test.zig
@@ -1816,6 +1816,50 @@ test "a queued vote for a block pruned before the drain takes the weight off the
     try testing.expectEqual(store.blockIndex(tagRoot(0x50)).?, (try store.getHead()).block);
 }
 
+test "a vote for a pruned block imported after the finalized block replaces the validator's earlier vote" {
+    const config = &@import("config").mainnet.config;
+    var store = try Store.initFromSummary(testing.allocator, config, 0, optimisticSummary(.{ .tag = 1, .parent = 0, .slot = 0, .status = .pre_merge }), 0, Provider.stateProvider());
+    defer store.deinit();
+    try store.onTick(store.slotStartMs(3));
+    try store.onBlockSummary(optimisticSummary(.{ .tag = 0x10, .parent = 1, .slot = 1, .status = .pre_merge }));
+    try store.onBlockSummary(optimisticSummary(.{ .tag = 0x30, .parent = 1, .slot = 1, .status = .pre_merge }));
+    try store.onBlockSummary(optimisticSummary(.{ .tag = 0x20, .parent = 1, .slot = 1, .status = .pre_merge }));
+    try store.onBlockSummary(optimisticSummary(.{ .tag = 0x40, .parent = 0x30, .slot = 2, .status = .pre_merge }));
+    try store.onBlockSummary(optimisticSummary(.{ .tag = 0x50, .parent = 0x30, .slot = 2, .status = .pre_merge }));
+
+    var v0 = [_]u64{0};
+    var earlier = indexedAttestation(&v0, 2, tagRoot(0x40), .{ .epoch = 0, .root = tagRoot(1) });
+    try store.onAttestation(.{ .electra = &earlier }, false);
+    try testing.expectEqual(store.blockIndex(tagRoot(0x40)).?, (try store.getHead()).block);
+
+    store.finalized_checkpoint = .{ .epoch = 0, .root = tagRoot(0x30) };
+    store.justified_checkpoint = store.finalized_checkpoint;
+    try testing.expectEqual(@as(usize, 3), try store.prune());
+    try store.onTick(store.slotStartMs(preset.SLOTS_PER_EPOCH + 1));
+
+    var later = indexedAttestation(&v0, preset.SLOTS_PER_EPOCH, tagRoot(0x20), .{ .epoch = 1, .root = tagRoot(0x20) });
+    try store.onAttestation(.{ .electra = &later }, false);
+    try testing.expectEqual(NO_BLOCK, store.latestMessage(0).?.block);
+    try testing.expectEqual(@as(u64, preset.SLOTS_PER_EPOCH), store.latestMessage(0).?.slot);
+    try testing.expectEqual(@as(u64, 0), try store.getWeight(Store.pendingNode(store.blockIndex(tagRoot(0x40)).?)));
+    try testing.expectEqual(store.blockIndex(tagRoot(0x50)).?, (try store.getHead()).block);
+
+    // 0x10 was imported before the finalized block, as proto-array forgets it at the prune.
+    var v1 = [_]u64{1};
+    var older = indexedAttestation(&v1, preset.SLOTS_PER_EPOCH, tagRoot(0x10), .{ .epoch = 1, .root = tagRoot(0x10) });
+    try testing.expectError(error.UnknownAttestationTarget, store.onAttestation(.{ .electra = &older }, false));
+
+    // Finalizing 0x40, imported after 0x20, forgets 0x20 and remembers 0x50.
+    store.finalized_checkpoint = .{ .epoch = 0, .root = tagRoot(0x40) };
+    store.justified_checkpoint = store.finalized_checkpoint;
+    try testing.expectEqual(@as(usize, 2), try store.prune());
+    var forgotten = indexedAttestation(&v1, preset.SLOTS_PER_EPOCH, tagRoot(0x20), .{ .epoch = 1, .root = tagRoot(0x20) });
+    try testing.expectError(error.UnknownAttestationTarget, store.onAttestation(.{ .electra = &forgotten }, false));
+    var remembered = indexedAttestation(&v1, preset.SLOTS_PER_EPOCH, tagRoot(0x50), .{ .epoch = 1, .root = tagRoot(0x50) });
+    try store.onAttestation(.{ .electra = &remembered }, false);
+    try testing.expectEqual(NO_BLOCK, store.latestMessage(1).?.block);
+}
+
 test "getHead returns the justified EMPTY node when nothing under a Gloas justified block is viable" {
     const config = gloasConfig();
     var store = try Store.initFromSummary(testing.allocator, &config, 0, optimisticSummary(.{ .tag = 1, .parent = 0, .slot = 0, .fork = .gloas }), 0, Provider.stateProvider());
```

Context metadata for this run:
- Reviewer: review-devils-advocate
- Reviewed commit: dc580f94998bb112ef4008c3b67cc2db52c75748

After finishing the review:
1) Write your full findings markdown with: bash ~/.openclaw/workspace/scripts/review/write-review-artifact.sh --pr 11524 --agent review-devils-advocate --head-repo /home/openclaw/lodestar-pr11524 <<'EOF' ... EOF
   Include the exact lines 'Reviewer: review-devils-advocate' and 'Reviewed commit: dc580f94998bb112ef4008c3b67cc2db52c75748' near the top. If there are no findings, write a short 'No findings' report anyway. Each finding: file, line in the new code, severity (must-fix/should-fix/suggestion), evidence.
2) In your final response, include the exact file path you wrote.
