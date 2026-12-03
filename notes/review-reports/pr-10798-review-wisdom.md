# PR #10798 — maintainability review
Reviewer: review-wisdom
Reviewed commit: 11a1f8895324a5f2044704ed2dcf81e8aa24b5e3
Compared against: f8b731825c24208755f02bfb242425d03f64fffd

Code quality is solid — no significant improvements suggested.

## Scope and evidence

Reviewed the latest changed lines in `packages/builder/src/services/bidder.ts`, `packages/builder/src/services/headTracker.ts`, `packages/builder/test/unit/services/bidder.test.ts` and `packages/builder/test/unit/services/headTracker.test.ts`. Read supporting timing and build interfaces to understand their contracts. No code modifications, tests or GitHub writes performed.

- The named preferred deadline, hard cutoff and minimum build interval are easy to follow without a broader abstraction. Returning null makes the no-more-build-time outcome explicit at each caller.
- Rechecking eligibility after dependent-root resolution documents a meaningful asynchronous boundary. Slot/head checks stay in a short domain helper, and `HeadTracker` supplies only observed state.
- The tests cover the late-preference replay path, normal proposal-slot bidding, the build-interval boundary, head arrival during the build, and latest-head tracking after a decreasing slot. The additional comments generally explain non-obvious timing or race rationale rather than requiring style-only feedback.

## Description follow-up — not an inline code finding

The saved PR description no longer matches the changed behavior: "only until their bid deadline" and "No change if the proposer preferences are known when the payload attributes are emitted" both predate this commit. Mention bidding until the proposal-slot attestation cutoff, the 500 ms minimum build interval, and stopping once the proposal-slot head is observed. No code-style or speculative-refactor findings are proposed.
