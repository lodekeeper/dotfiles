PR discussion coverage for ChainSafe/lodestar#10755
Fetched counts:
- Issue comments: 6
- Inline review comments: 7
- Review bodies: 5
Display limit: latest 20 per surface

Issue comments
- #7144214220 chatgpt-codex-connector[bot] 2026-12-01T16:39:46Z
  https://github.com/ChainSafe/lodestar/pull/10755#issuecomment-7144214220
  <!-- codex-pull-request-review-summary -->
  <!-- codex-review-state:v1 {"code_review":{"commit_sha":"d7184399d8fa2f40a0068b10dc5708f967e72892","has_any_findings":false,"has_unresolved_findings":false,"status":"completed"},"security_review":{"commit_sha":null,"h...
- #7317796955 markolazic01 2026-12-01T16:33:13Z
  https://github.com/ChainSafe/lodestar/pull/10755#issuecomment-7317796955
  > 🤖 _AI-generated reply_
  >
- #7312747473 markolazic01 2026-12-01T13:30:59Z
  https://github.com/ChainSafe/lodestar/pull/10755#issuecomment-7312747473
  just aligning with builder api branch
- #7197271474 markolazic01 2026-11-26T16:10:01Z
  https://github.com/ChainSafe/lodestar/pull/10755#issuecomment-7197271474
  merged to resolve a conflict
- #7165503094 nflaig 2026-11-25T14:35:08Z
  https://github.com/ChainSafe/lodestar/pull/10755#issuecomment-7165503094
  🤖 *AI-generated reply*
  Follow-up to the review above: still merge after #10732, with three additions.
- #7164573822 codecov[bot] 2026-11-25T13:58:57Z
  https://github.com/ChainSafe/lodestar/pull/10755#issuecomment-7164573822
  ## [Codecov](https://app.codecov.io/gh/ChainSafe/lodestar/pull/10755?dropdown=coverage&src=pr&el=h1&utm_medium=referral&utm_source=github&utm_content=comment&utm_campaign=pr+comments&utm_term=ChainSafe) Report
  :x: Patch coverage is `88.05970%` with `24 lines` in your changes missing coverage. Please review.

Inline review comments
- #4686814930 lodekeeper 2026-11-24T21:29:46Z .github/workflows/nightly-builder-smoke.yml:113 reply-to=4686502817
  https://github.com/ChainSafe/lodestar/pull/10755#discussion_r4686814930
  Fixed in `995f162` (and `602ae7d` on #10732): the counter now increments after the `publishBlockV2` error check.
- #4686541842 lodekeeper 2026-11-24T21:06:00Z .github/workflows/nightly-builder-smoke.yml:113 reply-to=4686502817
  https://github.com/ChainSafe/lodestar/pull/10755#discussion_r4686541842
  Valid. In `submitSignedBeaconBlock` (`packages/builder/src/api/impl.ts`), `metrics?.api.blockSubmissions.inc()` runs before `publishBlockV2` and before its error check. The validator's beacon node also gossips the blo...
  @markolazic01 since this assertion is what proves the forwarding works, I'd fix it here. Move the `inc()` below the error check, or give the metric a `result` label and assert `result="accepted" >= 1`, the same way `b...
- #4686502817 chatgpt-codex-connector[bot] 2026-11-24T21:02:29Z .github/workflows/nightly-builder-smoke.yml:113
  https://github.com/ChainSafe/lodestar/pull/10755#discussion_r4686502817
  **<sub><sub>![P2 Badge](https://img.shields.io/badge/P2-yellow?style=flat)</sub></sub> Verify successful block forwarding in the smoke test**
  If the builder-to-beacon-node `publishBlockV2` call consistently returns a 4xx, this smoke assertion can still pass: `packages/builder/src/api/impl.ts:173-187` increments this metric before awaiting and checking that ...
- #4682460984 lodekeeper 2026-11-24T15:37:22Z scripts/kurtosis/run-builder.sh:47 reply-to=4680421024
  https://github.com/ChainSafe/lodestar/pull/10755#discussion_r4682460984
  Correction: deleting first is needed. `kurtosis files download` unpacks into the existing directory, and on kurtosis `main` `path_compression.Unarchive` opens each file with `os.O_CREATE|os.O_WRONLY` and no `O_TRUNC` ...
- #4682257439 markolazic01 2026-11-24T15:22:55Z scripts/kurtosis/run-builder.sh:47 reply-to=4680421024
  https://github.com/ChainSafe/lodestar/pull/10755#discussion_r4682257439
  i think these are just overwritten, not sure if we wanna manually delete
- #4680421024 lodekeeper 2026-11-24T13:08:11Z scripts/kurtosis/run-builder.sh:47
  https://github.com/ChainSafe/lodestar/pull/10755#discussion_r4680421024
  The description says the downloaded network config and jwt secret are removed before downloading them again, but nothing here removes them. If that was meant to be in this commit:
  ```suggestion
- #4680421056 lodekeeper 2026-11-24T13:08:11Z .github/workflows/nightly-builder-smoke.yml:117
  https://github.com/ChainSafe/lodestar/pull/10755#discussion_r4680421056
  Could the check also fail on rejected requests? With the API under test, a rejection means the proposer's auth no longer matches the builder's, and the test would still pass as long as one bid was served. The `rejecte...
  ```suggestion

Review bodies
- #6058644537 nflaig 2026-11-25T13:39:30Z state=COMMENTED
  https://github.com/ChainSafe/lodestar/pull/10755#pullrequestreview-6058644537
  > 🤖 AI-generated review (Claude Code)
  LGTM, merge after #10732 (the workflow can only run once it is on unstable). Nit: the checks pass with a single served bid and a single submission, requiring submissions close to wins would catch a mostly failing API.
- #6047723572 lodekeeper 2026-11-24T21:29:45Z state=APPROVED
  https://github.com/ChainSafe/lodestar/pull/10755#pullrequestreview-6047723572
  The builder package matches #10732 at `602ae7d`, which fixes the codex P2: block submissions are only counted once the beacon node accepted the block, so the `api_block_submissions >= 1` check now proves the forwardin...
  The workflow still needs a `workflow_dispatch` from a branch on ChainSafe/lodestar before merging.
- #6047353764 chatgpt-codex-connector[bot] 2026-11-24T21:02:29Z state=COMMENTED
  https://github.com/ChainSafe/lodestar/pull/10755#pullrequestreview-6047353764
  <!-- codex-review-receipt:v1 -->
  ### 💡 Codex Review
- #6047222884 lodekeeper 2026-11-24T20:53:44Z state=APPROVED
  https://github.com/ChainSafe/lodestar/pull/10755#pullrequestreview-6047222884
  Both suggestions are in (`cd6b910`, `56f0192`). The netcfg and jwt directories are removed before the downloads, and the check fails on any `rejected` bid request, which only counts `ApiError`s from the auth checks, s...
  The rest of the diff is #10732 at `f572ed5`, which I approved there.
- #6039737190 lodekeeper 2026-11-24T13:08:10Z state=COMMENTED
  https://github.com/ChainSafe/lodestar/pull/10755#pullrequestreview-6039737190
  Reviewed the delta on top of #10732 (`f572ed5..397c4a6`). Running the builder from the devnet image in the enclave network looks right: `kt-<enclave>` matches the other kurtosis scripts, 5065 is the builder's default ...
  The head branch is on a fork, so the workflow can't be dispatched from it. Someone with access needs to run it from a branch on ChainSafe/lodestar before we rely on it.
