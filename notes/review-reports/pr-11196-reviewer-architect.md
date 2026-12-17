# Architecture review of [#11196](<https://github.com/ChainSafe/lodestar/pull/11196>)

Reviewer: reviewer-architect
Reviewed commit: bf838ff095909ee07184d7d7014e3b357029e9c1
Generated at: 2026-12-17 16:21 UTC

## Should-fix | Use the same fork rules for reconstructed ancestors

**Scope**

`packages/beacon-node/src/chain/forkChoice/index.ts:527` in the new classic ancestor loop. Compare the finalized seed at line 497 and native construction at lines 345 and 361-362.

**Issue**

The two initializers encode different rules for the same historical block. Classic spreads `...headBlock` into every ancestor. A Gloas head supplies a non-null `parentBlockHash`, so `isGloasBlock` selects the Gloas branch of `ProtoArray.onBlock` even for earlier forks. Native selects the fork from each ancestor's slot, consistent with `src/fork_choice/store.zig:678`.

**Impact**

With 32 slots per epoch, Gloas starting at slot 192, finalized and justified blocks at 128 and 160, an unfinalized anchor at 194 and no skips, both paths reconstruct the same 67 distinct roots. Slot 161 was absent from both paths on the base revision. Classic now creates `PENDING` and `EMPTY` nodes for it, while native creates only `FULL`. This makes the node set exposed by `IForkChoice.forwarditerateAncestorBlocks()` depend on the backend. The shared tests use a phase0 configuration and miss this boundary.

**Recommendation**

Derive one ordered list of distinct ancestors with the fork determined by each resolved slot, including the finalized seed. Set `parentBlockHash` to `null` for pre-Gloas ancestors and keep Gloas parent linkage specific to each backend. Add a case spanning the fork to `packages/beacon-node/test/unit/chain/forkChoice/checkpointSync.test.ts:523` that compares each node's slot, block root and payload status across both implementations.

## Other categories

- **Must-fix and nit** had no findings.
- **Package boundaries, dependency direction, coupling, technology choices, scalability and consensus-spec mapping** had no additional findings.
- **Skipped slots, limited block-root history, the native ancestor limit and finalized startup** had no additional architectural findings.

## Verification

I compared the supplied diff with `origin/unstable...HEAD` and exercised the TypeScript initialization and node construction code in memory with synthetic states and a stubbed native store. The anchor's current and previous dependent roots matched in the cases checked, including the fork boundary. I reviewed the Zig path statically. I did not run the addon or package test suites.
