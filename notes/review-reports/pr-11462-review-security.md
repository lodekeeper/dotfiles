# PR #11462 security review: tolerate clock disparity when checking peer fork digest

Reviewer: review-security
Reviewed commit: ee5463af64fe1ce5477dcdd8ee5d7c65b7ce5f39

## Result

No security vulnerabilities identified.

## What was checked

**Where the accepted digests come from** (`peerManager.ts:415-422`)
- The extra digests are built only from our local clock, `MAXIMUM_GOSSIP_CLOCK_DISPARITY`, our fork schedule and our genesis validators root. Nothing the peer sends goes into them.
- `slotWithPastTolerance` / `slotWithFutureTolerance` compute floor(slot at now ∓ 0.5 s). The window is inclusive at exactly 500 ms, which matches the `<=` used by `isCurrentSlotGivenGossipDisparity`.
- Before genesis the slot is negative. `getForkBoundaryAtEpoch` clamps it to epoch 0.
- `forkBoundary2ForkDigest` is keyed by boundary epoch, so blob parameter only (BPO) boundaries and boundaries that share an epoch both resolve. This is the same path `chain.getStatus()` uses for our own digest, so it cannot throw here when it doesn't throw there. Even if it did, the call is inside the existing try/catch.
- Away from a boundary, both clock digests equal our current digest, so the check is unchanged. Within 500 ms of a boundary the accepted set is at most {old, new}. Two boundaries are at least one epoch apart, so a third digest can never be accepted.

**Another network.** A digest commits to the genesis validators root and fork version (plus blob parameters for BPO). A peer on another network or another genesis can't match unless it hits a 4-byte digest collision, which is a pre-existing limitation. The "rejects another network" test covers this with a different genesis validators root.

**A peer that never upgraded (minority fork).**
- It is accepted with the old digest only if its status reaches us within 500 ms after the boundary. It then stays relevant until the next status exchange (`STATUS_INTERVAL_MS`, 5 min), where it is rejected.
- That exposure is the same as before this PR. Nothing re-statuses peers at a fork boundary (`onEpoch` in `networkCore.ts` only updates the local status cache and topics), so a non-upgraded peer that statused us shortly before the fork already stayed connected for up to 5 min.

**Malicious peers**
- The fork digest is peer-asserted and was never a trust boundary. An attacker can always echo our exact digest, so widening the accepted set by one digest for ±500 ms gives an attacker nothing new.
- No cool-down or scoring is bypassed: other irrelevance checks and RPC scoring are unchanged.

**What happens after acceptance**
- `peerData.status.forkDigest` isn't read anywhere else in `network/` or `sync/`.
- Reqresp context bytes come from the payload's slot or fork, not the peer's status.
- Gossip topics for both boundaries stay subscribed for `FORK_EPOCH_LOOKAHEAD` epochs on either side of the fork.
- Peer scoring is unchanged.

**DoS.** Each status adds two slot computations, a loop over at most ~15 boundaries and two map lookups. That cost is negligible, and Status requests are already rate-limited.

**Tests.** `peerManager.test.ts` and `assertPeerRelevance.test.ts` pass at the PR head (39/39). The fork-boundary cases use a real `Clock` with fake timers, cover both a hard fork (gloas) and a BPO fork, and assert both the relevance status and the cool-down. The accept cases (±400 ms) would fail without the change.

## Non-security note (out of scope, for the functional reviewer)

`forkName` passed to `assertPeerRelevance` is still taken from `clock.currentSlot`. At a boundary into a fork that changes the `Status` shape (only Fulu so far, with `earliestAvailableSlot`), a peer that is still on the previous fork and sends the old status would still be rejected with `NO_EARLIEST_AVAILABLE_SLOT`. This doesn't affect gloas or later forks, and Fulu has already activated on mainnet.
