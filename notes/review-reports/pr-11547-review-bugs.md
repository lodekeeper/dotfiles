# Review Findings — review-bugs — 11547

Reviewer: review-bugs
Reviewed commit: fbb93588e00205335d132338cba212580093814b
Generated at: 2026-12-30 11:59 UTC

## No findings

No functional bugs found.

TypeScript and Zig both exclude invalid nodes before adding vote weight to ancestors. In a mixed Gloas TypeScript fixture, invalidating FULL reduced support from 4,800 to 2,400 ETH for both balance sources. EMPTY and PENDING still counted. The block fell below the unchanged 3,630 ETH threshold. The adversarial budget and matching FFG target score stayed unchanged, consistent with consensus-specs v1.7.3. FULL votes gave no empty-slot discount to a child extending EMPTY.

All 47 targeted TypeScript tests passed. On the base commit, only the invalidated FULL case failed among the three new cases. All 64 tests in the existing Zig fork-choice binary passed, including both new regressions.
