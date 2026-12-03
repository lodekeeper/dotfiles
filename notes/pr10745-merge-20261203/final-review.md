# PR #10745 final merge review

## Verdict

**Approved for the merge resolution. No functional bugs found.** No outstanding source-review blocker. The parent owns test, lint, type and push gates; this approval does not claim that those gates or current-head CI have passed.

## Exact reviewed state

- Worktree: `/tmp/lodestar-pr10745`
- Pre-merge PR head / current `HEAD`: `c4dedd142d5be09fe60c0761dc560a2b57c65c70`
- Merge base: `b6f233b9647ee48517f0fec4d65eed19dc1e723b`
- Incoming / `MERGE_HEAD` / `origin/unstable`: `92f1daa8446c01282bf4eda2d1077a17f9fe9c95`
- Resolved staged tree (`git write-tree`): `e7d1c5ccf2dbc611cb69d24ff3908453e7dc6042`
- No unmerged index entries and no unstaged builder changes at inspection.
- `git diff --cached --check` exited 0 with no output.

Read the mandated bug-hunter persona at `skills/lodestar-review/references/review-bugs.md`. Reviewed staged builder changes against the PR head, remaining builder PR diff against exact incoming unstable, the manual resolution files and relevant auto-merged API/ledger/service test interactions. The earlier complete PR review at `c4dedd1` is not being reissued as a new full-protocol review.

## Preservation and integration findings

1. `builder.ts` keeps PR stale initialization before clock startup and epoch polling through `pollBuilderStatus()`, not through the raw tracker. The wrapper still serializes polls, pins all balance/payment queries to the captured head state root, settles only through that captured head slot after success, and retains per-slot stale recovery. It also keeps upstream proposer-duty prefetch as a separate epoch registration and forwards head events to both trackers. Real clock callbacks run independently, so a pending balance poll does not serialize duties fetching behind it.
2. `bidder.ts` preserves pending-payment and unsettled-ledger deductions, upstream bigint ceiling conversion and the proposal-slot argument. The slot-aware policy still applies subsidies before limits and the collateral check, so a subsidized bid cannot bypass the reduced coverable amount.
3. The previously identified test mismatch is fixed: `builder.test.ts` uses `.mockResolvedValue(true)` for the tracker returning `Promise<boolean>`. The proposer-prefetch mock continues returning void, as its contract requires.
4. Auto-merged ledger publication state is independent of payment settlement. Both fields are initialized, accepted publication does not settle a win, and settlement does not change whether the API can serve a published bid. API selection continues using the exact accepted signed bid; the PR does not introduce a second publication or reveal path.
5. The same head event updates payment-state tracking and proposer-duty invalidation. The upstream proposer tracker, API implementation and published-bid tests remain present. Pending-payment metrics and API metrics coexist. Incoming reveal retry-cutoff behavior is retained and does not change ledger settlement.
6. A zero-context addition/deletion comparison of the original PR (`merge-base..premerge-head`) with the remaining PR diff (`incoming..staged-tree`) found **identical production edit lines in every PR-modified builder source file**, plus unchanged PR README edits. This confirms no original PR source edits were lost while retaining incoming features. Test differences were the intentional boolean mock fix and diff alignment around the existing bidder table test; the table still contains pending-payment refusal and its original assertions. Upstream rounding and proposal-slot tests remain in that test file.

The PR's already documented slot-only settlement/reorg limitation remains unchanged. It is not introduced or fixed by this conflict resolution.

## Verification boundaries

This reviewer did not run tests, pnpm, dependency installation or build commands. No source, index, dependency, BACKLOG or ref changes were made. The explicitly permitted `git write-tree` materialized an immutable tree object for exact review attribution. Only review report files were written.

Targeted test commands and behavior coverage recommendations remain in `design-advisor.md`. Parent-run results must be attributed separately to their actual revision/tree and command.
