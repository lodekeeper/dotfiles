# Review Findings — review-devils-advocate — 11547

Reviewer: review-devils-advocate
Reviewed commit: fbb93588e00205335d132338cba212580093814b
Generated at: 2026-12-30 12:11 UTC

## Devil's Advocate Review

### Overall Assessment

Filtering votes before combining them by block fixes a real problem because a valid ancestor can inherit votes for an invalid descendant.

### Objections

No findings.

[Bellatrix optimistic sync § Fork Choice](https://github.com/ethereum/consensus-specs/blob/v1.7.3/specs/bellatrix/optimistic-sync.md#fork-choice) says “weights from those `INVALIDATED` blocks MUST NOT be applied to any `VALID` or `NOT_VALIDATED` ancestors.” The existing test logs show one TypeScript and two Zig regressions without the fix. Both fork-choice suites passed with it.

TypeScript (`fastConfirmation/utils.ts:461`) and Zig (`fast_confirmation.zig:283`) check the exact node each vote supports. Under [Gloas](https://github.com/ethereum/consensus-specs/blob/v1.7.3/specs/gloas/optimistic-sync.md#how-to-optimistically-import-payloads), invalidating FULL alone preserves EMPTY and PENDING support. Both paths reuse existing status data. Reusing head scores would require matching balances, as [Grandine checks](https://github.com/grandinetech/grandine/blob/be383142698bd69f782c03dc61ebf35970015eab/fork_choice_store/src/fast_confirmation.rs#L621-L641).

For either balance source, filtering can only reduce support in [`support > safety_threshold`](https://github.com/ethereum/consensus-specs/blob/v1.7.3/specs/phase0/fast-confirmation.md#is_one_confirmed). Committee weight, proposer boost and the equivocation-adjusted adversarial bound stay fixed. The [Gloas empty-slot discount](https://github.com/ethereum/consensus-specs/blob/v1.7.3/specs/gloas/fast-confirmation.md#modified-compute_empty_slot_support_discount) counts only parent PENDING and the variant the valid child extends.

Discarding messages globally would lose matching [FFG target votes](https://github.com/ethereum/consensus-specs/blob/v1.7.3/specs/phase0/fast-confirmation.md#get_current_target_score). The estimate still subtracts potential adversarial weight before adding remaining honest weight. Neither FFG threshold can substitute for the descendant's one-confirmed check.

### Verdict

**SOUND**. No fundamental issues.
