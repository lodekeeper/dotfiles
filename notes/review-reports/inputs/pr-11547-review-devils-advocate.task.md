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
packages/fork-choice/src/forkChoice/fastConfirmation/types.ts
packages/fork-choice/src/forkChoice/fastConfirmation/utils.ts
packages/fork-choice/src/forkChoice/forkChoice.ts
packages/fork-choice/test/unit/forkChoice/fastConfirmationInvalidVotes.test.ts
packages/fork-choice/test/unit/forkChoice/fastConfirmationTestUtils.ts
src/fork_choice/fast_confirmation.zig
src/fork_choice/store_test.zig

IMPORTANT: Only flag issues in the files listed above. Do NOT comment on files not in this list, even if they appear in the broader codebase context.

---

Review this diff for ChainSafe/lodestar PR #11547 (fix(fork-choice): ignore votes for invalid payloads in fast confirmation).

PR description:
**Motivation**

With fast confirmation enabled, a block can be confirmed on votes that fork choice itself ignores. When validators vote for an optimistically imported block and the execution engine later returns INVALID for it, head computation drops those votes, as the [optimistic sync spec](https://github.com/ethereum/consensus-specs/blob/master/specs/bellatrix/optimistic-sync.md) requires. The fast confirmation rule kept counting them as support for the block's ancestors, so an ancestor could be reported as confirmed, and used as the safe block, without enough valid support.

**Description**

The attestation score in the fast confirmation rule now skips votes whose supported node has an invalid payload, in both the TypeScript and the Zig fork choice. For Gloas blocks this is decided by the payload the vote is for: a vote for an invalidated payload no longer counts, while a vote for the same block without its payload still does.

The estimate of FFG support for the current target is unchanged. Those votes can still be included on chain and count toward justification, whatever the engine says about the head they voted for.

**AI Assistance Disclosure**

This PR was written primarily by Claude Code.


GrapeBaBa's Kurtosis A/B (issuecomment-8217819696): base confirms A in 4/5 runs when B turns INVALID, PR never (support 896-960 ETH vs threshold 1740.8); control with B VALID confirms the same slot.

The PR head is checked out read-only at ~/lodestar-pr11547 (detached at fbb93588e00205335d132338cba212580093814b). Read the fast confirmation rule in packages/fork-choice/src/forkChoice/fastConfirmation/ (utils.ts ensureVoteMaps and every user of the vote maps: attestation score, FFG support estimates, adversarial weight / one-confirmed checks) and src/fork_choice/fast_confirmation.zig (blockScores and any other vote sums) in full. Spec: consensus-specs fast confirmation spec (find it under ~/consensus-specs, e.g. grep -rl get_attestation_score) and specs/bellatrix/optimistic-sync.md. Check: does excluding invalid votes from attestation scores but not from FFG/other sums keep the rule's inequalities consistent (safety thresholds, honest/adversarial weight)? TS vs Zig parity, Gloas EMPTY/FULL handling. Do not modify any files except the artifact below.

```diff
diff --git a/packages/fork-choice/src/forkChoice/fastConfirmation/types.ts b/packages/fork-choice/src/forkChoice/fastConfirmation/types.ts
index 1e350b2af4a7..c446568ec4d1 100644
--- a/packages/fork-choice/src/forkChoice/fastConfirmation/types.ts
+++ b/packages/fork-choice/src/forkChoice/fastConfirmation/types.ts
@@ -1,7 +1,7 @@
 import {EffectiveBalanceIncrements, IBeaconStateView} from "@lodestar/state-transition";
 import {Epoch, RootHex, Slot, ValidatorIndex} from "@lodestar/types";
 import {Logger} from "@lodestar/utils";
-import {PayloadStatus, ProtoBlock} from "../../protoArray/interface.js";
+import {ExecutionStatus, PayloadStatus, ProtoBlock} from "../../protoArray/interface.js";
 import {CheckpointWithHex} from "../store.js";
 
 export type FastConfirmationBalanceSource = {
@@ -152,7 +152,10 @@ export type FastConfirmationContext = {
   getBlock(root: RootHex): ProtoBlock | null;
   getAncestor(root: RootHex, slot: Slot): RootHex;
   isDescendant(ancestor: RootHex, descendant: RootHex): boolean;
-  getLatestMessage(validatorIndex: ValidatorIndex): {root: RootHex; payloadStatus: PayloadStatus; epoch: Epoch} | null;
+  /** The statuses are those of the node the message supports */
+  getLatestMessage(
+    validatorIndex: ValidatorIndex
+  ): {root: RootHex; payloadStatus: PayloadStatus; executionStatus: ExecutionStatus; epoch: Epoch} | null;
   getParentNodePayloadStatus(blockRoot: RootHex): PayloadStatus | null;
   getUnrealizedJustified(): {checkpoint: CheckpointWithHex; balances: EffectiveBalanceIncrements};
   getFinalizedCheckpoint(): CheckpointWithHex;
diff --git a/packages/fork-choice/src/forkChoice/fastConfirmation/utils.ts b/packages/fork-choice/src/forkChoice/fastConfirmation/utils.ts
index 6ecd8deb9ec2..580c0c7693fe 100644
--- a/packages/fork-choice/src/forkChoice/fastConfirmation/utils.ts
+++ b/packages/fork-choice/src/forkChoice/fastConfirmation/utils.ts
@@ -457,6 +457,8 @@ function ensureVoteMaps(
     if (weight === 0) continue;
     const msg = ctx.getLatestMessage(i);
     if (!msg) continue;
+    // Optimistic sync: the weight of an invalidated node must not be applied to its ancestors
+    if (msg.executionStatus === ExecutionStatus.Invalid) continue;
     voteMap.set(msg.root, (voteMap.get(msg.root) ?? 0) + weight);
   }
 
diff --git a/packages/fork-choice/src/forkChoice/forkChoice.ts b/packages/fork-choice/src/forkChoice/forkChoice.ts
index 6bfe06d9a14c..77eb37e0a989 100644
--- a/packages/fork-choice/src/forkChoice/forkChoice.ts
+++ b/packages/fork-choice/src/forkChoice/forkChoice.ts
@@ -2502,6 +2502,7 @@ export class ForkChoice implements IForkChoice {
         return {
           root: node.blockRoot,
           payloadStatus: node.payloadStatus,
+          executionStatus: node.executionStatus,
           epoch: computeEpochAtSlot(this.voteNextSlots[validatorIndex]),
         };
       },
diff --git a/packages/fork-choice/test/unit/forkChoice/fastConfirmationInvalidVotes.test.ts b/packages/fork-choice/test/unit/forkChoice/fastConfirmationInvalidVotes.test.ts
new file mode 100644
index 000000000000..f90520c287e8
--- /dev/null
+++ b/packages/fork-choice/test/unit/forkChoice/fastConfirmationInvalidVotes.test.ts
@@ -0,0 +1,93 @@
+import {describe, expect, it, vi} from "vitest";
+import {fromHexString} from "@chainsafe/ssz";
+import {DataAvailabilityStatus} from "@lodestar/state-transition";
+import {Logger} from "@lodestar/utils";
+import {ExecutionStatus, ForkChoice, LVHInvalidJudged, ProtoArray} from "../../../src/index.js";
+import {getBlockRoot} from "../../utils/index.js";
+import {makeState} from "./fastConfirmationTestUtils.js";
+import {
+  BALANCE_INCREMENT,
+  VALIDATOR_COUNT,
+  genesisSlot,
+  getPayloadBlockHash,
+  gloasConfig,
+  makeStore,
+  toProtoBlock,
+} from "./proposerHeadTestUtils.js";
+
+describe("fast confirmation with an invalidated payload", () => {
+  const genesisRoot = getBlockRoot(genesisSlot);
+  const blockSlot = genesisSlot + 1;
+  const blockRoot = getBlockRoot(blockSlot);
+
+  it.each([
+    {votes: "FULL", index: 1, invalidated: false, confirmedRoot: blockRoot},
+    {votes: "FULL", index: 1, invalidated: true, confirmedRoot: genesisRoot},
+    {votes: "EMPTY", index: 0, invalidated: true, confirmedRoot: blockRoot},
+  ])("$votes votes, payload invalidated: $invalidated", ({index, invalidated, confirmedRoot}) => {
+    const protoArray = ProtoArray.initialize(toProtoBlock(genesisSlot, genesisRoot, false), genesisSlot);
+    protoArray.onBlock(
+      toProtoBlock(blockSlot, genesisRoot, true, {
+        executionPayloadBlockHash: getPayloadBlockHash(genesisSlot),
+        targetRoot: genesisRoot,
+      }),
+      blockSlot,
+      null
+    );
+    protoArray.onExecutionPayload(
+      blockRoot,
+      blockSlot,
+      getPayloadBlockHash(blockSlot),
+      blockSlot,
+      1,
+      null,
+      ExecutionStatus.Syncing,
+      DataAvailabilityStatus.Available
+    );
+    const fcStore = makeStore({state: makeState(VALIDATOR_COUNT, BALANCE_INCREMENT, [])});
+    fcStore.currentSlot = blockSlot + 2;
+    const warn = vi.fn();
+    const logger = {warn, info: vi.fn(), verbose: vi.fn(), debug: vi.fn()} as unknown as Logger;
+    const forkChoice = new ForkChoice(
+      gloasConfig,
+      fcStore,
+      protoArray,
+      VALIDATOR_COUNT,
+      null,
+      {fastConfirmation: true},
+      logger
+    );
+
+    const checkpoint = {epoch: 0, root: fromHexString(genesisRoot)};
+    forkChoice.onAttestation(
+      {
+        attestingIndices: Array.from({length: VALIDATOR_COUNT}, (_, i) => i),
+        data: {
+          slot: blockSlot + 1,
+          index,
+          beaconBlockRoot: fromHexString(blockRoot),
+          source: checkpoint,
+          target: checkpoint,
+        },
+        signature: new Uint8Array(96),
+      },
+      "",
+      true
+    );
+    if (invalidated) {
+      const verdict = forkChoice.validateLatestHash({
+        executionStatus: ExecutionStatus.Invalid,
+        latestValidExecHash: getPayloadBlockHash(genesisSlot),
+        invalidateFromBlockRoot: blockRoot,
+        invalidateFromBlockHash: getPayloadBlockHash(blockSlot),
+        judged: LVHInvalidJudged.FromBlock,
+      });
+      expect(verdict).toEqual({applied: true});
+    }
+
+    forkChoice.updateTime(blockSlot + 3);
+
+    expect(warn).not.toHaveBeenCalled();
+    expect(fcStore.confirmedRoot).toBe(confirmedRoot);
+  });
+});
diff --git a/packages/fork-choice/test/unit/forkChoice/fastConfirmationTestUtils.ts b/packages/fork-choice/test/unit/forkChoice/fastConfirmationTestUtils.ts
index 31f48326223d..5620bbbf9377 100644
--- a/packages/fork-choice/test/unit/forkChoice/fastConfirmationTestUtils.ts
+++ b/packages/fork-choice/test/unit/forkChoice/fastConfirmationTestUtils.ts
@@ -199,7 +199,12 @@ export function makeContext(
     getLatestMessage: (validatorIndex: ValidatorIndex) => {
       const message = latestMessages.get(validatorIndex);
       if (!message) return null;
-      return {root: message.root, epoch: message.epoch, payloadStatus: message.payloadStatus ?? PayloadStatus.FULL};
+      return {
+        root: message.root,
+        epoch: message.epoch,
+        payloadStatus: message.payloadStatus ?? PayloadStatus.FULL,
+        executionStatus: blocksByRoot.get(message.root)?.executionStatus ?? ExecutionStatus.PreMerge,
+      };
     },
     getParentNodePayloadStatus: (blockRoot: RootHex) => {
       const block = blocksByRoot.get(blockRoot);
diff --git a/src/fork_choice/fast_confirmation.zig b/src/fork_choice/fast_confirmation.zig
index 6611c331413a..282609459946 100644
--- a/src/fork_choice/fast_confirmation.zig
+++ b/src/fork_choice/fast_confirmation.zig
@@ -271,13 +271,16 @@ const Run = struct {
     }
 
     /// Spec `get_attestation_score` for every block. A vote counts toward every ancestor of the
-    /// block it supports, so one child-to-parent pass over the block array adds them up.
+    /// block it supports, so one child-to-parent pass over the block array adds them up. As in
+    /// `head.zig`, a vote for a node whose payload chain is invalid counts for no block.
     fn blockScores(self: *const Run, balances: *const BalanceSource) ![]u64 {
         const vote_weights = try self.voteWeights(balances);
         const scores = try self.allocator.alloc(u64, self.store.blocks.len);
         @memset(scores, 0);
-        for (self.store.distinct_votes.messages.items, vote_weights) |message, weight| {
+        const votes = &self.store.distinct_votes;
+        for (votes.messages.items, votes.nodes.items, vote_weights) |message, node, weight| {
             if (weight == 0 or message.block == NO_BLOCK) continue;
+            if (try self.store.executionStatus(store_mod.nodeAt(node)) == .invalid) continue;
             scores[message.block] += weight;
         }
         const parents = self.store.blocks.items(.parent);
diff --git a/src/fork_choice/store_test.zig b/src/fork_choice/store_test.zig
index 43a05a53157a..72161ed88f9a 100644
--- a/src/fork_choice/store_test.zig
+++ b/src/fork_choice/store_test.zig
@@ -846,6 +846,64 @@ test "onFastConfirmation keeps the slot's variable update when it runs without b
     try testing.expectEqual(store.finalized_checkpoint.root, fcr.confirmed_root);
 }
 
+const FastConfirmationProvider = struct {
+    fn checkpointBalanceSource(_: *anyopaque, allocator: std.mem.Allocator, _: Checkpoint) anyerror!store_mod.BalanceSource {
+        const increments = try allocator.alloc(u16, validator_count);
+        errdefer allocator.free(increments);
+        @memset(increments, 32);
+        var active = try std.bit_set.Dynamic.initFull(allocator, validator_count);
+        errdefer active.deinit(allocator);
+        return .{ .effective_balance_increments = increments, .active = active, .slashed = try .initEmpty(allocator, validator_count) };
+    }
+
+    const vtable: StateProvider.VTable = .{
+        .justifiedBalances = Provider.justifiedBalances,
+        .slotCommitteeMembers = Provider.slotCommitteeMembers,
+        .checkpointBalanceSource = checkpointBalanceSource,
+    };
+};
+
+test "onFastConfirmation does not count votes for an invalidated block toward its ancestors" {
+    const anchor = optimisticSummary(.{ .tag = 1, .parent = 0, .slot = 0, .status = .pre_merge });
+    for ([_]bool{ false, true }) |invalidated| {
+        var store = try Store.initFromSummary(testing.allocator, &@import("config").mainnet.config, 0, anchor, anchor.slot, .{ .ctx = &Provider.instance, .vtable = &FastConfirmationProvider.vtable });
+        defer store.deinit();
+        try store.onTick(store.slotStartMs(3));
+        try store.onBlockSummary(optimisticSummary(.{ .tag = 0x20, .parent = 1, .slot = 1, .status = .valid }));
+        try store.onBlockSummary(optimisticSummary(.{ .tag = 0x30, .parent = 0x20, .slot = 2 }));
+        var voters: [validator_count]u64 = std.simd.iota(u64, validator_count);
+        var vote = indexedAttestation(&voters, 2, tagRoot(0x30), anchor.justified_checkpoint);
+        try store.onAttestation(.{ .electra = &vote }, false);
+        if (invalidated) try testing.expectEqual(VerdictResult.applied, try store.onPayloadInvalid(tagRoot(0x30), tagHash(0x30), tagHash(0x20), .from_block));
+
+        var fcr = try FastConfirmation.init(&store);
+        try fcr.onFastConfirmation(&store);
+        try testing.expectEqual(if (invalidated) tagRoot(1) else tagRoot(0x20), fcr.confirmed_root);
+    }
+}
+
+test "onFastConfirmation counts a Gloas block's empty votes but not votes for its invalidated payload" {
+    const config = gloasConfig();
+    const anchor = optimisticSummary(.{ .tag = 1, .parent = 0, .slot = 0, .fork = .gloas });
+    for ([_]u64{ 0, 1 }) |payload_index| {
+        var store = try Store.initFromSummary(testing.allocator, &config, 0, anchor, anchor.slot, .{ .ctx = &Provider.instance, .vtable = &FastConfirmationProvider.vtable });
+        defer store.deinit();
+        try store.onExecutionPayloadEnvelope(tagRoot(1), .valid);
+        try store.onTick(store.slotStartMs(3));
+        try store.onBlockSummary(optimisticSummary(.{ .tag = 0x20, .parent = 1, .slot = 1, .fork = .gloas, .bid_parent = 1 }));
+        try store.onExecutionPayloadEnvelope(tagRoot(0x20), .syncing);
+        var voters: [validator_count]u64 = std.simd.iota(u64, validator_count);
+        var vote = indexedAttestation(&voters, 2, tagRoot(0x20), anchor.justified_checkpoint);
+        vote.data.index = payload_index;
+        try store.onAttestation(.{ .electra = &vote }, false);
+        try testing.expectEqual(VerdictResult.applied, try store.onPayloadInvalid(tagRoot(0x20), tagHash(0x20), tagHash(1), .from_block));
+
+        var fcr = try FastConfirmation.init(&store);
+        try fcr.onFastConfirmation(&store);
+        try testing.expectEqual(if (payload_index == 0) tagRoot(0x20) else tagRoot(1), fcr.confirmed_root);
+    }
+}
+
 test "onPayloadValid validates down to the merge boundary and onPayloadInvalid removes the branch" {
     const allocator = testing.allocator;
     const config = &@import("config").mainnet.config;
```

Context metadata for this run:
- Reviewer: review-devils-advocate
- Reviewed commit: fbb93588e00205335d132338cba212580093814b

After finishing the review:
1) Write your full findings markdown with: bash ~/.openclaw/workspace/scripts/review/write-review-artifact.sh --pr 11547 --agent review-devils-advocate --head-repo /home/openclaw/lodestar-pr11547 <<'EOF' ... EOF
   Include the exact lines 'Reviewer: review-devils-advocate' and 'Reviewed commit: fbb93588e00205335d132338cba212580093814b' near the top. If there are no findings, write a short 'No findings' report anyway. Each finding: file, line in the new code, severity (must-fix/should-fix/suggestion), evidence.
2) In your final response, include the exact file path you wrote.
