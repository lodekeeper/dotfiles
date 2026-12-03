# PR #10798: incremental functional review

Reviewer: review-bugs
Reviewed commit: 11a1f8895324a5f2044704ed2dcf81e8aa24b5e3
Compared commit: f8b731825c24208755f02bfb242425d03f64fffd
Scope: latest four-file delta only; source inspection, no test execution or source changes.

## Finding

### [P2] Recheck the attestation cutoff after asynchronous payload retrieval

- **File:Line:** `packages/builder/src/services/bidder.ts:156-160` (new post-build guard), with scheduling at lines 264-276.
- **Bug:** The new cutoff only checks whether the scheduled `getPayload` request fits before the attestation deadline. `orchestrator.run()` returns after the asynchronous `getPayload` response, and the post-build guard only checks the observed head slot. There is no deadline check before recording and publishing the returned bid. With a 12-second Gloas slot, known preferences and no proposal-slot head, starting at proposal-slot +2400ms schedules retrieval at +2900ms; an ordinary 200ms retrieval publishes at +3100ms, after the +3000ms cutoff, despite passing both new pre-build checks.
- **Impact:** In the newly admitted current-slot path the builder publishes and gossips bids after its advertised usefulness cutoff, when timely attesters have already voted without the proposal. This is not a consensus-invalid bid: beacon-node validation accepts bids throughout the current slot, so that later layer does not enforce this policy. The concrete impact is useless late bidding/work, not a demonstrated financial loss.
- **Fix:** Retain the absolute proposal-slot attestation cutoff and check the actual current time after `orchestrator.run()` and before storing/recording/publishing the bid. Optionally bound retrieval by the remaining cutoff budget. A fresh call to `getMsToGetPayload()` is not equivalent to an expiry check because it reserves another `MIN_BUILD_TIME` even though the payload is already built.
- **Evidence:** `PayloadOrchestrator.runJob()` waits until `getPayloadAt`, then gives `source.getPayload()` an independent `getPayloadTimeout` (lines 106-111); the default is 1000ms (`packages/builder/src/defaults.ts:15`). `Clock.msToSlot()` uses `Date.now()` (`packages/state-transition/src/util/clock.ts:87-88`). Gloas attesters race block arrival against the configured attestation deadline (`packages/validator/src/services/attestation.ts:78-85`). Bid validation checks current/next slot but not the attestation deadline (`packages/beacon-node/src/chain/validation/executionPayloadBid.ts:111-121`). This is source-traced; the parent owns runtime confirmation and final materiality assessment.

## Other examined paths

- The previous-slot scheduled retrieval arithmetic and the proposal-slot cutoff use the correct respective fork timings.
- Rechecking the head slot after dependent-root lookup and after payload construction handles a head advancing during either await.
- Tracking the latest head slot, rather than a monotonic maximum, correctly allows the slot to decrease on a backward reorg.
- No separate actionable head-tracker or test-delta functional bug found.
