# PR 10853 merge-resolution maintainability review

Reviewer: review-wisdom
Reviewed commit: 2426cc7d29daccc405dd535971f322920fa3b78c
Generated at: 2026-12-05 00:06 UTC

## Verdict

No standalone maintainability or readability finding. The merged code does not need a scope redesign or style-only cleanup on this review's account. This is not a blanket correctness/merge endorsement: the crossed pending-variant replay scenario below is not covered by the current regression tests and was sent to the parent correctness review.

## Provenance and scope

Reviewer: review-wisdom
Reviewed commit: 2426cc7d29daccc405dd535971f322920fa3b78c

Compared old feature head `679a937803d8a924664dc212103b42a65469d138`, merge `ac7461155f545d75a493e4469d85aad0f76db5f1`, its upstream second parent `986d3a4bae86ca9a917de76bfc1427875f8fda34`, and final follow-up `2426cc7d29daccc405dd535971f322920fa3b78c`. Read the full supplied PR diff, remerge-resolution patch, metadata, all inline feedback, all review bodies and all issue comments, including the integration note at https://github.com/ChainSafe/lodestar/pull/10853#discussion_r4798939772.

Code findings and observations are scoped to the seven supplied changed files: metrics, bidder, executionPayloadBid, payloadOrchestrator and their three affected test files. No tests were run, no source files edited, no GitHub writes made and no additional agents started. The parent owns runtime verification.

## Merge and maintainability assessment

- `packages/builder/src/services/bidder.ts:102`: supersession remains a distinct operation before the new late-build eligibility guard. The old normal-deadline/past-slot returns are not accidentally preserved alongside the broader upstream timing policy. There remains one timing-policy helper (`getMsToGetPayload`), not two competing deadline implementations.
- `packages/builder/src/services/bidder.ts:128`: pending attributes continue using their cached dependent root, while the feature's generation-identity check remains immediately after the potentially asynchronous lookup. The check following payload retrieval and identity-safe `finally` cleanup are also retained, with comments explaining the non-obvious replacement invariant.
- `packages/builder/src/services/payloadOrchestrator.ts:79`: per-job cancellation, deduplication and identity-safe cleanup are unchanged from the previously reviewed feature head. The abort/rebuild test exercises the public lifecycle contract rather than inspecting private map state.
- `packages/builder/src/services/executionPayloadBid.ts`: sanity-check guards and their typed errors are unchanged from the old feature head, as are their tests. This merge does not introduce the optional native block-hash recomputation from the separate PR.
- `2426cc7` repairs duplicate clock setup and updates feature test calls to the upstream `{root, hash}` helper contract. Those are faithful fixture adaptations. Its change from the old `deadlinePassed` metric to the upstream silent/debug cutoff path is explicit, rather than a second late-build policy hidden in tests.

## Test fidelity at the actual conflict points

### Existing tests that meaningfully protect the merge

- `packages/builder/test/unit/services/bidder.test.ts:342`: replacing the old "ignore after bid deadline" expectation is justified by upstream #10798's intentional late-bidding policy. The revised test holds the old payload retrieval pending, emits the replacement at the normal deadline, allows only `MIN_BUILD_TIME`, and checks the published parent hash and absence of an old-variant ledger entry. It does not merely relax a call-count assertion to make both variants acceptable.
- `packages/builder/test/unit/services/bidder.test.ts:375`: after there is insufficient budget for another build before the attestation cutoff, the replacement still cancels the outstanding old retrieval without starting another build or submitting the old bid. This preserves the cancellation-before-rejection ordering under the newly extended timing window.
- `packages/builder/test/unit/services/bidder.test.ts:499`: the inherited late-preference replay test remains, including minimum build time and publication. The inherited cutoff-overrun test at line 575 explicitly moves the clock inside retrieval and checks that no bid reaches the ledger.
- `packages/builder/test/unit/services/bidder.test.ts:286` and `:303`: switch-back-to-the-original-variant and dependent-root-lookup supersession remain covered with known preferences. These are meaningful generation-ownership assertions, not tests mirroring private data structures.

Changing the old deadline and past-slot expectations is therefore appropriate, not evidence that the author changed tests to restore obsolete behavior. The final suite retains the two separately requested contracts, late replacement and late preference replay.

### Important coverage limit for correctness synthesis

The tests exercise those contracts separately, not their interaction. `packages/builder/test/unit/services/bidder.test.ts:408` only replays one pending variant; its multi-parent test at line 460 uses different beacon roots, which deliberately do not supersede each other.

The parent correctness review was given this concrete untested sequence: receive A, B and then A again for the same slot/beacon root while preferences are absent, await each, then receive the preferences. In `packages/builder/src/services/bidder.ts:140`, an existing pending A is not reordered; `onProposerPreferences` at line 298 then enumerates the pending map in A/B insertion order, and its calls now pass through the new active-build supersession logic. This is the meaningful combined state transition to verify, not a hypothetical new feature request. The related older-pending-A/new-active-B/replay-A sequence should not be assumed covered either.

No runtime failure is claimed by this persona. Do not equate passing the separately named late-replacement and replay tests with proof that stale pending variants cannot supersede the latest variant. Resolve this in the parent's correctness evidence and attach a focused regression if needed; avoid a generic refactor or broader builder-session redesign as part of this bounded review.
