# Review Findings — review-devils-advocate — 11463

Reviewer: review-devils-advocate
Reviewed commit: e4bdc6aa6be3e369603f0d90866baa2b47935134
Generated at: 2026-12-30 03:11 UTC

## Devil's Advocate Review

### Overall Assessment
The approach is sound. It removes a false invariant ("the anchor always lies on an epoch boundary", ported from Lighthouse) at its source, and it reuses the target computation Lodestar already applies to every other block. I found no simpler or more spec-faithful path worth switching to.

### What I checked (supports SOUND)
- **Necessity is real, but only for unfinalized starts.** Before the PR, `headBlock.targetRoot = headRoot` (`packages/beacon-node/src/chain/forkChoice/index.ts:452`) made gossip `verifyAttestationTargetRoot` (`chain/validation/attestation.ts:827-845`) **REJECT** valid same-epoch votes for the head that used target = the epoch boundary root. That costs honest peers score right after startup. The same check accepted target = headRoot. With `--unsafeCheckpointState` taken at the head, and the head not at the first slot of its epoch, that covers every vote for the head until the next block is imported. The window is short, but the action is REJECT, not IGNORE.
- **Spec.** In phase0/gloas `validate_on_attestation`, the checks are `assert target.root in store.blocks` and then `get_checkpoint_block` -> `get_ancestor`. On a store built from only the anchor, the spec cannot resolve the anchor's same-epoch target: it walks to `parent_root` and hits a KeyError. After the PR:
  - On the finalized path, the boundary root is not in the proto-array, so `hasBlock(targetRootHex)` (`forkChoice.ts:2139`) returns UNKNOWN_TARGET_ROOT. That matches the spec.
  - On the unfinalized path, the boundary block is inserted as a stand-in ancestor. `get_checkpoint_block` over that store returns exactly what `getBlockTargetRoot` reads from `state.block_roots`.
  - Gloas keeps the same target check. `targetRoot` is a beacon block root and does not depend on the payload, and the PR adds no per-fork branching.
- **Cross-client.**
  - Lighthouse `ProtoArrayForkChoice::new` sets `target_root: finalized_checkpoint.root`, with the same comment Lodestar had. That is only safe there because Lighthouse starts from finalized anchors, where these votes have already expired.
  - Prysm (`beacon-chain/forkchoice/doubly-linked-tree/store.go:126-134`, `:231-233`) leaves `target = nil` for a tree root that is not epoch-aligned, so `TargetRootForEpoch` returns a zero root and the vote is rejected.
  - I considered Prysm's "unknown target -> reject" as an alternative and rejected it, for two reasons. (a) The unfinalized path needs the real root, because the boundary block is in the proto-array. (b) After pruning, Lodestar's proto-array already leaves every new finalized root with a `targetRoot` that points at a pruned block. This PR makes the anchor match that existing behavior instead of adding a sentinel.
- **Fallback.** `getBlockTargetRoot` returns `blockRoot` only when `state.slot > targetSlot + SLOTS_PER_HISTORICAL_ROOT`.
  - For the anchor, that needs about 8192 consecutive empty slots after it.
  - For scanned ancestors, it only affects blocks whose votes expired about 256 epochs ago.
  - In `getDependentRoot` (`forkChoice.ts:1697`), a block that is its own target just takes the `parentRoot` hop. That is slower but still correct, so a sentinel is not worth it.
- **Hidden cost.** The net production diff is small, and it removes the `as ProtoBlock` cast in `initialize`. There is precedent for the `!` marker: #11157 (`refactor(api)!`) shipped in v2.1.0, a minor release, so the breaking marker does not force a major bump.

### Objections (1)

#### 1. The breaking `ProtoArray.initialize` change is invariant cleanup, not part of the fix
- **File:** `packages/fork-choice/src/protoArray/protoArray.ts:150` (also `packages/beacon-node/src/chain/forkChoice/index.ts:161`, `:504`)
- **Severity:** suggestion

**Challenge:** The title and motivation read as if the `!` change fixes the bug, but it changes no observable behavior. `initialize` only ever receives a finalized block: the anchor on the finalized path, or `finalizedBlock` on the unfinalized path. The head block, whose target is the one that matters, goes through `protoArray.onBlock(headBlock, ...)` (`index.ts:543`). The native anchor (`index.ts:298`) never touches `ProtoArray.initialize`.

**Evidence:**
- Take an anchor for finalized epoch E. Its block epoch is at most E, and finalizing E requires clock epoch at least E+2.
- So any same-epoch vote for it fails `targetEpoch + 1 < epochNow` (`forkChoice.ts:2113`) and the block-import gate (`importBlock.ts:219`). The only exception is `AttestationImportOpt.Force`, which only spec tests use.
- The same holds for the unfinalized path's finalized block: block epoch is at most F, and the state epoch is at least F+2.
- Even if such a vote were live, the new target root (the slot 64 root in the example) is not in the single-node proto-array, so `hasBlock(targetRootHex)` (`forkChoice.ts:2139`) rejects it first.
- The only other reader is `getDependentRoot` (`forkChoice.ts:1697`). Neither hop target (the parent before the PR, the boundary root after it) is in the proto-array, so the walk ends the same way either way: through the `finalizedDependentRoots` short-circuit, or the same "No block for root" throw.
- In production, lines 161 and 504 plus the `initialize` change only alter the `target` field in the debug fork choice API (`api/impl/debug/index.ts:115`).

**Counter-proposal:** Keep the change. The old comment is false for every checkpoint whose first slot is missed, and requiring `targetRoot` stops the next caller from inheriting that assumption. But say this in the PR body, for example: "behavior fix: `index.ts:298` and `:452` (unfinalized head, native unfinalized anchor). The `initialize` signature change is a behavior-neutral invariant cleanup." If a stable backport is wanted, split it into a 2-line non-breaking `fix(fork-choice):` and a follow-up `refactor(fork-choice)!:`, because cherry-picking a `!` commit into a patch release is awkward.

**Impact if ignored:** Low. Reviewers may look for a finalized-path behavior change that does not exist, and the release notes will list a breaking change for a fix whose user-facing part is not breaking.

### Verdict
SOUND (no fundamental issues)
