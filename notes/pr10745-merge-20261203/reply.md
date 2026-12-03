Resolved the conflicts in [147d5089dd](https://github.com/lodekeeper/lodestar/commit/147d5089dd4b1b189790ec062f9f6f206af8461a), preserving payment reconciliation alongside unstable's proposer-duty prefetch, slot-aware subsidy and payload-value round-up.

Local checks: 191 targeted builder tests pass across 7 files; builder type-check and repository lint pass (7 existing Biome warnings). Tests used existing dependency/native builds, not a fresh install.

GitHub rejected my push here with 403, so this PR is still unchanged. The author or a maintainer can apply the merge by fast-forwarding from `lodekeeper:fix/pr10745-merge-unstable`:

```sh
git fetch https://github.com/lodekeeper/lodestar.git fix/pr10745-merge-unstable
git merge --ff-only FETCH_HEAD
```
