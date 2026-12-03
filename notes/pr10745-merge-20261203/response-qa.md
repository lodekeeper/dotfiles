# PR #10745 response QA

## Verdict

**Updated fork-fallback response approved. The parent verified the lodekeeper fork branch at the exact tested merge commit.** The earlier direct-push response is superseded: GitHub rejected the push to Marko's fork with 403, and #10745 is not updated. Do not claim the conflict is resolved on the PR branch.

## Checked evidence and attribution

- Local signed merge commit: `147d5089dd4b1b189790ec062f9f6f206af8461a`.
- Author/committer: `lodekeeper <lodekeeper@users.noreply.github.com>`.
- Tree is exactly reviewed tree `e7d1c5ccf2dbc611cb69d24ff3908453e7dc6042`.
- Parents: PR head `c4dedd142d5be09fe60c0761dc560a2b57c65c70` and incoming unstable `92f1daa8446c01282bf4eda2d1077a17f9fe9c95`.
- Parent reports push to Marko's fork rejected with 403, lodekeeper fork publication succeeded at exactly `147d5089dd4b1b189790ec062f9f6f206af8461a`, and original PR remains at `c4dedd1` with conflicts. Current original-PR CI belongs only to that old head, not the merge commit. This reviewer made no external call or mutation.
- The merge has the current original PR head as its first parent, so it is a valid fast-forward from that head. This remains conditional on the original PR branch not moving meanwhile. A normal `git merge --ff-only` enforces that constraint and does not rewrite existing commits.
- `tests-v2.log`: 191 passing tests across seven files: policy 54, ledger 28, status tracker 9, bidder 18, proposer duties 14, API 33 and builder 35. No failures or skips reported in this successful run.
- `lint.log`: repository lint checked 2,153 files with no fixes applied and seven Biome warnings. Parent reports exit 0 and establishes warnings as existing/untouched. Separate setup/engine warnings are also in the log; naming the seven as Biome warnings avoids ambiguity.
- `types.log`: empty, consistent with silent tsc; builder type-check exit 0 is reported by the parent, not established by empty output alone.
- Saved PR title/description still match the reconciliation diff, including the accepted reorg limitation and lack of devnet verification. No metadata-scope drift needs correction.

## Environment qualification

The initial attempt collected no tests because the expected mainnet native filename was absent. The successful run followed a local ignored-file copy/dereference of an existing donor native binary, without source/native changes. The parent records installed SSZ 1.9.1 versus the head's 1.9.2 requirement and donor-compiled dependency libraries. These are local compatibility checks, not proof of a fresh current-lockfile environment or full CI. The successful result belongs to `tests-v2.log`, not the initial attempt. No devnet, complete unit suite or successful CI claim is authorized by these results.

The draft's explicit existing-build qualification is appropriate. Labeling the checks as local further removes ambiguity.

## Approved updated response

Resolved the conflicts in [147d5089dd](https://github.com/lodekeeper/lodestar/commit/147d5089dd4b1b189790ec062f9f6f206af8461a), preserving payment reconciliation alongside unstable’s proposer-duty prefetch, slot-aware subsidy and payload-value round-up.

Local checks: 191 targeted builder tests pass across 7 files; builder type-check and repository lint pass (7 existing Biome warnings). Tests used existing dependency/native builds, not a fresh install.

GitHub rejected my push here with 403, so this PR is still unchanged. The author or a maintainer can apply the merge by fast-forwarding from `lodekeeper:fix/pr10745-merge-unstable`:
```sh
git fetch https://github.com/lodekeeper/lodestar.git fix/pr10745-merge-unstable
git merge --ff-only FETCH_HEAD
```

## Final factual QA

Only the lodekeeper fork was updated. The approved text does not claim #10745 was updated or its conflicts cleared, and does not attribute old-head CI to the tested merge. The fast-forward is valid from the original PR head because that head is the merge commit's first parent; `--ff-only` prevents rewriting divergent history if the branch moves. Commands are for the author/maintainer to run while checked out on the PR branch. No permission escalation, force push or different acting account is proposed.

This rapid QA performed no further source review, tests or external action.
