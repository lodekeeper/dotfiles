# Review Findings — review-devils-advocate — 11365

Reviewer: review-devils-advocate
Reviewed commit: f78e2431a6f3d20853935b80e9f7bb239ea11cd9
Generated at: 2026-12-23 13:08 UTC

## Devil's Advocate Review

### Overall Assessment
The approach is sound. It is the minimal faithful port of consensus-specs#6050: it deletes the removal helpers and their call sites, adds the one new guard, and puts the TS `initiateValidatorExit` and the Zig exit/slash/epoch signatures back to their pre-Heze shape. I have one non-blocking follow-up about a cost assumption that the spec change quietly invalidates.

What I checked and found no objection to:

- **Necessity:** Required. v1.7.2 spec tests assert the new semantics, for example `test_process_withdrawal_request__full_exit_keeps_pq_registration`, `test_process_builder_exit_request__keeps_pq_registration`, `test_process_parent_execution_payload__builder_exit_keeps_pq_data_reserved` and `..._pq_registrations_after_full_exit`, which asserts that the exited validator's key stays reserved. Lodestar fails these without the change.
- **Spec interpretation:** The new guard follows v1.7.2 `process_validator_pq_registration_request` exactly: "Verify the target is active and has not initiated an exit … `if target_validator.exit_epoch != FAR_FUTURE_EPOCH: return`". Because `is_active_validator` is true while `exit_epoch` is in the future, the extra check is needed and is not redundant with the active check. It is covered by `test_process_validator_pq_registration_request__consolidation_target_initiated_exit` and by the same-payload case `..._consolidation_and_pq_consolidation_in_same_payload`. The source-side `exit_epoch` check already existed, so an exited validator's registration is frozen. That matches the Izar upgrade note: "A validator keeps its eligible registration even if it has initiated an exit".
- **Root cause:** #6050 moves filtering out of Heze and into the Izar upgrade (`get_eligible_builder_pq_registrations`, and the `exit_epoch` and finalized-slot filters in `izar/fork.md`). Lodestar's Izar code is still boilerplate: Zig `upgradeStateToIzar` only sets the fork, and Izar is absent from Zig `supported_forks`. So no Izar code depends on the old "removed on exit" invariant, and skipping Izar fixtures in `defaultSkipOpts` is the right scope.
- **Simpler alternative:** None. Keeping the removal helpers "in case the spec flips back" would leave dead code. Git history is the right place for them. Removing the `pq_registration_positions` parameter from about 15 Zig signatures (exit, slashing, withdrawal/consolidation request, registry updates, `processEpoch`) also brings back a useful property: epoch processing and slashing no longer reach into Heze PQ state at all.
- **Cross-client precedent:** Little exists. A GitHub code search for `validator_pq_registrations` turns up only Lodestar and Erigon/Caplin type definitions besides the spec. Lighthouse, Prysm, Teku and Nimbus have nothing to compare against. EIP-8483 is `status: Draft` (created 2026-11-02). This is its third lifecycle change in about 7 weeks: swap-and-pop removal (v1.7.0-beta.6), then slot and consolidations (v1.7.0), then keep-on-exit (v1.7.2). The PR lowers Lodestar's coupling to that churn and does not add to it.

### Objections (max 3)

#### 1. Deleting `removeBuilderPqRegistration` removes the only bound on a list that Lodestar linearly scans per request (non-blocking, follow-up)
**Challenge:** #11005 decided that builder PQ registrations "stay few and are scanned as in the spec", while validator registrations got the positions cache and the shared registrants map. That decision assumed builder exits removed their entries, so `builder_pq_registrations` stayed bounded by live registered builders. After this PR, entries are never removed during Heze. Builder indices are reusable, but a reused index gets a new pubkey and therefore a new entry. The list is now bounded only by the number of distinct builder pubkeys that registered since Heze activated. Meanwhile each request still does a full pass: TS `processBuilderPqRegistrationRequest` runs `registrations.commit(); registrations.getAllReadonlyValues()`, which allocates N values, then `.some()` and `.findIndex()`. Zig iterates all N entries per request.
**Evidence:**
- v1.7.2 `BuilderPQRegistration` note: "Initiating an exit does not remove a builder's PQ registration. If a builder later registers with the same BLS public key, it inherits the existing PQ registration".
- Gloas `get_index_for_new_builder` reuses an index once `withdrawable_epoch <= current_epoch and balance == 0`, and `MIN_BUILDER_WITHDRAWABILITY_DELAY = 64`. Builder capital therefore recycles roughly every 64+ epochs, and each cycle with a fresh pubkey can now leave a permanent entry. Before this PR, each entry needed capital locked for as long as the entry existed.
- `MAX_BUILDER_PQ_REGISTRATION_REQUESTS_PER_PAYLOAD = 1024`, so the worst case per payload is 1024 × N value reads and allocations in TS.
- With honest traffic, N stays small and the cost is negligible. That is why this is a follow-up and not a blocker. I leave the adversarial growth analysis to the security reviewer.
**Counter-proposal:** Keep this PR spec-only. In a follow-up, extend the existing block-scoped `IndexedBuilderState` (TS `block/indexedBuilderState.ts`, Zig `indexed_builder_state.zig`). It is already built once per payload whenever builder PQ requests are present, so it can lazily build `positionByBuilderPubkey` and a `registeredPqData` set from one pass over `builder_pq_registrations`, and update both on upsert. That makes each request O(1) and puts a single O(N) pass on each payload. It needs no new cross-state cache, no copy-on-write and no new fork branching, at roughly 30 lines per language. At minimum, add a perf case to `processPqRegistrationRequests.test.ts` with about 10k builder registrations and 1024 builder requests so the cost stays visible. The PR already removed the exit benches, so this would replace them with the cost that now matters.
**Impact if ignored:** Nothing breaks now. The design note in #11005 stays in the codebase as a premise that is no longer true, and the per-request O(N) cost grows over the life of Heze without any benchmark showing it.

### Verdict
SOUND: no fundamental issues. Objection 1 is an optional follow-up and does not block this PR.
