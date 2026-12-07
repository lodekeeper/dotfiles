# PR 10853 latest merge maintainability review

Reviewer: review-wisdom
Reviewed commit: 59a88c9f57881b6c52375e6591ab22b8724ea0dc
Generated at: 2026-12-07 15:53 UTC

## Verdict

Code quality is solid: no significant improvements suggested. No substantive maintainability or test-fidelity finding in the latest merge resolution.

## Provenance and scope

Reviewed exact merge head `59a88c9f57881b6c52375e6591ab22b8724ea0dc` against approved first parent `3fb01c15d504b06dc5629789f6454101dae8b742` and upstream second parent `7815add7a2bebb3959168cecf3872dbce4f477a3`. Read the wisdom persona, supplied full metadata/discussion, remerge-resolution patch, current affected sources/tests and both parent comparisons.

Observations are confined to the seven allowed builder files: `src/metrics.ts`, `src/services/bidder.ts`, `src/services/executionPayloadBid.ts`, `src/services/payloadOrchestrator.ts`, and their three affected service test files. No tests were run, no source files edited, no GitHub writes made and no additional agents started. The parent owns runtime verification; prior-head approvals or coverage comments are not current-head test evidence.

## Conflict resolution and test fidelity

- `packages/builder/src/services/executionPayloadBid.ts:7`: the merged single input type and direct return adopt the upstream post-inclusion-list-removal contract. They do not retain obsolete fork-specific overloads or a Heze-only branch whose sole responsibility was adding inclusion-list bits. This reduces unnecessary fork handling rather than concealing a separate current validation path.
- `packages/builder/src/services/executionPayloadBid.ts:77`: the feature's prevRandao, timestamp, withdrawal equality and empty-transaction guards survive in one linear validation sequence before bid construction. Comparison with the upstream parent shows those additions explicitly; the remerge did not accidentally choose the upstream side and discard them.
- `packages/builder/test/unit/services/executionPayloadBid.test.ts`: removed cases specifically assert Heze inclusion-list-bit preservation, bit-length validation, the corresponding type requirement and presence/absence across the old input union. Those contracts were removed upstream. Keeping these cases would test obsolete behavior, so their removal is justified rather than lost coverage of a surviving feature.
- The full Gloas bid-content test remains at line 19, prevRandao rejection still covers both Gloas and Heze at line 51, and timestamp, withdrawals, empty-transaction, numeric, slot and parent consistency assertions remain. Removed inclusion-list expectations were not replaced with unconditional passing assertions or weakened error checks.
- `packages/builder/test/unit/services/bidder.test.ts:141`: the previously Gloas-only happy path now covers both Gloas and Heze, matching the upstream parent's already-supported fork behavior. Each case supplies matching fork configuration, payload-source handle and event version, then retains assertions for preparation inputs/timing, publication, bid fields, retained payload and ledger state. This is meaningful acceptance coverage for removing the obsolete Heze guard, not merely a no-throw check.
- `packages/builder/src/services/bidder.ts:265`: passing the retrieved payload through without forcing a Gloas fork is the matching upstream adaptation. The merge does not introduce a new arbitrary fork cast to satisfy the shared bid constructor.

## Previously sensitive integration behavior

The active/pending variant cleanup, cancellation-before-ledger-deduplication ordering and generation-identity guards are unchanged from approved `3fb01c15`. Their observable-state regression tests remain, including the submitted-A/building-B/reselected-A case at bidder test line 408, pending latest-variant replay at line 500 and dependent-root/replay interleaving at line 523. Late replacement, late preference replay and cutoff-overrun cases remain at lines 351, 590 and 666.

`metrics.ts`, `payloadOrchestrator.ts` and `payloadOrchestrator.test.ts` have no changes against that approved parent. The merge therefore does not silently undo the prior cancellation/replay fixes while resolving the independent payload-bid type conflict. No additional generic abstraction, test rewrite or scope redesign is warranted by this maintainability pass.
