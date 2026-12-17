# Review Findings — review-wisdom — 11196

Reviewer: review-wisdom
Reviewed commit: bf838ff095909ee07184d7d7014e3b357029e9c1
Generated at: 2026-12-17 16:28 UTC

# PR #11196 — Wise Senior Engineer review (maintainability / readability)

Reviewer: review-wisdom
Reviewed commit: bf838ff095909ee07184d7d7014e3b357029e9c1

Scope: readability, simplicity, DRY, naming, comment accuracy. Correctness, spec and security are left to the other reviewers. Line numbers refer to the new files at the head commit.

## Summary
- 1 should-fix: the classic and native paths each build the ancestor list with their own copy of the same code.
- 8 nits: mostly comments, doc strings or one error message that no longer match the code, plus readability in the tests.
- The PR adds about 55 comment lines (28 in `index.ts`, 19 in `checkpointSync.test.ts`, 3 in `nativeUnfinalizedAnchor.test.ts`, 3 in `store.zig`, 2 in `fork-choice.d.ts`). Most of them give a reason or an invariant and should stay. The ones that are wrong, vague or over 120 columns are listed below (findings 2–6, 8, 9).

---

### 1. [should-fix] Classic and native build the ancestor list with two near-identical loops
- **File:Line** — `packages/beacon-node/src/chain/forkChoice/index.ts:331-365` (native, `const candidates: [string, Slot][] = [`) and `:508-540` (classic, `const candidates: [RootHex, Slot][] = [`)
- **Principle** — DRY / one source of truth
- **Current** — Both functions do the same steps in the same order: seed candidates with justified root at its checkpoint slot and the anchor parent at `slot - 1`, add every block root from `getLowestAnchorAncestorSlot(...)` up to the anchor, sort by slot, skip roots that are the anchor, zero or already seen, link each to the previous one, and compute `getAncestorTargetRoot`. The copies have already drifted in small ways:
  - the same comment appears twice, with different case (`:340` "Roots repeat…" vs `:520` "roots repeat…")
  - tuple types differ: `[string, Slot]` vs `[RootHex, Slot]`
  - duplicates are skipped differently: `unfinalizedAncestors.some(...)` (a linear scan per candidate) vs `protoArray.hasBlock(...)`
  - parents are linked differently: `unfinalizedAncestors.at(-1)?.blockRoot ?? anchorFinalizedBlock.parentRoot` vs a mutable `let parentRoot`
  - the nodes' other fields differ: classic copies `...headBlock` into all ~190 ancestors (`timeliness: true`, the head's `executionPayloadBlockHash`, `executionStatus: Syncing`, the head's `payloadStatus`). Native sets them explicitly (`timeliness: false`, no payload, `PreMerge`, `payloadStatus` from each ancestor's own fork). Before this PR classic copied the head into 2 placeholder nodes. Now it copies it into every ancestor, so the hidden inheritance matters more. Whether either version is wrong is for the correctness review; the point here is that two copies can quietly disagree.
- **Suggested** — Move the shared part into one function that returns plain data. Each path then only converts that data into its own node type:
  ```ts
  type AnchorAncestor = {blockRoot: RootHex; slot: Slot; parentRoot: RootHex; targetRoot: RootHex};

  /** Blocks between an unfinalized anchor's finalized block and the anchor, oldest first */
  function getUnfinalizedAnchorAncestors(
    state: IBeaconStateView,
    anchor: {slot: Slot; blockRoot: RootHex; parentRoot: RootHex},
    finalized: {slot: Slot; blockRoot: RootHex},
    justifiedCheckpoint: phase0.Checkpoint
  ): AnchorAncestor[] {
    const candidates: [RootHex, Slot][] = [
      [toRootHex(justifiedCheckpoint.root), computeStartSlotAtEpoch(justifiedCheckpoint.epoch)],
      [anchor.parentRoot, anchor.slot - 1],
    ];
    for (let slot = getLowestAnchorAncestorSlot(state, finalized.slot); slot < anchor.slot; slot++) {
      candidates.push([toRootHex(state.getBlockRootAtSlot(slot)), slot]);
    }
    // Roots repeat over skipped slots: a block keeps the lowest slot it is known at
    candidates.sort((a, b) => a[1] - b[1]);
    const seen = new Set<RootHex>([anchor.blockRoot, finalized.blockRoot, ZERO_HASH_HEX]);
    const ancestors: AnchorAncestor[] = [];
    let parentRoot = finalized.blockRoot;
    for (const [blockRoot, slot] of candidates) {
      if (seen.has(blockRoot)) continue;
      seen.add(blockRoot);
      ancestors.push({blockRoot, slot, parentRoot, targetRoot: getAncestorTargetRoot(state, slot, blockRoot)});
      parentRoot = blockRoot;
    }
    return ancestors;
  }
  ```
  Classic would call `ProtoArray.initialize(finalizedBlock)` and then `onBlock({...ancestorDefaults, ...a})` for each entry. Native would push its finalized node first and then convert each entry. Spell out the inherited fields in one place (an `ancestorDefaults` object) rather than spreading `...headBlock`.
- **Why** — Issue #11110 asks reviewers to "check that classic and native build the same set of nodes". Right now that can only be checked by comparing two ~30-line loops by eye, or indirectly through the `describe.each` test. With one shared function, both paths build the same nodes by construction. A later change, for example to the window or the skipped-slot handling, then happens in one place and cannot drift between the two.

### 2. [nit] The ancestor comment's rule about slots is wrong for some blocks
- **File:Line** — `packages/beacon-node/src/chain/forkChoice/index.ts:327-328` ("A slot is the block's real slot, or an upper bound where the state's block roots do not reach back to it")
- **Principle** — Comments must match the code
- **Current** — Two candidates use a fixed slot instead of being looked up in the block roots: the justified root at `computeStartSlotAtEpoch(justifiedCheckpoint.epoch)` and the anchor parent at `blockHeader.slot - 1`. They only get their real slot if the loop from `getLowestAnchorAncestorSlot` also covers it. Example: finalized epoch 2, justified epoch 3 with slot 96 skipped (block at 95), state in epoch 8. Then `getLowestAnchorAncestorSlot` = 127, so the justified block is stored at slot 96. The state's block roots do hold slot 95, so the comment's rule is broken. The finalized block, by contrast, goes through `getLatestBlockSlotAtOrBefore` and gets its real slot.
- **Suggested** — Reuse the invariant the Zig side already documents on `AnchorAncestor`: "Slots may be later than the block's real slot, never earlier." Alternatively, find the justified block's slot with `getLatestBlockSlotAtOrBefore` when its checkpoint slot is in the block roots, the same way as the finalized block. Then the comment holds as written and the two checkpoints are handled the same way.
- **Why** — Someone debugging slot-dependent lookups (dependent roots, targets) will trust this comment.

### 3. [nit] The error message says "never justified" but the check is on the finalized root
- **File:Line** — `packages/beacon-node/src/chain/forkChoice/index.ts:237-241`
- **Principle** — Comments and messages must match the code
- **Current** — The guard checks `finalizedCheckpoint.root` (with the comment "The finalized root is zero whenever the justified one is"). The message says "of a chain that never justified a checkpoint". It also fires when the chain justified epoch ≥ 1 but never finalized past genesis, and the genesis root has left the block roots. A devnet that justifies and then stalls for longer than `SLOTS_PER_HISTORICAL_ROOT` would get a misleading message.
- **Suggested** — Change the message to "…of a chain that never finalized a checkpoint after genesis: …".
- **Why** — Error text is what operators search for and act on. It should describe the condition that was actually checked.

### 4. [nit] `getLowestAnchorAncestorSlot`: the doc leaves out two limits and one comment is inaccurate
- **File:Line** — `packages/beacon-node/src/chain/forkChoice/index.ts:603-615`
- **Principle** — Comments must match the code; keep comments short
- **Current**
  - The JSDoc says the function returns "the previous dependent root of the earliest checkpoint the chain can finalize next". The code returns that slot raised to at least `finalizedSlot + 1` and to at least the first slot the state's block roots still hold (`state.slot - SLOTS_PER_HISTORICAL_ROOT`). "Every later caller of getDependentRoot needs a higher one" does not say who "later caller" is.
  - `:611` "…whose dependent roots are populated in the fork choice constructor" is inaccurate. The roots are computed in `getFinalizedBlock` and passed to `ForkChoiceStore`. They are also `null` when the block roots do not reach back far enough. The line is 136 columns; every other comment in the file wraps at 120.
- **Suggested**
  ```ts
  /**
   * Lowest slot an unfinalized anchor's fork choice needs: the previous dependent root of the earliest checkpoint
   * the chain can finalize next, but no lower than the finalized block's child or the oldest slot in the block roots.
   */
  ...
  // Nothing older than the finalized block is needed: its dependent roots come from getFinalizedBlock
  ```
- **Why** — This function sets the size limit that the Zig store enforces (`MAX_ANCHOR_ANCESTORS`). Its doc should state exactly what it returns.

### 5. [nit] `getLatestBlockSlotAtOrBefore`: the name and doc don't cover blocks older than the block roots window
- **File:Line** — `packages/beacon-node/src/chain/forkChoice/index.ts:567-571`
- **Principle** — Meaningful names; a doc should describe the return value, not only the mechanism
- **Current** — The doc explains how skipped slots are stored, not what the function returns. The name says it returns the slot of the latest block at or before `slot`. When that block is older than the state's block roots, it actually returns the oldest slot still in the block roots, which is only an upper bound. The test "recent finalized checkpoint whose block is older than the state's block roots" depends on exactly that case.
- **Suggested** — Write a doc that states the return value: "Slot of the block whose root is at `slot` in the state's block roots, or the oldest slot holding that root when the block is older (an upper bound)." Or rename it to something like `getLowestSlotWithSameBlockRoot`.
- **Why** — Three callers depend on the upper-bound case. A name that implies an exact slot invites misuse.

### 6. [nit] `getAnchorDependentRoots` is now used for non-anchor blocks and repeats a check that `isInBlockRoots` now covers
- **File:Line** — `packages/beacon-node/src/chain/forkChoice/index.ts:618-634` (`Return the dependent roots of a finalized anchor block`, `if (state.slot > previousRootSlot + SLOTS_PER_HISTORICAL_ROOT) return null;`)
- **Principle** — Names and docs should match how a function is used; DRY
- **Current** — `getFinalizedBlock` (`:591`) now calls it with the unfinalized anchor's *finalized* block slot and root, not the anchor's. The doc and the parameter names (`anchorSlot`, `anchorRoot`) still say "anchor". It also repeats the block-roots window check and its spec comment, which the new `isInBlockRoots` helper now covers.
- **Suggested** — Rename to `getBlockDependentRoots(state, blockSlot, blockRoot)` with the doc "dependent roots of a block, read from a later state's block roots", and use `if (!isInBlockRoots(state, previousRootSlot)) return null;`. You can also reuse the same window start in `getLowestAnchorAncestorSlot`'s `state.slot - SLOTS_PER_HISTORICAL_ROOT`.
- **Why** — The block-roots window is then defined in one place.

### 7. [nit] `anchorFinalizedBlock` uses `null` to mean "the anchor itself is finalized", and the name hides that
- **File:Line** — `packages/beacon-node/src/chain/forkChoice/index.ts:259-266, 331` (native) and `:409, 496` (classic)
- **Principle** — Explicit over implicit; meaningful names
- **Current** — In the native function, `anchorFinalizedBlock === null` stands in for `isFinalizedState` (`:265`, `:331`), while `:375-377` still test `isFinalizedState` directly, so one condition is spelled two ways. The name "anchor finalized block" reads backwards when it is `null` exactly because the anchor *is* the finalized block. The comment at `:259` has to explain this. In the classic function, a summary `anchorFinalizedBlock` (returned by `getFinalizedBlock`) and a `finalizedBlock: ProtoBlock` sit next to each other, two similar names for different things.
- **Suggested** — Give the return type a name (e.g. `type FinalizedAncestor = {slot; parentRoot; dependentRoots}`) and call the variable `finalizedAncestor` ("the finalized block as an ancestor of an unfinalized anchor"). `null` then plainly means "no finalized ancestor", and the comment at `:259` can go. Possibly rename `getFinalizedBlock` to `readFinalizedAncestor` to match.
- **Why** — Readers no longer need to work out that the null check and the flag mean the same thing, and TypeScript narrowing still works.

### 8. [nit] The inline comment in `getFinalizedBlock` is hard to parse
- **File:Line** — `packages/beacon-node/src/chain/forkChoice/index.ts:589` ("getDependentRoot returns the parent root of a block at the first slot of the epoch it looks before")
- **Principle** — Keep only clear rationale
- **Current** — The reason (the finalized block's real parent root is needed because `getDependentRoot` can return it) is buried in a sentence that needs several readings.
- **Suggested** — "getDependentRoot returns this when the finalized block starts the epoch it looks back to". Or drop it; the JSDoc above already says the parent root matters.
- **Why** — A rationale comment only helps if it reads faster than the code.

### 9. [nit] Test readability in `checkpointSync.test.ts`
- **File:Line** — `packages/beacon-node/test/unit/chain/forkChoice/checkpointSync.test.ts:327, 347, 409, 413, 493/599, 520/615/637`
- **Principle** — Avoid magic numbers; express values consistently; DRY; avoid positional boolean flags
- **Current**
  - Each case writes its inputs in terms of the preset (`anchorSlot: 6 * SLOTS_PER_EPOCH + 2`) but its expected values as literals that assume the mainnet preset (`[128, ...range(129, 194)]`). One expression even mixes both: `range(SLOTS_PER_HISTORICAL_ROOT + 5 * SLOTS_PER_EPOCH - 1, SLOTS_PER_HISTORICAL_ROOT + 290)` (290 = 9·32 + 2). To check an expected value, the reader has to convert units by hand. The test only passes because `test/unit` runs with `LODESTAR_PRESET=mainnet`.
  - `:409` refers to "the epoch A-3 checkpoint", but `A` is never defined in this file (it comes from the issue text).
  - The `rootAt` slot-encoding helper is written twice (`:493`, `:599`).
  - `initialize(undefined, anchorState, false)` (`:520`, `:615`, `:637`) skips a positional default with `undefined` and passes a bare boolean.
- **Suggested** — Pick one style per table, preferably `SLOTS_PER_EPOCH`-based (e.g. `range(4 * SLOTS_PER_EPOCH + 1, 6 * SLOTS_PER_EPOCH + 2)`), or literals with a one-line note that they assume mainnet. Write "the anchor epoch minus 3" instead of "A-3". Move `rootAt` to one file-level helper. Change the test helper to `initialize({anchorState, isFinalizedState: false})`.
- **Why** — These tables are the main record of a subtle invariant. Reviewers should be able to check each expected row without converting units.

### 10. [nit] The ancestor limit is written as a bare formula in TypeScript, and the Zig comment doesn't show where 6 epochs comes from
- **File:Line** — `bindings/test/forkChoice.test.ts:129` (`6 * SLOTS_PER_EPOCH + 3`), `bindings/src/fork-choice.d.ts:150`, `src/fork_choice/store.zig:353-356`
- **Principle** — Named constants over magic numbers; document where a limit comes from
- **Current** — The Zig test now uses `store_mod.MAX_ANCHOR_ANCESTORS + 1`, which is good. The TS test hides "the limit + 1" in `6 * SLOTS_PER_EPOCH + 3`. The Zig doc comment is one long sentence. Its nested clause ("at most 3 epochs before the anchor state's epoch") is ambiguous, and it states "at most 6 epochs of blocks" without showing how that follows from the TS window logic.
- **Suggested** — In the TS test, use `const MAX_ANCHOR_ANCESTORS = 6 * SLOTS_PER_EPOCH + 2;` and `length: MAX_ANCHOR_ANCESTORS + 1`. Better, export the constant from the bindings, as `BLS_VERIFIER_MAX_BATCH_SIZE` and `COMMITTEE_PUBKEYS_MAX_ENTRIES` already are, and refer to it in the d.ts. Split the Zig doc into: what the ancestors are; where the window starts (previous dependent root of the checkpoint 3 epochs before the anchor state's epoch); and why that is at most 6 epochs (about 2 epochs up to that checkpoint's block, plus 4 epochs from the checkpoint to the anchor). Then add "+2 for the finalized and justified blocks".
- **Why** — The limit couples TS code that produces the list to Zig code that rejects it. If someone widens the TS window, the native path fails at startup with `TooManyAnchorAncestors`. Showing how the limit is derived next to it makes that coupling visible.

---

## Categories with no findings
- **Lodestar conventions**:
  - Logging still uses metadata objects.
  - No new metrics.
  - New helpers have explicit parameter and return types.
  - No default exports.
  - The `throw Error(...)` was moved, not introduced (it existed before this PR).
- **Function design**: the new helpers (`withGenesisRoot`, `isInBlockRoots`, `getAncestorTargetRoot`, `getLowestAnchorAncestorSlot`) are small and each does one job. The main issue is the duplicated caller loops (finding 1).
- **Defensive coding**: none in this lens.
- **`packages/fork-choice/src/forkChoice/{forkChoice,nativeForkChoice}.ts`**: only removes the TODOs that this PR resolves. No findings.
- **`src/fork_choice/store_test.zig`**: now uses `MAX_ANCHOR_ANCESTORS + 1`. No findings.
- **`nativeUnfinalizedAnchor.test.ts`**: No findings. Its comments state the skipped-slot convention the test data depends on.
- **Comments that should stay**: the `withGenesisRoot` JSDoc, the spec citation on `isInBlockRoots`, the `weigh_justification_and_finalization` reason for the `- 3`, and the per-case test comments that name the checkpoint block's slot (e.g. "The epoch 5 checkpoint block is at slot 159…").
