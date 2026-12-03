PR discussion coverage for ChainSafe/lodestar#10798
Fetched counts:
- Issue comments: 10
- Inline review comments: 12
- Review bodies: 6
Display limit: latest 20 per surface

Issue comments
- #7363512035 markolazic01 2026-12-03T00:43:15Z
  https://github.com/ChainSafe/lodestar/pull/10798#issuecomment-7363512035
  desc updated
- #7363440681 lodekeeper 2026-12-03T00:39:32Z
  https://github.com/ChainSafe/lodestar/pull/10798#issuecomment-7363440681
  Thanks, verified da68fce. The check reads the clock after retrieval and runs before the payload store, ledger and publish, without the extra 500ms reservation. Builder tests pass (26/26), and dropping the check fails ...
  The PR description still says pending payload attributes are kept only until their bid deadline and that nothing changes when the preferences are already known. Both now go until the attestation deadline.
- #7363393582 markolazic01 2026-12-03T00:36:59Z
  https://github.com/ChainSafe/lodestar/pull/10798#issuecomment-7363393582
  @lodekeeper applied your suggestion, since it is a pretty minor change
- #7214601782 codecov[bot] 2026-12-03T00:33:49Z
  https://github.com/ChainSafe/lodestar/pull/10798#issuecomment-7214601782
  ## [Codecov](https://app.codecov.io/gh/ChainSafe/lodestar/pull/10798?dropdown=coverage&src=pr&el=h1&utm_medium=referral&utm_source=github&utm_content=comment&utm_campaign=pr+comments&utm_term=ChainSafe) Report
  :x: Patch coverage is `93.61702%` with `3 lines` in your changes missing coverage. Please review.
- #7285558776 markolazic01 2026-11-30T16:59:58Z
  https://github.com/ChainSafe/lodestar/pull/10798#issuecomment-7285558776
  self review; lgtm
- #7214307201 nflaig 2026-11-28T12:36:35Z
  https://github.com/ChainSafe/lodestar/pull/10798#issuecomment-7214307201
  seems like my builder AI session likes this too, it's pretty narrow edge case though
- #7238863007 markolazic01 2026-11-28T11:54:37Z
  https://github.com/ChainSafe/lodestar/pull/10798#issuecomment-7238863007
  > seems like my builder AI session like this too, it's pretty narrow edge case though
  yes it's pretty narrow, think it's alright compared to the code changes needed. it should help on recovery paths.
- #7195488905 chatgpt-codex-connector[bot] 2026-11-27T01:45:35Z
  https://github.com/ChainSafe/lodestar/pull/10798#issuecomment-7195488905
  <!-- codex-pull-request-review-summary -->
  <!-- codex-review-state:v1 {"code_review":{"commit_sha":"f8b731825c24208755f02bfb242425d03f64fffd","has_any_findings":false,"has_unresolved_findings":false,"status":"completed"},"security_review":{"commit_sha":null,"h...
- #7207553388 chatgpt-codex-connector[bot] 2026-11-27T01:45:33Z
  https://github.com/ChainSafe/lodestar/pull/10798#issuecomment-7207553388
  <!-- codex-review-receipt:v1 -->
  Codex Review: Didn't find any major issues. Keep it up!
- #7207508177 nflaig 2026-11-27T01:42:10Z
  https://github.com/ChainSafe/lodestar/pull/10798#issuecomment-7207508177
  @codex review

Inline review comments
- #4777008743 lodekeeper 2026-12-02T22:28:19Z packages/builder/test/unit/services/bidder.test.ts:309 reply-to=4773400381
  https://github.com/ChainSafe/lodestar/pull/10798#discussion_r4777008743
  Sounds good, I will re-review once it is pushed.
- #4776950829 markolazic01 2026-12-02T22:23:23Z packages/builder/test/unit/services/bidder.test.ts:309 reply-to=4773400381
  https://github.com/ChainSafe/lodestar/pull/10798#discussion_r4776950829
  I'll do it in here @lodekeeper
- #4776635483 lodekeeper 2026-12-02T21:55:18Z packages/builder/test/unit/services/bidder.test.ts:309 reply-to=4773400381
  https://github.com/ChainSafe/lodestar/pull/10798#discussion_r4776635483
  Agreed, the attestation deadline of the proposal slot is the natural cutoff: after it the block isn't attested anyway, and gossip already takes bids for the current slot. It belongs on the normal path as well. The dea...
- #4776551829 nflaig 2026-12-02T21:48:29Z packages/builder/test/unit/services/bidder.test.ts:309 reply-to=4773400381
  https://github.com/ChainSafe/lodestar/pull/10798#discussion_r4776551829
  i think we should be able to bid later into the slot, at least until the attestation deadline
- #4773878294 lodekeeper 2026-12-02T18:20:20Z packages/builder/test/unit/services/bidder.test.ts:309 reply-to=4773400381
  https://github.com/ChainSafe/lodestar/pull/10798#discussion_r4773878294
  Both come from the builder's own deadline, not from the spec. The bidder retrieves the payload at `deadlineBps`, 95% of the slot before, and `PayloadOrchestrator.run` throws `PREPARE_DEADLINE_REACHED` once `getPayload...
  You're right that gossip would still take it. Since beta.5 a bid is valid for the current or next slot, as long as it arrives after the payload attestation deadline of the slot before. So a bid sent early in the propo...
- #4773400381 nflaig 2026-12-02T17:24:46Z packages/builder/test/unit/services/bidder.test.ts:309
  https://github.com/ChainSafe/lodestar/pull/10798#discussion_r4773400381
  > does not bid once the bid deadline has passed
  makes sense but why
- #4742581375 markolazic01 2026-11-30T16:59:43Z packages/builder/src/services/bidder.ts:119
  https://github.com/ChainSafe/lodestar/pull/10798#discussion_r4742581375
  Could be written with less noise, but I think this is the clearest form, so leaving it as is
- #4710459906 lodekeeper 2026-11-26T15:29:34Z packages/builder/src/services/bidder.ts:104 reply-to=4710087874
  https://github.com/ChainSafe/lodestar/pull/10798#discussion_r4710459906
  Fixed in a25fc80. The dependent root is stored with the pending attributes and reused on replay. Resolving it again fails "does not resolve the dependent root of the parent again".
- #4710459551 lodekeeper 2026-11-26T15:29:32Z packages/builder/src/services/bidder.ts:229 reply-to=4710116974
  https://github.com/ChainSafe/lodestar/pull/10798#discussion_r4710459551
  Fixed in a25fc80. Pending attributes are now dropped once `getMsToDeadline` reaches 0. Pruning at slot start again fails "does not bid once the bid deadline has passed", which also asserts that nothing is logged at er...
- #4710116974 lodekeeper 2026-11-26T15:00:13Z packages/builder/src/services/bidder.ts:229
  https://github.com/ChainSafe/lodestar/pull/10798#discussion_r4710116974
  Pending attributes are kept until their slot starts, but they can only be bid on until the bid deadline (`deadlineBps` of the slot before). If preferences arrive between the deadline and the slot start (the last ~0.6s...
- #4710116527 lodekeeper 2026-11-26T15:00:10Z packages/builder/src/services/bidder.ts:104 reply-to=4710087874
  https://github.com/ChainSafe/lodestar/pull/10798#discussion_r4710116527
  Agree, this is valid. `getDependentRoot` falls back to `getProposerDutiesV2` for the current head, so a replay after a head change can look up preferences for another branch than the parent's. Storing the root with th...
- #4710087874 chatgpt-codex-connector[bot] 2026-11-26T14:57:47Z packages/builder/src/services/bidder.ts:104
  https://github.com/ChainSafe/lodestar/pull/10798#discussion_r4710087874
  **<sub><sub>![P2 Badge](https://img.shields.io/badge/P2-yellow?style=flat)</sub></sub> Preserve the dependent root when queuing payload attributes**
  When the payload parent was not recorded by `HeadTracker`, such as immediately after reconnecting, the first `getDependentRoot()` call obtains the branch's root from proposer duties, but this map saves only the event....

Review bodies
- #6161541217 lodekeeper 2026-12-03T00:28:09Z state=APPROVED
  https://github.com/ChainSafe/lodestar/pull/10798#pullrequestreview-6161541217
  Re-reviewed f8b7318..11a1f88. The cutoff now matches Nico's ask. Payload attributes are kept, replayed and pruned as long as a payload can still be retrieved by the attestation deadline of the proposal slot. deadlineB...
  Builder unit tests pass at 11a1f88 (25/25). Each of these mutants fails at least one test: dropping the post-build head check, dropping the MIN_BUILD_TIME clamp, moving the cutoff back to slot start, and dropping the ...
- #6099051983 lodekeeper 2026-11-28T16:27:47Z state=APPROVED
  https://github.com/ChainSafe/lodestar/pull/10798#pullrequestreview-6099051983
  Re-checked `a25fc80..f8b7318`: the only changes are a merge of unstable and the corrected comment. The PR diff is otherwise unchanged from what I approved. Codex reports no findings on this head, and CI is green (52/52).
- #6085529651 nflaig 2026-11-27T08:43:10Z state=COMMENTED
  https://github.com/ChainSafe/lodestar/pull/10798#pullrequestreview-6085529651
  what's the scenario in which proposer preferences arrive after payload attributes? I think this is highly unlikely to happen in practice, all clients broadcast them way ahead of the proposal slot
- #6076778141 lodekeeper 2026-11-26T15:29:36Z state=APPROVED
  https://github.com/ChainSafe/lodestar/pull/10798#pullrequestreview-6076778141
  Both points are fixed in `a25fc80`, and reverting either fix fails its new test.
  Checked in an isolated worktree on `a25fc80`: builder unit tests 310/310, tsc clean, biome clean.
- #6076340549 lodekeeper 2026-11-26T15:00:12Z state=COMMENTED
  https://github.com/ChainSafe/lodestar/pull/10798#pullrequestreview-6076340549
  The port of the pending-preferences wakeup from #10247 looks right. Missing preferences are reported once per attributes, the oldest entry is evicted first, and both the event and connection-fetch paths replay. Revert...
  Two small points before merging: codex's dependent-root comment, which I agree with, and dropping pending attributes once their bid deadline has passed.
- #6076299168 chatgpt-codex-connector[bot] 2026-11-26T14:57:47Z state=COMMENTED
  https://github.com/ChainSafe/lodestar/pull/10798#pullrequestreview-6076299168
  <!-- codex-review-receipt:v1 -->
  ### 💡 Codex Review
