# PR #11421 review: Devil's Advocate

Reviewer: review-devils-advocate
Reviewed commit: 11b5a949fc1ed6e88f5b880381ee7ea29694a157

## Devil's Advocate Review

### Overall Assessment

The approach is sound. Banning the root only after confirming the proposer signature is the smallest correct fix, it matches what Teku and Prysm already do, and letting the state transition decide on generic signature-set errors is smaller and holds up across forks better than typing every throw at its source. One gap is worth closing in this PR: the ban stops at the invalid root, so its descendants keep being downloaded.

### Premise checks (verified against the code)

**Is the problem real?** Yes. Before this PR, each new reference to a CL-invalid root meant one by-root download, a regen and a full STF. When an STF bug splits the network, the minority's attestations and child blocks reference that root continuously. Lighthouse limits this by penalizing the serving peers. Lodestar deliberately does not, because deneb `BeaconBlocksByRoot v2` says "Clients SHOULD include a block in the response as soon as it passes the gossip validation rules". That leaves a ban as the only limit.

**Can a valid block get banned for local reasons?**
- BLS pool failure or verifier closing: the pool rejects and never resolves `false` (`bls/multithread/index.ts:160,422,506`). The `signaturesPromise.catch` waits for the STF and then rethrows the generic error. That error becomes `BEACON_CHAIN_ERROR`, which hits the default branch with no ban. An aborted `QueueError` skips the wait. OK.
- Abort: `ErrorAborted` from the STF loop and aborted queue errors are swallowed in `processBlocks` (`blocks/index.ts:200`) before any classification. Not banned.
- Native `PoolExhausted` / `OutOfMemory`: rethrown raw, so they become `BEACON_CHAIN_ERROR`. Not banned.
- Regen failure: becomes `PRESTATE_MISSING`, which is retried.
- Gloas parent payload variant: the pre-state is always the parent block state. The child carries `parentExecutionRequests`, which are checked against `latestExecutionPayloadBid` in `processParentExecutionPayload`, so the result depends only on the root. A missing parent envelope is `PARENT_PAYLOAD_UNKNOWN`. Not banned.
- EL / DA: these keep their own codes (`EXECUTION_ENGINE_ERROR`, `DATA_UNAVAILABLE`), and the PR test covers them as "retries".
- What's left: any other native error counts as invalid, because `throwStfError` forwards every Zig `@errorName`, e.g. `InvalidState` or `StateCallDepthExceeded` from `acquireState()`. No TS caller releases a view that the STF is using, so this is theoretical. See "Considered, not raised".

**Promise.all ordering in `verifyBlocksInEpoch`:**
- Both fail: `stateTransitionPromise` is itself in `Promise.all` and rejects first. The catch chain then rejects with the same object, and `Promise.all` handles that rejection. The STF error wins and there is no unhandled rejection.
- Signature sets fail with a generic error and the STF passes: the generic error wins, so the block is not banned. Correct.
- Signatures fail with a `BlockError` (bad empty sync aggregate, or an invalid signature): rejects at once, no wait.
- Cost: in a range-sync segment, a local signature-set error now waits for the STF of the whole segment (up to 32 blocks). Before, the segment was aborted at the next block. Rare and bounded, so acceptable.

**Empty sync aggregate vs spec:** `process_sync_aggregate` asserts `eth_fast_aggregate_verify(participant_pubkeys, ...)`. `altair/bls.md:58-66` returns `True` for empty pubkeys only when the signature is `G2_POINT_AT_INFINITY`. Otherwise it falls through to `bls.FastAggregateVerify([], ...)`, which is INVALID because IETF `AggregatePKs` requires n >= 1. The pre-check matches the spec. It repeats the condition already in `getSyncCommitteeSignatureSet` (`processSyncCommittee.ts:105-112`), but the rule has not changed since Altair, so the copy is unlikely to need rework.

**Proposer re-check:** correct, and the cheapest place to do it. BLS signatures are unique per (key, message), so a valid proposer signature pins down the only valid copy of the root. Any remaining failure then depends only on the root. The re-check also covers `disableBlsBatchVerify`, where a `verifyProposer` failure surfaces as `PER_BLOCK_PROCESSING_ERROR`. `removeAllDescendants` prunes `seenBlockInputCache`, so the next reference downloads a fresh copy. Verifying every adopted cached copy up front would add a BLS check to every successful import; this way the cost is paid only on failure.

**What other clients do:**
- Teku: `invalidBlockRoots` is an LRU of 500 (`BeaconChainController.java:1249`). It bans `FAILED_STATE_TRANSITION`, and even `INTERNAL_ERROR` unless it is a `RejectedExecutionException` (`BlockManager.java:322-352`). It extends the ban to children and REJECTs them on gossip (`BlockManager.java:143-148,225-237`).
- Prysm: `badBlockCache` is an LRU of 1000 (`sync/service.go:73`). It bans every STF error except context and execution-request errors (`blockchain/receive_block.go:550-556`). It extends the ban to children (`sync/pending_blocks_queue.go:335-341`, `validate_beacon_blocks.go:124`) and uses the cache in attestation validation.
- Lighthouse: no root ban. It penalizes the serving peers (`MidToleranceError`) and retries up to 4 times per lookup (`block_lookups/mod.rs:62-63,646-683`). A new reference starts a new lookup.

This PR is more cautious than Teku and Prysm: it requires a valid proposer signature, excludes native allocation errors and does not downscore. The one thing both of them do that it does not is extend the ban to children.

### Objections

#### 1. The ban stops at the root, so its descendants are still downloaded

**Challenge:** The reason for banning B (an authentic block that fails the STF is invalid by its root) applies even more strongly to its descendants. A child's root commits to `parent_root`, so no copy of it can ever be valid, whatever its signature. But `removeAndBanAllDescendants` only bans descendants that are already pending when B is banned. A child C that arrives later goes like this:
- By gossip: `onUnknownParent` calls `addByRootHex(B)`, which returns `false`, then `addByBlockInput(C)` (`unknownBlock.ts:367-369`).
- By root: same outcome.
- Either way, C reaches the `"parentBlock"` case of `advancePendingBlock` (`unknownBlock.ts:864-869`), returns `"blocked"` and stays there.

Before this PR, the failed re-download of B called `removeAllDescendants`, which flushed those children each time. Now nothing removes them until:
- `pruneUnresolvedBlocks` ages them out after 2 epochs (about 12.8 min on mainnet), and
- `removeUnresolvedBlock` drops only the block itself, so "its descendants request it again by root" (`unknownBlock.ts:798`).

`prunePendingBlocks` (`unknownBlock.ts:558`) also keeps full block inputs ahead of root-only entries. So under cap pressure the stuck subtree outlives honest unknown roots.

**Evidence:**
- Spec: `phase0/p2p-interface.md:661` and `gloas/p2p-interface.md:610` say `# [REJECT] The block's parent passes validation`, implemented as `raise GossipReject("block's parent is invalid")`. The spec treats descendants of an invalid block as invalid.
- Teku: `propagateInvalidity` bans child roots as `FAILED_DESCENDANT_OF_INVALID_BLOCK`.
- Prysm: `checkIfBlockIsBad` does `if parentIsBad { s.setBadBlock(ctx, blkRoot) }`.
- Lodestar already does this for the operator blacklist (`verifyBlocksSanityChecks.ts:63-66`).
- In a split caused by an STF bug (the case this PR is for), the minority fork attests to its own head every slot. Each new head is a root that is not banned. It gets one by-root download, then gets blocked, then is requested again by its descendants after it ages out. That is the problem this PR fixes, one level down.
- The same gap already exists for `EXECUTION_ENGINE_INVALID` bans, but minority forks happen with CL-invalid blocks, which this PR now bans.

**Counter-proposal:** about 5 lines in `advancePendingBlock`:

```ts
case "parentBlock": {
  if (this.knownBadBlocks.has(missingDependency.rootHex)) {
    this.removeAndBanAllDescendants(pendingBlock, DroppedItemReason.invalidParent);
    return "removed";
  }
  // existing addByRootHex logic
```

- No proposer-signature check is needed, because the child root commits to the banned parent.
- Both callers (`unknownBlock.ts:964-965,1283-1284`) already handle `"removed"`.
- Optionally, add the same check in `onUnknownParent` so the child is never inserted.
- Test: ban B, emit `blockUnknownParent` for a child of B, then expect the child root to be banned and a later `unknownBlockRoot` for the child not to download.

**Impact if ignored:** During a split, the minority chain keeps a share of `pendingBlocks` (cap 100, up to `MAX_PAYLOAD_SIZE` per gossip peer) for 2 epochs at a time and keeps being downloaded by root. Honest root-only entries are evicted first. This likely needs a follow-up PR the first time a devnet splits on an STF bug.

#### 2. `BLACKLISTED_BLOCK` needs neither the proposer check nor a copy in `knownBadBlocks` (minor)

**Challenge:** The comment that justifies the proposer check ("The root does not commit to the proposer signature ... Another copy of the block may then be valid") does not hold for `BLACKLISTED_BLOCK`. `verifyBlocksSanityChecks.ts:53-66` decides it from `hashTreeRoot(block.message)` and `parentRoot` alone, before any signature or STF work, so every copy fails the same way. Putting it in the group spends one BLS verification per ban for nothing. It also still costs one by-root download per blacklisted root, although the node already knows the answer in `chain.blacklistedBlocks` (node-wide, exposed on `IBeaconChain`, `chain/interface.ts:168`).

**Evidence:** `chain.blacklistedBlocks` is checked before regen, shufflings or BLS, and it already extends to children. `knownBadBlocks` is a 500-entry FIFO. Copying operator-controlled roots into it only duplicates state.

**Counter-proposal:**
- Drop `BLACKLISTED_BLOCK` from the new case group, so it falls through to the default drop.
- Check `this.chain.blacklistedBlocks.has(rootHex)` next to each `knownBadBlocks.has(...)` (`unknownBlock.ts:483,517,611,684`). A private `isKnownBad(rootHex)` keeps those four sites in sync.
- Result: no download and no BLS work for a blacklisted root, and the proposer-signature comment becomes true for every code left in the group.
- If you take #1, check both sets there as well.

**Impact if ignored:** Small. One wasted download and one BLS verification per blacklisted root, and a comment that is wrong for one of the four codes it covers. It only shows up when the operator blacklist is in use.

### Considered, not raised

- **Denylist of native errors** (`verifyBlocksStateTransitionOnly.ts:18`): this fails open over an open-ended set of errors. Every native error except the two allocation codes counts as "invalid", and so do all TS STF errors. I found no reachable path where a valid block gets banned this way, and Teku is more aggressive here. If it ever causes trouble, classify errors at the binding (Zig error sets are closed) instead of adding names to the denylist.
- **The same four codes are listed in two places**: range sync's `isPeerAttributableFailure` (`range/batch.ts:869-893`) and the new case group. If a future fork adds a block-invalid code and BlockInputSync misses it, it falls back to "drop, no ban", which is safe. A shared helper is not worth it now.
- **Range-sync wait cost** after a local signature-set error: covered above. Bounded and rare.

### Verdict

SOUND: no fundamental issues. Extending the ban to descendants (#1) is a small addition that finishes what the PR set out to do. #2 is an optional cleanup.
