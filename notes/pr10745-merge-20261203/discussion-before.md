PR discussion coverage for ChainSafe/lodestar#10745
Fetched counts:
- Issue comments: 10
- Inline review comments: 17
- Review bodies: 8
Display limit: latest 20 per surface

Local BACKLOG context (not GitHub discussion)
Non-authoritative context pointers only. Read referenced entries and surrounding context and verify their source/current head before a verdict; matches are not open findings, and no matches do not establish that other sessions have no findings.
Scan status: scanned
- BACKLOG.md:3

Issue comments
- #7379686670 nflaig 2026-12-03T13:21:14Z
  https://github.com/ChainSafe/lodestar/pull/10745#issuecomment-7379686670
  merge conflicts
- #7164585840 codecov[bot] 2026-12-02T17:07:34Z
  https://github.com/ChainSafe/lodestar/pull/10745#issuecomment-7164585840
  ## [Codecov](https://app.codecov.io/gh/ChainSafe/lodestar/pull/10745?dropdown=coverage&src=pr&el=h1&utm_medium=referral&utm_source=github&utm_content=comment&utm_campaign=pr+comments&utm_term=ChainSafe) Report
  :x: Patch coverage is `98.38710%` with `1 line` in your changes missing coverage. Please review.
- #7303310140 markolazic01 2026-12-01T06:48:55Z
  https://github.com/ChainSafe/lodestar/pull/10745#issuecomment-7303310140
  self reviewed; lgtm;
- #7283295061 markolazic01 2026-11-30T15:37:17Z
  https://github.com/ChainSafe/lodestar/pull/10745#issuecomment-7283295061
  resolved both codex comments
- #7146620999 chatgpt-codex-connector[bot] 2026-11-30T15:21:56Z
  https://github.com/ChainSafe/lodestar/pull/10745#issuecomment-7146620999
  <!-- codex-pull-request-review-summary -->
  <!-- codex-review-state:v1 {"code_review":{"commit_sha":"1ddbf99ae0deccbe762273217de46bbc82edab0f","has_any_findings":true,"has_unresolved_findings":true,"status":"completed"},"security_review":{"commit_sha":null,"has...
- #7282715618 markolazic01 2026-11-30T15:16:11Z
  https://github.com/ChainSafe/lodestar/pull/10745#issuecomment-7282715618
  @codex review
- #7282357297 markolazic01 2026-11-30T15:03:22Z
  https://github.com/ChainSafe/lodestar/pull/10745#issuecomment-7282357297
  Heads-up on reorgs: won bids are settled by slot, the builder assumes a bid won up to the polled head is in that head's chain. If the winning block is not (side branch, or reorged out and back in across a poll), its p...
- #7242201408 markolazic01 2026-11-28T16:23:06Z
  https://github.com/ChainSafe/lodestar/pull/10745#issuecomment-7242201408
  merged to resolve minor conflicts
- #7109890500 lodekeeper 2026-11-23T18:15:17Z
  https://github.com/ChainSafe/lodestar/pull/10745#issuecomment-7109890500
  Checked this against `nflaig/builder`. It fits: the fork's README lists exactly this reconciliation as a remaining limitation. The fork runs the ledger per identity though (primary plus gossip-stage ledgers, each sett...
  - `pollBuilderStatus(tracker, ledger, epoch)` instead of `this.*`, so the fork can loop it over its identities
- #7108897968 markolazic01 2026-11-23T17:36:07Z
  https://github.com/ChainSafe/lodestar/pull/10745#issuecomment-7108897968
  merged to resolve conflicts

Inline review comments
- #4750356190 lodekeeper 2026-12-01T06:54:50Z packages/builder/src/builder.ts:269 reply-to=4741270198
  https://github.com/ChainSafe/lodestar/pull/10745#discussion_r4750356190
  Fixed in 325384b. The `builderStatusPolling` guard allows one poll at a time, so an older result can no longer land after a newer one. The new builder test fails without the guard.
- #4750355910 lodekeeper 2026-12-01T06:54:47Z packages/builder/src/builder.ts:271 reply-to=4741270185
  https://github.com/ChainSafe/lodestar/pull/10745#discussion_r4750355910
  Fixed in 325384b. `settlePayments` records the polled `stateSlot`, and `recordWin` settles a win at or below it. The new bidLedger test fails without the watermark.
- #4750308252 markolazic01 2026-12-01T06:48:47Z packages/builder/README.md:24 reply-to=4743304503
  https://github.com/ChainSafe/lodestar/pull/10745#discussion_r4750308252
  it's an improvement, applied
- #4743519844 lodekeeper 2026-11-30T18:18:15Z packages/builder/README.md:24 reply-to=4743304503
  https://github.com/ChainSafe/lodestar/pull/10745#discussion_r4743519844
  Suggestion:
  ```suggestion
- #4743304503 markolazic01 2026-11-30T17:59:41Z packages/builder/README.md:24
  https://github.com/ChainSafe/lodestar/pull/10745#discussion_r4743304503
  should probably rephrase this
- #4741424515 lodekeeper 2026-11-30T15:33:23Z packages/builder/src/builder.ts:269 reply-to=4741270198
  https://github.com/ChainSafe/lodestar/pull/10745#discussion_r4741424515
  Valid in principle, but narrower than it reads. By default the clock awaits each task within its own loop, but the slot loop and the epoch loop are independent. So after a failed poll, an epoch poll that is still runn...
  If the older poll finishes last, it writes back a balance and pending payments that are missing the payments of wins the newer poll already settled. That overstatement fails the same way as the reorg case: a bid the b...
- #4741424070 lodekeeper 2026-11-30T15:33:20Z packages/builder/src/builder.ts:271 reply-to=4741270185
  https://github.com/ChainSafe/lodestar/pull/10745#discussion_r4741424070
  Valid, but narrow. `settlePayments(head.slot)` only marks records that already have a win, and `recordWin` runs from `BlockObserver` once it has fetched the block. So a block at or below the captured head, whose fetch...
  It errs on the safe side. The value is reserved twice, so the builder under-bids until the next successful poll, at most an epoch later. If you want to close it, a watermark is cheap: keep the highest settled `stateSl...
- #4741270185 chatgpt-codex-connector[bot] 2026-11-30T15:21:53Z packages/builder/src/builder.ts:271
  https://github.com/ChainSafe/lodestar/pull/10745#discussion_r4741270185
  **<sub><sub>![P2 Badge](https://img.shields.io/badge/P2-yellow?style=flat)</sub></sub> Preserve settlement for wins observed after the poll**
  If the state poll completes while `BlockObserver` is still fetching a block at or below `head.slot`, this call finds no recorded win and forgets that the slot was already accounted for. When `recordWin` runs later, it...
- #4741270198 chatgpt-codex-connector[bot] 2026-11-30T15:21:53Z packages/builder/src/builder.ts:269
  https://github.com/ChainSafe/lodestar/pull/10745#discussion_r4741270198
  **<sub><sub>![P2 Badge](https://img.shields.io/badge/P2-yellow?style=flat)</sub></sub> Serialize status polls before retrying in the next slot**
  After a failed poll leaves `builderStatusStale` true, an epoch poll that spans into the next slot runs concurrently with the slot retry. If the newer poll finishes first and settles a newly won bid, the older poll can...
- #4741136054 lodekeeper 2026-11-30T15:12:08Z packages/builder/src/builder.ts:265 reply-to=4687601220
  https://github.com/ChainSafe/lodestar/pull/10745#discussion_r4741136054
  Resolved by 1ddbf99. Wins are now settled by the slot of the polled head, and that state counts the payment whether it's still pending, already a pending withdrawal after `settle_builder_payment`, or debited. So the e...
- #4695720991 nflaig 2026-11-25T13:39:37Z packages/builder/src/services/bidLedger.ts:233
  https://github.com/ChainSafe/lodestar/pull/10745#discussion_r4695720991
  > 🤖 AI-generated review comment (Claude Code)
  The epoch poll runs at the epoch tick, when the head is usually still in the previous epoch, so this only fires at the start of epoch `bidEpoch + 3`, 65 to 96 slots after the win. That is roughly the old 3 epoch timer...
- #4687845614 lodekeeper 2026-11-24T23:15:29Z packages/builder/src/builder.ts:265 reply-to=4687598203
  https://github.com/ChainSafe/lodestar/pull/10745#discussion_r4687845614
  Agreed. This is the same issue as my inline on the same line (r4687601220): `settle_builder_payment` empties the entry when the next full block applies the parent payload, so the predicate never matches the normal won...
- #4687601220 lodekeeper 2026-11-24T22:49:35Z packages/builder/src/builder.ts:265
  https://github.com/ChainSafe/lodestar/pull/10745#discussion_r4687601220
  The payment doesn't stay in `builder_pending_payments` until the epoch transition anymore. With the deferred payload (alpha.6), the next block that builds on our full block runs `apply_parent_execution_payload`: `sett...
  Temporary test on this head: a win of 5 at slot 1, head at 2 with the payment as pending withdrawal, gives `pendingPaymentsGwei + getUnsettledValueGwei(1)` = 10 instead of 5. A builder that wins every slot holds back ...
- #4687598203 chatgpt-codex-connector[bot] 2026-11-24T22:49:15Z packages/builder/src/builder.ts:265
  https://github.com/ChainSafe/lodestar/pull/10745#discussion_r4687598203
  **<sub><sub>![P1 Badge](https://img.shields.io/badge/P1-orange?style=flat)</sub></sub> Reconcile bids after their payments move to withdrawals**
  When a normal full child block follows a won bid, `applyParentExecutionPayload` moves that bid from `builder_pending_payments` into `builder_pending_withdrawals` immediately (`packages/state-transition/src/block/proce...
- #4668698987 lodekeeper 2026-11-23T16:29:46Z packages/builder/src/builder.ts:247
  https://github.com/ChainSafe/lodestar/pull/10745#discussion_r4668698987
  Wins are released by slot only, and the three requests each resolve `head` on their own. A win can drop out of both the poll and the ledger in two ways:
  - the head switches between `getBuilderPendingPayments` and the other two reads, so payments come from one branch and withdrawals and balance from the other
- #4668699004 lodekeeper 2026-11-23T16:29:46Z packages/builder/test/unit/builder.test.ts:267
  https://github.com/ChainSafe/lodestar/pull/10745#discussion_r4668699004
  Changing `settlePaymentsBefore(headSlot + 1)` to `settlePaymentsBefore(headSlot)` keeps all tests green, since the wins here are at slots 1 and 3 with the head at 2. A win at exactly the head slot, and a `head_v2` tha...
- #4668699017 lodekeeper 2026-11-23T16:29:46Z packages/builder/src/services/builderStatusTracker.ts:49
  https://github.com/ChainSafe/lodestar/pull/10745#discussion_r4668699017
  nit: if this fails, every win since the last good poll stays reserved for another full epoch; retrying on the next slot until a poll succeeds would recover sooner. Also, if it fails at startup the status is `active` b...

Review bodies
- #6126465982 lodekeeper 2026-12-01T06:54:51Z state=APPROVED
  https://github.com/ChainSafe/lodestar/pull/10745#pullrequestreview-6126465982
  LGTM on c4dedd1.
  - 325384b addresses both codex P2s. Wins observed after the poll are settled through the `settledSlot` watermark, and `builderStatusPolling` serializes the epoch poll and the slot retry.
- #6115288026 lodekeeper 2026-11-30T15:42:41Z state=APPROVED
  https://github.com/ChainSafe/lodestar/pull/10745#pullrequestreview-6115288026
  Approving. I held back last time only because I took the ancestry suggestion for Nico's own design call. It came from his AI triage, and on the merits, settling by slot with the documented reorg limitation is fine.
  `1ddbf99..325384b` adds the README limitation, skips a poll while one is in flight, and settles a win observed after the poll that covers its slot. The new tests pin both: allowing concurrent polls fails "does not pol...
- #6114913745 chatgpt-codex-connector[bot] 2026-11-30T15:21:53Z state=COMMENTED
  https://github.com/ChainSafe/lodestar/pull/10745#pullrequestreview-6114913745
  <!-- codex-review-receipt:v1 -->
  ### 💡 Codex Review
- #6114740919 lodekeeper 2026-11-30T15:12:10Z state=COMMENTED
  https://github.com/ChainSafe/lodestar/pull/10745#pullrequestreview-6114740919
  The new direction looks right to me. All three reads are pinned to the state root of the head captured before the poll, and wins up to that head's slot are released. That state counts each payment whatever form it is ...
  Reverting each piece fails a test:
- #6058646367 nflaig 2026-11-25T13:39:37Z state=COMMENTED
  https://github.com/ChainSafe/lodestar/pull/10745#pullrequestreview-6058646367
  > 🤖 AI-generated review (Claude Code)
  Not ready yet. Reading one head state is the right direction, but besides the open thread on the settle predicate, the age fallback releases wins about as late as the old timer (inline).
- #6048625307 lodekeeper 2026-11-24T22:49:35Z state=COMMENTED
  https://github.com/ChainSafe/lodestar/pull/10745#pullrequestreview-6048625307
  Reading one state, the retry on the next slot and the new tests cover my earlier points. One problem with settling by pending payment, inline.
  Builder unit tests 292/292 and tsc clean on `3cd89ce`.
- #6048621878 chatgpt-codex-connector[bot] 2026-11-24T22:49:15Z state=COMMENTED
  https://github.com/ChainSafe/lodestar/pull/10745#pullrequestreview-6048621878
  <!-- codex-review-receipt:v1 -->
  ### 💡 Codex Review
- #6025331064 lodekeeper 2026-11-23T16:29:46Z state=COMMENTED
  https://github.com/ChainSafe/lodestar/pull/10745#pullrequestreview-6025331064
  The accounting matches the spec: payments plus withdrawals filtered by builder index is `get_pending_balance_to_withdraw_for_builder`, and `balance - MIN_DEPOSIT_AMOUNT - pending - unsettled` matches `can_builder_cove...
  Builder unit tests 285/285 and tsc clean on `40d56fc`.
