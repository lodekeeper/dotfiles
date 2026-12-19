Reviewer: review-bugs
Reviewed commit: da9632de74c80f8dd34a10d654d55a94eceb60f5

**Envelope finding fixed.** Both fork-choice backends walk actual parent variants. The new guard checks the canonical EMPTY variant for the same root before either serialized or object lookup, leaving the finalized checkpoint block and pruned ancestors alone. Both chain comment suggestions landed. The parent's two test logs support the 200 to 404 claim and 29 passing tests (27 PR tests and two local probe cases).

**Remaining concern, static analysis: packages/beacon-node/src/chain/chain.ts:917-918.** The new hot fallback also makes strict pre-checkpoint Gloas blocks available by slot to getDebugDataColumnSidecars and getBlobs. If the canonical chain built EMPTY but columns for the orphaned FULL are still present, the former serves them with finalized: true; the latter does likewise where custody and reconstruction permit. Column lookup merges cache and DB, and archiveBlocks.ts cleans orphaned payload columns only after block migration. The envelope-only guard does not change those consumers. [Prior payload finality work](https://github.com/ChainSafe/lodestar/pull/11144) says these endpoints report payload finality. Verify by reusing the by-slot probe with the debug handler and retained matching sidecar. Do not blanket reject a current checkpoint or a pruned ancestor. Would not approve if this case is confirmed.

**Description:** The first Description bullet and Cost paragraph still describe hot-first lookup. The block lookup uses archive first for finalized slots.
