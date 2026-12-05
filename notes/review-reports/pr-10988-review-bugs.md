# PR #10988 — functional correctness review

Reviewer: review-bugs
Reviewed commit: 823177c10a1bd66f6140d2b824bdb694d39865ce

## Findings

No functional bugs found.

## Checked

- Exact-head diff is limited to the three supplied CLI server/handler/test files.
- The production `isInitialized` callback and deferred API read the same live `builderApi` variable. It remains null until `Builder.init` resolves, then is assigned the API created from the enabled builder options. The hook does not capture an obsolete boolean or require re-registering routes after initialization.
- `status` bypasses the initialization check; known non-status routes return the same 503 code/message while unavailable. Unknown routes retain the existing not-found path.
- Fastify 5.12.6's installed source assembles route lifecycle hooks at `preReady`, so registering this hook after the routes does not omit it. Sending the response in `preHandler` stops the endpoint handler, while the existing `onResponse` hook remains applicable. The normal request/validation pipeline before `preHandler` is not bypassed.
- Once initialized, the hook falls through to the existing codecs and API handler. The deferred API's independent 503 fallback remains intact.
- All production and test constructor call sites provide the new required callback. The production API-enabled and API-disabled paths remain consistent.

Reviewed the saved PR description and discussion snapshots; no inline findings or reviews were present in that snapshot. Its automated-review summary was still running, not a clean-review result.

No tests run by this reviewer, no source changes, and no GitHub writes. Parent owns runtime/test verification and current CI reconciliation.
