# Review Findings — review-wisdom — 11076

Reviewer: review-wisdom
Reviewed commit: 9c6b76b51a349548589d0d253136f82e15630b3f
Generated at: 2026-12-17 16:22 UTC

PR: ChainSafe/lodestar#11076 — feat: limit attester slashings to one attesting index per attestation (EIP-8560)
Scope: clean-code / maintainability only (no bugs, security, config or architecture). Line numbers refer to the head commit.

## Summary

The EIP is small and the PR wires it in tightly. The maintainability cost sits in the wiring around the predicate:
- the "flag on AND post-Gloas AND oversized" rule is hand-written at 7 call sites, using two different fork-check idioms;
- "option not set" means *on* in two places and *off* in four;
- the new error codes are named `SLASHING_LIMIT_EXCEEDED`, which reads like the existing per-block *count* limit;
- the sync-side error handling now has three separate branches on the same error code.

On how easy the cap is to change if ACD moves it: in production code it is a one-line edit (`MAX_ATTESTER_SLASHING_INDICES` in `chain/opPools/utils.ts:10`). The CLI description and about 8 test fixtures also hardcode "1", so they need edits too (finding 6). The activation fork is hardcoded at 7 sites (finding 1).

| # | Severity | Topic |
|---|----------|-------|
| 1 | should-fix | One spec-named helper for the limit and its activation, instead of 7 inline copies |
| 2 | should-fix | One meaning for an unset `limitAttesterSlashingIndices` |
| 3 | should-fix | Error code names that say "attester slashing indices" |
| 4 | should-fix | Label the new gossip conditions and state that the IGNORE check must run first |
| 5 | should-fix | Merge the `DownloadByRootError` handling in `unknownBlock.ts` and state why the peer is not penalized |
| 6 | nit | Export the cap and derive test fixtures and CLI text from it |
| 7 | nit | Add structured context to the new error payloads |
| 8 | nit | Move the import-path check into `verifyBlocksSanityChecks` (or a named helper) |
| 9 | nit | Hoist `fork` in `fetchAndValidateBlock` |
| 10 | nit | Test clarity: positive assertion, domain wording, no boolean positional params |

---

## 1. One spec-named helper for the limit and its activation — should-fix

**File:Line**
- `packages/beacon-node/src/chain/opPools/utils.ts:12` (`exceedsAttesterSlashingLimit`)
- Call sites:
  - `chain/blocks/verifyBlock.ts:67-76`
  - `chain/validation/block.ts:103-109`
  - `chain/validation/attesterSlashing.ts:33-39`
  - `chain/opPools/opPool.ts:104-110` and `:307-313`
  - `sync/utils/downloadByRange.ts:725-731`
  - `sync/utils/downloadByRoot.ts:306-317`

**Principle:** DRY / single source of truth. Mirror spec function names.

**Current:** Each site rebuilds the same three-part condition by hand:

```ts
<flag> && <post-Gloas check> && block.message.body.attesterSlashings.some(exceedsAttesterSlashingLimit)
```

The post-Gloas check uses two idioms:
- `config.getForkSeq(slot) >= ForkSeq.gloas` or `stateFork >= ForkSeq.gloas` in `verifyBlock.ts` and `opPool.ts`;
- `isForkPostGloas(fork)` in `block.ts`, `attesterSlashing.ts`, `downloadByRange.ts` and `downloadByRoot.ts`.

The predicate also has the opposite polarity to the spec's `is_attester_slashing_within_limit` / `is_block_within_attester_slashing_limit`, and the block-level function has no equivalent at all.

**Suggested:** Define the EIP once, with the spec's names, and have every site call it:

```ts
/** https://eips.ethereum.org/EIPS/eip-8560#constants */
export const MAX_ATTESTER_SLASHING_INDICES = 1;

/** https://eips.ethereum.org/EIPS/eip-8560#limit */
export function isAttesterSlashingWithinLimit(slashing: AttesterSlashing): boolean {
  return (
    slashing.attestation1.attestingIndices.length <= MAX_ATTESTER_SLASHING_INDICES &&
    slashing.attestation2.attestingIndices.length <= MAX_ATTESTER_SLASHING_INDICES
  );
}

/** https://eips.ethereum.org/EIPS/eip-8560#limit */
export function isBlockWithinAttesterSlashingLimit(block: BeaconBlock): boolean {
  return block.body.attesterSlashings.every(isAttesterSlashingWithinLimit);
}

/** https://eips.ethereum.org/EIPS/eip-8560#activation */
export function isAttesterSlashingLimitActive(config: ChainForkConfig, enabled: boolean, slot: Slot): boolean {
  return enabled && isForkPostGloas(config.getForkName(slot));
}
```

Each call site then reads like the spec:

```ts
if (isAttesterSlashingLimitActive(config, enabled, slot) && !isBlockWithinAttesterSlashingLimit(block)) {
  // throw
}
```

For the standalone path, pass `chain.clock.currentSlot`. For block production, pass `state.slot`.

These functions are now called from `chain/validation`, `chain/blocks` and `sync/`, so they no longer belong in `chain/opPools/utils.ts`. Putting them in a small module of their own (for example `chain/validation/attesterSlashingLimit.ts`) keeps `sync/` from importing op-pool internals.

**Why:**
- Reviewers can check one function against the EIP text instead of seven inline expressions.
- Changing the activation epoch or fork is a one-line edit.
- Mixing `ForkSeq` comparisons with `isForkPostX` guards for the same rule invites drift.
- Lodestar already names helpers after spec functions (`getAttesterSlashableIndices`, `isSlashableValidator`), so these names make cross-referencing straightforward.

---

## 2. One meaning for an unset `limitAttesterSlashingIndices` — should-fix

**File:Line**
- Treated as **on** when unset:
  - `chain/opPools/opPool.ts:75` (`private readonly limitAttesterSlashingIndices = true`)
  - `sync/utils/downloadByRange.ts:660` (`limitAttesterSlashingIndices = true`)
  - fed by optional props at `downloadByRange.ts:81` and `:465` (`limitAttesterSlashingIndices?: boolean`)
- Treated as **off** when unset (`chain.opts.limitAttesterSlashingIndices && ...`):
  - `verifyBlock.ts:67`, `block.ts:104`, `attesterSlashing.ts:34`, `downloadByRoot.ts:307`
- The canonical default lives in `chain/options.ts:127`.

**Principle:** Explicit over implicit. Keep one source of truth for defaults.

**Current:** The default `true` is written in three places. An `opts` object without the key gives mixed behaviour:
- `new OpPool(config, undefined)` enforces the limit;
- `validateBlockByRangeResponse(..., undefined)` enforces it;
- gossip, import and by-root download do not.

The PR's own tests rely on this: `opts: {}` in `gossipValidatorFn.test.ts` and `downloadByRoot.test.ts`.

This also differs from the neighbouring opt-out. `disableProposerSlashings` (`options.ts:43`) is named so that falsy is the default, and is read as `=== true`. `graffitiAppend` is default-on and is read as `=== false` (`util/graffiti.ts:112`).

**Suggested:** Choose one of these:
- **(a)** Make the parameter required where it is threaded through. Use `limitAttesterSlashingIndices: boolean` in `DownloadAndCacheByRangeProps` and in the `validateResponses` props. Drop the `= true` parameter defaults. Pass an options object to the `OpPool` constructor (`new OpPool(config, {limitAttesterSlashingIndices})`). That also removes the bare `true`/`false` arguments at `opPool.test.ts:286, 329, 341, 359`.
- **(b)** Read the option the way the existing default-on flag is read: `chain.opts.limitAttesterSlashingIndices !== false`. Do it in one place, for example inside `isAttesterSlashingLimitActive` from finding 1, so no call site has to remember.

**Why:** A safety default that depends on which entry point a caller uses tends to be found only after it has gone wrong. With one rule for "unset", tests, embedders and future call sites all get the default the spec requires ("MUST be enabled by default") without having to think about it.

---

## 3. Error code names that say "attester slashing indices" — should-fix

**File:Line**
- `chain/errors/blockError.ts:58` (`SLASHING_LIMIT_EXCEEDED = "BLOCK_ERROR_SLASHING_LIMIT_EXCEEDED"`)
- `sync/utils/downloadByRange.ts:1068`
- `sync/utils/downloadByRoot.ts:461`
- For comparison: `chain/errors/attesterSlashingError.ts:5` (`TOO_MANY_INDICES`)

**Principle:** Meaningful, unambiguous names, consistent across related types.

**Current:** "Slashing limit" already means something else in this codebase: the per-block *count* limits `MAX_ATTESTER_SLASHINGS` / `MAX_ATTESTER_SLASHINGS_ELECTRA`, which `opPool.ts` uses a few lines below the new check. The name also does not say whether proposer or attester slashings are meant. The standalone path uses the clearer `TOO_MANY_INDICES`, so one rule has two different names.

**Suggested:** Use one name that describes the rule, for example `ATTESTER_SLASHING_TOO_MANY_INDICES`:
- `"BLOCK_ERROR_ATTESTER_SLASHING_TOO_MANY_INDICES"`
- `"DOWNLOAD_BY_RANGE_ERROR_ATTESTER_SLASHING_TOO_MANY_INDICES"`
- `"DOWNLOAD_BY_ROOT_ERROR_ATTESTER_SLASHING_TOO_MANY_INDICES"`

**Why:** These strings are emitted as metric labels (`syncRange.downloadByRange.error{code}`, `blockInputSync.downloadByRoot.error{code}`) and in logs. An operator who sees `SLASHING_LIMIT_EXCEEDED` around the Gloas fork will look in the wrong place. Labels are cheap to rename now and expensive once dashboards depend on them.

---

## 4. Label the new gossip conditions and state that the IGNORE check must run first — should-fix

**File:Line**
- `chain/validation/attesterSlashing.ts:33`
- `chain/validation/block.ts:103`

**Principle:** Consistent structure. Comments should record non-obvious invariants.

**Current:** Every other condition in both validators starts with its spec text (`// [IGNORE] At least one index in the intersection ...`, `// [REJECT] The current finalized_checkpoint is an ancestor ...`). The two new conditions have no label.

The attester-slashing check also depends on an ordering the code does not express. The EIP requires it to run "before every other condition of the topic", and in particular before `hasSeenAttesterSlashing` and before signature verification. A later refactor that adds a cheap check at the top of the function, or moves the seen-cache lookup up, would silently break that.

**Suggested:**

```ts
// [IGNORE] (EIP-8560) Neither attestation lists more than MAX_ATTESTER_SLASHING_INDICES indices.
// Must be evaluated before every other condition, in particular before the seen-index cache and BLS verification.
```

```ts
// [REJECT] (EIP-8560) Every attester slashing in the block is within the limit
```

**Why:** These files are read as a checklist against the p2p spec, and Lodestar reviewers ask for exact spec citations on consensus-relevant checks. A labelled condition that states its ordering constraint is easy to audit and hard to reorder by accident. The existing unit test checks the ordering, but a test does not explain the reason for it.

---

## 5. Merge the `DownloadByRootError` handling in `unknownBlock.ts` and state why the peer is not penalized — should-fix

**File:Line**
- `sync/unknownBlock.ts:1318-1329`: new `switch`. The `TOO_MANY_KZG_COMMITMENTS` branch at `:1331-1340` stays a separate `if` on the same `res.err instanceof DownloadByRootError` check.
- `sync/unknownBlock.ts:2192-2197`: new `throw e` branch. A second `throw e` branch follows at `:2207-2210`, and the report list sits at `:2199-2205`.

**Principle:** Straightforward control flow. Write down non-obvious rationale.

**Current:**
- **Result handler.** The new `switch` covers two codes. A third code with the same outcome (log, then `removeAndBanAllDescendants(block, DroppedItemReason.invalidBlock)`) stays in its own `if` just below. The two "block content is invalid" outcomes also differ in a way nothing explains: the KZG branch increments `blockInputSync.downloadedBlocksError` and the new branch does not.
- **`fetchBlockInput` catch.** The decision for one error code is now spread over three conditionals:
  - throw without reporting: `BELOW_FINALIZED_SLOT`, `SLASHING_LIMIT_EXCEEDED`;
  - report: a list of codes;
  - throw after reporting: `TOO_MANY_KZG_COMMITMENTS`.

  The existing comment "The block matched the requested root, so every peer would serve the same invalid block" applies equally to the new code, but it sits next to the KZG branch. Why the new code must *not* penalize the peer (the peer may run with the limit disabled; the EIP leaves penalties to the implementation) appears only in a test name in `batch.test.ts`.

**Suggested:** Use one `switch (errorCode)` in each place, grouped by outcome, with the reason on each group:

```ts
switch (errorCode) {
  // Local import policy (EIP-8560), not a peer fault: a peer with the limit disabled serves this block honestly.
  // The block matches the requested root, so retrying other peers is pointless.
  case DownloadByRootErrorCode.ATTESTER_SLASHING_TOO_MANY_INDICES:
  case DownloadByRootErrorCode.BELOW_FINALIZED_SLOT:
    throw e;
  // The block matched the requested root, so every peer would serve the same invalid block
  case DownloadByRootErrorCode.TOO_MANY_KZG_COMMITMENTS:
    this.network.reportPeer(peerId, PeerAction.LowToleranceError, errorCode);
    throw e;
  case DownloadByRootErrorCode.MISMATCH_BLOCK_ROOT:
  case DownloadByRootErrorCode.PROPOSAL_SIGNATURE_INVALID:
  case DownloadByRootErrorCode.UNKNOWN_PROPOSER:
    this.network.reportPeer(peerId, PeerAction.LowToleranceError, errorCode);
}
excludedPeers.add(peerId);
```

In the result handler, add `TOO_MANY_KZG_COMMITMENTS` as a case in the new `switch`. Then either increment `downloadedBlocksError` in both content-invalid cases, or add a comment explaining why the new case does not.

**Why:** Peer-scoring policy is easy to get subtly wrong and hard to see in review when it is spread across separate `if`s. With one `switch` per site, the next error code has one obvious place to go and one comment to read, and accidental differences such as the metric show up immediately.

---

## 6. Export the cap and derive test fixtures and CLI text from it — nit

**File:Line**
- `chain/opPools/utils.ts:10` (module-private constant)
- `packages/cli/src/options/beaconNodeOptions/chain.ts:281` ("...with more than one index in either attestation...")
- Test fixtures that hardcode `[0, 1]` as oversized and `[0]` as allowed:
  - `verifyBlock.test.ts:41, 70`
  - `opPool.test.ts:302` (plus the test name "includes a single index")
  - `attesterSlashing.test.ts:43`
  - `block.test.ts:90`
  - `unknownBlock.test.ts:1514`
  - `downloadByRoot.test.ts:158`
  - the `count: 1/2` table in `downloadByRange.test.ts`

**Principle:** No magic numbers. Derive values from the single named constant.

**Current:** The production change for a new cap is one line, but the value "1" is also spelled out in user-facing text and in every fixture. If ACD raised the cap to 2, every rejection test would start failing because `[0, 1]` becomes valid, and each one would need a manual rewrite.

**Suggested:**
- Export `MAX_ATTESTER_SLASHING_INDICES`.
- Build fixtures from it: `const oversized = Array.from({length: MAX_ATTESTER_SLASHING_INDICES + 1}, (_, i) => i)`.
- Phrase the CLI description without the number ("with more attesting indices than allowed in either attestation"), or interpolate the constant.

**Why:** A spec parameter that may still change should be edited in one place, with tests that follow it automatically. This PR is a likely case for that.

---

## 7. Add structured context to the new error payloads — nit

**File:Line**
- `chain/errors/blockError.ts:142` (`| {code: BlockErrorCode.SLASHING_LIMIT_EXCEEDED}`)
- `chain/errors/attesterSlashingError.ts:11` (`| {code: AttesterSlashingErrorCode.TOO_MANY_INDICES}`)

**Principle:** Structured, self-describing errors (Lodestar logs error `type` objects as metadata).

**Current:** Both payloads carry only the code. The neighbouring limit error `TOO_MANY_KZG_COMMITMENTS` carries `count` and `limit`, so its log line says what was exceeded and by how much.

**Suggested:** Add the lengths and the limit, plus the index of the offending slashing for blocks:
- `{code; attestation1Indices: number; attestation2Indices: number; limit: number}`
- for blocks, also `{slashingIndex: number}`

**Why:** When nodes start rejecting blocks at the fork, a log line such as `attestation1Indices=347 limit=1` points straight at the source (old slasher software, or a deliberate test) without anyone decoding SSZ.

---

## 8. Move the import-path check into `verifyBlocksSanityChecks` (or a named helper) — nit

**File:Line:** `chain/blocks/verifyBlock.ts:67-76`

**Principle:** Cohesion. Functions should keep to one level of abstraction.

**Current:** `verifyBlocksInEpoch` coordinates prestate regen, DA, signatures, the state transition and the EL. It now opens with a second inline per-block loop that runs a cheap check with no state access.

`verifyBlocksSanityChecks` already exists for exactly this purpose. Its doc says "early cheap sanity checks on the block before running the full state transition". It already has `config` and `opts: IChainOptions`, and already loops over every block with `throw new BlockError(block, …)` for `BLACKLISTED_BLOCK`, `FUTURE_SLOT` and similar.

**Suggested:** Add the check to that loop just before `relevantBlocks.push(blockInput)`, which keeps today's "relevant blocks only" behaviour. Alternatively, extract an `assertBlocksWithinAttesterSlashingLimit(blocks)` helper and call it from `verifyBlocksInEpoch`.

**Why:** Each pipeline stage keeps one job, and the next person looking for "where do we cheaply reject a block on import" finds every such rule in one place.

---

## 9. Hoist `fork` in `fetchAndValidateBlock` — nit

**File:Line:** `sync/utils/downloadByRoot.ts:308` (`isForkPostGloas(config.getForkName(slot))`). `const fork = config.getForkName(slot)` follows at `:327`.

**Principle:** Compute once and name it. Keep sibling functions the same shape.

**Current:** The fork is computed inline for the new check and again 19 lines later for the KZG check. `validateBlockByRangeResponse` computes `fork` once and uses it for both checks.

**Suggested:** Move `const fork = config.getForkName(slot);` above the new check and use it in both places.

**Why:** It is a small change, but it keeps the two download validators with the same structure, so later changes can be made to both side by side.

---

## 10. Test clarity — nit

- **`test/unit/chain/blocks/verifyBlock.test.ts:83`: positive assertion.**
  - **Current:** `.rejects.not.toMatchObject({type: {code: SLASHING_LIMIT_EXCEEDED}})` passes on *any* other rejection. Here the rejection is incidental: the auto-mocked `regen.getPreState` returns `undefined`, so `.catch` throws a `TypeError`.
  - **Suggested:** Use `chain.regen.getPreState.mockRejectedValue(new Error("stop"))` and assert `.rejects.toMatchObject({type: {code: BlockErrorCode.PRESTATE_MISSING}})`.
  - **Why:** The test then fails for the right reason if behaviour changes, not because of how the mock happens to be wired.
- **Test names use the wrong term.** `verifyBlock.test.ts:32` says "oversized attestations" and `opPool.test.ts:355` says "propose an oversized attestation". The EIP's term is "oversized attester slashing", and an attestation itself is never limited. Use the domain term so test names grep cleanly alongside the code.
- **`test/unit/sync/unknownBlock.test.ts:1332`: positional parameters.**
  - **Current:** `setupSignatureTest` now takes four positional parameters, and calls read `setupSignatureTest(new Map(), 0, true, gloasConfig)`. The new `limitAttesterSlashingIndices = false` default also differs from the production default, which is unnecessary: the existing callers serve phase0 blocks, which the limit never affects.
  - **Suggested:** Use an options object, `setupSignatureTest(servedBlocks, {finalizedSlot, config, limitAttesterSlashingIndices})`, defaulting to `defaultChainOptions`.

---

## Categories with no findings

- **Lodestar conventions:**
  - new log calls use metadata objects (`logCtx`);
  - only named exports;
  - relative imports keep `.js`;
  - errors use the typed `LodestarError` code unions, with no string matching;
  - no new Prometheus metrics, so unit suffixes do not apply.
- **Comments:** the new comments add information. The EIP link on the constant, the `IChainOptions` JSDoc, and the conformance-test comments (which follow the existing `maxSkipSlots` pattern) are all useful. None just restate the code.
- **Function design / guard clauses:** apart from items 5 and 8, the new checks are flat early-throw guards at sensible points.
- **Defensive coding:** nothing beyond item 2.
