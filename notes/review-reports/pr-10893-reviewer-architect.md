# PR 10893 architectural review

Reviewer: reviewer-architect
Reviewed commit: f4faa881cfc6fffb9b6f027f9191b33a47da4fa7
Generated at: 2026-12-02 16:18 UTC

## Verdict

No architectural concerns: changes align with existing patterns.

## Scope and evidence

Reviewed the saved full PR diff against the supplied 11-file allowlist at the exact reviewed head. Read the architect persona and used unchanged neighboring modules only to check dependency and lifecycle contracts. No tests were run; setup and execution are owned by the parent review.

- `packages/builder/src/services/executionPayloadBid.ts:1`: calls the existing `@lodestar/native/execution-block-hash` entry point directly. `@lodestar/native` is already a declared direct builder dependency. This shares the actual hash algorithm with the beacon node without importing beacon-node internals or adding an upward package dependency. The small builder adapter intentionally has a post-Gloas, non-null-input contract, unlike the broader beacon-node adapter.
- `packages/builder/src/services/bidder.ts:79`: parent-variant supersession stays in Bidder, where slot, beacon-parent root and published-bid state are already available. It does not leak fork-choice or gossip internals into PayloadSource.
- `packages/builder/src/services/payloadOrchestrator.ts:49`: the orchestrator owns per-job controllers, retrieval scheduling and deduplication. The source continues to own transport operations and observes the supplied signal. One lifetime listener forwards builder shutdown to active jobs; completed jobs do not add accumulating parent-signal listeners.
- `packages/builder/src/services/payloadOrchestrator.ts:87` and `packages/builder/src/services/bidder.ts:218`: identity-checked cleanup makes replacement jobs independent of a superseded invocation's asynchronous completion. The relevant tests exercise abort/rebuild and the switch-back-to-the-original-variant case.
- `packages/cli/src/cmds/builder/handler.ts:188`: user-input constraints remain at the CLI boundary, while operational deadline checks stay with bidding and orchestration. New outcomes use the existing bounded-cardinality bid metric.

No architectural finding is proposed. This verdict does not substitute for the separate correctness/spec review.

## Nonblocking PR metadata note

The saved title is accurate for the principal change, but the body describes only block-hash recomputation. The actual diff also introduces parent-variant supersession/cancellation, deadline-based event rejection and minimum CLI deadline validation, plus timestamp/withdrawal/empty-transaction validation. Expand the description to disclose those behavior changes, or split the scheduling work if that is the author's intended scope. This is a reviewability note, not an architectural code defect or inline blocker.
