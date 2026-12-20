# Lodestar PR #10787 — scoped review

Reviewer: review-defender
Reviewed commit: e4f67bd4ab625852728df756d41d8392704fb394

**Verdict:** The tip changes only the JSDoc for `isOrphanedFinalizedPayload`; no behavior changed from its parent. In the broader diff, the slot fallback serves canonical finalized beacon blocks before archival. The three Gloas payload endpoints reject a matching canonical EMPTY strict ancestor without applying the guard to the checkpoint itself. One exception to the draft's implied scope:

- **P2 — Preserve empty blob and column responses for blocks with no commitments.** `packages/beacon-node/src/api/impl/beacon/blocks/index.ts:1243` and `packages/beacon-node/src/api/impl/debug/index.ts:178` reject a matching EMPTY ancestor before checking its blob count. A finalized Gloas block with zero commitments previously returned an empty list (assuming sufficient custody for `getBlobs`); it now returns 404 while the ancestor is retained in fork choice, then returns an empty list again once that entry is pruned. No orphaned blob or column data is served in the zero-commitment branch. Apply the guard only where the endpoint would read sidecars, and add an EMPTY/zero-commitments regression case.

The base-to-head diff is confined to the six listed files; imports reuse existing dependencies, and no manifest or lockfile changed. The new unit cases cover hot/archive/cache lookup, skipped slots, and matching EMPTY/FULL payload behavior; the new payload fixture always has one commitment, so it misses the regression above. `git diff --check` passed. Tests were not run as requested; no repository files were edited and nothing was posted externally.
