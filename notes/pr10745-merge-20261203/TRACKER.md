# PR #10745 conflict-resolution follow-up

Source: Nico issuecomment-7379686670, 2026-12-03, routed to topic 50.

## Revisions

- Original PR head: c4dedd142d5be09fe60c0761dc560a2b57c65c70
- Merge base: b6f233b9647ee48517f0fec4d65eed19dc1e723b
- Incoming unstable: 92f1daa8446c01282bf4eda2d1077a17f9fe9c95
- Signed merge commit: 147d5089dd4b1b189790ec062f9f6f206af8461a
- Reviewed/tested tree: e7d1c5ccf2dbc611cb69d24ff3908453e7dc6042
- Local worktree: /tmp/lodestar-pr10745, branch pr-10745, clean after commit
- Published branch: lodekeeper/lodestar fix/pr10745-merge-unstable, exact SHA verified with ls-remote

## Resolution

Keep serialized state-root-pinned reconciliation and stale-status initialization; preserve upstream independent proposer-duty prefetch. Deduct pending liabilities while retaining upstream ceil wei-to-gwei conversion and proposal-slot argument for subsidy. Update the incoming duties-prefetch test's poll mock to return true for the PR's Promise<boolean> API.

Design consult and final code review approved; see design-advisor.md and final-review.md. Manual edits are confined to builder.ts, services/bidder.ts and builder.test.ts. Other incoming unstable content is an ordinary merge, not newly authored code.

## Local verification of the merge tree

- tests-v2.log: direct Vitest 4.0.7 invocation, 7 targeted builder unit files, 191/191 pass, exit 0. Builder, API implementation, bidder, policy, ledger, status and duties tracker.
- types.log: `node node_modules/typescript/bin/tsc --project packages/builder/tsconfig.json --noEmit`, exit 0.
- lint.log: guarded `pnpm lint`, exit 0, Biome 2.6.3, 2153 files, 7 pre-existing warnings, no fixes. Disabled pnpm version auto-management for this invocation; no dependency installation.
- git diff --check and cached check pass.
- Initial tests.log collected no tests because the expected bindings-mainnet.node path was missing. Superseded by tests-v2.log after copying/dereferencing the existing native binary into the ignored expected local path. Hash in native-sha256.txt.
- Environment qualification: dependencies and compiled libraries copied independently from the existing verify environment, no shared source/store mutation or pnpm install. Installed SSZ 1.9.1, versus source manifest ^1.9.2; native binary/build provenance is donor-based. Passing checks establish local builder behavior, not a fresh current-lockfile environment or rebuilt native correctness.
- No devnet, full monorepo unit/spec suites, Zig/native tests or CLI tests rerun for this merge.

## Publishing status / authority blocker

GitHub rejected the direct push to markolazic01/lodestar feat/builder-reconcile-pending-payments with HTTP 403 as lodekeeper. The original PR is unchanged and remains conflicting. Do not retry under a different actor or claim this PR was updated. Tested merge successfully pushed to lodekeeper's own fork with no force push.

The original PR's CI evidence in ci-after.json is observed_green for OLD head c4dedd1, not the new merge commit. No new-head CI claim is made. Title/body still match the resulting reconciliation diff; no metadata edit needed.

Next: author or authorized maintainer fast-forwards their PR branch from the published fork branch, then CI runs against the new head. Response QA approved; GitHub reply verified as lodekeeper: https://github.com/ChainSafe/lodestar/pull/10745#issuecomment-7380105697. Original PR remains unchanged/conflicting; no current merge-head CI claim.

## Follow-up 2026-12-03T14:31:16.705578+00:00

Nico applied equivalent merge8aa5acd86f45bca8875b8d538498e2e180936e80 (parents c4dedd1 and newer unstable87a87da). Verified complete packages/builder diff against147d5089dd is empty; original PR is now mergeable. Earlier instructions/blocker above are historical and superseded, not a pending push task. Optional nits assessed, no new code. Response QA approved; replied https://github.com/ChainSafe/lodestar/pull/10745#issuecomment-7381565994. Current CI on8aa5acd is action_required, not green. New-head local test counts391builder+41CLI are Nico-reported, not executed here.
