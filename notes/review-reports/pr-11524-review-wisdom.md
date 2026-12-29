# Review Findings — review-wisdom — 11524

Reviewer: review-wisdom
Reviewed commit: dc580f94998bb112ef4008c3b67cc2db52c75748
Generated at: 2026-12-29 11:33 UTC

## Summary

The fix is well-contained. The remembered set is bounded by the TS prune point, `rememberPruned` reserves before it mutates, and a pruned vote reuses the existing slot-only `NO_BLOCK` message that `distinct_votes.remap` already produces. The findings below are about maintainability: two of them (1, 6) are should-fix, the rest are suggestions. Only finding 1 changes any observable result, and only which error variant is returned in two edge cases (see its trade-off note).

## Findings

### 1. should-fix: `src/fork_choice/store.zig:1307-1342`: one spec function, two copies

- **Principle:** DRY / single source of truth for consensus rules.
- **Current:** `validatePrunedVote` re-implements the second half of `validateOnAttestation`: the future-block check, the three Gloas index/payload asserts (1317-1321 vs 1333-1336) and the checkpoint comparison. The spec rule "target unknown is reported before block unknown" is also written twice, with different predicates: the conditional `return if (self.hasBlock(target.root)) error.UnknownAttestationBlock else error.UnknownAttestationTarget;` (1309) plus 1313 for live blocks, and `hasBlock or pruned_blocks.contains` (1330) for pruned ones.
- **Suggested:** keep one linear function in spec assertion order, and put the live/pruned difference in a single lookup that returns what the checks need:

```zig
const VotedBlock = struct { slot: Slot, payload_known: bool, checkpoint_root: ?Root };

fn votedBlock(self: *const Store, root: Root, epoch: Epoch) ?VotedBlock {
    if (self.blockIndex(root)) |block| {
        const checkpoint = self.getCheckpointBlock(block, epoch);
        return .{
            .slot = self.blockSlot(block),
            .payload_known = self.isPayloadKnown(block),
            .checkpoint_root = if (checkpoint) |index| self.blockRoot(index) else null,
        };
    }
    const pruned = self.pruned_blocks.get(root) orelse return null;
    return .{
        .slot = pruned.slot,
        .payload_known = pruned.payload_known,
        .checkpoint_root = if (epoch > computeEpochAtSlot(pruned.slot)) root else pruned.target_root,
    };
}

// validateOnAttestation, after the epoch/slot check:
if (!self.hasBlock(target.root) and !self.pruned_blocks.contains(target.root)) return error.UnknownAttestationTarget;
const voted = self.votedBlock(data.beacon_block_root, target.epoch) orelse return error.UnknownAttestationBlock;
if (voted.slot > data.slot) return error.AttestationForFutureBlock;
if (self.config.forkSeq(data.slot).gte(.gloas)) {
    if (data.index != 0 and data.index != 1) return error.InvalidAttestationIndex;
    if (voted.slot == data.slot and data.index != 0) return error.SameSlotFullVote;
    if (data.index == 1 and !voted.payload_known) return error.AttestationPayloadNotVerified;
}
const checkpoint_root = voted.checkpoint_root orelse return error.AttestationTargetNotInChain;
if (!std.mem.eql(u8, &checkpoint_root, &target.root)) return error.AttestationTargetNotInChain;
```

- **Why:** `validate_on_attestation` changes by fork (Gloas just added three asserts). With two copies, the next spec change has to land twice. If one copy is missed, only pruned votes diverge, and that path has the least test coverage. The single version reads top to bottom like the spec and drops the conditional-error expression. Valid votes do the same work as today.
- **Trade-off:** sharing the target check means a target in `pruned_blocks` also passes it for a live block. That is closer to the spec, where such a target is still in `store.blocks`, and the vote is still rejected. The only change is the error in two edge cases: a live block with a pruned target gives `AttestationTargetNotInChain`, and an unknown block with a pruned target gives `UnknownAttestationBlock`. Today both give `UnknownAttestationTarget`. `nativeForkChoice.ts:1971-1980` maps all three to `INVALID_ATTESTATION`, so only the inner code differs. The new test's assertions (`older`, `forgotten`) still hold.

### 2. suggestion: `src/fork_choice/store.zig:1320` and `src/fork_choice/store.zig:2005`: name the "payload known" rule once

- **Principle:** DRY; keep the rationale next to the rule.
- **Current:** `fork.lt(.gloas) or self.isPayloadVerified(block)` is written out twice. Its rationale ("A pre-Gloas block carries its own payload") sits only at the first site. The pruned path only matches the live one if `PrunedBlock.payload_known` stays equal to the live expression.
- **Suggested:**

```zig
/// A pre-Gloas block carries its own payload.
fn isPayloadKnown(self: *const Store, block: BlockIndex) bool {
    return self.blocks.items(.fork)[block].lt(.gloas) or self.isPayloadVerified(block);
}
```

- **Why:** two call sites that must stay identical is where a helper beats inline logic. It also removes the inline comment at 1319.

### 3. suggestion: `src/fork_choice/store.zig:1353`: keep the invariant that `.?` used to assert

- **Principle:** fail fast / assert invariants (AGENTS.md Zig rules).
- **Current:** `self.blockIndex(data.beacon_block_root).?` became `orelse NO_BLOCK`. The old form panicked in safe builds if `validateOnAttestation` ever passed an unknown block. With the new form, such a regression is quietly recorded as a slot-only vote, which takes the validator's weight off its previous block.
- **Suggested:**

```zig
const block = self.blockIndex(data.beacon_block_root) orelse blk: {
    std.debug.assert(self.pruned_blocks.contains(data.beacon_block_root));
    break :blk NO_BLOCK;
};
```

- **Why:** it keeps the contract between validation and application ("validated means live or remembered") checked, and costs nothing on the live-block path.

### 4. suggestion: `src/fork_choice/store.zig:1974-1975`: say what the allocation order guarantees

- **Principle:** document invariants that look incidental but are correctness-critical.
- **Current:** "Only the first step allocates." The doc names two steps (remember, then forget), so "first step" reads as "remember". The allocation is actually the `ensureUnusedCapacity` that runs before both. What matters is that this function reserves before it removes entries, and that `prune` calls it (1928) before its first mutation (`distinct_votes.remap`). Together these mean an OOM leaves the whole store unchanged.
- **Suggested:** copy the wording of `DistinctVotes.compact` (`distinct_votes.zig:82-83`), e.g. "Allocates before changing anything, so a failure leaves `pruned_blocks` unchanged. `prune` must call it before its first mutation."
- **Why:** it stops a later edit from moving the call below `distinct_votes.remap`, or moving the removal loop above the reservation, without anyone noticing.

### 5. suggestion: `src/fork_choice/store.zig:2002`: use `putAssumeCapacityNoClobber`

- **Principle:** assert invariants and match the patterns already in the file.
- **Current:** `putAssumeCapacity` silently overwrites.
- **Suggested:** use `putAssumeCapacityNoClobber`, as `index_by_root` (877, 1949) and `payload_by_hash` (870, 1968) already do.
- **Why:** a dropped root comes from `blocks`. A root in `pruned_blocks` cannot be re-imported, because a dropped block after the finalized one always has a dropped parent. So the two maps never overlap, and `NoClobber` checks that for free in safe builds.

### 6. should-fix: `src/fork_choice/store_test.zig:1819`: one test covers three behaviors, and the trickiest branch never runs

- **Principle:** testability; one behavior per test.
- **Current:** the test is named "replaces the validator's earlier vote", but it also covers "a block imported before the finalized block is not remembered" (1847-1850) and "a later prune forgets entries imported before the new finalized block" (1852-1860). No phase keeps a remembered entry alive through a second prune. After the first prune, `0x20` has `kept_before = 1`. The second prune finalizes index 1, so `0x20` is removed. The re-indexing branch at `store.zig:1986-1989` (`findNone` over `remap`) therefore never runs. The other tests that call `prune` twice return early on the first call (`finalized == 0`), so no Zig test reaches that branch either.
- **Suggested:** split this into focused tests, each named for its behavior. Add one where a remembered block survives a prune (finalize a block imported before it) and a later prune then forgets it. Assert the vote is accepted between the two prunes and refused after the second.
- **Why:** when a phase fails, the test name should point to what broke. The `kept_before` re-indexing is the least obvious arithmetic in the PR, which makes it the likeliest place for an off-by-one. A test also fixes its meaning for future readers.
