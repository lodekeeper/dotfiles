PR discussion coverage for ChainSafe/lodestar#10893
Fetched counts:
- Issue comments: 8
- Inline review comments: 3
- Review bodies: 1
Display limit: latest 20 per surface

Local BACKLOG context (not GitHub discussion)
Non-authoritative context pointers only. Read referenced entries and surrounding context and verify their source/current head before a verdict; matches are not open findings, and no matches do not establish that other sessions have no findings.
Scan status: scanned
- BACKLOG.md:3
- BACKLOG.md:4

Issue comments
- #7491576563 markolazic01 2026-12-07T18:12:13Z
  https://github.com/ChainSafe/lodestar/pull/10893#issuecomment-7491576563
  resolved conflicts
- #7440389631 nflaig 2026-12-05T15:24:19Z
  https://github.com/ChainSafe/lodestar/pull/10893#issuecomment-7440389631
  🤖 Heads-up: https://github.com/ChainSafe/lodestar/pull/10996 removes FOCIL from heze. It drops `INCLUSION_LIST_COMMITTEE_SIZE` and `isForkPostHeze` from `executionPayloadBid.ts` and makes heze bids plain gloas bids, s...
- #7353302116 codecov[bot] 2026-12-03T22:52:42Z
  https://github.com/ChainSafe/lodestar/pull/10893#issuecomment-7353302116
  ## [Codecov](https://app.codecov.io/gh/ChainSafe/lodestar/pull/10893?dropdown=coverage&src=pr&el=h1&utm_medium=referral&utm_source=github&utm_content=comment&utm_campaign=pr+comments&utm_term=ChainSafe) Report
  :white_check_mark: All modified and coverable lines are covered by tests.
- #7394375253 markolazic01 2026-12-03T22:33:41Z
  https://github.com/ChainSafe/lodestar/pull/10893#issuecomment-7394375253
  Updated so zig ci fix lands and workflows pass in the next run
- #7380422080 nflaig 2026-12-03T13:48:36Z
  https://github.com/ChainSafe/lodestar/pull/10893#issuecomment-7380422080
  I suppose the checks are cheap enough now that we moved block hash computation into zig
- #7363186984 markolazic01 2026-12-03T00:26:07Z
  https://github.com/ChainSafe/lodestar/pull/10893#issuecomment-7363186984
  >bit skeptical about all these checks, there are many ways a payload can be invalid that we cannot check on the CL side, if you wanna make sure it's valid you'd have a execution client re-execute it. it's definitely f...
  (https://github.com/ChainSafe/lodestar/pull/10893#discussion_r4773074368)
- #7360430386 markolazic01 2026-12-02T22:14:55Z
  https://github.com/ChainSafe/lodestar/pull/10893#issuecomment-7360430386
  resolved conflicts
- #7351791569 chatgpt-codex-connector[bot] 2026-12-02T16:26:59Z
  https://github.com/ChainSafe/lodestar/pull/10893#issuecomment-7351791569
  <!-- codex-pull-request-review-summary -->
  <!-- codex-review-state:v1 {"code_review":{"commit_sha":"f4faa881cfc6fffb9b6f027f9191b33a47da4fa7","has_any_findings":false,"has_unresolved_findings":false,"status":"completed"},"security_review":{"commit_sha":null,"h...

Inline review comments
- #4798940214 nflaig 2026-12-04T11:03:53Z packages/builder/src/services/executionPayloadBid.ts:126 reply-to=4773074368
  https://github.com/ChainSafe/lodestar/pull/10893#discussion_r4798940214
  🤖 Follow-up from testing this against our builder: the cost scales with payload size. Including serialization and bid construction, local medians were 0.34 ms for the real 36.8 kB Sepolia fixture, 5.5 ms for a roughly...
  For a builder signing repeated revisions and several identities, putting this in every `createExecutionPayloadBid` call repeats the work on the same body. A reusable validation step before an immutable payload becomes...
- #4776266009 markolazic01 2026-12-02T21:24:05Z packages/builder/src/services/executionPayloadBid.ts:126 reply-to=4773074368
  https://github.com/ChainSafe/lodestar/pull/10893#discussion_r4776266009
  I understand, will simplify this then
- #4773074368 nflaig 2026-12-02T16:53:45Z packages/builder/src/services/executionPayloadBid.ts:126
  https://github.com/ChainSafe/lodestar/pull/10893#discussion_r4773074368
  bit skeptical about all these checks, there are many ways a payload can be invalid that we cannot check on the CL side, if you wanna make sure it's valid you'd have a execution client re-execute it. it's definitely fi...

Review bodies
- #6187831690 nflaig 2026-12-04T11:03:56Z state=COMMENTED
  https://github.com/ChainSafe/lodestar/pull/10893#pullrequestreview-6187831690
  🤖 Reviewed `7697ac2`. The native block-hash check looks correct and is compatible with our native constructor. It checks payload integrity without requiring geth or re-execution; it does not establish execution validi...
  For our repeated revisions and staged identities, I recommend separating payload validation from bid creation so the same immutable payload can be checked once before signing. Added measurements and the proposed bound...
