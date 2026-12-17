# Review Findings — review-bugs — 11076

Reviewer: review-bugs
Reviewed commit: 9c6b76b51a349548589d0d253136f82e15630b3f
Generated at: 2026-12-17 16:21 UTC

## Must-fix

### 1. `packages/beacon-node/src/chain/validation/block.ts:108` — REJECT overrides a block-topic IGNORE

**Bug:** EIP-8560 §Blocks requires REJECT **unless an IGNORE condition applies**. The new throw runs before the unknown-parent (129), invalid-parent-execution (135, 155) and unknown-parent-payload (147) checks. With an unseen, correctly signed Gloas proposal and an oversized proof, I reproduced `REJECT:SLASHING_LIMIT_EXCEEDED` both for an unknown parent and for a known parent with an unseen payload. The same calls without the limit returned `IGNORE:PARENT_BLOCK_UNKNOWN` and `IGNORE:PARENT_PAYLOAD_UNKNOWN`. The new test in `packages/beacon-node/test/unit/chain/validation/block.test.ts:93` actually asserts REJECT with the null parent lookup configured at line 55.

**Impact:** The relay receives the standard block rejection penalty instead of no penalty. This also bypasses unknown-parent handling.

**Fix:** Put the limit check after the parent and payload IGNORE checks, before the remaining block validity checks. Give the rejection test a known valid parent and payload; add separate IGNORE cases for unknown parent and missing payload. Retain the independent import guard.

### 2. `packages/beacon-node/src/chain/options.ts:45` — omitting the optional flag disables validation but not proposal or range filtering

**Bug:** `limitAttesterSlashingIndices?: boolean` permits a programmatic `BeaconNode.init` caller to omit this field. Unlike CLI startup, this path passes chain options through without merging defaults. `packages/beacon-node/src/chain/chain.ts:347` stores the supplied options directly. The truthiness checks in `chain/blocks/verifyBlock.ts:67`, `chain/validation/block.ts:104`, `chain/validation/attesterSlashing.ts:34` and `sync/utils/downloadByRoot.ts:307` all treat omission as opt-out. In contrast, the pool constructor at `chain/opPools/opPool.ts:75` and range validator at `sync/utils/downloadByRange.ts:660` default the same undefined value to true.

**Impact:** Without an explicit opt-out the same node refuses an oversized Gloas block by range but lets it through the limit check on direct import. In isolated checks with the option omitted, import reached state regeneration and the otherwise-valid standalone proof passed validation, exactly as with explicit false. This violates §Configuration. The normal CLI default is not affected.

**Fix:** Normalize once in the chain constructor, e.g. `this.opts = {...opts, limitAttesterSlashingIndices: opts.limitAttesterSlashingIndices ?? true}`, and pass the normalized value to the pool. Test omitted, true and false on a programmatically constructed chain.

### 3. `packages/beacon-node/src/chain/validation/attesterSlashing.ts:35` — a wall-clock correction reverses standalone activation

**Bug:** §Activation selects the current **store** epoch. The guard reads `chain.clock.currentSlot`, which returns the wall-clock slot even when time steps backwards. The store advances via `chain/chain.ts:1963` and does not rewind. With Gloas at slot 32, advancing the clock 31 → 32 → 31 left the store at 32. The validator ignored an oversized proof at 32, then accepted it on the final read with otherwise successful validation.

**Impact:** After a backward clock adjustment across activation, oversized standalone proofs again reach fork choice and the API broadcast path while the store is already in Gloas.

**Fix:** Use `chain.config.getForkName(chain.forkChoice.getTime())` for the activation guard. Preserve the clock tick before reading store time if needed for lazy clock advancement. Test store slot 32 with wall slot 31, confirming IGNORE before seen-cache or BLS work.

## Should-fix

### 4. `packages/beacon-node/src/chain/opPools/opPool.ts:312` — a pre-fork aggregate blocks a usable API replacement

**Bug:** A Fulu proof with lists `[0,1]` and `[0]` records validator 0 in `attesterSlashingIndexes` (228). At Gloas, selection skips that proof, but the permanent seen set still reports validator 0 as covered. An API submission of a valid `[0]` / `[0]` proof then fails with `ALREADY_EXISTS` at `packages/beacon-node/src/chain/validation/attesterSlashing.ts:46`. I reproduced that result and an empty proposal selection. The new production test inserts replacements directly, bypassing validation.

**Impact:** A node running through activation cannot accept the usable proof via the pool API or select it for its own blocks. A node restarted after activation skips the old proof on restore (104–110) and accepts the replacement.

**Fix:** Distinguish validator coverage by limit-compliant proofs from historical gossip sightings. For API deduplication under active enforcement, allow a fully validated replacement when only oversized proofs cover the index. Preserve the gossip topic's prior-seen rule. Exercise Fulu insertion → Gloas API validation → proposal selection in one test.

## Nits

No findings.

## Other checks

No additional findings for either-list length comparisons, per-block slot activation during import/sync, first-check ordering for oversized standalone gossip, explicit CLI opt-out, or persistence of rejected block roots across restart. The by-root ban set is in memory. The cap is centralized at `packages/beacon-node/src/chain/opPools/utils.ts:10`; changing it takes one production constant plus updating boundary fixtures and the CLI description.

Verification: read-only review of the pinned checkout and isolated Node runs of extracted TypeScript functions with stubbed dependencies, including a simulated clock correction using the Lodestar clock class. No full repository test suite was run.
