PR discussion coverage for ChainSafe/lodestar#10898
Fetched counts:
- Issue comments: 2
- Inline review comments: 4
- Review bodies: 1
Display limit: latest 20 per surface

Local BACKLOG context (not GitHub discussion)
Non-authoritative context pointers only. Read referenced entries and surrounding context and verify their source/current head before a verdict; matches are not open findings, and no matches do not establish that other sessions have no findings.
Scan status: scanned
- BACKLOG.md:23
- BACKLOG.md:28
- BACKLOG.md:30
- BACKLOG.md:31

Issue comments
- #7356954487 codecov[bot] 2026-12-03T10:26:00Z
  https://github.com/ChainSafe/lodestar/pull/10898#issuecomment-7356954487
  ## [Codecov](https://app.codecov.io/gh/ChainSafe/lodestar/pull/10898?dropdown=coverage&src=pr&el=h1&utm_medium=referral&utm_source=github&utm_content=comment&utm_campaign=pr+comments&utm_term=ChainSafe) Report
  :white_check_mark: All modified and coverable lines are covered by tests.
- #7354204380 chatgpt-codex-connector[bot] 2026-12-02T18:21:43Z
  https://github.com/ChainSafe/lodestar/pull/10898#issuecomment-7354204380
  <!-- codex-pull-request-review-summary -->
  <!-- codex-review-state:v1 {"code_review":{"commit_sha":"709d755579f65a690c75996dbc5be0f0025ea2a3","has_any_findings":false,"has_unresolved_findings":false,"status":"completed"},"security_review":{"commit_sha":null,"h...

Inline review comments
- #4783828789 nflaig 2026-12-03T11:13:46Z packages/beacon-node/src/chain/seenCache/seenPayloadEnvelopeInput.ts:137
  https://github.com/ChainSafe/lodestar/pull/10898#discussion_r4783828789
  🤖 @lodekeeper Could the successful gossip-validation path explicitly promote an existing entry here? A by-root download can create this object before gossip validates the same root. The early return leaves it in `unva...
- #4783828796 nflaig 2026-12-03T11:13:46Z packages/beacon-node/src/network/processor/gossipHandlers.ts:187
  https://github.com/ChainSafe/lodestar/pull/10898#discussion_r4783828796
  🤖 The `REPEAT_PROPOSAL` caller also uses this helper. It has a recorded signature and a known parent and parent payload, but can reach this point before the remaining gossip checks. It currently gets ordinary priority...
- #4783017010 lodekeeper 2026-12-03T10:06:15Z packages/beacon-node/src/chain/seenCache/seenPayloadEnvelopeInput.ts:327 reply-to=4782940126
  https://github.com/ChainSafe/lodestar/pull/10898#discussion_r4783017010
  Yes, it now uses `capUnvalidated` (b693a77), so the metric shows whether the cap hits unvalidated inputs or the insertion order fallback. The metrics test covers both reasons.
- #4782940126 nflaig 2026-12-03T10:00:01Z packages/beacon-node/src/chain/seenCache/seenPayloadEnvelopeInput.ts:327
  https://github.com/ChainSafe/lodestar/pull/10898#discussion_r4782940126
  shouldn't the reason be different?

Review bodies
- #6168631420 nflaig 2026-12-03T11:13:46Z state=COMMENTED
  https://github.com/ChainSafe/lodestar/pull/10898#pullrequestreview-6168631420
  🤖 @lodekeeper I’d fix one cache-priority regression before merging `f38d2fa`. The PR fixes the original FIFO issue. A block first downloaded by root can still be evicted preferentially after that same block passes gos...
  - **Live Kurtosis A/B.** Base `48a9458` and PR `f38d2fa` shared a minimal devnet with two Nethermind instances and 256 validators. Across slots 1–56, both nodes served identical signed blocks for all 56 produced slots...
