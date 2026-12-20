# Lodestar PR 10787 — Round 4

Reviewer: review-wisdom  
Reviewed commit: e4f67bd4ab625852728df756d41d8392704fb394  
Base: c40284b755327384733af610175e68a8e699f4d1

**Verdict: No material findings.** The tip only shortens the JSDoc. The slot lookup prefers archived blocks and falls back to fork choice and the input cache or hot DB, preserving access to finalized beacon blocks before archival. The three Gloas payload-data endpoints return 404 for a matching strict finalized ancestor whose canonical variant is EMPTY; they do not apply that rule to the checkpoint itself.

**Non-blocking test suggestion:** In `packages/beacon-node/test/unit/api/impl/beacon/blocks/executionOptimistic.test.ts:63`, the checkpoint tests vary the FULL lookup but do not make the canonical slot lookup return EMPTY for that same root. An explicit matching EMPTY checkpoint fixture with FULL data still available would protect the exception: the endpoints should still serve the data with `finalized: false`.

Read-only review of the six requested files; tests were not run.
