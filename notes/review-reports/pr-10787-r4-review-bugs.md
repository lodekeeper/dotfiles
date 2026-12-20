Reviewer: review-bugs
Reviewed commit: e4f67bd4ab625852728df756d41d8392704fb394

**Medium — A still-syncing FULL payload is reported as non-optimistic on the newly served slot path.** For a strict finalized Gloas ancestor not yet archived, the slot fallback now succeeds instead of returning 404. If its matching canonical FULL node has ExecutionStatus.Syncing, blocks/utils.ts:81–83 discards that status. blocks/index.ts:1100,1243–1247 and debug/index.ts:178–182 then serve the envelope, blobs and columns with executionOptimistic: false solely because payloadFinalized is true. The archiver explicitly supports still-optimistic FULL ancestors (archiveBlocks.ts:365–367,391). Retain the matching canonical variant from the EMPTY check and use its FULL execution status for these responses; test a syncing FULL ancestor by slot. The beacon block's default variant reports the parent payload, so it cannot substitute here.

Otherwise the draft holds: the last commit only shortens JSDoc, the archive retry and default-variant fallback look sound, and matching EMPTY ancestors are rejected without applying that rule to the checkpoint. Static review only; no tests run.
