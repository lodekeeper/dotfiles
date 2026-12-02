# PR #10892: Devil's Advocate review

Reviewer: review-devils-advocate
Reviewed commit: 4fae458b94158b4cb5b8a9a9318aa938bb7f2384

## Devil's Advocate Review

### Overall Assessment

The approach is fundamentally sound: an additive subsidy provides a capability distinct from the existing absolute minimum, and an optional proposal-slot cutoff is a small, stateless way to bound when it applies.

### Objections

None requiring an implementation change.

### Premise clarification, not a blocker

The motivation that the builder currently has no way to bid above payload value is overstated. minValueGwei already permits that when it exceeds the computed payload share. For example, with shareBps=10000, fixedCostGwei=0, payload value 100 and minimum 200, the existing policy bids 200.

That does not make this PR redundant. A floor of 200 bids only 1000 for a payload worth 1000, whereas a subsidy of 200 bids 1200. The proposed feature provides a fixed premium regardless of payload value, subject to the existing maximum and collateral check. If the sole goal were an empty first-fork-slot bid, a suitable existing floor would suffice; willingness to pay that premium above ordinary payload value is the stronger justification for this feature.

Concrete documentation suggestion: describe the new capability as an additive, optionally time-bounded premium rather than the first support for overbidding. This does not justify replacing the implementation with the floor because those semantics differ.

### Cutoff assessment

- Proposal-slot-based expiry is preferable to a wall-clock timer or mutable activation state. Bids are built in the previous slot, so passing the actual proposal slot through BidContext is correct.
- Including the configured slot makes the first slot of a scheduled fork straightforward to target. With no cutoff, perpetual subsidization is explicitly opt-in through the nonzero subsidy setting, since the default subsidy is zero.
- The cutoff disables only the subsidy. A nonzero minValueGwei can still produce bids above payload revenue after the cutoff; that is the existing floor continuing to apply, not an expiry failure.
- The maximum cap and insufficient-cover rejection retain authority. A subsidy is not a guarantee of winning against arbitrarily larger competing bids, and a configured maximum can cap away some or all of it.

### Spec interpretation

Pinned consensus-specs v1.7.0-beta.5 permits external-builder bids backed by the builder's collateral without requiring the bid to be bounded by payload revenue. process_execution_payload_bid delegates that check to can_builder_cover_bid; the latter compares bid_amount with the builder balance after reserving the minimum deposit and pending withdrawals. Subsidization is therefore a local economic policy, not a speculative interpretation of a new consensus requirement.

Sources:

- https://github.com/ethereum/consensus-specs/blob/v1.7.0-beta.5/specs/gloas/beacon-chain.md#new-can_builder_cover_bid
- https://github.com/ethereum/consensus-specs/blob/v1.7.0-beta.5/specs/gloas/beacon-chain.md#new-process_execution_payload_bid
- Freshly fetched upstream master 7091c5ce6 (2026-12-02) preserves this distinction.

### Hidden costs

Two optional pricing parameters and one new context field carrying the proposal slot already known by the bidder. No persistent state, fork-specific subsidy code, additional network request, or new service is introduced. The changed tests cover an active subsidy, absent cutoff, the inclusive boundary and following slot, the maximum cap, collateral rejection, and invalid option values. I did not independently execute tests in this persona review.

### Verdict

SOUND: no fundamental issues. Clarify the motivation, but retain the additive policy and optional cutoff.
