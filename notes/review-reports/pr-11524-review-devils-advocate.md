# Review Findings — review-devils-advocate — 11524

Reviewer: review-devils-advocate
Reviewed commit: dc580f94998bb112ef4008c3b67cc2db52c75748
Generated at: 2026-12-29 11:38 UTC

## Devil's Advocate Review

### Overall Assessment
If the gap has to be closed, the fix has the right shape: a side table of dropped roots, where a vote for one becomes a `NO_BLOCK` latest message. But the trigger is narrow enough that closing it is optional. Two parts of the implementation also cost more over time than the gap justifies: the retention rule that copies TS array order, and the second copy of `validate_on_attestation`.

### Objections (max 3, ranked)

#### 1. The gap is narrow, clears itself, and Prysm has the same behavior
- File: `src/fork_choice/store.zig`
- Line: 1307 (pruned branch in `validateOnAttestation`), 1976 (`rememberPruned`)
- Severity: suggestion

**Challenge:** The PR adds a persistent map that is coupled to `prune`, plus a new validation path, for a case that needs a minority split exactly at a finalization boundary. That case causes a temporary weight error on a block that is usually not contested.

**Evidence:** All of these must hold for the new branch to change anything:
1. Block B is imported after the finalized block F and conflicts with it. That means B was imported before F was finalized, because `on_block` rejects non-descendants afterwards (gloas/fork-choice.md:1069-1075).
2. The store finalizes F's epoch `E_F` at the start of `E_F+2` at the earliest. Block attestations only reach fork choice with target epoch in `{current-1, current}` (`packages/beacon-node/src/chain/blocks/importBlock.ts:217-220`, `FORK_CHOICE_ATT_EPOCH_LIMIT = 1`). So the vote for B has target `>= E_F+1`: the validator still had a head conflicting with F a full epoch after F's checkpoint.
3. Once the node has finalized, gossip IGNOREs the vote (phase0/p2p-interface.md:1089, "finalized_checkpoint is an ancestor of the block defined by beacon_block_root"). It can only arrive in a block from a proposer that pooled it before finalizing.
4. The validator's previous vote must be for F or a descendant of F. A previous vote on B's branch or on an ancestor of F is already `NO_BLOCK` after `prune` (`distinct_votes.remap`). So only validators whose votes moved from F's subtree to a conflicting branch are affected.
5. The stale weight on that earlier block X only changes a head decision if X is on a live branch that still competes with a sibling. If X is F, or an ancestor of every live tip, nothing changes.

The stale weight is also temporary. The validator's next accepted vote replaces it, and it stops mattering once finalization passes X's slot, because that prune drops X. The PR's own entries live for a similar window.

Cross-client: Prysm drops every node that competes with the finalized root (`beacon-chain/forkchoice/doubly-linked-tree/store.go:253-256`). It feeds a block attestation to fork choice only when `HasNode(beaconBlockRoot)` (`beacon-chain/blockchain/process_block.go:609-621`), otherwise it goes to the pool. That is the pre-PR Zig behavior, and it runs on mainnet. The native wrapper also lists the aggressive prune as intended spec-following behavior (`nativeForkChoice.ts:157`), and `chain.nativeForkChoice` defaults to `false`.

**Counter-proposal:** Don't add `pruned_blocks`. Document the divergence once in the `prune` doc comment (store.zig:1893-1897), for example: "A later vote for a dropped block is refused, so the validator's previous vote keeps its weight until its next accepted vote or until a prune drops that block. Prysm does the same." Then invert the new test so it pins that behavior. If TS parity in native mode is a hard requirement (for example, a differential run found this), say so in the PR description and take the slimmer form from #2 and #3.

**Impact if ignored:** About 80 more lines in `store.zig`, one more public type, and one more map whose lifetime every future `prune` change has to respect. The only effect shows up during a minority split at a finalization boundary.

#### 2. `kept_before` copies proto-array's array layout, which is not a protocol rule
- File: `src/fork_choice/store.zig`
- Line: 488 (`PrunedBlock.kept_before`), 1980-1990 (entry remap loop in `rememberPruned`)
- Severity: suggestion

**Challenge:** The rule for forgetting an entry is "forget a remembered block at the first prune whose finalized block was imported after it". It exists only so the Store forgets at the same prune where TS's `nodes.slice(finalizedIndex)` drops the block (protoArray.ts:1469-1492). That behavior comes from proto-array storing nodes in import order and slicing at the finalized index. Neither the spec nor TS chose it as a retention policy. Copying it costs a field that indexes into `blocks`, so every prune must remap it: iterate all entries, then a `findNone` scan from `kept_before`. It also brings in the hardest invariant in the PR ("the new index of the next live block is the number of live blocks before it").

**Evidence:** The spec never forgets, so any forgetting rule diverges from it. TS-exact timing differs from a slot-based rule only when import order and slot order disagree around `F_{k+1}`. Example: a dead block D, conflicting with `F_k`, arrives late, after `F_{k+1}` is imported but before `F_k` is finalized. For that to matter, a vote for D has to arrive after prune k+1, which by the bound in #1 means target `>= E_{k+1}+1`. The validator would still be heading a branch that was finalized away epochs earlier. Native fork choice is also meant to replace TS. Once proto-array is gone, "forget it where TS deletes it" has nothing to refer to and will look arbitrary.

**Counter-proposal:** Keep the insertion rule, since it reads `remap` directly at prune time (dropped blocks with index > finalized). Replace the forgetting rule with one that needs no index:
```zig
// in rememberPruned, replacing the kept_before remap
if (pruned.slot <= slots[finalized]) self.pruned_blocks.removeByPtr(entry.key_ptr);
```
and drop `kept_before` from `PrunedBlock`. A simpler option is `clearRetainingCapacity()` at the start of `rememberPruned`, meaning "remembered for one finalization round". Either option removes about 10 lines and one field, and differs from TS only in the corner above.

**Impact if ignored:** Every future change to how `prune` assigns block indices must keep `kept_before` remapping correct as well. The PR's test already needs a second prune just to exercise this.

#### 3. `validatePrunedVote` is a second copy of `validate_on_attestation`
- File: `src/fork_choice/store.zig`
- Line: 1328-1342 (`validatePrunedVote`), 1307-1323 (`validateOnAttestation`)
- Severity: should-fix

**Challenge:** The pruned path re-implements 6 spec checks: target known, future block, `index in [0, 1]`, same-slot `index == 0`, payload verified for `index == 1`, and LMD/FFG target consistency. EIP-7732 added three of these to `validate_on_attestation`. Any heze/izar change to that function now has to land in two Zig functions plus TS. Nothing fails if only one is updated: the Zig spec runner prunes only after all steps (`test/spec/runner/fork_choice.zig:333-339`), the TS runner never prunes (`disableArchiveOnCheckpoint: true`), and only the new unit test reaches this path.

**Evidence:** The `[New in Gloas:EIP7732]` block (gloas/fork-choice.md:937-944) appears at store.zig:1316-1320 and again at 1332-1336. The two target checks are written differently (`getCheckpointBlock(block, target.epoch)` vs `target.epoch > epoch(slot) ? root : target_root`) but are the same rule. `getCheckpointBlock` returns the block itself when `target.epoch > epoch(block.slot)`, and `target.epoch < epoch(block.slot)` is already ruled out by the future-block check. TS already uses the second form for every block (`forkChoice.ts:2173`).

**Counter-proposal:** Resolve the voted root once, then run one check sequence:
```zig
const VotedBlock = union(enum) {
    live: BlockIndex,
    pruned: PrunedBlock,
    // slot(), payloadKnown(), ownEpochTarget(store): ?Root
    // live: ownEpochTarget = root of getCheckpointBlock(i, epoch(slot)), computed only when needed
};
```
In `validateOnAttestation`, use `expected_target = if (target.epoch > epoch(v.slot())) data.beacon_block_root else v.ownEpochTarget(self) orelse return error.AttestationTargetNotInChain`, and use `hasBlock(target.root) or pruned_blocks.contains(target.root)` for both arms. For live votes this gives the same result. A live vote in a later epoch than its block also skips the `getAncestor` walk. `validatePrunedVote` goes away, and `PrunedBlock` stays as the stored form of the `.pruned` arm.

**Impact if ignored:** A future fork that changes attestation validation gets patched in `validateOnAttestation`, the spec tests pass, and the pruned path keeps the old rules without anyone noticing.

### What is sound
- Recording the replacing vote as `NO_BLOCK` with the new slot, instead of keeping dead blocks in `blocks` the way TS does, is the right trade-off. Keeping dead subtrees in `blocks` would break the invariant that everything in `blocks` descends from index 0, and the head and weight code relies on it.
- Not trying to match the spec for blocks that TS also deletes is correct. With `target.root == beacon_block_root` allowed for any later epoch, matching the spec exactly would mean keeping every dropped root forever.

### Verdict
RECONSIDER. Simpler options exist: document the divergence as Prysm effectively does (#1), or keep the fix but drop `kept_before` (#2) and merge the two validators (#3).
