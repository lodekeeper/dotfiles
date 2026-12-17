# Review Findings — reviewer-architect — 11076

Reviewer: reviewer-architect
Reviewed commit: 9c6b76b51a349548589d0d253136f82e15630b3f
Generated at: 2026-12-17 16:19 UTC

## Should-fix — Resolve the slashing policy once at the chain boundary

**Scope:** `packages/beacon-node/src/chain/options.ts:45` (`limitAttesterSlashingIndices?: boolean`) and `packages/beacon-node/src/chain/chain.ts:376` (`new OpPool(config, opts.limitAttesterSlashingIndices)`); block import, gossip/API validation, proposal selection and sync.

**Issue:** The chain exposes an unresolved optional flag to multiple modules, and each interprets it independently. The normal CLI merges the default of `true` from `chain/options.ts:127`, but a programmatic caller can legally omit the option. The chain keeps the supplied options unchanged. With the option omitted:

- `chain/opPools/opPool.ts:75` and `sync/utils/downloadByRange.ts:660` default to `true`.
- `chain/blocks/verifyBlock.ts:67`, `chain/validation/block.ts:104`, `chain/validation/attesterSlashing.ts:34` and `sync/utils/downloadByRoot.ts:307` use truthiness, so `undefined` disables the checks.

**Impact:** On the same node, an otherwise valid oversized Gloas block is refused by range sync but can pass the slashing checks during by-root sync and import. The pool excludes proofs that standalone validation lets through. EIP-8560 §Configuration requires default-on enforcement and §Blocks requires the same validity decision regardless of acquisition path. Adding another consumer should not require choosing which default to reproduce.

**Recommendation:** Normalize `opts.limitAttesterSlashingIndices ?? true` once when constructing the chain, preserving explicit `false`. Give the pool and sync paths that same resolved boolean rather than independent defaults. Keep the shared block predicate in a chain-level validation helper that takes the block slot, leaving each adapter responsible for its own error or gossip action. Test the same post-Gloas proof across paths with the flag omitted and explicitly false.

## Cap change

The numerical threshold is centralized in `packages/beacon-node/src/chain/opPools/utils.ts:10`. A different initial cap requires one production constant change, plus the CLI description at `packages/cli/src/options/beaconNodeOptions/chain.ts:281` and boundary fixtures that assume two indices are oversized.

**Must-fix:** None. **Nit:** None. No other architectural findings.
