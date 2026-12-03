PR discussion coverage for ChainSafe/lodestar#10893
Fetched counts:
- Issue comments: 4
- Inline review comments: 2
- Review bodies: 0
Display limit: latest 20 per surface

Issue comments
- #7363186984 markolazic01 2026-12-03T00:26:07Z
  https://github.com/ChainSafe/lodestar/pull/10893#issuecomment-7363186984
  >bit skeptical about all these checks, there are many ways a payload can be invalid that we cannot check on the CL side, if you wanna make sure it's valid you'd have a execution client re-execute it. it's definitely f...
  (https://github.com/ChainSafe/lodestar/pull/10893#discussion_r4773074368)
- #7360430386 markolazic01 2026-12-02T22:14:55Z
  https://github.com/ChainSafe/lodestar/pull/10893#issuecomment-7360430386
  resolved conflicts
- #7353302116 codecov[bot] 2026-12-02T17:26:13Z
  https://github.com/ChainSafe/lodestar/pull/10893#issuecomment-7353302116
  ## [Codecov](https://app.codecov.io/gh/ChainSafe/lodestar/pull/10893?dropdown=coverage&src=pr&el=h1&utm_medium=referral&utm_source=github&utm_content=comment&utm_campaign=pr+comments&utm_term=ChainSafe) Report
  :white_check_mark: All modified and coverable lines are covered by tests.
- #7351791569 chatgpt-codex-connector[bot] 2026-12-02T16:26:59Z
  https://github.com/ChainSafe/lodestar/pull/10893#issuecomment-7351791569
  <!-- codex-pull-request-review-summary -->
  <!-- codex-review-state:v1 {"code_review":{"commit_sha":"f4faa881cfc6fffb9b6f027f9191b33a47da4fa7","has_any_findings":false,"has_unresolved_findings":false,"status":"completed"},"security_review":{"commit_sha":null,"h...

Inline review comments
- #4776266009 markolazic01 2026-12-02T21:24:05Z packages/builder/src/services/executionPayloadBid.ts:148 reply-to=4773074368
  https://github.com/ChainSafe/lodestar/pull/10893#discussion_r4776266009
  I understand, will simplify this then
- #4773074368 nflaig 2026-12-02T16:53:45Z packages/builder/src/services/executionPayloadBid.ts:148
  https://github.com/ChainSafe/lodestar/pull/10893#discussion_r4773074368
  bit skeptical about all these checks, there are many ways a payload can be invalid that we cannot check on the CL side, if you wanna make sure it's valid you'd have a execution client re-execute it. it's definitely fi...

Review bodies
- (none)
