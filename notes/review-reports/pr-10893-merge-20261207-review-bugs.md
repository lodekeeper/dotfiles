# PR #10893 latest merge: functional correctness review

Reviewer: review-bugs
Reviewed commit: f0caea482025953bb57d674533879ac8dce91c15

No functional bugs found.

## Reviewed scope

Source-only review of the nine-file allowlist in `memory/reviews/pr-10893-merge-2026-12-07/changed-files.txt`, the full PR diff, and the remerge/conflict-resolution diff. Verified the checkout is the exact requested merge with parents `7697ac292a461e85e6010137514466aade504fb4` and `fef99864eeec222c34b79257b75f7ee2618080b7`. Read checkout `AGENTS.md` and the bug-hunter persona. Read all saved issue comments (8), inline review comments (3), and review submissions (4), including Nico's latest explicit position that the integrity check stays and validation-boundary extraction is nonblocking.

## Merge checks

- `bidder.ts` and `payloadOrchestrator.ts` are byte-identical to the previously reviewed/tested #10853 merge `59a88c9f57881b6c52375e6591ab22b8724ea0dc`. Their conflict resolutions preserve the `3fb01c1` fixes rather than reverting them.
- Active supersession runs before duplicate/already-submitted returns and before the timing eligibility check. It excludes the incoming build ID, so a duplicate does not cancel itself. Reselecting a variant that was already bid on still cancels another active variant.
- Pending attributes for the superseded variant are removed before the dependent-root await. An old callback cannot repopulate them after supersession because its build-instance identity is rechecked. Replay retains the cached dependent root, while different parent beacon roots remain independent.
- Build-instance identity and controller-identity finalizers preserve replacement builds after A-to-B-to-A selection. Per-job abort reaches preparation, the retrieval wait, and retrieval.
- Upstream late bidding remains: payload retrieval uses `getMsToGetPayload`, including `MIN_BUILD_TIME`, while the attestation cutoff and proposed-slot checks run after dependent-root resolution and again after retrieval. The obsolete pre-deadline-only helper was removed rather than accidentally restoring it.
- FOCIL removal is combined with the new validation: obsolete Heze inclusion-list input variants, imports, and tests are removed; the bidder accepts post-Gloas forks and constructs the now-common Gloas bid. Native hash inputs continue to use the payload's actual fork. The native implementation and its source tests explicitly share the Gloas/Heze execution-header layout.
- The native hash helper still passes fork sequence, serialized execution payload, parent beacon block root, and serialized execution requests, matching the beacon-node wrapper. The check runs after timestamp/withdrawal/empty-transaction validation and before bid signing/publication. Hash mismatch, changed parent root, and changed execution requests remain covered by source-level regression tests.
- Test fixtures now compute matching advertised hashes where the new check is reached. The changed cancellation tests retain both the late-replacement path and the too-late replacement cancellation path; pending replay tests retain the supersession cases.

The meaningful production difference from `59a88c9` is the native hash helper/check in `executionPayloadBid.ts`; bidder scheduling and cancellation are unchanged. No concrete introduced functional or merge-resolution regression was identified on the allowed files.

## Verification limits

No tests, builds, source edits, or GitHub writes were performed by this reviewer. Runtime verification belongs to the parent review; this report does not claim CI success or re-execution validity of payloads.
