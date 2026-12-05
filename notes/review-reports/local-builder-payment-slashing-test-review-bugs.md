# Attester-slashing builder-payment regression review

Reviewer: review-bugs
Reviewed commit: ad0f676f6f2ddda75f5418c855d8f1789b9c7cef
Review target: uncommitted test diff, 48 inserted lines, only `packages/state-transition/test/unit/block/processParentExecutionPayload.test.ts`.

No functional bugs found. Approved from the bug-review perspective.

- Faithfully ports the single attester-slashing regression from `origin/review-10351-original`, adapting the BLS import to `@lodestar/native/blst` and strengthening the payment assertion to the complete default value.
- The active validator, balance and participation fixture makes index 0 slashable and supports the real Gloas slashing path. Different beacon-block roots with equal target epochs form the conflicting double vote; disabling signatures does not bypass slashability or validator processing.
- The nonzero payment targets proposer 0. The test invokes `processAttesterSlashing`, verifies the validator was actually slashed, commits the view, and checks payment cancellation independently from the unchanged builder balance and empty withdrawal queue.
- Current `processAttesterSlashing` reaches `slashValidator`; its Gloas branch clears pending payments by slashed proposer. The regression detects removal or proposer-only confinement of that clearing, rather than merely testing a helper directly.
- Tracked diff contains no production change and no optional queue tests. Existing two parent-payload tests remain present.

This reviewer read the current diff and closest production code, but performed no tests, source edits, GitHub writes, or further delegation. Parent reports 3/3 file tests passing and an isolated mutation of payment clearing failing the intended assertion, followed by byte-for-byte production-source restoration. Typecheck/lint completion remains the parent's verification gate; no passing claim is made here.
