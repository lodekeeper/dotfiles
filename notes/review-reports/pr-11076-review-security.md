# Review Findings — review-security — 11076

Reviewer: review-security
Reviewed commit: 9c6b76b51a349548589d0d253136f82e15630b3f
Generated at: 2026-12-17 16:33 UTC

# PR #11076 security review: EIP-8560 attester slashing limit

Scope: robustness of the new validation and peer handling against untrusted network input. Line numbers refer to the head checkout `/home/openclaw/lodestar-review-11076`.

## Summary

| # | Severity | Area | Short |
|---|----------|------|-------|
| F1 | should-fix (Low–Medium) | range / by-root peer scoring | Unsigned, made-up oversized blocks now fail sync requests with no peer penalty. Before this PR the same block was penalized as INVALID_SIGNATURE / PROPOSAL_SIGNATURE_INVALID. |
| F2 | should-fix (Low) | op pool / standalone gossip | Oversized proofs pooled before Gloas are never pruned after activation. Their indices stay in the seen set, so compliant single-index proofs for the same validators are IGNOREd as ALREADY_EXISTS. |
| F3 | should-fix (spec MUST, Low) | beacon_block gossip ordering | The REJECT is evaluated before the parent / parent-payload / parent-invalid IGNORE conditions, but the EIP says REJECT applies only "unless an IGNORE condition of the topic applies". |
| F4 | nit (Low) | option defaults | Some sites treat an undefined option as "enforce" and others as "don't enforce". A chain built without `defaultChainOptions` therefore enforces in range sync and proposals but not on gossip, by-root or import. |
| F5 | nit | CLI help | The opt-out help text doesn't say that the node's own proposals may become invalid for enforcing nodes. |

Categories with no findings are listed under "Clean" with the reasoning.

---

## F1: sync paths let peers serve made-up oversized blocks without penalty (should-fix, Low–Medium)

**Where**
- `packages/beacon-node/src/sync/utils/downloadByRange.ts:725-731`: `throw new DownloadByRangeError({code: DownloadByRangeErrorCode.SLASHING_LIMIT_EXCEEDED, slot});`
- `packages/beacon-node/src/sync/utils/downloadByRoot.ts:306-317`: the limit check sits before the proposer-signature block.
- `packages/beacon-node/src/sync/unknownBlock.ts:2192-2196` rethrows before the `LowToleranceError` branch, and `:1324-1326` calls `removeAndBanAllDescendants` without reporting the peer.
- `packages/beacon-node/src/chain/blocks/verifyBlock.ts:67-76`: the processing-time error falls into the non-attributable default of `isPeerAttributableFailure`, which the new `batch.test.ts` case asserts.

**Vulnerability**: CWE-693 (protection mechanism failure). This is a peer-accountability regression on untrusted req/resp input.

**Evidence**
All three checks run before the proposer signature is verified. The PR tests assert `verifySignatureSets` is not called. None of the resulting errors maps to a peer penalty:
- **Range sync.** `SLASHING_LIMIT_EXCEEDED` is not in the `reportPeer` switch in `sync/range/chain.ts` (~L620-634). Its neighbour `TOO_MANY_KZG_COMMITMENTS` is. The only effect is `batch.downloadingError(peer)`. After `MAX_BATCH_DOWNLOAD_ATTEMPTS` (5), `shouldReportPeerOnBatchError(MAX_DOWNLOAD_ATTEMPTS)` returns `null`.
- **By-root sync.** The error is rethrown at `unknownBlock.ts:2194`, before the `MISMATCH_BLOCK_ROOT / PROPOSAL_SIGNATURE_INVALID / UNKNOWN_PROPOSER / TOO_MANY_KZG_COMMITMENTS → LowToleranceError` branch, and then banned with no report.
- **Before this PR**, the same made-up block got a penalty:
  - Range: it reached processing and failed `INVALID_SIGNATURE`, which is peer-attributable, so the peer got `LowToleranceError` after 3 attempts.
  - By-root: it failed `PROPOSAL_SIGNATURE_INVALID`, which gives `LowToleranceError` and excludes the peer.

  The PR turns a penalized misbehaviour into an unpenalized one. The cheapest way to fail a sync request is now penalty-free.

**Attack vector**
- **Range.** A peer advertises a Gloas finalized or head target. It answers each `BeaconBlocksByRange` with one block it made itself, at any Gloas slot in the range, carrying a 2-index attester slashing. This needs no key, no valid signature and no parent linkage. Every attempt fails the batch at zero score cost.
  - The peer balancer only skips failed peers for that batch (`peerBalancer.ts:123-128`). Each Sybil can therefore fail each batch once for free. Enough Sybils push batches to `MAX_DOWNLOAD_ATTEMPTS` and kill the `SyncChain`, which is re-created on the next status and fails again.
  - Finalized sync is otherwise deliberately strict (`chain.ts` penalizes `MISSING_COLUMNS` and similar in Finalized mode).
- **By-root.** An attacker gossips messages that reference made-up roots. `NetworkProcessor.searchUnknownBlock` emits `unknownBlockRoot` with the gossiping peer as a preferred source. The attacker then serves an unsigned oversized block whose root matches. The root is banned and the peer is not penalized.
  - Repeating this churns `knownBadBlocks`, which is capped at 500 with FIFO eviction via `pruneSetToMax`. That evicts roots banned for real reasons, and they get re-downloaded later.

The thread rationale was "a sync peer only answers our request with the exact root/range we asked for". That holds for blocks the proposer actually signed. It doesn't hold for made-up blocks, and by-range content is chosen entirely by the peer.

**Mitigation** (keeps the "don't blame honest non-enforcing peers" intent)
- **By-root** (`downloadByRoot.ts:306`): when the limit check fails, verify the proposer signature before throwing. That is one BLS op, at most once per root since the root is banned afterwards.
  - Signature invalid, or `proposerIndex >= pubkeyCache.size`: report `LowToleranceError` and still ban, because the body is bound to the root.
  - Signature valid: keep the current behaviour (ban, no report).
  - Implementation: carry e.g. `validSignature: boolean` on the error and branch at `unknownBlock.ts:1324` / `:2194`.
- **Range** (`range.ts`, `RangeSync.downloadByRange`): on `SLASHING_LIMIT_EXCEEDED`, verify the offending block's proposer signature. Use the same pattern as the existing `signatureMismatch` handling at `range.ts:316-321`, which calls `verifyBlockProposerSignature`. Report `LowToleranceError` if the signature is invalid or the proposer unknown.
  - Minimum alternative: add the code to the Finalized-sync penalty switch in `sync/range/chain.ts`.
- **Tests**: split the new `batch.test.ts` and `unknownBlock.test.ts` cases into signed and unsigned variants.

---

## F2: pre-Gloas oversized pool entries block compliant slashings after activation (should-fix, Low)

**Where**
- `packages/beacon-node/src/chain/opPools/opPool.ts:306-313`: the `continue` comes before the `verifiedDomains` delete at :314-317.
- `packages/beacon-node/src/chain/validation/attesterSlashing.ts:46`: `chain.opPool.hasSeenAttesterSlashing(intersectingIndices)`.
- `packages/beacon-node/src/chain/opPools/opPool.ts:69`, `:228`: `attesterSlashingIndexes` is never pruned.

**Vulnerability**: CWE-664 (improper control of a resource through its lifetime). The stale seen-state lets equivocators evade slashing.

**Evidence**
- `insertAttesterSlashing` adds every intersecting index to `attesterSlashingIndexes`, and nothing ever removes them.
- Take a proof received in the last Fulu epoch that was not included before the fork. With `MAX_ATTESTER_SLASHINGS_ELECTRA = 1` per block, a backlog at the boundary is plausible in a mass-equivocation event.
  - After Gloas, `getSlashingsAndExits` skips it via `continue` before the domain-mismatch delete.
  - `pruneAttesterSlashings` only drops it once all its validators have exited, which cannot happen because it is never included.
  - So it stays for the whole process lifetime. After a restart, `fromPersisted` drops it (`opPool.ts:104-110`).
- Meanwhile a compliant `[v]/[v]` proof for any `v` in that intersection hits `hasSeenAttesterSlashing`. The result is `IGNORE ALREADY_EXISTS` on gossip and an error on the pool API. The proof is never pooled, never proposed and never relayed by this node.
- The EIP puts the size check first "because it has to run before the checks that record the validators as seen". The intent is that oversized proofs must not shadow compliant ones, but pre-activation proofs still do.
- The new op-pool test ("skips either oversized list in a Gloas … block and includes a single index") calls `insertAttesterSlashing` directly and bypasses validation. Through gossip, its third proof (`[0]/[0]`) would be IGNOREd.

**Attack vector / impact**: equivocating validators covered by a leftover oversized proof are not slashed by Lodestar proposers. Lodestar nodes also don't relay the compliant proof until they restart. There is no consensus split.

**Mitigation**
- When the limit applies (flag on and fork ≥ gloas), delete oversized entries instead of `continue`.
- Rebuild `attesterSlashingIndexes` from the remaining entries, or make `hasSeenAttesterSlashing` consider only within-limit entries after activation.
- `pruneAll` is a natural hook because it runs on finalization: if the flag is on and the head state fork ≥ gloas, drop oversized entries and rebuild the set.
- Add a test that goes through `validateGossipAttesterSlashing` before and after the fork.

---

## F3: beacon_block REJECT pre-empts parent IGNORE conditions (should-fix for EIP conformance, Low security impact)

**Where**: `packages/beacon-node/src/chain/validation/block.ts:103-109`.

The check runs before these IGNOREs:
- `PARENT_BLOCK_UNKNOWN` (:129, and the regen fallback at :264)
- `PARENT_EXECUTION_INVALID` (:136, :156)
- `PARENT_PAYLOAD_UNKNOWN` (:148)
- the post-signature `REPEAT_PROPOSAL` re-check at the end of the function

**Evidence**: EIP-8560 §Blocks says "On the beacon_block topic, the validation result MUST be REJECT unless an IGNORE condition of the topic applies." Lodestar currently REJECTs an oversized block whose parent or parent payload it hasn't seen, or whose parent is execution-invalid. That costs the relaying peer gossipsub P4 plus the −10 block-gossip report, where the EIP requires IGNORE. The future-slot, finalized-slot, already-known and first-proposal IGNOREs are correctly evaluated first.

**Impact**: small.
- Honest enforcing nodes never relay such a block, so the penalty lands only on non-enforcing relayers. Those are penalized anyway once the parent is known.
- The current ordering also helps against DoS. It keeps oversized blocks out of the unknown-parent branch in `gossipHandlers.ts`, which verifies the proposer signature, calls `seenBlockProposers.add` and emits `blockUnknownParent`.

**Mitigation** (pick one)
- (a) Preferred, since the PR author is also the EIP author: amend the EIP to allow the REJECT before the parent-related IGNORE conditions, because the limit does not depend on the parent. Also add a comment here citing that.
- (b) Compute `oversized` early. At each parent IGNORE site, throw IGNORE with `SLASHING_LIMIT_EXCEEDED` rather than a `PARENT_*` code. That way the gossip handler does not queue the block, add it to `seenBlockProposers` or emit `blockUnknownParent`. Throw REJECT only after those gates.

---

## F4: inconsistent behaviour when `limitAttesterSlashingIndices` is undefined (nit, Low)

**Where**
- Truthy checks, where undefined means no enforcement:
  - `chain/validation/block.ts:104`
  - `chain/validation/attesterSlashing.ts:34`
  - `chain/blocks/verifyBlock.ts:67`
  - `sync/utils/downloadByRoot.ts:307`
- Defaults where undefined means enforcement:
  - `chain/opPools/opPool.ts:75` (`= true`)
  - `sync/utils/downloadByRange.ts:660` (`= true`)
- `sync/range/range.ts:293` forwards a possibly undefined value.

**Evidence / impact**: production nodes are fine because the CLI merges `defaultChainOptions` after `removeUndefinedRecursive`. Programmatic embedders and tests that build `IChainOptions` without defaults get a node that:
- refuses oversized blocks in range sync but accepts them on gossip, by-root and import;
- skips them in proposals.

That also breaks the EIP's "enabled by default" for most paths. The maintainer already asked for default-true on `OpPool` for safety.

**Fix**: use `chain.opts.limitAttesterSlashingIndices !== false` at the four truthy sites, or make the field required in `IChainOptions`.

---

## F5: CLI help understates opt-out consequences (nit)

**Where**: `packages/cli/src/options/beaconNodeOptions/chain.ts:281`, "A node that disables this accepts blocks that other nodes reject."

**Evidence**: with the flag off, `OpPool.getSlashingsAndExits` also includes oversized proofs in this node's own post-Gloas proposals (`opPool.ts:306-313` is bypassed). Enforcing nodes REJECT such a block on gossip and refuse to import it, so the proposal is orphaned. This matches the EIP's "behaves as if it did not implement this EIP", but operators should know about it.

**Fix**: append something like "…and may propose blocks that nodes enforcing the limit reject."

---

## Clean (checked, no findings)

### attester_slashing gossip result and ordering
- The limit check is the first statement of `validateAttesterSlashing` (`attesterSlashing.ts:33-39`). It runs before `hasSeenAttesterSlashing` (the seen set), `assertValidAttesterSlashing` and BLS. The result is IGNORE, so there is no penalty.
- `gossipHandlers.ts:1017-1025` runs `insertAttesterSlashing`, `forkChoice.onAttesterSlashing` and the event only after validation succeeds. A thrown IGNORE therefore means no on_attester_slashing and no forwarding.
- The pool API (`api/impl/beacon/pool/index.ts:199-213`) shares the function, so the request fails before insert, onAttesterSlashing or publish.
- Activation is by `clock.currentSlot`, which equals `get_current_store_epoch`.
- The IGNORE also removes the 131k-key aggregation and BLS cost that oversized spam used to trigger.

### Coverage of every entry path, with the right activation epoch
- **Gossip block**: `block.ts:103`. It uses the topic fork rather than `computeEpochAtSlot(block.slot)`, which is equivalent for any block that decodes and hashes under its slot's fork types.
- **API publish**: gossip mode goes through `validateGossipBlock`, consensus modes through `verifyBlocksInEpoch`. Locally produced blocks rely on the op-pool skip, and `blockProductionCache` is keyed by a root that commits the body.
- **Import**: `processBlocks → verifyBlocksInEpoch` is the only caller of `importBlock`. The check at `verifyBlock.ts:67-76` runs per block slot, before regen, BLS and the EL, and is not gated by any `skip*` or `validProposerSignature` option. It also covers the gossip REPEAT_PROPOSAL sibling import and `BlockInputSync.processReadyBlock`.
- **Range sync**: download-time check plus the import check.
- **By-root sync**: the check runs after `MISMATCH_BLOCK_ROOT` and `BELOW_FINALIZED_SLOT` and before signature verification and column requests, plus the import check.
- **Op pool load**: uses the clock slot (`opPool.ts:104-110`).
- **Block production**: uses `stateFork` from `state.slot`, which is the block slot (`opPool.ts:306-313`).
- **Pre-Gloas blocks imported after the fork**: `importBlock` still runs `onAttesterSlashing` for them, which is correct per "a block from an earlier epoch is never subject to the limit".
- An oversized in-block proof after Gloas never reaches `forkChoice.onAttesterSlashing`, because import fails first.

### Unbounded work or memory from bans and retries
- The check is a length comparison over at most 1 slashing (Electra and later) and runs before any expensive step.
- On range, by-root and gossip, the check runs before caching, so oversized blocks never enter `seenBlockInputCache`.
- By-root has no retries across peers, bans the root, and the ban set is capped by `MAX_KNOWN_BAD_BLOCKS = 500`.
  - The ban is bound to the root and happens only after the root match, so an attacker cannot get an honest root banned.
  - The churn and eviction concern is covered in F1.
- Range retries are bounded at 5 download attempts per batch.
- A processing-time `SLASHING_LIMIT_EXCEEDED` in `BlockInputSync` goes through `removeAllDescendants`, so there is no retry loop.
- Memory held by stale pool entries is bounded by pre-fork traffic (F2).

### Divergence between enforcing and non-enforcing nodes
- The flag turns off all seven sites.
- Bans, caches and seen sets are in memory only, and the flag needs a restart. "Including for blocks it rejected earlier" therefore holds. `persistInvalidSszValue` is debug-only and never read back.
- Honest enforcing peers never relay or serve an oversized post-Gloas block:
  - REJECT happens before `seenBlockProposers` and caching.
  - `getSerializedBlockByRoot` only serves fork-choice or archived blocks.
- So the gossip REJECT, and the "BadGossipBlock" report when importing a REPEAT_PROPOSAL sibling fails, only penalize non-enforcing relayers, as the EIP intends.
- The only unintended divergences are F2 and F4.

### How easy it is to change the cap
- A single module-private constant (`opPools/utils.ts:10`) sits behind one helper used at all seven sites, so changing the value is a one-line change. Caveats:
  - Tests hardcode `[0, 1]` as oversized and `[0]` as within the limit, across the verifyBlock, opPool, attesterSlashing, block, downloadByRange, downloadByRoot and unknownBlock tests. A larger cap needs fixture updates. Exporting the constant and building fixtures as `MAX + 1` indices would avoid that.
  - The CLI help at `cli/.../chain.ts:281` says "more than one index".
  - The helper takes no fork, so raising the limit at a later network upgrade (which the EIP's block-invalidity rationale requires) would need a fork-aware value threaded through every site.
