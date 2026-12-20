# Lodestar PR 10787 — API response contract
Reviewer: review-security
Reviewed commit: e4f67bd4ab625852728df756d41d8392704fb394

No material findings in the six-file diff from c40284b755327384733af610175e68a8e699f4d1. The head commit only shortens JSDoc.

The fallback keeps finalized beacon blocks available **by slot** before archival, preserves fork-choice optimism, and rejects mismatched slots. For a strict finalized Gloas ancestor whose canonical root matches and payload status is EMPTY, the envelope, blobs, and debug columns handlers return 404. The checkpoint's own payload remains unfinalized and outside this guard. Root lookup itself is unchanged; the API tests mock block resolution.

Static review only; no tests run.
