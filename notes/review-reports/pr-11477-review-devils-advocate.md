# Review Findings — review-devils-advocate — 11477

Reviewer: review-devils-advocate
Reviewed commit: 855bb38c44f5412b5999c3dcff8f8a3df0d353a0
Generated at: 2026-12-30 06:47 UTC

## Devil's Advocate Review

### Overall Assessment
The approach is sound. Turning `executionStatuses()` into a pure read is justified even without the missing-state trigger, and sharing the per-block rule that `compute` already uses is the smallest way to do it. The one real gap: the provider failure it works around still takes out the rest of the slot through the store's own pre-import `getHead()`.

**Necessity.** The motivating trigger is the boosted block's parent state missing from `blockStateCache`. The JS `ForkChoice` treats that as a broken invariant (`packages/fork-choice/src/forkChoice/forkChoice.ts:1783-1791`, "the state is always cached"), so the failure is speculative today. The change still earns its place:
- A getter should not run head selection or call providers in the middle of a mutation.
- The JS `ForkChoice` never computes the head in `onBlock`. Proto-array clients like Lighthouse (per-node `execution_status`) and Prysm (per-node `optimistic`) update status on verdicts and never run head selection to read it.
- The "head invalidated after the status read" path gets 6-8x cheaper.

**Alternatives considered and rejected:**
- *Catch every error in the old binding and return `head_cache.execution`.* It is fully written before `shouldApplyProposerBoost` runs. This is a smaller diff, but it still calls the provider, depends on statement order inside `compute`, and returns stale data if `updateVoteWeights` fails before the first loop.
- *Maintain statuses incrementally in the store (Lighthouse style).* This adds per-node state that must stay correct across the `prune` remap and both verdict walks. Deriving on read reuses the rule `compute` already has.
- *Skip the refresh after `onBlock`.* Not possible: a VALID import marks ancestor payloads valid (`store.zig:1165`, `markChainValid(parent_payload)`).

**Block order.** `writeExecutionStatuses` needs parents before children. `compute` already relies on the same thing ("one pass is enough"). `onBlock` appends. `prune` keeps relative order: `kept` is assigned in increasing `i`, and a block is kept only if `remap[parent] != NO_BLOCK`, so a kept parent always gets the smaller new index. `store.zig:1922` asserts the same invariant for payloads. No new assumption is introduced.

### Objections

#### 1. The fix covers the boosted block's import, but the same missing state still rejects every other block in that slot
- **File:** `src/fork_choice/head.zig:483` (`isHeadWeak` calls `provider.slotCommitteeMembers`); `bindings/test/forkChoice.test.ts:319`
- **Severity:** suggestion (pin it in the test now, fix the root cause as a follow-up)

**Challenge:** The PR removes one caller of head selection. But `Store.importBlock` calls `self.getHead()` before it mutates anything (`store.zig:1139`), because `updateProposerBoostRoot` needs the head. Once boosted block B is in and its parent's state is missing, every further `onBlock` in that slot fails at that `getHead()` (for example a late sibling or an equivocating proposer's second block). The same goes for `updateHead`, `recomputeHeadAfterELInvalidResponse` and the `updateHead` at the end of `onExecutionPayload`. The failure clears only when `onTick` resets the boost.

**Evidence:**
- **Scratch repro.** I ran it against the built mainnet addon from a temp dir outside the checkout, extending the PR's own test. It confirmed the PR behaviour: `executionStatuses()` made zero provider calls. After that, `onBlock(summary(5, parent, 2, {...proposerIndex: 1}))` throws `Missing parent state` and `blockCount` stays 3. After `onTick(slot 3)`, a new block imports again.
- **Spec.** Gloas `is_head_weak` reads `head_state` only for the shuffling:
  ```python
  head_state = store.block_states[head_root]
  ...
  for index in range(get_committee_count_per_slot(head_state, epoch)):
      committee = get_beacon_committee(head_state, head_block.slot, CommitteeIndex(index))
  ```
  (`specrefs/functions.yml:9785-9792`. Izar keeps the same dependency at 9814-9822.)

**Counter-proposal:**
- **In this PR:** add one assertion to the regression test that a sibling `onBlock` at slot 2 throws and leaves `blockCount` unchanged. Also say in the description that the remaining failure covers the rest of the slot, not only explicit head reads, so the "does not make block import atomic" caveat is precise.
- **Follow-up (root-cause fix):** stop needing the parent's block state to get committees. `shouldApplyProposerBoost` reaches `isHeadWeak` only when `slots[parent] + 1 == slot` (`head.zig:465`). So `parent.slot` is in the boosted block's current or previous epoch, and the boosted block's post-state has identical committees. That state is already in `blockStateCache` via `regen.processState` (`importBlock.ts:169`) before step 5 recomputes the head. Two options:
  - (a) `NativeForkChoice.provideSlotCommitteeMembers` falls back to the boosted block's state when the parent's state is missing.
  - (b) Key the provider by shuffling `(epoch, dependentRoot)` and serve it from the beacon-node `ShufflingCache`. The store already has `getShufflingDependentRoot`. (b) also covers `getProposerHead`'s `isHeadWeak(head)`, and Izar's `get_fork_choice_indices` change does not affect it because that reads the justified state, not the head state.
  - Either way, `stateBalanceIncrements` still needs a block state, but only for equivocating members with zero justified increments, which is rare.

**Impact if ignored:** If this ever happens in production, the node still can't import blocks or update its head for the rest of the slot, and a second PR is needed. Likelihood today is low given the cached-parent invariant.

#### 2. The shared helper adds about 2 ns per block to every head computation
- **File:** `src/fork_choice/head.zig:160-171` (helper), `head.zig:210` (call in `compute`)
- **Severity:** suggestion (low priority)

**Challenge:** `compute` hoists `parents`, `forks` and `parent_statuses` once (`head.zig:189-191`). The shared helper instead re-reads `store.blocks.items(...)` three times per block. To the compiler, writes through `exec` may alias the store, so those loads probably can't be hoisted. The PR itself measures head recomputation about 2 ns per block slower.

**Evidence:** The PR's Performance section. At 3200 blocks that is roughly 6-7 µs per `compute` (about 3%), and it grows linearly with tree size, so it gets worse during non-finality on the hottest fork-choice path. At normal tree sizes (80-320 blocks) it is under 1 µs, which is why this is low priority.

**Counter-proposal:** Keep one rule but drop the per-call loads. Either:
- pass the hoisted slices into the helper (`writeBlockExecutionStatuses(store, parents, parent_statuses, forks, exec, index)`), with `writeExecutionStatuses` hoisting them once too; or
- have `compute` call `writeExecutionStatuses(store, exec)` as its own pass before the flags loop, and read `exec` there.

Re-run the same microbenchmark to confirm the 2 ns goes away.

**Impact if ignored:** A small, permanent head-selection regression that scales with the number of unfinalized blocks.

### Verdict
SOUND: no fundamental issues. Objection 1 is a note on scope plus a follow-up, not a blocker.

---
Review note: while I was reviewing, the shared worktree picked up uncommitted edits (not mine) that revert `head.zig` and `bindings/napi/ForkChoice.zig` to the pre-PR code. This review and its line numbers are based on the committed `855bb38c44` (`git show HEAD:...`). The repro observed the PR behaviour (no provider call from `executionStatuses()`), so the addon it loaded contained the PR code. I did not touch the checkout. The scratch files are in `/tmp/da-11477/`.
