# Review Findings — review-devils-advocate — 11076

Reviewer: review-devils-advocate
Reviewed commit: 9c6b76b51a349548589d0d253136f82e15630b3f
Generated at: 2026-12-17 16:24 UTC

## Devil's Advocate Review — PR #11076 (EIP-8560 attester slashing limit)

Reviewer: review-devils-advocate
Reviewed commit: 9c6b76b51a349548589d0d253136f82e15630b3f

### Overall Assessment
The enforcement design holds up: it stays outside the state transition, adds one check per entry point, refuses at the API, and skips oversized slashings when packing. It matches Prysm's equivalent PR (#18004) and in one place is stricter than it. The problem is **when** it activates. Hard-wiring activation to `ForkSeq.gloas` turns it on retroactively, one node at a time, on every network that is already past Gloas.

### Objections (ranked)

#### 1. On Sepolia, Hoodi and Plataberget, `ForkSeq.gloas` activation means enforcement starts when each node upgrades, not at a shared epoch (must-fix before this ships in a release that runs on those networks)
**Where:** `packages/beacon-node/src/chain/blocks/verifyBlock.ts:70` (`this.config.getForkSeq(block.message.slot) >= ForkSeq.gloas`). The same gate appears in `validation/block.ts:105`, `validation/attesterSlashing.ts:35`, `opPools/opPool.ts:106` and `:309`, `sync/utils/downloadByRange.ts:727`, and `sync/utils/downloadByRoot.ts:308`.

**Challenge:** The PR follows the EIP's text, "activation epoch = GLOAS_FORK_EPOCH". But this branch's merge base already schedules Gloas everywhere (#11188), and on several live networks that epoch is in the past:
- sepolia `GLOAS_FORK_EPOCH: 353024` → 2026-10-06 13:53 UTC
- hoodi `143616` → 2026-12-15 19:12 UTC (two days ago)
- plataberget `1536` → 2026-08-20
- mainnet `505600` → 2027-01-26 (still ahead, so this is fine)

On the first three networks, an upgraded Lodestar node starts rejecting blocks the moment it restarts. Nodes that are not upgraded, and every other client, keep accepting them. The EIP's own rationale rules this out: "Enforcement starts at an epoch shared by all nodes and **not at the time a node is upgraded**, so that the set of valid blocks changes for all enforcing nodes at the same slot." The author made the same point on this PR (2026-12-14): "enabling this outside of a fork epoch has non zero risk of a chain split".

**Evidence that this will happen, not just could:**
- Xatu `canonical_beacon_block_attester_slashing` for Hoodi in 2026 (data ends 2026-10-28, so post-Gloas blocks are not covered): **474 slashings included, 457 oversized (96%)**.
- Outside the January burst, Feb–Oct had 90 of 97 oversized, spread over 27 distinct days. That is roughly one oversized inclusion every ~10 days.
- Mainnet in 2026: 34 of 34 oversized.
- Today's slashers build proofs from aggregates, which the EIP acknowledges (104 of 118 post-EIP-7549 mainnet slashings would be refused).
- Other clients are not enforcing yet. I found no Lighthouse PR. Prysm #18004 is open and unmerged. I could not search Teku.

So an upgraded Lodestar node on Hoodi can be expected to hit an oversized slashing within days and stall at its parent. That is the "stopped at its parent" outcome from the author's own 70%-control A/B run. Worse, if any oversized slashing has already been included on Hoodi since 2026-12-15, an upgraded node cannot range-sync through that block from any checkpoint before it. The EIP's Backwards Compatibility section ("a node that applied the limit to those blocks could not process the chain from genesis") applies to these networks in full.

**Counter-proposal:** Stop gating on `ForkSeq.gloas`. Gate on a per-network activation epoch read through one helper (see #2):
```ts
// opPools/utils.ts (or wherever the helper lands)
function getAttesterSlashingLimitEpoch(config: ChainForkConfig): Epoch {
  // Networks that were already past Gloas when the limit was introduced need a separately agreed epoch.
  return ATTESTER_SLASHING_LIMIT_EPOCH_OVERRIDES[config.CONFIG_NAME] ?? config.GLOAS_FORK_EPOCH;
}
```
- Set `sepolia`/`hoodi`/`plataberget` to `Infinity` until an epoch is agreed on ACD, then to that epoch.
- Ephemery can stay at `GLOAS_FORK_EPOCH` (0), because its periodic reset re-genesises it.
- In parallel, since the author also wrote the EIP: amend EIP-8560's Activation section to define the epoch for networks already past Gloas.

**Impact if ignored:** The first Lodestar release containing this PR splits Lodestar off Hoodi/Sepolia on the next oversized slashing, and possibly leaves those networks un-syncable from older checkpoints. That is a testnet incident caused by a soft fork that, on those networks, never had a shared activation epoch.

#### 2. The activation rule and the toggle are re-implemented at 7 sites, in four different forms, while both are still being decided on ACD (should-fix)
**Where:** `verifyBlock.ts:67-71`, `validation/block.ts:103-106`, `validation/attesterSlashing.ts:33-36`, `opPool.ts:104-107` and `:307-310`, `downloadByRange.ts:725-728`, `downloadByRoot.ts:306-309`.

**Challenge:** Two things remain open. The cap already changed from 512 to 1 during this PR. Whether activation is at Gloas is still undecided, in the author's words "the details to iron out … is whether we wanna active this at the gloas epoch and what the limit should be".

- **Changing the cap is easy:** one line, `opPools/utils.ts:10` (`const MAX_ATTESTER_SLASHING_INDICES = 1;`).
- **Changing the activation is not:**
  - Each of the 7 sites derives "subject to the limit" separately, in four ways:
    - `getForkSeq(block.slot) >= ForkSeq.gloas`
    - `isForkPostGloas(fork)` using the gossip topic's `fork` argument
    - `isForkPostGloas(getForkName(clock.currentSlot))`
    - `stateFork >= ForkSeq.gloas`
  - The toggle comes from three sources with different defaults:
    - `chain.opts.*`, where undefined means off
    - the `OpPool` constructor parameter, defaulting to `true`
    - the `validateBlockByRangeResponse` parameter, defaulting to `true`

  The EIP defines exactly two activation rules: block-slot epoch for blocks and store epoch for standalone slashings. Moving activation (to an agreed epoch per #1, to Heze, or to never) means 7 coordinated edits. Missing one silently splits behaviour between gossip, import and block production. For example, the node could pack a block that its own import path rejects, or reject on gossip what sync accepts.

**Counter-proposal:** Add two helpers that mirror the EIP's own functions and take the slot explicitly:
```ts
isAttesterSlashingLimitActive(config, enabled: boolean, slot: Slot): boolean      // epoch >= getAttesterSlashingLimitEpoch(config)
isBlockWithinAttesterSlashingLimit(config, enabled: boolean, block: BeaconBlock): boolean  // uses block.slot
```
- Block sites (gossip, `verifyBlocksInEpoch`, by-range, by-root) call the block helper.
- Standalone sites (gossip/API validation, pool load) pass `clock.currentSlot`.
- Packing passes `state.slot`.

After that, both open ACD questions are one-line changes, and the topic-fork vs block-slot derivation question disappears by construction.

**Impact if ignored:** Every ACD decision on activation becomes a 7-site patch under release pressure, about 40 days before mainnet Gloas. The likely failure is one missed site producing exactly the gossip/import/production divergence this PR's tests were written to prevent.

#### 3. The EIP's recovery path is "operators disable enforcement", but every refusal is logged at debug/verbose only (should-fix)
**Where:** `packages/beacon-node/src/sync/unknownBlock.ts:1325` (`this.logger.debug("Downloaded block exceeds the attester slashing limit", ...)`), `validation/block.ts:108`, `verifyBlock.ts:73`, and the flag at `cli/src/options/beaconNodeOptions/chain.ts:277-283`.

**Challenge:** The EIP's Security Considerations accept that a minority of enforcing nodes "stop following the chain until their operators disable enforcement". The flag is this PR's only recovery mechanism, yet nothing an operator would see points to it:
- Gossip refusals surface through the generic debug-level "Gossip block has error".
- Range-sync refusals appear as verbose "Batch process error".
- By-root refusals are logged at debug.
- The flag is `hidden: true`. Most flags in this group are hidden too, so that alone is fine. But together with the debug-level logs, a stalled operator gets neither a message nor a `--help` entry.

**Counter-proposal:**
- Keep the flag hidden if that is meant to discourage casual opt-out.
- Emit one rate-limited `warn` the first time a block is refused for `SLASHING_LIMIT_EXCEEDED`, whether on gossip, during import, or by root. Include slot and root, and name EIP-8560 and `--chain.limitAttesterSlashingIndices=false`.
- The by-root case is the single line at `unknownBlock.ts:1325`. The gossip and import cases can be handled where `SLASHING_LIMIT_EXCEEDED` is thrown.

**Impact if ignored:** During the split scenario the EIP itself describes, Lodestar operators see a stalled node with no actionable message. Recovery then depends on someone reading the code or the EIP.

### Dimensions with no objection
- **Necessity:** No objection. ACD agreed to do this, Prysm (#18004) has a matching default-on PR, and the motivation (forging a 131,072-validator slashing with one recovered key) is concrete.
- **Simpler alternatives / root cause:**
  - Considered putting the rule in `processAttesterSlashing` / `assertValidAttesterSlashing` as a single choke point. Rejected: the EIP says the STF is unchanged, the spec tests would then need a flag inside state-transition, and gossip must IGNORE before seen-cache and BLS work, which the STF cannot express. The PR's choice is the right one.
  - Considered objecting to the extra early checks in `downloadByRange`/`downloadByRoot`, which duplicate the import check in `verifyBlocksInEpoch`. Dropped: they follow the existing `TOO_MANY_KZG_COMMITMENTS` precedent, avoid KZG/column work on batches that are doomed, and banning by root before signature checks is sound because the slashings are part of the block root.
- **Cross-client:**
  - Placement matches Prysm #18004: gossip REJECT after the seen-proposer checks, refusal at import before the STF, IGNORE-first for standalone slashings, skip when packing.
  - Lodestar also refuses at the pool API. Prysm does not, and the EIP requires it ("received by any means other than inside a block … MUST NOT run on_attester_slashing … MUST NOT broadcast").
  - The by-sync policy of not penalizing the serving peer is allowed ("left to the implementation").
- **Spec compliance against each MUST (verified at the head commit):**
  - Blocks are gated by block slot (`verifyBlock`, by-range, by-root). Gossip uses the topic `fork` argument instead; see #2.
  - Standalone slashings are gated by `clock.currentSlot`.
  - Gossip block result is REJECT. It is placed after the future-slot, finalized, already-known and seen-proposer IGNOREs and before the parent-unknown IGNORE. That is compliant, because "MUST be REJECT unless an IGNORE condition applies" puts no constraint on the cases where an IGNORE also applies.
  - The `attester_slashing` IGNORE is the first statement of `validateAttesterSlashing`, ahead of the seen cache and BLS.
  - The API path validates before `insertAttesterSlashing`, `onAttesterSlashing` and `publishAttesterSlashing`.
  - Oversized slashings are skipped when packing, keyed on `stateFork`.
  - Default-on survives CLI parsing: `removeUndefinedRecursive` strips the undefined arg before the default is merged.
  - With the flag off, all 7 sites are disabled, which matches "behaves as if it did not implement this EIP". The remaining gap is activation timing on already-forked networks (#1).

### Verdict
**RECONSIDER.** The enforcement design is sound. The activation gating needs to change before release: use one helper keyed to a per-network activation epoch rather than `ForkSeq.gloas` at seven sites.
