## Devil's Advocate Review

Reviewer: review-devils-advocate
Reviewed commit: 11a1f8895324a5f2044704ed2dcf81e8aa24b5e3
Compared against: f8b731825c24208755f02bfb242425d03f64fffd

### Overall Assessment

The approach is fundamentally sound: it separates the usual retrieval target from the last useful late-build window, on both fresh attributes and queued replay, without creating a second bidding pipeline.

### Premise and Spec Checks

- **Late bids are permitted, not a new consensus requirement.** Tagged `v1.7.0-beta.5` builder specification explicitly says: “Builders can broadcast a payload bid for the current or the next slot's proposer to include.” The previous rejection at slot start was local builder policy, not a protocol restriction. Preserving `deadlineBps` as the normal target while extending recovery is consistent with the requested scope. [Builder activities](https://github.com/ethereum/consensus-specs/blob/v1.7.0-beta.5/specs/gloas/builder.md#constructing-the-signedexecutionpayloadbid).
- **The two attestation timings have different roles.** Bid gossip accepts current/next-slot bids, with the previous slot's payload-attestation due time as an earliest-arrival constraint. It does not impose the proposal slot's ordinary attestation due time as a bid-validity deadline. The new upper bound is therefore a deliberately narrower usefulness policy, not a claim that gossip rejects all later bids. [Bid gossip validation](https://github.com/ethereum/consensus-specs/blob/v1.7.0-beta.5/specs/gloas/p2p-interface.md#new-execution_payload_bid).
- **The head-slot guard does not exclude the proposer-reorg exception.** A bid must target a slot strictly after its parent. Head compatibility also permits building on the head's parent, but that exception requires `bid.slot == head.slot + 1`; it cannot rescue a bid whose target slot is at or behind the current head. Tracking the latest announced slot rather than a historical maximum also permits recovery after a head rollback. This guard need not duplicate full root/hash compatibility validation. [Head compatibility](https://github.com/ethereum/consensus-specs/blob/v1.7.0-beta.5/specs/gloas/p2p-interface.md#new-is_bid_compatible_with_head).
- **The cutoff matches the intended recovery opportunity.** Validators attest on receiving a valid assigned-slot block or when ordinary attestation due time elapses, whichever comes first. This makes ordinary attestation due a reasonable latest useful recovery target when a proposer has not yet produced a block; it does not guarantee inclusion for a bid retrieved exactly at that instant. [Attesting](https://github.com/ethereum/consensus-specs/blob/v1.7.0-beta.5/specs/phase0/validator.md#attesting).

### Objections

No findings. Reusing the existing orchestrator with a positive late-build window is simpler than adding a separate late-bid service, replay-only special case, or new configurable policy surface. No new fork-specific abstraction is needed.

### Verdict

**SOUND — no fundamental issues.** This is a premise/spec review of the four changed files only, not a claim that asynchronous publication is guaranteed to complete before the cutoff. No tests, source edits, or GitHub writes performed.
