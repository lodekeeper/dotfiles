# PR #10853 merge-resolution functional review

Reviewer: review-bugs
Reviewed commit: 2426cc7d29daccc405dd535971f322920fa3b78c
Prior reviewed head: 679a937803d8a924664dc212103b42a65469d138
Merge commit: ac7461155f545d75a493e4469d85aad0f76db5f1
Merged upstream parent: 986d3a4bae86ca9a917de76bfc1427875f8fda34

Scope: the seven-file changed-path allowlist, focusing on #10798 late/pending bidding combined with #10853 supersession/job abortion. Read all four issue-comment bodies, eleven inline-comment bodies, and twelve review bodies in the saved GitHub discussion artifacts, plus the full diff and remerge resolution. Persona work was source inspection only; no tests, source edits, GitHub writes, or further agents were performed by this reviewer. Parent-provided runtime evidence was subsequently inspected, as attributed below.

## Findings

### [P2] Remove superseded pending variants before preference replay can treat them as new events

- **File:Line:** `packages/builder/src/services/bidder.ts:100-109`; interaction with pending insertion at lines 138-150 and replay at lines 298-308.
- **Bug:** The supersession scan only removes `activeBuilds`. A variant waiting for preferences is no longer active after its invocation returns, so its `pendingPayloadAttributes` entry survives subsequent selections. Replaying those old entries invokes the same superseding entry point as a fresh beacon-node event. For a fixed slot and beacon parent root, receive A, B, then A again while preferences are absent. The map remains ordered `[A, B]` because the repeated A entry is not reinserted. On preference arrival replay starts selected A, then stale B cancels A and is the only surviving build. The current A-to-B-to-A unit test does not cover this: it installs preferences before all three events.
- **Production reachability:** Empty A to full B to empty A is supported by the actual node. Initial attributes can use the empty head. `onExecutionPayloadImported()` re-prepares when an envelope was locally timely, before a PTC verdict is required (`prepareNextSlot.ts:565-581`). A subsequent negative timeliness/data-availability PTC quorum re-prepares again (`:553-555`), and `shouldBuildOnFull()` rejects the full variant for that verdict (`protoArray.ts:928-941`, native `store.zig:1912-1919`). The same beacon block root is retained while its selected payload hash changes. The node emits the attributes corresponding to that selected hash (`prepareNextSlot.ts:426-438,461-470`).
- **Additional reachable ordering:** Queue A without preferences; receive newer B and leave its dependent-root lookup in flight; receive preferences and replay pending A. Replay A cancels newer active B before B's root lookup finishes. B then fails its active-token check and only stale A builds. `Builder.subscribeToEvents()` invokes handlers without serial awaiting (`builder.ts:333-335`), and root lookup is explicitly awaited, so a batched SSE delivery or delayed duties API permits this ordering without a three-way variant cycle.
- **Impact:** The selected variant receives no bid from this build, while the stale variant is signed and submitted. A real beacon node ignores the latter as incompatible with its selected head branch (`validation/executionPayloadBid.ts:147-156`); the publisher has already recorded it (`bidPublisher.ts:83-92`). This defeats the point of both pending-preference replay and supersession when combined.
- **Fix:** Track the most recently announced variant per `(slot,parentBlockRoot)` and clear the superseded variant's pending attributes as well as aborting its active job. Preference replay must not become a fresh variant-selection announcement. Add a pending-preferences A-to-B-to-A regression and/or the delayed-dependent-root ordering above.

### [P2] Apply supersession even when the restored variant already has a signed bid

- **File:Line:** `packages/builder/src/services/bidder.ts:95-103`.
- **Bug:** `ledger.hasSubmitted()` returns before the supersession scan. In the merged late-bidding window, A can publish at the normal deadline, B can be selected and start a late replacement build, and A can be selected again while B builds. The A event returns because its signed bid is recorded, without removing B's active token or aborting B's orchestrator job. B then passes the post-build token check and submits a bid for the deselected variant. The new late-build support makes this ordering possible after the normal deadline; the older standalone branch refused to start B in that window.
- **Impact:** An obsolete build is submitted instead of being aborted, producing a beacon-node incompatibility rejection/error and a recorded signed B bid. A's existing retained offer remains available, so this finding does not claim that A's payload is lost. Because `hasSubmitted()` includes signed bids even if the publish failed (`bidLedger.ts:90-91`), another selection of B cannot retry that rejected submission.
- **Fix:** Perform the supersession scan before the signed/submitted dedupe return, excluding the current `buildId` so that an already active matching build is not aborted. Preserve the existing A signed bid and retained payload; only cancel B. Cover publish A, start late B, restore A before B returns.

## Other examined paths

- Conflict resolution correctly removed the old proposal-slot/normal-deadline guards and retained the late retrieval cutoff.
- The actual post-retrieval cutoff check from #10798 is preserved; the previously reported late-publication overrun is not present at this head.
- Active-build identity tokens protect both a delayed dependent-root completion and a payload completion racing with supersession; guarded `finally` cleanup does not unregister a same-ID replacement.
- Orchestrator per-job abort removes the entry before aborting, permits rebuilding the same ID, forwards global abort, and uses identity-aware completion cleanup.
- No separate actionable correctness issue found in the timestamp/withdrawals/empty-transaction checks or the other allowlisted files.

## Parent-confirmed runtime evidence

The parent ran the following against untouched exact-head sources at `2426cc7d29daccc405dd535971f322920fa3b78c`; this reviewer inspected the saved logs and scratch fixture but did not execute the tests. The four allowlisted production source files still match that commit.

- Existing focused tests: **110/110 passed**, four test files, saved in `memory/reviews/pr-10853-merge-2026-12-05/tests.log`.
- Added regression probes: **3/3 fail on the intended parent/count assertions**, saved in `memory/reviews/pr-10853-merge-2026-12-05/repro-all.log`; scratch test is `packages/builder/test/unit/services/review10853.repro.test.ts` in the isolated review worktree.
- Finding 1, pending A-to-B-to-A: expected selected A parent hash (`0x05…05`), actual publishing call uses stale B (`0x0a…0a`).
- Finding 1, pending A versus B awaiting duties: expected selected B (`0x0a…0a`), actual publishing call uses stale A (`0x05…05`).
- Finding 2, published A then late B then A selection: expected one publish call (the original A), actual two calls (A, then obsolete B).

These probes use the real bidder/orchestrator/publisher/ledger path but mock the downstream beacon API. They prove attempted publication and wrong build selection, not network acceptance. Rejection of the obsolete variant is independently source-traced through the beacon-node compatibility validator. The first finding loses the current selection's bid opportunity; the second retains A's existing offer but incorrectly submits B. Neither finding demonstrates a consensus-invalid block, a security exploit, a lost retained payload, or a realized payment loss. Both are P2 functional integration defects.
