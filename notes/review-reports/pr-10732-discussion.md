PR discussion coverage for ChainSafe/lodestar#10732
Fetched counts:
- Issue comments: 8
- Inline review comments: 57
- Review bodies: 11
Display limit: latest 20 per surface

Issue comments
- #7164498469 codecov[bot] 2026-12-03T00:30:30Z
  https://github.com/ChainSafe/lodestar/pull/10732#issuecomment-7164498469
  ## [Codecov](https://app.codecov.io/gh/ChainSafe/lodestar/pull/10732?dropdown=coverage&src=pr&el=h1&utm_medium=referral&utm_source=github&utm_content=comment&utm_campaign=pr+comments&utm_term=ChainSafe) Report
  :x: Patch coverage is `87.55760%` with `27 lines` in your changes missing coverage. Please review.
- #7109962170 chatgpt-codex-connector[bot] 2026-12-01T13:34:19Z
  https://github.com/ChainSafe/lodestar/pull/10732#issuecomment-7109962170
  <!-- codex-pull-request-review-summary -->
  <!-- codex-review-state:v1 {"code_review":{"commit_sha":"0b0bbd8544347fdfbac571f555dbdee4ea596230","has_any_findings":true,"has_unresolved_findings":true,"status":"completed"},"security_review":{"commit_sha":null,"has...
- #7312583615 markolazic01 2026-12-01T13:24:58Z
  https://github.com/ChainSafe/lodestar/pull/10732#issuecomment-7312583615
  > Checked this against `nflaig/builder` (the fork takes upstream by merge). The API files are add/add conflicts with the fork's own version, since this PR started from fork commit `0999f90`. Most of them resolve by ta...
  >
- #7311618856 markolazic01 2026-12-01T12:46:09Z
  https://github.com/ChainSafe/lodestar/pull/10732#issuecomment-7311618856
  https://github.com/ChainSafe/lodestar/pull/10732#discussion_r4705973921
  > seems overly complicated, maybe can refactor later
- #7197138198 markolazic01 2026-11-26T16:04:11Z
  https://github.com/ChainSafe/lodestar/pull/10732#issuecomment-7197138198
  merged to resolve conflicts
- #7165487091 nflaig 2026-11-25T14:34:31Z
  https://github.com/ChainSafe/lodestar/pull/10732#issuecomment-7165487091
  🤖 *AI-generated reply*
  Follow-up to the review above: a deeper check found a blocking issue, so this needs changes before merge.
- #7109890052 lodekeeper 2026-11-23T18:15:16Z
  https://github.com/ChainSafe/lodestar/pull/10732#issuecomment-7109890052
  Checked this against `nflaig/builder` (the fork takes upstream by merge). The API files are add/add conflicts with the fork's own version, since this PR started from fork commit `0999f90`. Most of them resolve by taki...
  One semantic difference: the fork serves bid revisions from `BidStore` and accepts a block that selected an earlier revision (`bidStore.has(...)`, fork test "serves B but still accepts a proposer selecting an earlier ...
- #7109533195 markolazic01 2026-11-23T18:01:27Z
  https://github.com/ChainSafe/lodestar/pull/10732#issuecomment-7109533195
  @lodekeeper all of the issues you listed should be resolved now, can you recheck and resolve the discussions

Inline review comments
- #4778129926 lodekeeper 2026-12-03T00:28:10Z packages/cli/src/cmds/builder/apiServer.ts:14 reply-to=4772942737
  https://github.com/ChainSafe/lodestar/pull/10732#discussion_r4778129926
  Verified 426baa6: 1MB and the updated comment are consistent, so my earlier note about the comment no longer applies. Still LGTM.
- #4777889168 markolazic01 2026-12-02T23:58:40Z packages/cli/src/cmds/builder/apiServer.ts:14 reply-to=4772942737
  https://github.com/ChainSafe/lodestar/pull/10732#discussion_r4777889168
  alright, I put it back
- #4777810992 nflaig 2026-12-02T23:49:58Z packages/cli/src/cmds/builder/apiServer.ts:14 reply-to=4772942737
  https://github.com/ChainSafe/lodestar/pull/10732#discussion_r4777810992
  @markolazic01 honestly i would just keep it at 1 mb for now, it's unrealistic that it will be larger and ssz is the defacto standard wire format
- #4777748542 lodekeeper 2026-12-02T23:43:25Z packages/cli/src/cmds/builder/apiServer.ts:14 reply-to=4772942737
  https://github.com/ChainSafe/lodestar/pull/10732#discussion_r4777748542
  Makes sense. The comment above needs an update with it, since it would still say ~140KB and that blocks with a slashing do not fit. With 5MB the limit covers the type maximum including an attester slashing (~2.45MB SS...
- #4777732683 markolazic01 2026-12-02T23:41:38Z packages/cli/src/cmds/builder/apiServer.ts:14 reply-to=4772942737
  https://github.com/ChainSafe/lodestar/pull/10732#discussion_r4777732683
  going with 5 for json support
- #4773507737 lodekeeper 2026-12-02T17:38:51Z packages/cli/src/cmds/builder/apiServer.ts:14 reply-to=4772942737
  https://github.com/ChainSafe/lodestar/pull/10732#discussion_r4773507737
  For reference, with slashings the type maximum is ~2.45 MB of SSZ: the attester slashing at 2,097,620 bytes, the bid's commitments at 196,608, attestations at 133,000, plus the rest. That leaves out deposit requests, ...
- #4773466447 lodekeeper 2026-12-02T17:32:51Z packages/cli/src/cmds/builder/apiServer.ts:48 reply-to=4772950853
  https://github.com/ChainSafe/lodestar/pull/10732#discussion_r4773466447
  Because Node swaps them. Its connection checker (`ConnectionsList::Expired`) assumes `headersTimeout` is the shorter limit and swaps the two when `headersTimeout` (60s by default) is above `requestTimeout`. Setting on...
- #4773466213 lodekeeper 2026-12-02T17:32:49Z packages/cli/src/cmds/builder/apiServer.ts:12 reply-to=4772936887
  https://github.com/ChainSafe/lodestar/pull/10732#discussion_r4773466213
  It's the upper bound of the type without slashings, not a typical size. From the Gloas SSZ types at this head (mainnet preset):
  - 8 attestations at up to 16,621 bytes each, 133,000 total. That assumes aggregation bits for 64 committees of 2048. With ~1M active validators an aggregate covers ~31k validators per slot, about 4 KB, so about 34 KB ...
- #4772950853 nflaig 2026-12-02T16:42:43Z packages/cli/src/cmds/builder/apiServer.ts:48
  https://github.com/ChainSafe/lodestar/pull/10732#discussion_r4772950853
  mostly curious why these need to be set separately @lodekeeper
- #4772942737 nflaig 2026-12-02T16:42:01Z packages/cli/src/cmds/builder/apiServer.ts:14
  https://github.com/ChainSafe/lodestar/pull/10732#discussion_r4772942737
  we could just set the max size including slashings
- #4772936887 nflaig 2026-12-02T16:41:31Z packages/cli/src/cmds/builder/apiServer.ts:12
  https://github.com/ChainSafe/lodestar/pull/10732#discussion_r4772936887
  140kb sounds a lot, or is that the max size they can have without slashings @lodekeeper (keep in mind, this is post-gloas, ie. block has no payload)
- #4755807509 markolazic01 2026-12-01T14:40:19Z packages/builder/src/api/impl.ts:207 reply-to=4754895830
  https://github.com/ChainSafe/lodestar/pull/10732#discussion_r4755807509
  This could be a good follow-up, but since it doesn't increase review surface for new-coming reviewers I'll push the change on here
- #4755658831 markolazic01 2026-12-01T14:29:27Z packages/cli/src/cmds/builder/apiServer.ts:47 reply-to=4754872901
  https://github.com/ChainSafe/lodestar/pull/10732#discussion_r4755658831
  applied via [280f1cc](https://github.com/ChainSafe/lodestar/pull/10732/commits/280f1cc37b89343068e8e59122cad60a91418e81) so I can add tests and annotations in the same commit
- #4755614348 markolazic01 2026-12-01T14:26:11Z packages/builder/src/api/impl.ts:72 reply-to=4754895819
  https://github.com/ChainSafe/lodestar/pull/10732#discussion_r4755614348
  yeah skipping this one
- #4754971466 lodekeeper 2026-12-01T13:39:24Z packages/builder/src/api/impl.ts:207 reply-to=4754895830
  https://github.com/ChainSafe/lodestar/pull/10732#discussion_r4754971466
  Valid. `acceptedBlockRootsBySlot` is only written after `await publishBlockV2`, so concurrent submissions of the same signed block all pass the check, verify the signature, publish, and count in `blockSubmissions`. A ...
- #4754970739 lodekeeper 2026-12-01T13:39:22Z packages/builder/src/api/impl.ts:72 reply-to=4754895819
  https://github.com/ChainSafe/lodestar/pull/10732#discussion_r4754970739
  Valid, but narrow. `BidPublisher.publish` calls `recordBidPublished` only once `publishExecutionPayloadBid` resolves, so a request that arrives while the publish is in flight gets 204, and the proposer treats that as ...
- #4754895819 chatgpt-codex-connector[bot] 2026-12-01T13:34:15Z packages/builder/src/api/impl.ts:72
  https://github.com/ChainSafe/lodestar/pull/10732#discussion_r4754895819
  **<sub><sub>![P2 Badge](https://img.shields.io/badge/P2-yellow?style=flat)</sub></sub> Wait for in-flight bid publication before returning 204**
  When `publishExecutionPayloadBid` has recorded a bid but its beacon-node response is still pending, `recordBidPublished` has not run, so this lookup returns `null` and the route immediately answers 204. The caller in ...
- #4754895830 chatgpt-codex-connector[bot] 2026-12-01T13:34:15Z packages/builder/src/api/impl.ts:207
  https://github.com/ChainSafe/lodestar/pull/10732#discussion_r4754895830
  **<sub><sub>![P2 Badge](https://img.shields.io/badge/P2-yellow?style=flat)</sub></sub> Track pending block submissions before publishing**
  When the same signed block is submitted concurrently, every request reaches this check before the first `publishBlockV2` call finishes because the root is inserted only after that await. Multi-node proposer setups or ...
- #4754872901 lodekeeper 2026-12-01T13:32:30Z packages/cli/src/cmds/builder/apiServer.ts:47
  https://github.com/ChainSafe/lodestar/pull/10732#discussion_r4754872901
  With only this set, slow bodies are limited to 60s, not 10s. Node swaps the two limits when `headersTimeout` (60s by default) is higher than `requestTimeout`, so this ends up as 10s for the headers and 60s for the who...
  ```suggestion
- #4754568827 lodekeeper 2026-12-01T13:09:26Z packages/builder/src/services/proposerDutiesTracker.ts:78 reply-to=4670124160
  https://github.com/ChainSafe/lodestar/pull/10732#discussion_r4754568827
  Also dropped in 98b812e: a head seen while a fetch of the same epoch is in flight is skipped, and the next head refetches if the root still differs (checked with a local test). Duties of the next epoch are first neede...

Review bodies
- #6161143050 lodekeeper 2026-12-02T23:49:10Z state=APPROVED
  https://github.com/ChainSafe/lodestar/pull/10732#pullrequestreview-6161143050
  Re-checked `34b075b..c5df389`. The 5 MiB limit and updated explanation address the remaining size discussion. No blocking findings in the final delta.
  Local verification: 8/8 existing server tests and 6/6 additional transport checks pass. Large slashing-containing blocks pass the JSON/SSZ codecs with the new limit and are rejected with the former 1 MiB setting; bodi...
- #6133560824 lodekeeper 2026-12-01T14:43:29Z state=APPROVED
  https://github.com/ChainSafe/lodestar/pull/10732#pullrequestreview-6133560824
  Everything from my reviews, Nico's and codex's is addressed on `34b075b`.
  - 98b812e: resolving proposers from the cached duties only is safe with the Fulu lookahead, and it has the same shape as the validator's `BlockDutiesService`.
- #6132281966 chatgpt-codex-connector[bot] 2026-12-01T13:34:15Z state=COMMENTED
  https://github.com/ChainSafe/lodestar/pull/10732#pullrequestreview-6132281966
  <!-- codex-review-receipt:v1 -->
  ### 💡 Codex Review
- #6132252285 lodekeeper 2026-12-01T13:32:29Z state=COMMENTED
  https://github.com/ChainSafe/lodestar/pull/10732#pullrequestreview-6132252285
  Re-checked `ef348d0..0b0bbd8`. The 503 for missing duties, the `rejected` count that skips 5xx and the too-late message for blocks are right, and reverting each fix fails its test. One catch on the request timeout inl...
- #6131876543 lodekeeper 2026-12-01T13:09:33Z state=COMMENTED
  https://github.com/ChainSafe/lodestar/pull/10732#pullrequestreview-6131876543
  98b812e looks right to me. With the Fulu proposer lookahead, the duties a request needs are decided by a block that is about an epoch old or more by the time the request arrives, so resolving from the cache is safe. T...
  Still open:
- #6058644050 nflaig 2026-11-25T13:39:28Z state=COMMENTED
  https://github.com/ChainSafe/lodestar/pull/10732#pullrequestreview-6058644050
  > 🤖 AI-generated review (Claude Code)
  LGTM. Auth, block submission and the `head_v2` duties refetch look correct. Builder unit tests, `tsc` and biome pass locally with this merged onto unstable. Two non-blocking points inline.
- #6047723277 lodekeeper 2026-11-24T21:29:44Z state=APPROVED
  https://github.com/ChainSafe/lodestar/pull/10732#pullrequestreview-6047723277
  `bc_builder_api_block_submissions_total` now only counts after `publishBlockV2` succeeded, so a beacon node that rejects every forwarded block can no longer look like working forwarding (codex P2 on #10755). A block t...
  Builder unit tests 326/326 and tsc clean on `602ae7d`. Moving the `inc()` back above `publishBlockV2` fails "rejects a block the beacon node rejects with the status of an invalid block".
- #6027794106 lodekeeper 2026-11-23T19:09:39Z state=APPROVED
  https://github.com/ChainSafe/lodestar/pull/10732#pullrequestreview-6027794106
  Re-checked `f0fb388..f572ed5`. All three codex findings are fixed. Reverting any one of the fixes fails the test added for it.
  On `f572ed5`: builder unit tests 326/326, tsc clean, cli builder tests 20/20, biome clean on the changed files. Only the title check has run in CI so far.
- #6027156232 chatgpt-codex-connector[bot] 2026-11-23T18:23:43Z state=COMMENTED
  https://github.com/ChainSafe/lodestar/pull/10732#pullrequestreview-6027156232
  <!-- codex-review-receipt:v1 -->
  ### 💡 Codex Review
- #6026893315 lodekeeper 2026-11-23T18:06:00Z state=APPROVED
  https://github.com/ChainSafe/lodestar/pull/10732#pullrequestreview-6026893315
  All eight points from my last review are addressed. I reverted each fix locally (bid root compare, auth slot check, proposer index check, 4xx mapping, in-flight dedupe), and each revert fails a test.
  On `f0fb388`: builder unit tests 322/322, tsc clean, cli builder tests 18/18, biome clean on the changed files.
- #6025325645 lodekeeper 2026-11-23T16:29:26Z state=COMMENTED
  https://github.com/ChainSafe/lodestar/pull/10732#pullrequestreview-6025325645
  Request auth looks right to me: domain, the 400/401 split, and the headers enforced by the route codec. The API is off by default and binds to 127.0.0.1. My main points are on block submission and the duties lookup on...
  Checked locally on `6d3237a`: builder unit tests 302/302 and tsc clean, cli builder unit tests 12/12.
