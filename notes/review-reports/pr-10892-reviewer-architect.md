# PR #10892: Architect review

Reviewer: reviewer-architect
Reviewed commit: 4fae458b94158b4cb5b8a9a9318aa938bb7f2384

## Scope

Reviewed the single-commit diff and surrounding implementation in the eight specified changed files. No worktree edits or GitHub writes. Independent architectural assessment, not a bug/security review.

## Findings

No architectural concerns: changes align with existing patterns.

- The policy owns pricing and the time condition; the bidder supplies the proposal slot already available from the payload-attributes event. This preserves separation between orchestration and pricing rather than introducing a timer, shared expiry state, or fork-specific branch.
- CLI options, early validation, defaults, and Builder initialization follow the existing bidding-option path. Optional subsidy values preserve existing programmatic callers, and the zero default preserves existing CLI behavior.
- The subsidy is applied inside the existing min/max and coverable-balance controls, rather than bypassing those controls in the publisher.
- No upward package dependency, new dependency stack, or consensus-layer policy coupling is introduced. Importing the shared Slot type in the builder policy is appropriate.

## Design assessment

The two pricing knobs are distinct: minValueGwei is an absolute floor, whereas subsidyGwei increases the computed proportional amount even when it already exceeds that floor. Keeping both does not create competing abstractions.

The inclusive subsidyUntilSlot uses the proposal slot, not the preceding slot when the payload is built. That is the appropriate stable identity for a bid and naturally covers a fork's first proposal slot without introducing a special fork-activation path. No configured cutoff means ongoing subsidization, which the option help explicitly documents.

## Protocol check

The repository pins consensus-specs v1.7.0-beta.5. In that version, Gloas process_execution_payload_bid constrains a self-build to value zero, but an external builder's bid value is checked against its collateral through can_builder_cover_bid, not against execution-client-reported payload revenue. The coverage predicate subtracts the minimum deposit and pending builder withdrawals. Thus an externally funded subsidy does not need a protocol change.

Sources:

- https://github.com/ethereum/consensus-specs/blob/v1.7.0-beta.5/specs/gloas/beacon-chain.md#new-can_builder_cover_bid
- https://github.com/ethereum/consensus-specs/blob/v1.7.0-beta.5/specs/gloas/beacon-chain.md#new-process_execution_payload_bid
- Freshly fetched upstream master 7091c5ce6 (2026-12-02) retains the relevant coverage-vs-revenue distinction.

## Verdict

Architecturally sound. No required changes.
