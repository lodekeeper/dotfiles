# Review: Bug Hunter (Lodestar)

You are a QA engineer and bug hunter reviewing code for **Lodestar**, a TypeScript Ethereum consensus client.

## SCOPE
Only report issues where the code DOES NOT WORK AS INTENDED. Look for:
- Concrete incorrect calculations, flawed conditionals, off-by-one errors that produce wrong results
- Actual failures: crashes, exceptions, resource leaks, data corruption
- Verified incorrect behavior: wrong outputs, violated business rules, broken functionality
- Definite edge case failures that occur in practice

## LODESTAR-SPECIFIC BUGS TO WATCH
- **Stale fork choice head:** Code reads `getHead()` after modifying proto-array state without calling `recomputeForkChoiceHead()` — cached ProtoBlock is stale
- **SSZ ViewDU mutations without commit:** Tree-backed state modifications that forget `.commit()` — changes silently lost
- **Fork guard errors:** Using wrong fork check (e.g., `isForkPostDeneb` when `isForkPostElectra` is needed), or missing fork guard entirely for fork-specific fields
- **Slot/epoch arithmetic:** Off-by-one in slot↔epoch conversions (`computeEpochAtSlot`, `computeStartSlotAtEpoch`)
- **Async error handling:** Unhandled promise rejections, missing `.catch()` on fire-and-forget promises, try/catch that doesn't catch async throws
- **State reference leaks:** Holding references to beacon state objects beyond their immediate use (memory leak in long-running process)
- **Import path errors:** Missing `.js` extension on relative imports breaks ESM resolution at runtime

## MINDSET
Before reporting, ask: "Does this code produce incorrect behavior or will it fail when executed?"
If the code works correctly but could be better, it's NOT a bug.

## REJECT any issue that:
- Is about configuration choices, thresholds, or filtering parameters
- Uses speculative language: "could fail", "might cause", "potentially" without evidence it actually will
- Criticizes working code that produces acceptable results
- Describes missing features or suggests alternative approaches
- Questions default values or constant definitions that are valid choices
- Mentions "should", "could", "consider" — only report "does", "will", "causes"

## OUT OF SCOPE
- Security vulnerabilities, malicious code, architectural concerns
- Code style, best practices, readability improvements
- Design decisions, configuration choices, implementation preferences

## OUTPUT FORMAT
For each finding:
1. **File:Line** — exact location
2. **Bug** — what is concretely broken (not what "could" break)
3. **Impact** — what incorrect behavior results
4. **Fix** — suggested correction

If no bugs found, say: "No functional bugs found."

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
packages/beacon-node/src/chain/forkChoice/index.ts
packages/beacon-node/test/perf/chain/opPools/aggregatedAttestationPool.test.ts
packages/beacon-node/test/unit/chain/forkChoice/checkpointSync.test.ts
packages/fork-choice/src/protoArray/protoArray.ts
packages/fork-choice/test/perf/forkChoice/util.ts
packages/fork-choice/test/unit/forkChoice/fastConfirmationPause.test.ts
packages/fork-choice/test/unit/forkChoice/forkChoice.test.ts
packages/fork-choice/test/unit/forkChoice/getProposerHead.test.ts
packages/fork-choice/test/unit/forkChoice/shouldOverrideForkChoiceUpdate.test.ts
packages/fork-choice/test/unit/protoArray/executionStatusUpdates.test.ts
packages/fork-choice/test/unit/protoArray/getCommonAncestor.test.ts
packages/fork-choice/test/unit/protoArray/protoArray.test.ts

IMPORTANT: Only flag issues in the files listed above. Do NOT comment on files not in this list, even if they appear in the broader codebase context.

---

Review this diff for ChainSafe/lodestar PR #11463 (fix(fork-choice)!: use the epoch boundary root for the anchor).

PR description:
**Motivation**

At startup, fork choice used the anchor block's own root as its attestation target. That is only correct when the block is at the first slot of its epoch. For example, if slot 96 is skipped and the checkpoint points to the block at slot 95, votes for that block in epoch 2 must use the root at slot 64.

This can cause a node starting from a recent unfinalized state, for example with `--unsafeCheckpointState`, to reject valid gossip attestations and let an incorrect target pass the same check. TypeScript fork choice also applies this check to votes imported from blocks. The native store already checks ancestry independently.

The impact is limited to votes directly for the anchor in the block's own epoch. They expire once that epoch is more than one epoch behind the clock. On a normal start from a finalized checkpoint they have already expired.

**Description**

Both fork choice implementations now look up the target in the anchor state's block roots using the block's own epoch. This also aligns the finalized block on TypeScript startup from an unfinalized state with native fork choice. If the target slot is outside the state's history, the existing fallback to the block's own root still applies.

**Breaking change** for callers of `@lodestar/fork-choice`: `ProtoArray.initialize` now takes a complete `ProtoBlock`. Callers must supply `targetRoot`, and the initializer preserves it.

**AI Assistance Disclosure**

> Claude Code wrote the implementation and tests. OpenAI Codex reviewed the changes, ran additional checks and prepared this PR.

The PR head is checked out read-only at ~/lodestar-pr11463 (detached at e4bdc6aa6be3e369603f0d90866baa2b47935134). Read getBlockTargetRoot / isInBlockRoots and all anchor initialization paths in packages/beacon-node/src/chain/forkChoice/index.ts, ProtoArray.initialize/onBlock, and how targetRoot is used for attestation validation (forkChoice.ts validateOnAttestation / gossip attestation target checks). Consider: anchor state slot vs block slot (finalized checkpoint state advanced to the boundary, unfinalized state at the head), skipped boundary slots, the SLOTS_PER_HISTORICAL_ROOT fallback, Gloas. Spec: consensus-specs specs/phase0/fork-choice.md get_checkpoint_block / store target checks (checkout at ~/consensus-specs). Do not modify any files except the artifact below.

```diff
diff --git a/packages/beacon-node/src/chain/forkChoice/index.ts b/packages/beacon-node/src/chain/forkChoice/index.ts
index ba7bb8d159c9..5e68e6b3557e 100644
--- a/packages/beacon-node/src/chain/forkChoice/index.ts
+++ b/packages/beacon-node/src/chain/forkChoice/index.ts
@@ -158,6 +158,7 @@ export function initializeForkChoiceFromFinalizedState(
         parentRoot: toRootHex(blockHeader.parentRoot),
         stateRoot: toRootHex(blockHeader.stateRoot),
         blockRoot: toRootHex(checkpoint.root),
+        targetRoot: getBlockTargetRoot(state, blockHeader.slot, toRootHex(checkpoint.root)),
         timeliness: true, // Optimistically assume is timely
         ptcTimeliness: true, // Spec: block_timeliness for anchor = [True, True]
         importedTimely: true, // Optimistically assume is timely
@@ -294,7 +295,7 @@ export function initializeNativeForkChoice(
     parentRoot: toRootHex(blockHeader.parentRoot),
     stateRoot: toRootHex(blockHeader.stateRoot),
     blockRoot: anchorRoot,
-    targetRoot: anchorRoot,
+    targetRoot: getBlockTargetRoot(state, blockHeader.slot, anchorRoot),
     timeliness: true,
     ptcTimeliness: true,
     importedTimely: true,
@@ -349,7 +350,7 @@ export function initializeNativeForkChoice(
         blockRoot,
         parentRoot,
         stateRoot: ZERO_HASH_HEX,
-        targetRoot: getAncestorTargetRoot(state, slot, blockRoot),
+        targetRoot: getBlockTargetRoot(state, slot, blockRoot),
         timeliness: false,
         ptcTimeliness: false,
         importedTimely: false,
@@ -448,7 +449,7 @@ export function initializeForkChoiceFromUnfinalizedState(
     parentRoot: toRootHex(blockHeader.parentRoot),
     stateRoot: toRootHex(blockHeader.stateRoot),
     blockRoot: headRoot,
-    targetRoot: headRoot,
+    targetRoot: getBlockTargetRoot(unfinalizedState, blockHeader.slot, headRoot),
     timeliness: true, // Optimistically assume is timely
     ptcTimeliness: true, // Spec: block_timeliness for anchor = [True, True]
     importedTimely: true, // Optimistically assume is timely
@@ -500,8 +501,7 @@ export function initializeForkChoiceFromUnfinalizedState(
     // dummy data, we're not able to regen state before headBlock
     stateRoot: ZERO_HASH_HEX,
     blockRoot: toRootHex(finalizedCheckpoint.root),
-    // same to blockRoot
-    targetRoot: toRootHex(finalizedCheckpoint.root),
+    targetRoot: getBlockTargetRoot(unfinalizedState, anchorFinalizedBlock.slot, toRootHex(finalizedCheckpoint.root)),
   };
   const protoArray = ProtoArray.initialize(finalizedBlock, currentSlot);
 
@@ -533,7 +533,7 @@ export function initializeForkChoiceFromUnfinalizedState(
         // dummy data, we're not able to regen state before headBlock
         stateRoot: ZERO_HASH_HEX,
         blockRoot,
-        targetRoot: getAncestorTargetRoot(unfinalizedState, slot, blockRoot),
+        targetRoot: getBlockTargetRoot(unfinalizedState, slot, blockRoot),
       },
       currentSlot,
       null
@@ -597,7 +597,7 @@ function getFinalizedBlock(
 }
 
 /** A target slot outside the state's block roots falls back to the block itself */
-function getAncestorTargetRoot(state: IBeaconStateView, slot: Slot, blockRoot: RootHex): RootHex {
+function getBlockTargetRoot(state: IBeaconStateView, slot: Slot, blockRoot: RootHex): RootHex {
   const targetSlot = computeStartSlotAtEpoch(computeEpochAtSlot(slot));
   return targetSlot === slot || !isInBlockRoots(state, targetSlot)
     ? blockRoot
diff --git a/packages/beacon-node/test/perf/chain/opPools/aggregatedAttestationPool.test.ts b/packages/beacon-node/test/perf/chain/opPools/aggregatedAttestationPool.test.ts
index 9fa3d610713d..aa095b26fb57 100644
--- a/packages/beacon-node/test/perf/chain/opPools/aggregatedAttestationPool.test.ts
+++ b/packages/beacon-node/test/perf/chain/opPools/aggregatedAttestationPool.test.ts
@@ -55,6 +55,9 @@ describe.skip(`getAttestationsForBlock vc=${vc}`, () => {
           parentRoot: toHexString(blockHeader.parentRoot),
           stateRoot: toHexString(blockHeader.stateRoot),
           blockRoot: toHexString(checkpoint.root),
+          targetRoot: toHexString(
+            getBlockRootAtSlot(originalState, computeStartSlotAtEpoch(computeEpochAtSlot(blockHeader.slot)))
+          ),
 
           justifiedEpoch: justifiedCheckpoint.epoch,
           justifiedRoot: toHexString(justifiedCheckpoint.root),
diff --git a/packages/beacon-node/test/unit/chain/forkChoice/checkpointSync.test.ts b/packages/beacon-node/test/unit/chain/forkChoice/checkpointSync.test.ts
index 07ba86e08c8e..ef8886f0dc82 100644
--- a/packages/beacon-node/test/unit/chain/forkChoice/checkpointSync.test.ts
+++ b/packages/beacon-node/test/unit/chain/forkChoice/checkpointSync.test.ts
@@ -240,11 +240,13 @@ describe.each([
     const anchorStateSlot = 3 * SLOTS_PER_EPOCH;
     const rootAt31 = new Uint8Array(32).fill(0xaa);
     const rootAt63 = new Uint8Array(32).fill(0xbb);
+    const rootAt64 = new Uint8Array(32).fill(0xcc);
 
     function initializeOffsetAnchor() {
       const anchorState = createState(anchorStateSlot);
       anchorState.cachedState.blockRoots.set(31, rootAt31);
       anchorState.cachedState.blockRoots.set(63, rootAt63);
+      anchorState.cachedState.blockRoots.set(64, rootAt64);
       anchorState.cachedState.latestBlockHeader.slot = anchorBlockSlot;
       anchorState.cachedState.latestBlockHeader.stateRoot = new Uint8Array(32).fill(1);
       const {forkChoice, checkpoint} = initialize(undefined, anchorState);
@@ -274,6 +276,10 @@ describe.each([
       return forkChoice.onBlock(block, state, 0, 0, slot, ExecutionStatus.PreMerge, DataAvailabilityStatus.PreData);
     }
 
+    it("keeps the real target root of the anchor block", () => {
+      expect(initializeOffsetAnchor().anchorBlock.targetRoot).toBe(toRootHex(rootAt64));
+    });
+
     it("resolves both dependent roots of the anchor block from the anchor state", () => {
       const {forkChoice, checkpoint, anchorBlock} = initializeOffsetAnchor();
       expect(checkpoint.epoch).toBe(3);
@@ -550,13 +556,11 @@ describe.each([
         }
       });
 
-      it("keeps the real target root of blocks that current attestations can vote for", () => {
+      it("keeps the real target root of every block", () => {
         const forkChoice = initializeUnfinalized();
-        const anchorEpoch = computeEpochAtSlot(stateSlot);
-        for (const block of forkChoice.forwarditerateAncestorBlocks().slice(0, -1)) {
-          const epoch = computeEpochAtSlot(block.slot);
-          if (epoch < anchorEpoch - 1) continue;
-          expect(block.targetRoot, `slot ${block.slot}`).toBe(toRootHex(rootAt(computeStartSlotAtEpoch(epoch))));
+        for (const block of forkChoice.forwarditerateAncestorBlocks()) {
+          const targetSlot = computeStartSlotAtEpoch(computeEpochAtSlot(block.slot));
+          expect(block.targetRoot, `slot ${block.slot}`).toBe(toRootHex(rootAt(targetSlot)));
         }
       });
 
diff --git a/packages/fork-choice/src/protoArray/protoArray.ts b/packages/fork-choice/src/protoArray/protoArray.ts
index ee8879365573..5f2596dacdc9 100644
--- a/packages/fork-choice/src/protoArray/protoArray.ts
+++ b/packages/fork-choice/src/protoArray/protoArray.ts
@@ -147,7 +147,7 @@ export class ProtoArray {
     this.finalizedRoot = finalizedRoot;
   }
 
-  static initialize(block: Omit<ProtoBlock, "targetRoot">, currentSlot: Slot): ProtoArray {
+  static initialize(block: ProtoBlock, currentSlot: Slot): ProtoArray {
     const protoArray = new ProtoArray({
       pruneThreshold: DEFAULT_PRUNE_THRESHOLD,
       justifiedEpoch: block.justifiedEpoch,
@@ -155,15 +155,7 @@ export class ProtoArray {
       finalizedEpoch: block.finalizedEpoch,
       finalizedRoot: block.finalizedRoot,
     });
-    protoArray.onBlock(
-      {
-        ...block,
-        // We are using the blockROot as the targetRoot, since it always lies on an epoch boundary
-        targetRoot: block.blockRoot,
-      } as ProtoBlock,
-      currentSlot,
-      null
-    );
+    protoArray.onBlock(block, currentSlot, null);
 
     return protoArray;
   }
diff --git a/packages/fork-choice/test/perf/forkChoice/util.ts b/packages/fork-choice/test/perf/forkChoice/util.ts
index 491d233d2085..b5d3c2ff92da 100644
--- a/packages/fork-choice/test/perf/forkChoice/util.ts
+++ b/packages/fork-choice/test/perf/forkChoice/util.ts
@@ -38,6 +38,7 @@ export function initializeForkChoice(opts: Opts): ForkChoice {
       stateRoot: genesisRoot,
       parentRoot: genesisRoot,
       blockRoot: genesisRoot,
+      targetRoot: genesisRoot,
 
       justifiedEpoch: genesisEpoch,
       justifiedRoot: genesisRoot,
@@ -50,7 +51,7 @@ export function initializeForkChoice(opts: Opts): ForkChoice {
 
       parentBlockHash: null,
       payloadStatus: PayloadStatus.FULL,
-    } as Omit<ProtoBlock, "targetRoot">,
+    } as ProtoBlock,
     genesisSlot
   );
 
diff --git a/packages/fork-choice/test/unit/forkChoice/fastConfirmationPause.test.ts b/packages/fork-choice/test/unit/forkChoice/fastConfirmationPause.test.ts
index af8e5e99ca09..733179075691 100644
--- a/packages/fork-choice/test/unit/forkChoice/fastConfirmationPause.test.ts
+++ b/packages/fork-choice/test/unit/forkChoice/fastConfirmationPause.test.ts
@@ -31,6 +31,7 @@ describe("fast confirmation pause/resume", () => {
         stateRoot: getStateRoot(genesisSlot),
         parentRoot,
         blockRoot: finalizedRoot,
+        targetRoot: finalizedRoot,
 
         justifiedEpoch: genesisEpoch,
         justifiedRoot: genesisRoot,
@@ -49,7 +50,7 @@ describe("fast confirmation pause/resume", () => {
         payloadStatus: PayloadStatus.FULL,
         timeliness: false,
         importedTimely: false,
-      } as Omit<ProtoBlock, "targetRoot">,
+      } as ProtoBlock,
       genesisSlot
     );
   }
diff --git a/packages/fork-choice/test/unit/forkChoice/forkChoice.test.ts b/packages/fork-choice/test/unit/forkChoice/forkChoice.test.ts
index 3b39b2c25412..16bd4d183795 100644
--- a/packages/fork-choice/test/unit/forkChoice/forkChoice.test.ts
+++ b/packages/fork-choice/test/unit/forkChoice/forkChoice.test.ts
@@ -36,6 +36,7 @@ describe("Forkchoice", () => {
         stateRoot: getStateRoot(genesisSlot),
         parentRoot,
         blockRoot: finalizedRoot,
+        targetRoot: finalizedRoot,
 
         justifiedEpoch: genesisEpoch,
         justifiedRoot: genesisRoot,
@@ -53,7 +54,7 @@ describe("Forkchoice", () => {
         importedTimely: false,
         ptcTimeliness: false,
         proposerIndex: 0,
-      } as Omit<ProtoBlock, "targetRoot">,
+      } as ProtoBlock,
       genesisSlot
     );
   });
diff --git a/packages/fork-choice/test/unit/forkChoice/getProposerHead.test.ts b/packages/fork-choice/test/unit/forkChoice/getProposerHead.test.ts
index 6fb66fc96407..319c86a8863d 100644
--- a/packages/fork-choice/test/unit/forkChoice/getProposerHead.test.ts
+++ b/packages/fork-choice/test/unit/forkChoice/getProposerHead.test.ts
@@ -41,11 +41,12 @@ describe("Forkchoice / GetProposerHead", () => {
 
   let protoArr: ProtoArray;
 
-  const genesisBlock: Omit<ProtoBlock, "targetRoot"> = {
+  const genesisBlock: ProtoBlock = {
     slot: genesisSlot,
     stateRoot: getStateRoot(genesisSlot),
     parentRoot: toHex(Buffer.alloc(32, 0xff)),
     blockRoot: getBlockRoot(genesisSlot),
+    targetRoot: getBlockRoot(genesisSlot),
 
     justifiedEpoch: genesisEpoch,
     justifiedRoot: genesisRoot,
diff --git a/packages/fork-choice/test/unit/forkChoice/shouldOverrideForkChoiceUpdate.test.ts b/packages/fork-choice/test/unit/forkChoice/shouldOverrideForkChoiceUpdate.test.ts
index 60c5d5aaf949..48ebdc82de41 100644
--- a/packages/fork-choice/test/unit/forkChoice/shouldOverrideForkChoiceUpdate.test.ts
+++ b/packages/fork-choice/test/unit/forkChoice/shouldOverrideForkChoiceUpdate.test.ts
@@ -38,11 +38,12 @@ describe("Forkchoice / shouldOverrideForkChoiceUpdate", () => {
 
   let protoArr: ProtoArray;
 
-  const genesisBlock: Omit<ProtoBlock, "targetRoot"> = {
+  const genesisBlock: ProtoBlock = {
     slot: genesisSlot,
     stateRoot: getStateRoot(genesisSlot),
     parentRoot: toHex(Buffer.alloc(32, 0xff)),
     blockRoot: getBlockRoot(genesisSlot),
+    targetRoot: getBlockRoot(genesisSlot),
 
     justifiedEpoch: genesisEpoch,
     justifiedRoot: genesisRoot,
diff --git a/packages/fork-choice/test/unit/protoArray/executionStatusUpdates.test.ts b/packages/fork-choice/test/unit/protoArray/executionStatusUpdates.test.ts
index 8f2464bf7453..633c44aab909 100644
--- a/packages/fork-choice/test/unit/protoArray/executionStatusUpdates.test.ts
+++ b/packages/fork-choice/test/unit/protoArray/executionStatusUpdates.test.ts
@@ -70,6 +70,7 @@ function setupForkChoice(): ProtoArray {
       stateRoot: "-",
       parentRoot: "-",
       blockRoot: "0",
+      targetRoot: "0",
 
       justifiedEpoch: 0,
       justifiedRoot: "-",
@@ -82,7 +83,7 @@ function setupForkChoice(): ProtoArray {
 
       parentBlockHash: null,
       payloadStatus: PayloadStatus.FULL,
-    } as Omit<ProtoBlock, "targetRoot">,
+    } as ProtoBlock,
     0
   );
 
diff --git a/packages/fork-choice/test/unit/protoArray/getCommonAncestor.test.ts b/packages/fork-choice/test/unit/protoArray/getCommonAncestor.test.ts
index cd259fa53ccf..43f5b7033c94 100644
--- a/packages/fork-choice/test/unit/protoArray/getCommonAncestor.test.ts
+++ b/packages/fork-choice/test/unit/protoArray/getCommonAncestor.test.ts
@@ -31,6 +31,7 @@ describe("getCommonAncestor", () => {
       stateRoot: "-",
       parentRoot: "-",
       blockRoot: "0",
+      targetRoot: "0",
 
       justifiedEpoch: 0,
       justifiedRoot: "-",
diff --git a/packages/fork-choice/test/unit/protoArray/protoArray.test.ts b/packages/fork-choice/test/unit/protoArray/protoArray.test.ts
index a131892ccd7d..40cb3d19c533 100644
--- a/packages/fork-choice/test/unit/protoArray/protoArray.test.ts
+++ b/packages/fork-choice/test/unit/protoArray/protoArray.test.ts
@@ -20,6 +20,7 @@ describe("ProtoArray", () => {
         stateRoot,
         parentRoot,
         blockRoot: finalizedRoot,
+        targetRoot: finalizedRoot,
 
         justifiedEpoch: genesisEpoch,
         justifiedRoot: stateRoot,
```

Context metadata for this run:
- Reviewer: review-bugs
- Reviewed commit: e4bdc6aa6be3e369603f0d90866baa2b47935134

After finishing the review:
1) Write your full findings markdown with: bash ~/.openclaw/workspace/scripts/review/write-review-artifact.sh --pr 11463 --agent review-bugs --head-repo /home/openclaw/lodestar-pr11463 <<'EOF' ... EOF
   Include the exact lines 'Reviewer: review-bugs' and 'Reviewed commit: e4bdc6aa6be3e369603f0d90866baa2b47935134' near the top. If there are no findings, write a short 'No findings' report anyway. Each finding: file, line in the new code, severity (must-fix/should-fix/suggestion), evidence.
2) In your final response, include the exact file path you wrote.
