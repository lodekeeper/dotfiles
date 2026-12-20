Reviewer: review-linter
Reviewed commit: e4f67bd4ab625852728df756d41d8392704fb394

No findings in the six-file scope; no material objections to the draft verdict. Relative to d8bcfd301bf15004046fe8f507fbf5fabecc39ef, the head only shortens the helper's JSDoc, preserving its caller precondition and archival rationale.

The canonical-slot fallback keeps finalized beacon blocks available before archival. Separately, the Gloas envelope, blobs, and debug columns endpoints return 404 for a strict finalized ancestor whose root matches the canonical EMPTY variant at that slot. The finalized checkpoint block bypasses that guard.

Static review only; scoped git diff --check passed. No tests run.
