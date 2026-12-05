# PR 10853 follow-up maintainability review

Reviewer: review-wisdom
Reviewed commit: 3fb01c15d504b06dc5629789f6454101dae8b742
Generated at: 2026-12-05 15:12 UTC

## Verdict

Code quality is solid: no significant improvements suggested. No substantive maintainability or test-fidelity finding in the bounded follow-up.

## Scope and evidence

Compared predecessor `2426cc7d29daccc405dd535971f322920fa3b78c` with exact head `3fb01c15d504b06dc5629789f6454101dae8b742`. Read the wisdom persona, saved metadata/fix patch, current discussion report and the affected bidder/test context. Only these follow-up files are in scope:

- `packages/builder/src/services/bidder.ts`
- `packages/builder/test/unit/services/bidder.test.ts`

No tests were run, no source files edited, no GitHub writes made and no additional agents started. The parent's existing-suite and three-regression-probe execution remains separate evidence; this report does not claim their outcomes.

## Maintainability assessment

- `packages/builder/src/services/bidder.ts:100`: the active-build scan now clearly excludes the incoming build ID. Moving supersession before deduplication is accompanied by a useful invariant comment explaining why an already-submitted variant can still invalidate other work. It does not conflate duplicate suppression with selection-state maintenance.
- `packages/builder/src/services/bidder.ts:109`: pending and active work use parallel, explicit same-slot/same-beacon-parent selection criteria. Clearing obsolete pending entries synchronously before dependent-root lookup establishes the intended selection invariant at the event boundary, without inventing another queue or lifecycle state machine.
- `packages/builder/src/services/bidder.ts:120`: deduplication still returns early for work on the current identity after invalidating only other variants. Existing timing checks, cached current-identity dependent-root handling and generation-safe asynchronous cleanup are retained. The change remains small and local; extracting generic map-management helpers would obscure rather than improve this specific lifecycle rule.

## Test fidelity

- `packages/builder/test/unit/services/bidder.test.ts:399`: the submitted-A, building-B, selected-A-again test drives the public event interface and checks that no extra build starts, only the original bid publishes, and B never enters the ledger. This meaningfully exercises the new scan-before-ledger-deduplication ordering rather than just asserting the loop ran.
- `packages/builder/test/unit/services/bidder.test.ts:491`: the deferred-preferences A-to-B test asserts both the number of preparations and the actual `forkchoiceState.headBlockHash`. That latter assertion matters because a global payload-result stub could otherwise hide which variant was prepared. This is a genuine observable-state regression test, not a private-map assertion.
- `packages/builder/test/unit/services/bidder.test.ts:514`: the deferred dependent-root promise explicitly holds the latest variant at the asynchronous boundary while preference replay occurs. The test verifies that only the latest parent's build is prepared and submitted. This covers the interaction absent from the predecessor's separate cancellation and replay tests.
- The pre-existing repeated-current-identity test at line 244 remains relevant to the new `supersededBuildId !== buildId` condition: a duplicate of the live build must not cancel or restart itself. Late replacement, cutoff rejection and late preference replay tests are unchanged by this follow-up, so the fix does not restore the obsolete normal-deadline policy.

The repository additions directly target the newly combined pending/cancellation behavior and the deduplication ordering. The prior A-to-B-to-A pending sequence is not reproduced verbatim by these three additions, so that exact sequence should be described only through the parent's separate regression evidence. The source now clears other pending variants on each event, addressing the stale insertion-order mechanism identified in the predecessor review without requiring a broader redesign.
