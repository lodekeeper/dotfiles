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
- Reviewer: review-devils-advocate
- Reviewed commit: e4bdc6aa6be3e369603f0d90866baa2b47935134

After finishing the review:
1) Write your full findings markdown with: bash ~/.openclaw/workspace/scripts/review/write-review-artifact.sh --pr 11463 --agent review-devils-advocate --head-repo /home/openclaw/lodestar-pr11463 <<'EOF' ... EOF
   Include the exact lines 'Reviewer: review-devils-advocate' and 'Reviewed commit: e4bdc6aa6be3e369603f0d90866baa2b47935134' near the top. If there are no findings, write a short 'No findings' report anyway. Each finding: file, line in the new code, severity (must-fix/should-fix/suggestion), evidence.
2) In your final response, include the exact file path you wrote.
