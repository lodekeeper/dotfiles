PR discussion coverage for ChainSafe/lodestar#10853
Fetched counts:
- Issue comments: 6
- Inline review comments: 11
- Review bodies: 6
Display limit: latest 20 per surface

Local BACKLOG context (not GitHub discussion)
Non-authoritative context pointers only. Read referenced entries and surrounding context and verify their source/current head before a verdict; matches are not open findings, and no matches do not establish that other sessions have no findings.
Scan status: scanned
- BACKLOG.md:207

Issue comments
- #7447479442 markolazic01 2026-12-05T23:19:01Z
  https://github.com/ChainSafe/lodestar/pull/10853#issuecomment-7447479442
  > merge conflicts now, sorry
  no worries at all
- #7447164142 nflaig 2026-12-05T22:55:30Z
  https://github.com/ChainSafe/lodestar/pull/10853#issuecomment-7447164142
  merge conflicts now, sorry
- #7409147324 codecov[bot] 2026-12-05T15:37:23Z
  https://github.com/ChainSafe/lodestar/pull/10853#issuecomment-7409147324
  ## [Codecov](https://app.codecov.io/gh/ChainSafe/lodestar/pull/10853?dropdown=coverage&src=pr&el=h1&utm_medium=referral&utm_source=github&utm_content=comment&utm_campaign=pr+comments&utm_term=ChainSafe) Report
  :white_check_mark: All modified and coverable lines are covered by tests.
- #7362429297 markolazic01 2026-12-02T23:47:29Z
  https://github.com/ChainSafe/lodestar/pull/10853#issuecomment-7362429297
  resolved conflicts
- #7284062800 chatgpt-codex-connector[bot] 2026-12-01T17:00:27Z
  https://github.com/ChainSafe/lodestar/pull/10853#issuecomment-7284062800
  <!-- codex-pull-request-review-summary -->
  <!-- codex-review-state:v1 {"code_review":{"commit_sha":"37ea826285cb7296fd33bda50d2c61734d5a0f75","has_any_findings":true,"has_unresolved_findings":true,"status":"completed"},"security_review":{"commit_sha":null,"has...
- #7284051628 markolazic01 2026-11-30T16:03:45Z
  https://github.com/ChainSafe/lodestar/pull/10853#issuecomment-7284051628
  @codex review

Inline review comments
- #4798939772 nflaig 2026-12-04T11:03:51Z packages/builder/src/services/bidder.ts:99
  https://github.com/ChainSafe/lodestar/pull/10853#discussion_r4798939772
  🤖 Integration note for #10798: its current version deliberately accepts attributes after the normal bid deadline and into the proposal slot, until the attestation cutoff. These two guards would discard that behavior i...
  When combining the PRs, keep the supersession scan first, then use the late-build cutoff from #10798. Please retain tests for both a late replacement and late preference replay. This concerns the combined stack, not a...
- #4758176447 lodekeeper 2026-12-01T17:28:22Z packages/builder/src/services/bidder.ts:100 reply-to=4757810689
  https://github.com/ChainSafe/lodestar/pull/10853#discussion_r4758176447
  Verified on 9d9bc6f. The past-slot return now runs after the supersession scan, and the new "proposal slot started" case covers it. The bidder tests pass 17/17, and moving the guard back above the scan fails that case.
- #4758114339 markolazic01 2026-12-01T17:23:34Z packages/builder/src/services/bidder.ts:100 reply-to=4757810689
  https://github.com/ChainSafe/lodestar/pull/10853#discussion_r4758114339
  went with moving below the supersession scan
- #4757886658 lodekeeper 2026-12-01T17:06:12Z packages/builder/src/services/bidder.ts:100 reply-to=4757810689
  https://github.com/ChainSafe/lodestar/pull/10853#discussion_r4757886658
  Valid, but the window is very narrow. The old build's payload is retrieved from the 95% deadline onward, so the replacement has to be emitted in roughly the last 600 ms of the slot before and only arrive after the bou...
  @markolazic01 the past-slot return can move below the supersession scan, or simply go. The deadline check after the scan already covers past slots, since `getMsToDeadline` is negative there. The only difference is tha...
- #4757810689 chatgpt-codex-connector[bot] 2026-12-01T17:00:24Z packages/builder/src/services/bidder.ts:100
  https://github.com/ChainSafe/lodestar/pull/10853#discussion_r4757810689
  **<sub><sub>![P2 Badge](https://img.shields.io/badge/P2-yellow?style=flat)</sub></sub> Abort superseded builds before the past-slot guard**
  When a replacement `payload_attributes` event is emitted before the proposal slot but is delivered after the slot boundary, the `slot <= clock.getCurrentSlot()` return still runs before this cancellation scan. With th...
- #4757669539 lodekeeper 2026-12-01T16:50:10Z packages/builder/src/services/bidder.ts:105 reply-to=4741706005
  https://github.com/ChainSafe/lodestar/pull/10853#discussion_r4757669539
  Addressed in 4ae0596 and 37ea826. Late attributes are now skipped at debug level and counted as `deadlinePassed`, after any superseded build has been aborted.
- #4742319114 lodekeeper 2026-11-30T16:39:09Z packages/builder/src/services/bidder.ts:91 reply-to=4741938700
  https://github.com/ChainSafe/lodestar/pull/10853#discussion_r4742319114
  Verified on 37ea826, looks right. The superseded build is aborted before the late skip, and the check after `orchestrator.run` covers a payload that resolves just as the build gets superseded. The bidder tests pass 16...
- #4742130845 markolazic01 2026-11-30T16:24:53Z packages/builder/src/services/bidder.ts:91 reply-to=4741938700
  https://github.com/ChainSafe/lodestar/pull/10853#discussion_r4742130845
  applied in the lates commit [37ea826](https://github.com/ChainSafe/lodestar/pull/10853/commits/37ea826285cb7296fd33bda50d2c61734d5a0f75)
- #4742109629 lodekeeper 2026-11-30T16:23:16Z packages/builder/src/services/bidder.ts:91 reply-to=4741938700
  https://github.com/ChainSafe/lodestar/pull/10853#discussion_r4742109629
  Agreed, and the ordering comes from my skip suggestion. If the variant changes after the deadline, the late event now returns before the supersession loop, so the previous build keeps running. Its payload is retrieved...
  @markolazic01 moving the deadline check below the supersession loop (and above `activeBuilds.set`) fixes it. A late re-emission then aborts the superseded build (`superseded`) and skips the new one (`deadlinePassed`)....
- #4741938700 chatgpt-codex-connector[bot] 2026-11-30T16:10:15Z packages/builder/src/services/bidder.ts:91
  https://github.com/ChainSafe/lodestar/pull/10853#discussion_r4741938700
  **<sub><sub>![P2 Badge](https://img.shields.io/badge/P2-yellow?style=flat)</sub></sub> Abort superseded work before dropping late attributes**
  When a parent-payload variant changes just after the bid deadline while the previous variant is still in `getPayload` (which may run for the configured retrieval timeout), this early return runs before the supersessio...
- #4741706005 lodekeeper 2026-11-30T15:53:15Z packages/builder/src/services/bidder.ts:105
  https://github.com/ChainSafe/lodestar/pull/10853#discussion_r4741706005
  Since re-emissions are now expected, a late one is worth handling. The beacon node re-prepares on `ptc_quorum` and on a payload imported with a present PTC verdict. Both can land after the bid deadline (95% by default...

Review bodies
- #6203848860 lodekeeper 2026-12-05T15:16:05Z state=APPROVED
  https://github.com/ChainSafe/lodestar/pull/10853#pullrequestreview-6203848860
  Re-reviewed `3fb01c15d5` after integration with #10798. Both cancellation findings are resolved: stale pending variants are cleared, and supersession runs before submitted-bid deduplication without cancelling the matc...
  Validation: 113 focused local tests and all three previously failing regression probes pass. No remaining blocking finding. Ready for CI from my side; fork workflows still need maintainer approval.
- #6187830463 nflaig 2026-12-04T11:03:51Z state=COMMENTED
  https://github.com/ChainSafe/lodestar/pull/10853#pullrequestreview-6187830463
  🤖 Reviewed `679a937`. The cancellation and payload sanity checks look sound for the upstream single-build path; no standalone correctness blocker found.
  For our builder, cancellation must preserve retained alternate offers and payloads already promised in signed bids. We will keep our bounded sessions, handoff/release logic and late staged/API updates when integrating...
- #6136012843 chatgpt-codex-connector[bot] 2026-12-01T17:00:23Z state=COMMENTED
  https://github.com/ChainSafe/lodestar/pull/10853#pullrequestreview-6136012843
  <!-- codex-review-receipt:v1 -->
  ### 💡 Codex Review
- #6135841062 lodekeeper 2026-12-01T16:50:12Z state=APPROVED
  https://github.com/ChainSafe/lodestar/pull/10853#pullrequestreview-6135841062
  Ready from my side. It matches `v1.7.0-beta.5` (bid timing, `is_bid_compatible_with_head` and the envelope gossip checks). The late re-emission point and the codex ordering finding are fixed.
  On `37ea826` merged with current unstable: builder unit tests 313/313, cli builder tests 22/22, tsc and biome clean. This conflicts with #10798 in `bidder.ts` and its test, since both add `getMsToDeadline`, so whichev...
- #6115840608 chatgpt-codex-connector[bot] 2026-11-30T16:10:15Z state=COMMENTED
  https://github.com/ChainSafe/lodestar/pull/10853#pullrequestreview-6115840608
  <!-- codex-review-receipt:v1 -->
  ### 💡 Codex Review
- #6115513674 lodekeeper 2026-11-30T15:53:15Z state=COMMENTED
  https://github.com/ChainSafe/lodestar/pull/10853#pullrequestreview-6115513674
  Checked against consensus-specs `v1.7.0-beta.5` (`gloas/builder.md` and `p2p-interface.md`). It's aligned:
  - **Bid timing:** the bid gossip rule ignores bids received before `slot - 1 + get_payload_attestation_due_ms()`, and builder.md says to broadcast no earlier than that. Rejecting `deadlineBps < PAYLOAD_ATTESTATION_DUE...
