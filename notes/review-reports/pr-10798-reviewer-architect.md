# PR #10798 — architecture review
Reviewer: reviewer-architect
Reviewed commit: 11a1f8895324a5f2044704ed2dcf81e8aa24b5e3
Compared against: f8b731825c24208755f02bfb242425d03f64fffd

No architectural concerns — changes align with existing patterns.

## Scope and evidence

Reviewed only the latest delta in `packages/builder/src/services/bidder.ts`, `packages/builder/src/services/headTracker.ts`, and their unit tests. Read timing/configuration, payload-orchestrator and publisher contracts as context; no code modifications, tests or GitHub writes performed.

- `Bidder.getMsToGetPayload` keeps the preferred retrieval time (`deadlineBps`, timed using slot - 1), minimum build interval and proposal-slot attestation cutoff distinct. Existing `ChainForkConfig` timing methods provide the offsets, while `IClock.msToSlot` supplies the slot-relative time. The existing relative-to-Unix timestamp conversion remains compatible with `PayloadOrchestrator.getPayloadAt`.
- `HeadTracker` remains an event-state cache: `getHeadSlot` returns the latest announced slot or null, and policy decisions remain in `Bidder.isSlotProposed`. It correctly does not turn the latest head into a monotonically increasing high-water mark; the new decreasing-slot unit test captures that contract.
- The change introduces neither package dependency changes nor a new timing framework. A dedicated timing service or bid-policy object is not warranted by this delta.

## Scope/description observation — not an architectural blocker

The saved PR body is stale despite the heuristic metadata guard reporting no drift. It says pending attributes are retained "only until their bid deadline" and "No change if the proposer preferences are known when the payload attributes are emitted". The latest code intentionally accepts builds later than the former deadline, including the proposal slot, and applies the 500 ms floor to the normal path too (`bidder.ts:88`, `:130`, `:264`). This is supported by the saved maintainer discussion, so it is authorized scope expansion, not unrelated scope creep. Update the description to mention the new late-bid window and normal-path behavior. The title still describes a real part of the diff and need not be changed solely for this addition.

## Boundary of this assessment

This is an architectural assessment, not proof of runtime cutoff enforcement. The orchestrator contract requests retrieval at a target instant and independently permits time to retrieve the payload; whether publication must re-check the attestation cutoff after awaiting retrieval belongs to the functional review.
