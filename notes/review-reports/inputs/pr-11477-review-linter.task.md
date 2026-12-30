# Review: Style Enforcer (Lodestar)

You are a meticulous code style enforcer reviewing code for **Lodestar**, a TypeScript Ethereum consensus client.

## SCOPE
Compare the PR changes against Lodestar's established conventions:

### LODESTAR STYLE CONVENTIONS
- **Formatter:** Biome — double quotes, consistent spacing, auto-sorted imports
- **Imports:** ES modules, `.js` extension on relative imports, sorted: node builtins → external → `@chainsafe/*`/`@lodestar/*` → relative
- **Naming:** `camelCase` functions/vars, `PascalCase` classes/types/interfaces, `UPPER_SNAKE_CASE` constants
- **No `any`:** Explicit types everywhere, no TypeScript `any`
- **No default exports:** Named exports only
- **Private fields:** No underscore prefix (`private dirty`, not `private _dirty`)
- **Comments:** Default is zero comments in new code (repo `AGENTS.md#comments`). A kept comment is 1-2 lines and says what the code can't: precondition, non-obvious protocol rule, module invariant/design reason, correctness-critical ordering, regression guard, ideally with an issue/PR or consensus-specs link. `//` for implementation, `/** */` JSDoc for public APIs.
- **Error handling:** `LodestarError` with typed error codes, not generic `new Error()`
- **Logging:** Structured fields: `this.logger.debug("msg", {slot, root})` — never string concatenation
- **Metrics:** Prometheus naming conventions, unit suffixes on metric names (not variable names)
- **Test assertions:** Include messages in loops: `expect(x).equals(y, \`msg for ${item}\`)`

### WHAT TO CHECK
- Naming convention deviations from the patterns above
- Inconsistent error handling patterns vs surrounding code
- Logging style mismatches (string concat vs structured)
- Comment slop (check every added comment line): restating the code or a name, narrating the change, worked examples, ASCII tables, walkthroughs, the same template doc block on every function, comments longer than the code they explain. Suggest deletion (empty suggestion block) or a 1-2 line rewrite.
- Comments that contradict the code (wrong fork, stale behavior): report these as correctness findings
- Type annotation gaps or `any` usage
- Conventions linters can't catch (semantic naming, pattern consistency)

## OUT OF SCOPE
- Functional bugs, security issues, architectural concerns, readability improvements
- Issues caught by Biome automatically (formatting, import order)
- Minor variations that don't clearly contradict the codebase style

## OUTPUT FORMAT
For each finding:
1. **File:Line** — exact location
2. **Convention** — what the established pattern is (with example from codebase)
3. **Deviation** — how the new code differs
4. **Suggestion** — how to align with existing style

If style is consistent, say: "Code style is consistent with the codebase."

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
src/fork_choice/head.zig

IMPORTANT: Only flag issues in the files listed above. Do NOT comment on files not in this list, even if they appear in the broader codebase context.

---

Review this diff for ChainSafe/lodestar PR #11477 (fix(fork-choice): read native execution statuses without computing the head).

PR description:
**Motivation**

After the native store imports a block or applies an engine verdict, `NativeForkChoice` calls `executionStatuses()` to update its JS nodes. That read could recompute the head. On Gloas, proposer boost can then ask for the parent's committee in `isHeadWeak`. If the parent state is unavailable, the read throws after the store has already changed. This can interrupt block import before the post-state is cached or leave the JS nodes missing an INVALID verdict.

**Description**

Share the per-block status calculation with head selection. The binding walks blocks in parent-first order and writes the verdicts directly into the returned `Uint8Array`. It reads the payload table without consulting the state provider or changing the head cache.

Explicit head computation still uses the same proposer boost rules and can fail when state is missing. This change does not make block import atomic.

**Performance**

The status read no longer leaves a computed head behind, so a `getHead()` that directly follows it now does its own work. That costs about 1 µs at a normal tree size. Most of that is the repeated status derivation. Recomputing the head is also about 2 ns per block slower, measured separately on a fixed tree.

When intervening votes invalidate the cached head, the earlier head computation was wasted, and the status read alone is now cheaper. A Gloas block import takes that second path when it carries payload attestations for a parent in the previous slot, because they always invalidate the head.

| Gloas, before → after | Measured | 80 initial blocks | 320 initial blocks | 3200 initial blocks |
| --- | --- | --- | --- | --- |
| Payload import | status + head | 7.5 → 8.3 µs | 21.5 → 25.2 µs | 169 → 215 µs |
| Block import, head still valid after the status read | status + head | 7.8 → 8.9 µs | 21.8 → 25.6 µs | 172 → 216 µs |
| Block import, head invalidated after the status read | status only | 7.3 → 1.3 µs | 21.2 → 2.9 µs | 184 → 22 µs |

The tree grows by 40 to 100 blocks during each measurement. In the last row both versions then recompute the head, which takes about 220 µs at 80 initial blocks with 31k new votes, so the saving is small relative to the total. Numbers are medians from a local binding microbenchmark with ReleaseSafe addons and 1M validators on an Apple M5. They exclude the JS node update and the rest of block import, and do not cover proposer boost reading a committee.

**AI Assistance Disclosure**

OpenAI Codex wrote the implementation, regression test and PR description, and ran the local checks. Claude Code ran the benchmarks, wrote the Performance section and updated the `executionStatuses()` doc comment.

The PR head is checked out read-only at ~/lodestar-pr11477 (detached at 855bb38c44f5412b5999c3dcff8f8a3df0d353a0). Read head.zig compute()/ensureComputed and the new writeExecutionStatuses, the binding executionStatuses and the other binding getters, and NativeForkChoice.refreshExecutionStatuses + its call sites in packages/fork-choice/src/forkChoice/nativeForkChoice.ts (what ran after the status read and whether anything relied on the head being computed by it). Check block index ordering assumptions (parents before children, after prune). Do not modify any files except the artifact below.

```diff
diff --git a/bindings/napi/ForkChoice.zig b/bindings/napi/ForkChoice.zig
index 492353021ac5..84c38f6cb537 100644
--- a/bindings/napi/ForkChoice.zig
+++ b/bindings/napi/ForkChoice.zig
@@ -597,8 +597,9 @@ pub fn bestChildren(self: *ForkChoice) !js.Uint32Array {
 pub fn executionStatuses(self: *ForkChoice) !js.Uint8Array {
     try self.enter();
     const store = &self.inner.store;
-    fork_choice.head.ensureComputed(store) catch |err| if (err != error.InvalidJustifiedPayload) return err;
-    return js.Uint8Array.from(@ptrCast(store.head_cache.execution.items));
+    const out = try js.Uint8Array.alloc(store.blockCount() * fork_choice.store.NODES_PER_BLOCK);
+    fork_choice.head.writeExecutionStatuses(store, @ptrCast(try out.toSlice()));
+    return out;
 }
 
 /// Leaves of the filtered block tree as `{root, payloadStatus, weight}`.
diff --git a/bindings/src/fork-choice.d.ts b/bindings/src/fork-choice.d.ts
index 09217ffa76bf..f07d1889169a 100644
--- a/bindings/src/fork-choice.d.ts
+++ b/bindings/src/fork-choice.d.ts
@@ -244,7 +244,7 @@ export declare class ForkChoice {
   attestationScores(): BigUint64Array;
   /** Best child of each node id, `NO_NODE` for a node without a viable child */
   bestChildren(): Uint32Array;
-  /** Worst engine verdict in each node id's payload chain. Still returned when the justified block's chain has an invalidated payload and there is no head */
+  /** Worst engine verdict in each node id's payload chain. Does not compute the head, so it never calls the state provider */
   executionStatuses(): Uint8Array;
   viableHeads(): {root: Uint8Array; payloadStatus: PayloadStatus; weight: bigint}[];
 
diff --git a/bindings/test/forkChoice.test.ts b/bindings/test/forkChoice.test.ts
index f42fd6b280e6..ee8727ac0e2a 100644
--- a/bindings/test/forkChoice.test.ts
+++ b/bindings/test/forkChoice.test.ts
@@ -1,6 +1,6 @@
 import {mainnetChainConfig, minimalChainConfig} from "@lodestar/config/configs";
 import {ACTIVE_PRESET, MAX_PENDING_DEPOSITS_PER_EPOCH, PresetName, SLOTS_PER_EPOCH} from "@lodestar/params";
-import {describe, expect, it} from "vitest";
+import {describe, expect, it, vi} from "vitest";
 import {
   type BalanceSource,
   type BlockSummary,
@@ -12,6 +12,7 @@ import {
   type StateProvider,
 } from "../src/fork-choice.js";
 import bindings from "../src/index.js";
+import {gloasConfig} from "./gloasFixture.js";
 
 const chainConfig = ACTIVE_PRESET === PresetName.minimal ? minimalChainConfig : mainnetChainConfig;
 const VALIDATOR_COUNT = 8;
@@ -282,6 +283,49 @@ describe("ForkChoice", () => {
     ).toThrow("BigIntExpected");
   });
 
+  it("reads execution statuses without the parent state needed for proposer boost", () => {
+    const slotCommitteeMembers = vi.fn(() => {
+      throw Error("Missing parent state");
+    });
+    const config = new bindings.BeaconConfig(gloasConfig, new Uint8Array(32));
+    const {PreMerge, Syncing, Invalid} = ExecutionStatus;
+    const anchor = summary(1, root(0), 0, {executionStatus: Syncing, payloadBlockHash: root(0xa1)});
+    const forkChoice = new ForkChoice(config, 0, anchor, {
+      justifiedBalances: () => new Uint16Array(VALIDATOR_COUNT).fill(32),
+      slotCommitteeMembers,
+    });
+    const parent = root(2);
+    const hash = root(0xa2);
+    forkChoice.onTick(forkChoice.timeAtSlotMs(1));
+    forkChoice.onBlock(summary(2, ANCHOR, 1, {executionStatus: Syncing, payloadBlockHash: hash}));
+    forkChoice.onExecutionPayload(parent, Syncing);
+    const data = {index: 0n, slot: 1n, source: anchorSlashingCheckpoint, target: anchorSlashingCheckpoint};
+    forkChoice.onAttesterSlashing(
+      {...data, beaconBlockRoot: parent},
+      Uint32Array.of(0),
+      {...data, beaconBlockRoot: root(4)},
+      Uint32Array.of(0)
+    );
+    forkChoice.onTick(forkChoice.timeAtSlotMs(2));
+    forkChoice.onBlock(
+      summary(3, parent, 2, {bidParentBlockHash: hash, executionStatus: Syncing, payloadBlockHash: root(0xa3)})
+    );
+
+    const anchorStatuses = [PreMerge, Syncing, PreMerge];
+    expect(forkChoice.executionStatuses()).toEqual(
+      Uint8Array.from([...anchorStatuses, PreMerge, Syncing, PreMerge, Syncing, Syncing, Syncing])
+    );
+    expect(slotCommitteeMembers).not.toHaveBeenCalled();
+    expect(() => forkChoice.getHead()).toThrow("Missing parent state");
+    expect(slotCommitteeMembers).toHaveBeenCalledWith(parent, 1);
+
+    expect(forkChoice.onPayloadInvalid(parent, hash, undefined, "from_block")).toBe("applied");
+    expect(forkChoice.executionStatuses()).toEqual(
+      Uint8Array.from([...anchorStatuses, PreMerge, Invalid, PreMerge, Invalid, Invalid, Invalid])
+    );
+    expect(slotCommitteeMembers).toHaveBeenCalledTimes(1);
+  });
+
   it("rejects a provider re-entering the store", () => {
     let reentry: unknown;
     const forkChoice: ForkChoice = createForkChoice({
diff --git a/src/fork_choice/head.zig b/src/fork_choice/head.zig
index af5106ad2c53..66a649c499ab 100644
--- a/src/fork_choice/head.zig
+++ b/src/fork_choice/head.zig
@@ -151,6 +151,26 @@ pub fn ensureComputed(store: *Store) !void {
     try compute(store);
 }
 
+/// Writes one verdict per node id, parents before children, without computing the head.
+pub fn writeExecutionStatuses(store: *const Store, out: []ExecutionStatus) void {
+    std.debug.assert(out.len == store.blockCount() * NODES_PER_BLOCK);
+    for (0..store.blockCount()) |i| writeBlockExecutionStatuses(store, out, @intCast(i));
+}
+
+fn writeBlockExecutionStatuses(store: *const Store, exec: []ExecutionStatus, index: BlockIndex) void {
+    const parent = store.blocks.items(.parent)[index];
+    const parent_status = store.blocks.items(.parent_payload_status)[index];
+    const gloas = store.blocks.items(.fork)[index].gte(.gloas);
+
+    // A node's status is the worst of its parent node's status and, before Gloas or for `.full`
+    // nodes, the block's own payload.
+    const base = if (parent == NO_BLOCK) store.root_base_status else exec[nodeId(.{ .block = parent, .payload_status = parent_status })];
+    const with_own = base.worst(store.ownPayloadStatus(index));
+    exec[nodeId(Store.pendingNode(index))] = if (gloas) base else with_own;
+    exec[nodeId(.{ .block = index, .payload_status = .empty })] = if (gloas) base else with_own;
+    exec[nodeId(.{ .block = index, .payload_status = .full })] = with_own;
+}
+
 fn compute(store: *Store) !void {
     const allocator = store.allocator;
     const cache = &store.head_cache;
@@ -187,13 +207,7 @@ fn compute(store: *Store) !void {
         const empty = nodeId(.{ .block = index, .payload_status = .empty });
         const full = nodeId(.{ .block = index, .payload_status = .full });
 
-        // A node's status is the worst of its parent node's status and, before Gloas or for `.full`
-        // nodes, the block's own payload.
-        const base: ExecutionStatus = if (parent == NO_BLOCK) store.root_base_status else exec[nodeId(.{ .block = parent, .payload_status = parent_statuses[i] })];
-        const with_own = base.worst(store.ownPayloadStatus(index));
-        exec[pending] = if (gloas) base else with_own;
-        exec[empty] = if (gloas) base else with_own;
-        exec[full] = with_own;
+        writeBlockExecutionStatuses(store, exec, index);
 
         // A block after the finalized slot has the same checkpoint block as its parent.
         flags[pending].finalized_descendant = if (slots[i] <= finalized_slot or parent == NO_BLOCK)
```

Context metadata for this run:
- Reviewer: review-linter
- Reviewed commit: 855bb38c44f5412b5999c3dcff8f8a3df0d353a0

After finishing the review:
1) Write your full findings markdown with: bash ~/.openclaw/workspace/scripts/review/write-review-artifact.sh --pr 11477 --agent review-linter --head-repo /home/openclaw/lodestar-pr11477 <<'EOF' ... EOF
   Include the exact lines 'Reviewer: review-linter' and 'Reviewed commit: 855bb38c44f5412b5999c3dcff8f8a3df0d353a0' near the top. If there are no findings, write a short 'No findings' report anyway. Each finding: file, line in the new code, severity (must-fix/should-fix/suggestion), evidence.
2) In your final response, include the exact file path you wrote.
