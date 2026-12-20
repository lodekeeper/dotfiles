# Lodestar PR #10787 — round 4

Reviewer: review-devils-advocate
Reviewed commit: e4f67bd4ab625852728df756d41d8392704fb394

**Finding (low, functional):** `packages/beacon-node/src/api/impl/beacon/blocks/index.ts:1243` and `packages/beacon-node/src/api/impl/debug/index.ts:178` reject a strict canonical EMPTY ancestor before checking its blob commitment count. For a block with zero commitments, both endpoints previously returned an empty list (assuming sufficient custody for `getBlobs`); the diff makes them return 404 while fork choice retains the EMPTY ancestor and return an empty list again after pruning. No orphaned blobs or columns can be served in this case. Put these two guards in their nonzero-commitment branches and cover zero commitments in the API tests. The envelope guard should remain independent of blob count.

**Draft verdict:** The head commit only shortens the JSDoc. The slot fallback is necessary during archival lag and correctly uses the default summary for the beacon block's optimism (execution history it builds on), while the API guard uses the canonical EMPTY/FULL variant to decide whether to serve the block's own payload. All three callers exempt the finalized checkpoint itself. The root-ID endpoint tests stub block resolution; they establish guard behavior once resolved, not pre-archive root availability. The unchanged root resolver can still miss a strict ancestor before archival.

Static review only; no tests run and no repository files changed.
