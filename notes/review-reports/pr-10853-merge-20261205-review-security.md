# PR #10853 merge-resolution security review

Reviewer: review-security
Reviewed commit: 2426cc7d29daccc405dd535971f322920fa3b78c

## Security verdict

No security vulnerabilities identified in the merged payload-validation or per-job abort implementation. One concrete pending-replay correctness integration concern is recorded below for the parent and bug reviewer; no independent exploit or security severity is asserted.

## Verified scope

Read the complete supplied inline comments, issue comments, and review bodies, including the late-bidding and pending-preference integration notes. Inspected the net feature diff, the `ac7461155f` remerge resolution against parents `679a937803` and `986d3a4bae`, and the final follow-up commit. Findings are limited to the seven changed files supplied by the parent.

- `executionPayloadBid.ts:99` retains the expected `prevRandao`, timestamp, complete withdrawals equality, and nonempty-transaction checks before returning a bid. The sole production caller supplies the original beacon-node payload attributes. These checks are unchanged from the reviewed feature parent.
- `bidder.ts:102` cancels a superseded active variant before applying the late-build cutoff. Object-identity checks after dependent-root resolution and payload retrieval reject late completions of a cancelled generation, including an A/B/A replacement with a reused build ID. The matching `finally` guard cannot unregister its replacement.
- `payloadOrchestrator.ts:79` and `payloadOrchestrator.ts:103` retain per-job controllers, abort propagation through preparation/retry, waiting and retrieval, and controller-identity cleanup. Cancellation does not delete payloads already retained for signed bids. The post-retrieval cutoff and head checks from upstream late bidding remain before storage/signing.

## Correctness integration concern for parent verification

**`packages/builder/src/services/bidder.ts:102`, `:140`, `:298`: pending replay can select a superseded variant.**

Source-backed sequence, without running a test:

1. Preferences are absent. Fresh payload-attribute events select A, then B, then A again for the same slot and beacon parent root.
2. The cancellation scan covers only active builds. Each missing-preferences invocation has already left that map. Pending entries remain in insertion order `[A, B]`; the repeated A does not refresh its position or remove B because `pendingPayloadAttributes.has(buildId)` is true.
3. Preferences arrive while the slot is still eligible. `onProposerPreferences` replays A then B. Both reuse their cached dependent roots, so A starts its build before B's replay cancels it. B survives although the latest real event selected A.
4. The builder attempts a bid for the deselected B variant and loses the valid A build. The existing selected-again test supplies preferences beforehand, while the replay tests use one variant, so neither covers this composition.

The new cancellation policy makes this a combined-path regression: upstream replay did not cancel A when starting B. Forwarded the sequence to the parent for a narrow runtime probe. Keep only the latest pending selection per slot/root, or otherwise distinguish fresh selection events from replayed cached attributes.

## Verification boundary

Source inspection only. No tests, source edits, GitHub writes, or further agents. Parent and bug reviewer own runtime confirmation and final correctness classification.
