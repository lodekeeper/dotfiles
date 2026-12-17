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


## Reviewer calibration (patterns from real Lodestar reviews)
# Lodestar Review Patterns

Patterns mined from ~2000 review comments across ~1000 PRs. Use this to understand what Lodestar maintainers actually flag.

## Top Reviewers & Their Focus Areas

### nflaig (Lead maintainer — 576 comments)
**Primary concerns:**
- **Spec alignment:** "please check the spec reference", "check against CL spec and implement as per spec". Expects spec section citations for consensus-critical code.
- **Forward-compatible naming:** "naming that makes sense 2-3 forks from now". Avoid current fork codenames in identifiers (e.g., "epbs" in variable names). Use abstract names.
- **Type safety:** Specific generic type suggestions (`BeaconBlockBody<ForkPostGloas>`), removing type casts, narrowing types properly.
- **Inline suggestions:** Heavy use of GitHub suggestion blocks for quick fixes.
- **Cross-referencing:** Links to related PRs, issues, spec sections, and existing code patterns.
- **Pragmatism:** "keep it simple for now", "I rather keep the todos" — accepts incomplete implementations with TODOs for devnet milestones.
- **Comment-code consistency:** "this does the opposite of what the comment says" — catches stale comments.
- **CI/workflow:** Limits concurrency on workflows, correct trigger patterns (`push: unstable/stable only`, `pull_request`, `workflow_dispatch`).
- **Backward compat:** "we had users run with X, we need to keep that in mind" — remembers edge case configurations.
- **Dashboard awareness:** "these metrics are still used in dashboards, we should update those too."

### twoeths (Fork choice/state expert — 157 comments)
**Primary concerns:**
- **ProtoBlock variant correctness:** EMPTY/FULL/PENDING status tracking. "we want the correct parent variant", "ambiguous function when we have different branches with same root."
- **State cache management:** "need payloadPresent as part of key?", state access patterns.
- **Function signatures:** Specific parameter requirements for post-Gloas functions.
- **Getter vs function:** "use getters for mandatory properties, functions for one-time use."

### wemeetagain (Architecture — 80 comments)
**Primary concerns:**
- **Metrics:** "add a metric here", "tracking all interactions with EL via metrics."
- **Code simplification:** "can be simplified to just use sszTypesFor?"
- **Pattern suggestions:** Fork-aware if/else ordering, suggestion blocks.
- **Future TODOs:** "add a todo here for supporting non-self-builder."

### ensi321 (Correctness — 74 comments)
**Primary concerns:**
- **Edge cases:** "a single validator can only be chosen to attest for exactly one slot per epoch" — concrete validator lifecycle knowledge.
- **Spec divergence:** "definition here are not matching the ones in the spec."
- **Test correctness:** "I think this test is wrong" — verifies test logic matches production code.
- **Scope enforcement:** "Out of scope of this PR" — keeps PRs focused.

## Most Reviewed Packages (by comment count)
1. beacon-node (883) — core logic, networking, sync, API
2. state-transition (183) — spec implementation, consensus functions
3. fork-choice (110) — proto-array, fork choice rules
4. cli (72) — command-line interface
5. types (53) — SSZ type definitions
6. api (34) — REST API routes and codecs
7. validator (33) — validator client
8. reqresp (32) — libp2p request/response

## Common Review Themes (by frequency)

### 1. Spec References (very frequent)
Reviewers expect spec citations for consensus-critical logic. Not just "per spec" but exact links to spec sections.

### 2. Naming Conventions (frequent)
- Don't name things after the current fork (`epbs`, `gloas`) — use abstract names
- File names: no `Utils` suffix when file is in utils folder
- Variables/types: descriptive, forward-compatible

### 3. Type Safety (frequent)
- Avoid `any`, remove unnecessary type casts
- Use specific fork generics (`ForkPostGloas`, `ForkPostElectra`)
- Function signatures should be explicit

### 4. Comment Accuracy (moderate)
- Stale comments that contradict code get flagged
- Comments must match current behavior, not planned behavior

### 5. Metrics Coverage (moderate)
- New functionality should include relevant Prometheus metrics
- EL interactions should be tracked
- Check if existing dashboard definitions need updating

### 6. Test Quality (moderate)
- Tests should verify the right thing (test code reviewed carefully)
- Add assertion messages in loops
- Consider edge cases in test scenarios

### 7. CI/Workflow Hygiene (occasional)
- Limit concurrency to 1 for resource-heavy workflows
- Correct trigger patterns (not `push` to all branches)
- Allow manual dispatch

### 8. Backward Compatibility (occasional)
- Consider existing user configurations
- Don't break flags, config options, or metrics that users rely on
- Dashboard compatibility

## My Own Learnings (Lodekeeper)

### Code Writing
- **Fork choice `getHead()` caching:** After calling `validateLatestHash` or any proto-array mutation, must call `recomputeForkChoiceHead()` to refresh the cached head. Missed this in EIP-8025 work.
- **`JobItemQueue.push()` semantics:** `push()` resolves when the job *finishes* (not when enqueued) — `await push()` means "wait for the job (e.g. a DB write) to complete", much stronger throttling than intended. For capacity backpressure use `await waitForSpace()`.
- **Fire-and-forget needs `.catch()`:** `void someAsyncFunction()` without `.catch()` creates unhandled rejection. Use `void someAsyncFunction().catch(logError)`.
- **Always run `pnpm lint` before pushing.** Biome formatting issues waste CI round-trips.

### Reviewing
- **Address ALL review comments** — including bot reviewers (Gemini, Codex). Nico expects every comment addressed within one heartbeat cycle.
- **Reply in-thread** — use `gh api -X POST repos/{owner}/{repo}/pulls/{pr_number}/comments -f body="..." -F in_reply_to={comment_id}`, not `gh pr comment`.
- **Read ALL comments before dismissing notifications** — new comments on already-read threads don't create new unread notifications.
- **Don't force push after review starts** — use incremental commits so reviewers can track changes.
- **Use merge, not rebase** for upstream changes — `git fetch origin unstable && git merge origin/unstable` (local `unstable` lags origin), not rebase + force-push.


---

## Issue this PR closes (#11110)

# Dependent roots are wrong for the first epochs after starting from an unfinalized state

Found while reviewing https://github.com/ChainSafe/lodestar/pull/11057. Low priority: it needs `--unsafeCheckpointState` or `--lastPersistedCheckpointState`, and it heals itself about 2 epochs after startup.

When starting from an unfinalized state, `initializeForkChoiceFromUnfinalizedState` adds sparse placeholder nodes (head parent, justified, finalized). The justified node links straight to the finalized root, so `getDependentRoot` skips the real blocks between them and returns a wrong root instead of throwing. With anchor epoch A, justified A-1 and finalized A-2, a differential harness on unstable (30 seeds) showed:

- classic fork choice: `previous` is wrong for every block in epoch A while the clock is in A or A+1, which affects head events and attestation lookups
- classic and native: shuffling epoch A-1 is wrong at clock epoch A

Gossip attestations hitting a wrong root are IGNOREd (shuffling decision root mismatch on regen), and head/head_v2 events carry a wrong `previous_duty_dependent_root`. With https://github.com/ChainSafe/lodestar/pull/11057, the finalized block dependent roots computed at the first new finalized checkpoint can also be wrong (see the TODO there).

Fix: initialize fork choice with dense nodes from the state's `block_roots` instead of placeholders, so dependent roots resolve like after a finalized start.



Note: native fork choice (`--chain.nativeForkChoice`, Zig in src/fork_choice/) is off by default; classic TS fork choice is the default. Both are changed here; review both, and check that classic and native build the same set of nodes. Also check behavior when the anchor state block_roots window does not cover the needed range, skipped slots, and that the finalized-start path is unchanged.

---

## PR under review
ChainSafe/lodestar PR #11196: fix: resolve dependent roots after starting from an unfinalized state (author: twoeths, a Lodestar maintainer)
Head commit: bf838ff095909ee07184d7d7014e3b357029e9c1
A checkout of the exact head is at `/home/openclaw/lodestar-review-11196` (detached HEAD). Read surrounding code there whenever the diff alone is not enough; compare against unstable with `git -C /home/openclaw/lodestar-review-11196 diff origin/unstable...HEAD`. Do not modify files in it and do not run pnpm/npm there.
Some earlier review comments on the PR are prefixed with a robot emoji: those are AI-written replies by the author's assistant. Judge every claim on its merits.

### PR description
**Motivation**

When the node starts from an unfinalized state (`--unsafeCheckpointState` or `--lastPersistedCheckpointState`), fork choice holds only a few stand-in blocks between the finalized block and the anchor. `getDependentRoot` then returns a wrong or zero root instead of the real one. This breaks `previous_duty_dependent_root` on head events and causes gossip attestations to be ignored for a shuffling decision root mismatch, until the chain moves on about 2 epochs. The cached dependent roots of the first checkpoint finalized after startup can also be wrong.

Closes #11110

**Description**

  - classic and native fork choice now hold every block from the previous dependent root of the earliest checkpoint the chain can finalize next up to the anchor's parent, read from the anchor state's block roots

**Kurtosis**

Minimal preset, Fulu, 3s slots, ethereum-package `58ea169e`. Two synced Lodestar nodes (classic and native fork choice) plus four nodes booted at the same slot (epoch 5: justified 4, finalized 3), from the finalized state or from the mid-epoch head state (`--unsafeCheckpointState`). A temporary log line (not in this PR) printed the finalized block dependent roots, compared against the synced nodes.

| Booted node | `unstable` (`00c62763fb`) | This PR |
| --- | --- | --- |
| classic, finalized state | correct | correct |
| native, finalized state | correct | correct |
| classic, unfinalized state | first finalized checkpoint after boot: zero `previous` and wrong `current` dependent root; stalls once the anchor's epoch is justified (`PROTO_ARRAY_ERROR_JUSTIFIED_NODE_UNKNOWN`), loses all peers, stops finalizing | correct, follows the chain |
| native, unfinalized state | first finalized checkpoint after boot: zero `previous` dependent root | correct |

**AI Assistance Disclosure**

Used Claude Code.


## Files Changed in This PR
bindings/src/fork-choice.d.ts
bindings/test/forkChoice.test.ts
packages/beacon-node/src/chain/forkChoice/index.ts
packages/beacon-node/test/unit/chain/forkChoice/checkpointSync.test.ts
packages/beacon-node/test/unit/chain/forkChoice/nativeUnfinalizedAnchor.test.ts
packages/fork-choice/src/forkChoice/forkChoice.ts
packages/fork-choice/src/forkChoice/nativeForkChoice.ts
src/fork_choice/store.zig
src/fork_choice/store_test.zig

IMPORTANT: Only flag issues in the files listed above. Do NOT comment on files not in this list, even if they appear in the broader codebase context.

For every finding give: severity (must-fix / should-fix / nit), file path, the exact line in the NEW file (or a unique code snippet on that line), why it is wrong with concrete evidence (code path, spec text), and a concrete fix. Say explicitly when a category has no findings. Do not pad with praise.

---

Review this diff:

```diff
diff --git a/bindings/src/fork-choice.d.ts b/bindings/src/fork-choice.d.ts
index 618981b2112d..eeda7354ea8e 100644
--- a/bindings/src/fork-choice.d.ts
+++ b/bindings/src/fork-choice.d.ts
@@ -146,8 +146,8 @@ export declare class ForkChoice {
    *   (spec `get_forkchoice_store`), at the first epoch starting at or after `anchor.stateSlot`.
    * - With them, the anchor is not finalized and the store starts from the anchor's checkpoints.
    *   Its unrealized checkpoints must then equal its realized ones.
-   * - Ancestors run oldest first from the finalized block to the anchor: at most seven, with
-   *   distinct non-zero roots and ascending slots.
+   * - Ancestors run oldest first from the finalized block to the anchor: at most
+   *   `6 * SLOTS_PER_EPOCH + 2`, with distinct non-zero roots and ascending slots.
    * - They must include the justified and finalized checkpoint blocks, unless the anchor is that block.
    * - They should also include the checkpoint blocks of the anchor's epoch and the previous epoch;
    *   otherwise the head cannot be computed once the chain justifies a block the store lacks.
diff --git a/bindings/test/forkChoice.test.ts b/bindings/test/forkChoice.test.ts
index cab6c729955f..f2868f3955c0 100644
--- a/bindings/test/forkChoice.test.ts
+++ b/bindings/test/forkChoice.test.ts
@@ -126,9 +126,8 @@ describe("ForkChoice", () => {
     expect(() => new ForkChoice(config, 0, anchor, provider, ancestors.slice(1))).toThrow(
       "AnchorCheckpointNotAncestor"
     );
-    expect(() => new ForkChoice(config, 0, anchor, provider, [...ancestors, ...ancestors, ...ancestors])).toThrow(
-      "TooManyAnchorAncestors"
-    );
+    const tooMany = Array.from({length: 6 * SLOTS_PER_EPOCH + 3}, () => ancestors[0]);
+    expect(() => new ForkChoice(config, 0, anchor, provider, tooMany)).toThrow("TooManyAnchorAncestors");
     const unrealizedAhead = {...anchor, unrealizedJustifiedCheckpoint: {epoch: 3, root: root(0x0b)}};
     expect(() => new ForkChoice(config, 0, unrealizedAhead, provider, ancestors)).toThrow(
       "AnchorUnrealizedCheckpointMismatch"
diff --git a/packages/beacon-node/src/chain/forkChoice/index.ts b/packages/beacon-node/src/chain/forkChoice/index.ts
index ee443db7d7c1..6a0705f0c4e2 100644
--- a/packages/beacon-node/src/chain/forkChoice/index.ts
+++ b/packages/beacon-node/src/chain/forkChoice/index.ts
@@ -232,19 +232,14 @@ export function initializeNativeForkChoice(
   // The state caches the bid of its latest block, except at genesis: the genesis block carries no bid
   const anchorBid = blockHeader.slot === GENESIS_SLOT ? null : bid;
 
-  // The store aliases no root to genesis, so a checkpoint the chain never moved off genesis is
-  // given the genesis block root. Only possible while that root is still in the state's history.
-  const withGenesisRoot = (cp: phase0.Checkpoint): phase0.Checkpoint => {
-    if (!ssz.Root.equals(cp.root, ZERO_HASH)) return cp;
-    if (state.slot > GENESIS_SLOT + SLOTS_PER_HISTORICAL_ROOT) {
-      throw Error(
-        `The native fork choice cannot start from an unfinalized state at slot ${state.slot} of a chain that never justified a checkpoint: the genesis block root has left the state's block roots. Start without --chain.nativeForkChoice`
-      );
-    }
-    return {epoch: cp.epoch, root: state.getBlockRootAtSlot(GENESIS_SLOT)};
-  };
-  const justifiedCheckpoint = isFinalizedState ? checkpoint : withGenesisRoot(state.currentJustifiedCheckpoint);
-  const finalizedCheckpoint = isFinalizedState ? checkpoint : withGenesisRoot(state.finalizedCheckpoint);
+  const justifiedCheckpoint = isFinalizedState ? checkpoint : withGenesisRoot(state, state.currentJustifiedCheckpoint);
+  const finalizedCheckpoint = isFinalizedState ? checkpoint : withGenesisRoot(state, state.finalizedCheckpoint);
+  // The store aliases no root to genesis. The finalized root is zero whenever the justified one is.
+  if (ssz.Root.equals(finalizedCheckpoint.root, ZERO_HASH)) {
+    throw Error(
+      `The native fork choice cannot start from an unfinalized state at slot ${state.slot} of a chain that never justified a checkpoint: the genesis block root has left the state's block roots. Start without --chain.nativeForkChoice`
+    );
+  }
   const justifiedRoot = toRootHex(justifiedCheckpoint.root);
   const finalizedRoot = toRootHex(finalizedCheckpoint.root);
 
@@ -261,13 +256,15 @@ export function initializeNativeForkChoice(
     });
   }
 
+  // A finalized anchor's checkpoint is at or after the state slot, outside its block roots
+  const anchorFinalizedBlock = isFinalizedState ? null : getFinalizedBlock(state, finalizedCheckpoint);
   const store = new ForkChoiceStore(
     currentSlot,
     justifiedCheckpoint,
     finalizedCheckpoint,
-    // An unfinalized anchor's finalized block is a placeholder with a zero parent root, so its dependent roots are
-    // unknown
-    isFinalizedState ? getAnchorDependentRoots(state, blockHeader.slot, anchorRoot) : null,
+    anchorFinalizedBlock === null
+      ? getAnchorDependentRoots(state, blockHeader.slot, anchorRoot)
+      : anchorFinalizedBlock.dependentRoots,
     // For an unfinalized anchor this is not the justified state, but no other state is at hand
     state.getEffectiveBalanceIncrementsZeroInactive(),
     justifiedBalancesGetter,
@@ -326,27 +323,19 @@ export function initializeNativeForkChoice(
     parentBlockHash: bid === null ? null : toRootHex(bid.parentBlockHash),
   };
 
-  // Ancestors of the anchor known by root only: the finalized block, the justified block, the
-  // anchor's parent, and for the anchor's epoch and the one before the checkpoint block, which the
-  // chain can still justify and which current votes target, and the block before it, the
-  // dependent root of the next epoch's duties. Their slots are upper bounds and their payloads
+  // Ancestors of the anchor known by root only: the finalized block, the justified block, and every
+  // block from getLowestAnchorAncestorSlot to the anchor's parent. A slot is the block's real slot,
+  // or an upper bound where the state's block roots do not reach back to it. Their payloads are
   // unknown, so they carry none.
   const unfinalizedAncestors: ProtoBlock[] = [];
-  if (!isFinalizedState) {
-    const finalizedSlot = computeStartSlotAtEpoch(finalizedCheckpoint.epoch);
+  if (anchorFinalizedBlock !== null) {
     const candidates: [string, Slot][] = [
-      [finalizedRoot, finalizedSlot],
+      [finalizedRoot, anchorFinalizedBlock.slot],
       [justifiedRoot, computeStartSlotAtEpoch(justifiedCheckpoint.epoch)],
       [block.parentRoot, blockHeader.slot - 1],
     ];
-    const anchorEpoch = computeEpochAtSlot(state.slot);
-    for (const epoch of [anchorEpoch - 1, anchorEpoch]) {
-      const checkpointSlot = computeStartSlotAtEpoch(epoch);
-      for (const slot of [checkpointSlot - 1, checkpointSlot]) {
-        if (slot > finalizedSlot && slot < blockHeader.slot) {
-          candidates.push([toRootHex(state.getBlockRootAtSlot(slot)), slot]);
-        }
-      }
+    for (let slot = getLowestAnchorAncestorSlot(state, anchorFinalizedBlock.slot); slot < blockHeader.slot; slot++) {
+      candidates.push([toRootHex(state.getBlockRootAtSlot(slot)), slot]);
     }
     // Roots repeat over skipped slots: a block keeps the lowest slot it is known at
     candidates.sort((a, b) => a[1] - b[1]);
@@ -354,13 +343,13 @@ export function initializeNativeForkChoice(
       const isKnown = blockRoot === anchorRoot || unfinalizedAncestors.some((b) => b.blockRoot === blockRoot);
       if (isKnown || blockRoot === ZERO_HASH_HEX) continue;
       const isGloas = config.getForkSeq(slot) >= ForkSeq.gloas;
-      const targetSlot = computeStartSlotAtEpoch(computeEpochAtSlot(slot));
+      const parentRoot = unfinalizedAncestors.at(-1)?.blockRoot ?? anchorFinalizedBlock.parentRoot;
       unfinalizedAncestors.push({
         slot,
         blockRoot,
-        parentRoot: unfinalizedAncestors.at(-1)?.blockRoot ?? ZERO_HASH_HEX,
+        parentRoot,
         stateRoot: ZERO_HASH_HEX,
-        targetRoot: targetSlot === slot ? blockRoot : toRootHex(state.getBlockRootAtSlot(targetSlot)),
+        targetRoot: getAncestorTargetRoot(state, slot, blockRoot),
         timeliness: false,
         ptcTimeliness: false,
         importedTimely: false,
@@ -414,9 +403,10 @@ export function initializeForkChoiceFromUnfinalizedState(
   logger?: Logger
 ): ForkChoice {
   const {blockHeader} = unfinalizedState.computeAnchorCheckpoint();
-  const finalizedCheckpoint = unfinalizedState.finalizedCheckpoint;
-  const justifiedCheckpoint = unfinalizedState.currentJustifiedCheckpoint;
+  const finalizedCheckpoint = withGenesisRoot(unfinalizedState, unfinalizedState.finalizedCheckpoint);
+  const justifiedCheckpoint = withGenesisRoot(unfinalizedState, unfinalizedState.currentJustifiedCheckpoint);
   const headRoot = toRootHex(ssz.phase0.BeaconBlockHeader.hashTreeRoot(blockHeader));
+  const anchorFinalizedBlock = getFinalizedBlock(unfinalizedState, finalizedCheckpoint);
 
   const logCtx = {
     currentSlot: currentSlot,
@@ -439,9 +429,7 @@ export function initializeForkChoiceFromUnfinalizedState(
     currentSlot,
     justifiedCheckpoint,
     finalizedCheckpoint,
-    // An unfinalized anchor's finalized block is a placeholder with a zero parent root, so its dependent roots are
-    // unknown
-    null,
+    anchorFinalizedBlock.dependentRoots,
     justifiedBalances,
     justifiedBalancesGetter,
     stateGetter,
@@ -505,47 +493,50 @@ export function initializeForkChoiceFromUnfinalizedState(
     parentBlockHash: isPostGloasAnchor ? toRootHex(unfinalizedState.latestBlockHash) : null,
   };
 
-  const parentSlot = blockHeader.slot - 1;
-  const parentEpoch = computeEpochAtSlot(parentSlot);
-  // parent of head block
-  const parentBlock: ProtoBlock = {
-    ...headBlock,
-    slot: parentSlot,
-    // link this to the dummy justified block
-    parentRoot: toRootHex(justifiedCheckpoint.root),
-    // dummy data, we're not able to regen state before headBlock
-    stateRoot: ZERO_HASH_HEX,
-    blockRoot: headBlock.parentRoot,
-    targetRoot: toRootHex(unfinalizedState.getBlockRootAtSlot(computeStartSlotAtEpoch(parentEpoch))),
-  };
-
-  const justifiedBlock: ProtoBlock = {
-    ...headBlock,
-    slot: computeStartSlotAtEpoch(justifiedCheckpoint.epoch),
-    // link this to the finalized root so that getAncestors can find the finalized block
-    parentRoot: toRootHex(finalizedCheckpoint.root),
-    // dummy data, we're not able to regen state before headBlock
-    stateRoot: ZERO_HASH_HEX,
-    blockRoot: toRootHex(justifiedCheckpoint.root),
-    // same to blockRoot
-    targetRoot: toRootHex(justifiedCheckpoint.root),
-  };
-
   const finalizedBlock: ProtoBlock = {
     ...headBlock,
-    slot: computeStartSlotAtEpoch(finalizedCheckpoint.epoch),
-    // we don't care parent of finalized block
-    parentRoot: ZERO_HASH_HEX,
+    slot: anchorFinalizedBlock.slot,
+    parentRoot: anchorFinalizedBlock.parentRoot,
     // dummy data, we're not able to regen state before headBlock
     stateRoot: ZERO_HASH_HEX,
     blockRoot: toRootHex(finalizedCheckpoint.root),
     // same to blockRoot
     targetRoot: toRootHex(finalizedCheckpoint.root),
   };
-
   const protoArray = ProtoArray.initialize(finalizedBlock, currentSlot);
-  protoArray.onBlock(justifiedBlock, currentSlot, null);
-  protoArray.onBlock(parentBlock, currentSlot, null);
+
+  // the justified block, and every block from getLowestAnchorAncestorSlot to the head's parent
+  const candidates: [RootHex, Slot][] = [
+    [toRootHex(justifiedCheckpoint.root), computeStartSlotAtEpoch(justifiedCheckpoint.epoch)],
+    [headBlock.parentRoot, blockHeader.slot - 1],
+  ];
+  for (
+    let slot = getLowestAnchorAncestorSlot(unfinalizedState, anchorFinalizedBlock.slot);
+    slot < blockHeader.slot;
+    slot++
+  ) {
+    candidates.push([toRootHex(unfinalizedState.getBlockRootAtSlot(slot)), slot]);
+  }
+  // roots repeat over skipped slots: a block keeps the lowest slot it is known at
+  candidates.sort((a, b) => a[1] - b[1]);
+  let parentRoot = finalizedBlock.blockRoot;
+  for (const [blockRoot, slot] of candidates) {
+    if (blockRoot === headRoot || blockRoot === ZERO_HASH_HEX || protoArray.hasBlock(blockRoot)) continue;
+    protoArray.onBlock(
+      {
+        ...headBlock,
+        slot,
+        parentRoot,
+        // dummy data, we're not able to regen state before headBlock
+        stateRoot: ZERO_HASH_HEX,
+        blockRoot,
+        targetRoot: getAncestorTargetRoot(unfinalizedState, slot, blockRoot),
+      },
+      currentSlot,
+      null
+    );
+    parentRoot = blockRoot;
+  }
   protoArray.onBlock(headBlock, currentSlot, null);
 
   logger?.verbose("Initialized protoArray successfully", {...logCtx, length: protoArray.length()});
@@ -557,6 +548,73 @@ export function initializeForkChoiceFromUnfinalizedState(
   return new forkchoiceConstructor(config, store, protoArray, unfinalizedState.validatorCount, metrics, opts, logger);
 }
 
+/**
+ * A checkpoint the chain never moved off genesis has a zero root. Give it the genesis block root, as a start from
+ * genesis does, so getDependentRoot returns that root for the first two epochs. The zero root is kept once the genesis
+ * block root has left the state's block roots.
+ */
+function withGenesisRoot(state: IBeaconStateView, checkpoint: phase0.Checkpoint): phase0.Checkpoint {
+  return ssz.Root.equals(checkpoint.root, ZERO_HASH) && isInBlockRoots(state, GENESIS_SLOT)
+    ? {epoch: checkpoint.epoch, root: state.getBlockRootAtSlot(GENESIS_SLOT)}
+    : checkpoint;
+}
+
+/** Spec get_block_root_at_slot: `slot < state.slot <= slot + SLOTS_PER_HISTORICAL_ROOT` */
+function isInBlockRoots(state: IBeaconStateView, slot: Slot): boolean {
+  return slot >= 0 && slot < state.slot && state.slot <= slot + SLOTS_PER_HISTORICAL_ROOT;
+}
+
+/** A skipped slot repeats the root of the block before it in the state's block roots */
+function getLatestBlockSlotAtOrBefore(state: IBeaconStateView, slot: Slot): Slot {
+  const blockRoot = toRootHex(state.getBlockRootAtSlot(slot));
+  while (isInBlockRoots(state, slot - 1) && toRootHex(state.getBlockRootAtSlot(slot - 1)) === blockRoot) slot--;
+  return slot;
+}
+
+/**
+ * Read an unfinalized anchor state's finalized block from its block roots. Where they do not reach back to the
+ * block, the slot is the lowest one it is known at, an upper bound, and its parent and dependent roots are unknown.
+ */
+function getFinalizedBlock(
+  state: IBeaconStateView,
+  finalizedCheckpoint: phase0.Checkpoint
+): {slot: Slot; parentRoot: RootHex; dependentRoots: FinalizedBlockDependentRoots | null} {
+  const checkpointSlot = computeStartSlotAtEpoch(finalizedCheckpoint.epoch);
+  const slot = isInBlockRoots(state, checkpointSlot)
+    ? getLatestBlockSlotAtOrBefore(state, checkpointSlot)
+    : checkpointSlot;
+  if (!isInBlockRoots(state, slot - 1)) return {slot, parentRoot: ZERO_HASH_HEX, dependentRoots: null};
+  return {
+    slot,
+    // getDependentRoot returns the parent root of a block at the first slot of the epoch it looks before
+    parentRoot: toRootHex(state.getBlockRootAtSlot(slot - 1)),
+    dependentRoots: getAnchorDependentRoots(state, slot, toRootHex(finalizedCheckpoint.root)),
+  };
+}
+
+/** A target slot outside the state's block roots falls back to the block itself */
+function getAncestorTargetRoot(state: IBeaconStateView, slot: Slot, blockRoot: RootHex): RootHex {
+  const targetSlot = computeStartSlotAtEpoch(computeEpochAtSlot(slot));
+  return targetSlot === slot || !isInBlockRoots(state, targetSlot)
+    ? blockRoot
+    : toRootHex(state.getBlockRootAtSlot(targetSlot));
+}
+
+/**
+ * Return the lowest slot whose block an unfinalized anchor's fork choice needs: the previous dependent root of the
+ * earliest checkpoint the chain can finalize next. Every later caller of getDependentRoot needs a higher one.
+ */
+function getLowestAnchorAncestorSlot(state: IBeaconStateView, finalizedSlot: Slot): Slot {
+  // Spec weigh_justification_and_finalization finalizes a checkpoint at most 3 epochs before the epoch it processes,
+  // and the state's next epoch transition processes its own epoch
+  const earliestFinalizableSlot = computeStartSlotAtEpoch(computeEpochAtSlot(state.slot) - 3);
+  // The next finalized checkpoint is newer than the finalized block, whose dependent roots are populated in the fork choice constructor
+  if (earliestFinalizableSlot <= finalizedSlot) return finalizedSlot + 1;
+  const checkpointBlockEpoch = computeEpochAtSlot(getLatestBlockSlotAtOrBefore(state, earliestFinalizableSlot));
+  const previousDependentRootSlot = computeStartSlotAtEpoch(checkpointBlockEpoch - 1) - 1;
+  return Math.max(previousDependentRootSlot, finalizedSlot + 1, state.slot - SLOTS_PER_HISTORICAL_ROOT);
+}
+
 /**
  * Return the dependent roots of a finalized anchor block, read from the anchor state
  */
diff --git a/packages/beacon-node/test/unit/chain/forkChoice/checkpointSync.test.ts b/packages/beacon-node/test/unit/chain/forkChoice/checkpointSync.test.ts
index ae401a8217e1..3dbf31c874ec 100644
--- a/packages/beacon-node/test/unit/chain/forkChoice/checkpointSync.test.ts
+++ b/packages/beacon-node/test/unit/chain/forkChoice/checkpointSync.test.ts
@@ -8,6 +8,8 @@ import {
   BeaconStateView,
   DataAvailabilityStatus,
   IBeaconStateView,
+  computeEpochAtSlot,
+  computeStartSlotAtEpoch,
   createBeaconStateView,
 } from "@lodestar/state-transition";
 import {RootHex, Slot, phase0, ssz} from "@lodestar/types";
@@ -17,6 +19,10 @@ import {initializeForkChoice} from "../../../../src/chain/forkChoice/index.js";
 import {createCachedBeaconStateTest} from "../../../utils/cachedBeaconState.js";
 import {generateState} from "../../../utils/state.js";
 
+function range(from: number, to: number): number[] {
+  return Array.from({length: to - from}, (_, i) => from + i);
+}
+
 describe.each([
   {name: "proto-array", nativeForkChoice: false},
   {name: "native", nativeForkChoice: true},
@@ -41,14 +47,18 @@ describe.each([
     return new BeaconStateView(createCachedBeaconStateTest(state, config));
   }
 
-  function initialize(anchorEpoch = 2, anchorState: IBeaconStateView = createState(anchorEpoch * SLOTS_PER_EPOCH)) {
+  function initialize(
+    anchorEpoch = 2,
+    anchorState: IBeaconStateView = createState(anchorEpoch * SLOTS_PER_EPOCH),
+    isFinalizedState = true
+  ) {
     const checkpoint = anchorState.computeAnchorCheckpoint().checkpoint;
     const forkChoice = initializeForkChoice(
       config,
       new ChainEventEmitter(),
       anchorState.slot,
       anchorState,
-      true,
+      isFinalizedState,
       {nativeForkChoice},
       (_checkpoint, state) => state.getEffectiveBalanceIncrementsZeroInactive(),
       () => null,
@@ -307,6 +317,337 @@ describe.each([
     });
   });
 
+  describe.each([
+    {
+      name: "early chain finalized at genesis",
+      anchorSlot: 2 * SLOTS_PER_EPOCH + 2,
+      finalizedEpoch: 0,
+      justifiedEpoch: 1,
+      skippedSlots: [] as Slot[],
+      ancestorSlots: [0, ...range(1, 66)],
+      resolvedFromSlot: Number.NEGATIVE_INFINITY,
+      next: {finalizedEpoch: 1, justifiedEpoch: 2, childSlot: 3 * SLOTS_PER_EPOCH},
+    },
+    {
+      name: "early chain finalized one epoch after genesis",
+      anchorSlot: 3 * SLOTS_PER_EPOCH + 2,
+      finalizedEpoch: 1,
+      justifiedEpoch: 2,
+      skippedSlots: [] as Slot[],
+      ancestorSlots: [32, ...range(33, 98)],
+      next: {finalizedEpoch: 2, justifiedEpoch: 3, childSlot: 4 * SLOTS_PER_EPOCH},
+    },
+    {
+      name: "finalized and justified in the two epochs before the anchor",
+      anchorSlot: 6 * SLOTS_PER_EPOCH + 2,
+      finalizedEpoch: 4,
+      justifiedEpoch: 5,
+      skippedSlots: [] as Slot[],
+      // The finalized block, then every block after it
+      ancestorSlots: [128, ...range(129, 194)],
+      next: {finalizedEpoch: 5, justifiedEpoch: 6, childSlot: 7 * SLOTS_PER_EPOCH},
+    },
+    {
+      name: "earliest finalizable checkpoint and finalized checkpoint at skipped slots",
+      anchorSlot: 8 * SLOTS_PER_EPOCH + 2,
+      finalizedEpoch: 3,
+      justifiedEpoch: 7,
+      skippedSlots: [96, 160],
+      // The epoch 5 checkpoint block is at slot 159, so its previous dependent root is the finalized block at slot 95
+      ancestorSlots: [95, ...range(97, 160), ...range(161, 258)],
+      next: {finalizedEpoch: 5, justifiedEpoch: 8, childSlot: 9 * SLOTS_PER_EPOCH},
+    },
+    {
+      name: "finalized and justified before the earliest finalizable checkpoint's dependent root",
+      anchorSlot: 8 * SLOTS_PER_EPOCH + 2,
+      finalizedEpoch: 2,
+      justifiedEpoch: 3,
+      skippedSlots: [] as Slot[],
+      // The finalized and justified blocks, then every block since the dependent root of the epoch 5 checkpoint
+      ancestorSlots: [64, 96, ...range(127, 258)],
+      // Blocks between the justified block and slot 127 are not needed
+      resolvedFromSlot: 127,
+      next: {finalizedEpoch: 5, justifiedEpoch: 8, childSlot: 9 * SLOTS_PER_EPOCH},
+    },
+    {
+      name: "justified block in the finalized block's epoch and skipped anchor epoch boundaries",
+      anchorSlot: 8 * SLOTS_PER_EPOCH + 2,
+      finalizedEpoch: 6,
+      justifiedEpoch: 7,
+      skippedSlots: [224, 256],
+      // The justified checkpoint block is at slot 223, so its previous dependent root is below the finalized block
+      ancestorSlots: [192, ...range(193, 224), ...range(225, 256), 257],
+      next: {finalizedEpoch: 7, justifiedEpoch: 8, childSlot: 9 * SLOTS_PER_EPOCH},
+    },
+    {
+      name: "most ancestors, the earliest finalizable checkpoint block an epoch earlier",
+      anchorSlot: 10 * SLOTS_PER_EPOCH + 31,
+      finalizedEpoch: 2,
+      justifiedEpoch: 3,
+      skippedSlots: range(192, 225),
+      // The epoch 7 checkpoint block is at slot 191, so its previous dependent root is at slot 127
+      ancestorSlots: [64, 96, ...range(127, 192), ...range(225, 351)],
+      resolvedFromSlot: 127,
+      next: {finalizedEpoch: 7, justifiedEpoch: 10, childSlot: 11 * SLOTS_PER_EPOCH},
+    },
+    {
+      name: "anchor block before the state slot",
+      anchorSlot: 8 * SLOTS_PER_EPOCH - 3,
+      stateSlot: 8 * SLOTS_PER_EPOCH + 5,
+      finalizedEpoch: 6,
+      justifiedEpoch: 7,
+      skippedSlots: [] as Slot[],
+      ancestorSlots: [192, ...range(193, 253)],
+      next: {finalizedEpoch: 7, justifiedEpoch: 8, childSlot: 9 * SLOTS_PER_EPOCH},
+    },
+    {
+      name: "finalized block older than the state's block roots",
+      anchorSlot: SLOTS_PER_HISTORICAL_ROOT + 9 * SLOTS_PER_EPOCH + 2,
+      finalizedEpoch: 2,
+      justifiedEpoch: SLOTS_PER_HISTORICAL_ROOT / SLOTS_PER_EPOCH + 8,
+      skippedSlots: [] as Slot[],
+      // The finalized block keeps its checkpoint slot, then every block since the dependent root of the epoch A-3
+      // checkpoint
+      ancestorSlots: [
+        64,
+        ...range(SLOTS_PER_HISTORICAL_ROOT + 5 * SLOTS_PER_EPOCH - 1, SLOTS_PER_HISTORICAL_ROOT + 290),
+      ],
+      resolvedFromSlot: SLOTS_PER_HISTORICAL_ROOT + 5 * SLOTS_PER_EPOCH - 1,
+      next: {
+        finalizedEpoch: SLOTS_PER_HISTORICAL_ROOT / SLOTS_PER_EPOCH + 6,
+        justifiedEpoch: SLOTS_PER_HISTORICAL_ROOT / SLOTS_PER_EPOCH + 9,
+        childSlot: SLOTS_PER_HISTORICAL_ROOT + 10 * SLOTS_PER_EPOCH,
+      },
+    },
+    {
+      name: "recent finalized checkpoint whose block is older than the state's block roots",
+      anchorSlot: SLOTS_PER_HISTORICAL_ROOT + 44 * SLOTS_PER_EPOCH - 1,
+      stateSlot: SLOTS_PER_HISTORICAL_ROOT + 44 * SLOTS_PER_EPOCH,
+      finalizedEpoch: SLOTS_PER_HISTORICAL_ROOT / SLOTS_PER_EPOCH + 42,
+      justifiedEpoch: SLOTS_PER_HISTORICAL_ROOT / SLOTS_PER_EPOCH + 43,
+      // The finalized block is at slot 63, then no block until the slot after the finalized checkpoint's
+      skippedSlots: range(64, SLOTS_PER_HISTORICAL_ROOT + 42 * SLOTS_PER_EPOCH + 1),
+      // The finalized block is at the lowest slot the block roots hold, an upper bound and an epoch start
+      ancestorSlots: [
+        44 * SLOTS_PER_EPOCH,
+        ...range(
+          SLOTS_PER_HISTORICAL_ROOT + 42 * SLOTS_PER_EPOCH + 1,
+          SLOTS_PER_HISTORICAL_ROOT + 44 * SLOTS_PER_EPOCH - 1
+        ),
+      ],
+      resolvedFromSlot: 44 * SLOTS_PER_EPOCH,
+      next: {
+        finalizedEpoch: SLOTS_PER_HISTORICAL_ROOT / SLOTS_PER_EPOCH + 43,
+        justifiedEpoch: SLOTS_PER_HISTORICAL_ROOT / SLOTS_PER_EPOCH + 44,
+        childSlot: SLOTS_PER_HISTORICAL_ROOT + 45 * SLOTS_PER_EPOCH,
+      },
+    },
+    {
+      name: "justified checkpoint whose block is older than the state's block roots",
+      anchorSlot: SLOTS_PER_HISTORICAL_ROOT + 44 * SLOTS_PER_EPOCH - 1,
+      stateSlot: SLOTS_PER_HISTORICAL_ROOT + 44 * SLOTS_PER_EPOCH,
+      finalizedEpoch: 1,
+      justifiedEpoch: SLOTS_PER_HISTORICAL_ROOT / SLOTS_PER_EPOCH + 42,
+      // The justified block is at slot 127, then no block until the slot after the justified checkpoint's
+      skippedSlots: range(128, SLOTS_PER_HISTORICAL_ROOT + 42 * SLOTS_PER_EPOCH + 1),
+      // The finalized block keeps its checkpoint slot and the justified block the lowest slot the block roots hold,
+      // both upper bounds
+      ancestorSlots: [
+        32,
+        44 * SLOTS_PER_EPOCH,
+        ...range(
+          SLOTS_PER_HISTORICAL_ROOT + 42 * SLOTS_PER_EPOCH + 1,
+          SLOTS_PER_HISTORICAL_ROOT + 44 * SLOTS_PER_EPOCH - 1
+        ),
+      ],
+      resolvedFromSlot: 44 * SLOTS_PER_EPOCH,
+      next: {
+        finalizedEpoch: SLOTS_PER_HISTORICAL_ROOT / SLOTS_PER_EPOCH + 42,
+        justifiedEpoch: SLOTS_PER_HISTORICAL_ROOT / SLOTS_PER_EPOCH + 44,
+        childSlot: SLOTS_PER_HISTORICAL_ROOT + 45 * SLOTS_PER_EPOCH,
+      },
+    },
+  ])(
+    "unfinalized anchor, $name",
+    ({
+      anchorSlot,
+      stateSlot = anchorSlot,
+      finalizedEpoch,
+      justifiedEpoch,
+      skippedSlots,
+      ancestorSlots,
+      resolvedFromSlot = 0,
+      next,
+    }) => {
+      const skipped = new Set(skippedSlots);
+      const blockSlotAt = (slot: Slot): Slot => {
+        while (skipped.has(slot)) slot--;
+        return slot;
+      };
+      const anchorHeader: phase0.BeaconBlockHeader = {
+        ...ssz.phase0.BeaconBlockHeader.defaultValue(),
+        slot: anchorSlot,
+        // A non-zero state root keeps the anchor root independent of the state
+        stateRoot: new Uint8Array(32).fill(0xaa),
+      };
+      const rootAt = (slot: Slot): Uint8Array => {
+        if (stateSlot !== anchorSlot && slot >= anchorSlot)
+          return ssz.phase0.BeaconBlockHeader.hashTreeRoot(anchorHeader);
+        const root = new Uint8Array(32).fill(0xee);
+        root[0] = blockSlotAt(slot) & 0xff;
+        root[1] = blockSlotAt(slot) >> 8;
+        return root;
+      };
+      const checkpointAt = (epoch: number): phase0.Checkpoint => ({epoch, root: rootAt(epoch * SLOTS_PER_EPOCH)});
+      const dependentSlotOf = (slot: Slot, epochDifference: EpochDifference): Slot =>
+        computeStartSlotAtEpoch(computeEpochAtSlot(slot) - epochDifference) - 1;
+      const dependentRootOf = (slot: Slot, epochDifference: EpochDifference): RootHex =>
+        // Spec-wise the shuffling of the first two epochs is decided by the genesis block
+        toRootHex(rootAt(Math.max(0, dependentSlotOf(slot, epochDifference))));
+
+      anchorHeader.parentRoot = rootAt(anchorSlot - 1);
+
+      function initializeUnfinalized() {
+        const anchorState = createState(stateSlot, checkpointAt(justifiedEpoch), checkpointAt(finalizedEpoch));
+        for (let slot = Math.max(0, stateSlot - SLOTS_PER_HISTORICAL_ROOT); slot < stateSlot; slot++) {
+          anchorState.cachedState.blockRoots.set(slot % SLOTS_PER_HISTORICAL_ROOT, rootAt(slot));
+        }
+        if (stateSlot === anchorSlot) {
+          anchorState.cachedState.latestBlockHeader.parentRoot = rootAt(anchorSlot - 1);
+        } else {
+          anchorState.cachedState.latestBlockHeader = ssz.phase0.BeaconBlockHeader.toViewDU(anchorHeader);
+        }
+        return initialize(undefined, anchorState, false).forkChoice;
+      }
+
+      it("holds every ancestor a dependent root can be asked for", () => {
+        const forkChoice = initializeUnfinalized();
+        const blocks = forkChoice.forwarditerateAncestorBlocks();
+        expect(blocks.slice(0, -1).map((block) => block.slot)).toEqual(ancestorSlots);
+        expect(blocks.slice(0, -1).map((block) => block.blockRoot)).toEqual(
+          ancestorSlots.map((slot) => toRootHex(rootAt(slot)))
+        );
+        // The finalized block resolves from its own fields and the record read from the anchor state
+        for (const block of blocks) {
+          for (const epochDifference of [EpochDifference.current, EpochDifference.previous]) {
+            if (dependentSlotOf(block.slot, epochDifference) < resolvedFromSlot) continue;
+            expect(
+              forkChoice.getDependentRoot(block, epochDifference),
+              `slot ${block.slot} epochDifference ${epochDifference}`
+            ).toBe(dependentRootOf(block.slot, epochDifference));
+          }
+        }
+      });
+
+      it("keeps the real target root of blocks that current attestations can vote for", () => {
+        const forkChoice = initializeUnfinalized();
+        const anchorEpoch = computeEpochAtSlot(stateSlot);
+        for (const block of forkChoice.forwarditerateAncestorBlocks().slice(0, -1)) {
+          const epoch = computeEpochAtSlot(block.slot);
+          if (epoch < anchorEpoch - 1) continue;
+          expect(block.targetRoot, `slot ${block.slot}`).toBe(toRootHex(rootAt(computeStartSlotAtEpoch(epoch))));
+        }
+      });
+
+      it("resolves the dependent roots of the first checkpoint finalized after the anchor", () => {
+        const forkChoice = initializeUnfinalized();
+        const nextFinalized = checkpointAt(next.finalizedEpoch);
+        const finalizedBlock = forkChoice.getBlockDefaultStatus(nextFinalized.root);
+        if (finalizedBlock === null) throw Error("No next finalized block");
+
+        const anchorRoot = forkChoice.getHead().blockRoot;
+        const state = createState(next.childSlot, checkpointAt(next.justifiedEpoch), nextFinalized);
+        const block = {
+          ...ssz.phase0.BeaconBlock.defaultValue(),
+          slot: next.childSlot,
+          parentRoot: fromHex(anchorRoot),
+          stateRoot: state.hashTreeRoot(),
+        };
+        forkChoice.updateTime(next.childSlot);
+        const child = forkChoice.onBlock(
+          block,
+          state,
+          0,
+          0,
+          next.childSlot,
+          ExecutionStatus.PreMerge,
+          DataAvailabilityStatus.PreData
+        );
+        expect(forkChoice.getFinalizedCheckpoint().rootHex).toBe(toRootHex(nextFinalized.root));
+
+        for (const pruned of [false, true]) {
+          if (pruned) forkChoice.prune(toRootHex(nextFinalized.root));
+          for (const epochDifference of [EpochDifference.current, EpochDifference.previous]) {
+            // Pruning drops the genesis block, which getDependentRoot needs for the first two epochs
+            if (pruned && dependentSlotOf(finalizedBlock.slot, epochDifference) < 0) continue;
+            if (dependentSlotOf(finalizedBlock.slot, epochDifference) < resolvedFromSlot) continue;
+            expect(
+              forkChoice.getDependentRoot(finalizedBlock, epochDifference),
+              `epochDifference ${epochDifference} pruned ${pruned}`
+            ).toBe(dependentRootOf(finalizedBlock.slot, epochDifference));
+          }
+          expect(forkChoice.getDependentRoot(child, EpochDifference.previous), `child pruned ${pruned}`).toBe(
+            dependentRootOf(next.childSlot, EpochDifference.previous)
+          );
+        }
+      });
+    }
+  );
+
+  it("resolves genesis dependent roots from a state whose finalized checkpoint is the genesis zero root", () => {
+    const stateSlot = 2 * SLOTS_PER_EPOCH + 2;
+    const rootAt = (slot: Slot): Uint8Array => {
+      const root = new Uint8Array(32).fill(0xee);
+      root[0] = slot & 0xff;
+      root[1] = slot >> 8;
+      return root;
+    };
+    // A real chain keeps the zero root in its finalized checkpoint until it finalizes epoch 1 or later
+    const anchorState = createState(
+      stateSlot,
+      {epoch: 1, root: rootAt(SLOTS_PER_EPOCH)},
+      ssz.phase0.Checkpoint.defaultValue()
+    );
+    for (let slot = 0; slot < stateSlot; slot++) {
+      anchorState.cachedState.blockRoots.set(slot, rootAt(slot));
+    }
+    anchorState.cachedState.latestBlockHeader.parentRoot = rootAt(stateSlot - 1);
+    const {forkChoice} = initialize(undefined, anchorState, false);
+
+    const head = forkChoice.getHead();
+    expect(forkChoice.getDependentRoot(head, EpochDifference.previous)).toBe(toRootHex(rootAt(SLOTS_PER_EPOCH - 1)));
+    expect(forkChoice.getDependentRoot(head, EpochDifference.current)).toBe(toRootHex(rootAt(2 * SLOTS_PER_EPOCH - 1)));
+    const epoch1Block = forkChoice.getBlockDefaultStatus(rootAt(SLOTS_PER_EPOCH + 8));
+    if (epoch1Block === null) throw Error("No epoch 1 block");
+    // Attestations of epoch 1 are still valid gossip in the anchor epoch and need the genesis decision root
+    expect(forkChoice.getDependentRoot(epoch1Block, EpochDifference.previous)).toBe(toRootHex(rootAt(0)));
+    expect(forkChoice.getDependentRoot(epoch1Block, EpochDifference.current)).toBe(
+      toRootHex(rootAt(SLOTS_PER_EPOCH - 1))
+    );
+  });
+
+  it("starts from an unfinalized genesis anchor advanced through an empty epoch", () => {
+    const anchorState = createState(SLOTS_PER_EPOCH);
+    const genesisHeader = {...ssz.phase0.BeaconBlockHeader.defaultValue(), stateRoot: new Uint8Array(32).fill(0xaa)};
+    anchorState.cachedState.latestBlockHeader = ssz.phase0.BeaconBlockHeader.toViewDU(genesisHeader);
+    const genesisRoot = ssz.phase0.BeaconBlockHeader.hashTreeRoot(genesisHeader);
+    for (let slot = 0; slot < SLOTS_PER_EPOCH; slot++) {
+      anchorState.cachedState.blockRoots.set(slot, genesisRoot);
+    }
+    const {forkChoice} = initialize(undefined, anchorState, false);
+
+    const head = forkChoice.getHead();
+    expect(head.slot).toBe(0);
+    expect(head.blockRoot).toBe(toRootHex(genesisRoot));
+    expect(forkChoice.getFinalizedCheckpoint().rootHex).toBe(head.blockRoot);
+    expect(forkChoice.forwarditerateAncestorBlocks().map((block) => block.blockRoot)).toEqual([head.blockRoot]);
+    for (const epochDifference of [EpochDifference.current, EpochDifference.previous]) {
+      expect(forkChoice.getDependentRoot(head, epochDifference), `epochDifference ${epochDifference}`).toBe(
+        head.blockRoot
+      );
+    }
+  });
+
   it("initializes when the anchor state no longer holds the dependent roots", () => {
     const anchorSlot = 2 * SLOTS_PER_EPOCH;
     const anchorState = createState(anchorSlot + SLOTS_PER_HISTORICAL_ROOT);
diff --git a/packages/beacon-node/test/unit/chain/forkChoice/nativeUnfinalizedAnchor.test.ts b/packages/beacon-node/test/unit/chain/forkChoice/nativeUnfinalizedAnchor.test.ts
index d192e05560b4..12c384614f1f 100644
--- a/packages/beacon-node/test/unit/chain/forkChoice/nativeUnfinalizedAnchor.test.ts
+++ b/packages/beacon-node/test/unit/chain/forkChoice/nativeUnfinalizedAnchor.test.ts
@@ -6,6 +6,7 @@ import {
   BeaconStateView,
   computeAnchorCheckpoint,
   getEffectiveBalanceIncrementsZeroed,
+  processSlots,
 } from "@lodestar/state-transition";
 import {Slot, phase0, ssz} from "@lodestar/types";
 import {toRootHex} from "@lodestar/utils";
@@ -27,7 +28,11 @@ describe("native fork choice from an unfinalized state", () => {
     latestBlockHeader.slot = anchorSlot;
     latestBlockHeader.parentRoot = parentRoot;
     const blockRoots = ssz.phase0.BeaconState.defaultValue().blockRoots;
+    // Skipped slots repeat the root of the block before them
+    blockRoots.fill(finalizedCheckpoint.root, SLOTS_PER_EPOCH, 2 * SLOTS_PER_EPOCH);
+    blockRoots.fill(justifiedCheckpoint.root, 2 * SLOTS_PER_EPOCH, 3 * SLOTS_PER_EPOCH);
     blockRoots[3 * SLOTS_PER_EPOCH] = epochCheckpointRoot;
+    blockRoots[3 * SLOTS_PER_EPOCH + 1] = parentRoot;
     const cachedState = createCachedBeaconStateTest(
       generateState(
         {
@@ -89,6 +94,27 @@ describe("native fork choice from an unfinalized state", () => {
     expect(forkChoice.prune(toRootHex(justifiedCheckpoint.root))).toEqual([]);
   });
 
+  it("starts from a genesis state advanced through an empty epoch", () => {
+    const genesisState = createCachedBeaconStateTest(generateState({slot: 0}, config), config);
+    const state = new BeaconStateView(processSlots(genesisState, SLOTS_PER_EPOCH));
+    const forkChoice = initializeForkChoice(
+      config,
+      new ChainEventEmitter(),
+      state.slot,
+      state,
+      false,
+      {nativeForkChoice: true},
+      () => getEffectiveBalanceIncrementsZeroed(0),
+      () => null,
+      null
+    );
+
+    // The finalized checkpoint is given the genesis block root, which is the anchor
+    expect(forkChoice.getHead().slot).toBe(0);
+    expect(forkChoice.getFinalizedCheckpoint().rootHex).toBe(forkChoice.getHead().blockRoot);
+    expect(forkChoice.forwarditerateAncestorBlocks().map((block) => block.slot)).toEqual([0]);
+  });
+
   it("makes a finalized anchor both checkpoints", () => {
     const {forkChoice, anchorRoot, anchorEpoch} = initialize(true);
 
@@ -129,8 +155,11 @@ describe("native fork choice anchor ancestors", () => {
     latestBlockHeader.slot = shape.blockSlot;
     latestBlockHeader.parentRoot = shape.parentRoot;
     const blockRoots = ssz.phase0.BeaconState.defaultValue().blockRoots;
-    for (const [slot, blockRoot] of Object.entries(shape.blockRoots)) {
-      blockRoots[Number(slot) % SLOTS_PER_HISTORICAL_ROOT] = blockRoot;
+    // Skipped slots repeat the root of the block before them
+    let blockRoot: Uint8Array = new Uint8Array(32);
+    for (let slot = 0; slot < shape.stateSlot; slot++) {
+      blockRoot = shape.blockRoots[slot] ?? blockRoot;
+      blockRoots[slot % SLOTS_PER_HISTORICAL_ROOT] = blockRoot;
     }
     const cachedState = createCachedBeaconStateTest(
       generateState(
diff --git a/packages/fork-choice/src/forkChoice/forkChoice.ts b/packages/fork-choice/src/forkChoice/forkChoice.ts
index 0a4a4d5c9975..f77a7c6e08c9 100644
--- a/packages/fork-choice/src/forkChoice/forkChoice.ts
+++ b/packages/fork-choice/src/forkChoice/forkChoice.ts
@@ -1704,8 +1704,6 @@ export class ForkChoice implements IForkChoice {
     throw Error(`Not found dependent root for block slot ${block.slot}, epoch difference ${epochDifference}`);
   }
 
-  // TODO: this may return incorrect root for the 1st finalized checkpoint after an unfinalized state boot, see
-  // https://github.com/ChainSafe/lodestar/issues/11110
   private computeFinalizedBlockDependentRoots(rootHex: RootHex): FinalizedBlockDependentRoots | null {
     const block = this.getBlockHexDefaultStatus(rootHex);
     if (block === null) return null;
diff --git a/packages/fork-choice/src/forkChoice/nativeForkChoice.ts b/packages/fork-choice/src/forkChoice/nativeForkChoice.ts
index d0776ca3b863..021a15c23271 100644
--- a/packages/fork-choice/src/forkChoice/nativeForkChoice.ts
+++ b/packages/fork-choice/src/forkChoice/nativeForkChoice.ts
@@ -1704,8 +1704,6 @@ export class NativeForkChoice implements IForkChoice {
     throw Error(`Not found dependent root for block slot ${block.slot}, epoch difference ${epochDifference}`);
   }
 
-  // TODO: this may return incorrect root for the 1st finalized checkpoint after an unfinalized state boot, see
-  // https://github.com/ChainSafe/lodestar/issues/11110
   private computeFinalizedBlockDependentRoots(rootHex: RootHex): FinalizedBlockDependentRoots | null {
     const block = this.getDefaultNode(rootHex);
     if (block === undefined) return null;
diff --git a/src/fork_choice/store.zig b/src/fork_choice/store.zig
index 156336083c5f..6a7ac33f1637 100644
--- a/src/fork_choice/store.zig
+++ b/src/fork_choice/store.zig
@@ -350,9 +350,10 @@ pub const AnchorAncestor = struct {
     slot: Slot,
 };
 
-/// The finalized block, the justified block and the anchor's parent, plus the checkpoint
-/// block and the block before it for the anchor's epoch and the previous epoch.
-pub const MAX_ANCHOR_ANCESTORS = 7;
+/// The finalized block, the justified block and every block from the previous dependent root of
+/// the earliest checkpoint the chain can finalize next, at most 3 epochs before the anchor state's
+/// epoch, to the anchor's parent: at most 6 epochs of blocks.
+pub const MAX_ANCHOR_ANCESTORS = 6 * preset.SLOTS_PER_EPOCH + 2;
 
 /// Balances of the justified checkpoint state (spec `store.checkpoint_states[store.justified_checkpoint]`).
 /// Owned by the store once returned from `StateProvider`.
diff --git a/src/fork_choice/store_test.zig b/src/fork_choice/store_test.zig
index f624f6eca842..a9a65e878caf 100644
--- a/src/fork_choice/store_test.zig
+++ b/src/fork_choice/store_test.zig
@@ -1939,7 +1939,7 @@ test "initFromUnfinalizedSummary rejects ancestors that are too many, unordered,
     ancestors[2].slot = unfinalized_anchor_slot;
     try testing.expectError(error.InvalidAnchorAncestor, Store.initFromUnfinalizedSummary(allocator, config, 0, anchor, anchor.slot, &ancestors, provider));
 
-    const too_many = unfinalized_ancestors ++ unfinalized_ancestors ++ unfinalized_ancestors;
+    const too_many: [store_mod.MAX_ANCHOR_ANCESTORS + 1]store_mod.AnchorAncestor = @splat(unfinalized_ancestors[0]);
     try testing.expectError(error.TooManyAnchorAncestors, Store.initFromUnfinalizedSummary(allocator, config, 0, anchor, anchor.slot, &too_many, provider));
 }
 

```

Context metadata for this run:
- Reviewer: review-devils-advocate
- Reviewed commit: bf838ff095909ee07184d7d7014e3b357029e9c1

After finishing the review:
1) Write your full findings markdown to `~/.openclaw/workspace/notes/review-reports/pr-11196-review-devils-advocate.md`.
   - Preferred helper (avoids marker drift):
     `bash ~/.openclaw/workspace/scripts/review/write-review-artifact.sh --pr 11196 --agent review-devils-advocate --head-repo /home/openclaw/lodestar-review-11196 <<'EOF'
<findings markdown>
EOF`
   - Include the exact metadata line `Reviewer: review-devils-advocate` near the top of the artifact.
   - Include the exact metadata line `Reviewed commit: bf838ff095909ee07184d7d7014e3b357029e9c1` near the top of the artifact.
   - If there are no findings, write a short "No findings" report anyway.
2) In your final chat response, include the exact file path you wrote.
