# Review Findings — review-devils-advocate — 11521

Reviewer: review-devils-advocate
Reviewed commit: 8337d66f9d605cab1fa421938b9eaf56497b4a02
Generated at: 2026-12-29 10:32 UTC

## Devil's Advocate Review

PR: ChainSafe/lodestar#11521, fix(fork_choice): widen an earlier INVALID verdict to an older latest valid hash

### Overall Assessment
The store change is the right one. The spec has no exemption for an already-invalid payload in question, Lighthouse and Prysm both widen, and the cost is one extra walk per INVALID verdict with no new state. My two objections are about how far the fix actually reaches and how the new `already_applied` contract classifies a faulty EL.

### What holds up
- **Spec:** `specs/gloas/optimistic-sync.md` @ dbc6c68e3, "How to apply `latestValidHash` when payload status is `INVALID`": "`invalidPayload` is the child of the payload with `block_hash == latestValidHash` in the chain containing the payload in question ... `invalidPayload` and all its descendant payloads MUST be transitioned from `NOT_VALIDATED` to `INVALIDATED`." Nothing exempts a verdict whose payload in question is already INVALIDATED, so the old early return (store.zig@3b3cafb L1698-1702) did not conform.
- **Cross-client:** Lighthouse `propagate_execution_payload_invalidation` has no early return on head status. `find_deepest_node_to_invalidate` walks up to the LVH child, and `invalidate_node_and_descendants` re-marks `Invalid` as a no-op. Prysm deletes invalidated nodes, so a repeated verdict resolves through the parent and walks down to the LVH (`beacon-chain/forkchoice/doubly-linked-tree/optimistic_sync.go:11-75`).
- **Hidden cost:** no new fields and no per-fork branching. It adds one `validWalk`, O(depth to the first valid payload), per INVALID verdict, and INVALID verdicts are rare.
- **Simpler alternative:** I don't see one. Each of the three edits is needed. Dropping the early return alone would make already-invalid payloads count as `conflict`, so `.child_payload` would return `contradiction` and `.from_block` would truncate to one payload. Without the no-change check, a redundant verdict would report `applied` and trigger a head recompute plus a warn log.

### Objections

#### 1. The fix only reaches a narrow race on the opt-in backend
**File:** `src/fork_choice/store.zig:1698` (the new path at 1711, 1737, 1754)
**Severity:** should-fix (scope and PR claim, not the store code)

**Challenge:** The PR says fork choice keeps invalid payloads as head candidates when the engine reports a payload INVALID a second time. After merge that is still true in most configurations, because the store never receives most second verdicts.

**Evidence:**
- **fcU path:** `applyForkchoiceUpdatedResult` returns before `validateLatestHash` when the head node is already Invalid (`packages/beacon-node/src/chain/forkChoiceExecutionEngine.ts:192-194`). On the native backend that status is the store's derived chain status (`refreshExecutionStatuses`, `nativeForkChoice.ts:1183-1196`), which is exactly `start_status == .invalid`. So an fcU INVALID carrying an older LVH, the most natural "second verdict", gets dropped before it reaches the store.
- **newPayload paths:** a block whose parent chain is already Invalid is rejected before the EL call (`importExecutionPayload.ts:152`). The new branch runs only when an earlier verdict lands while envelope or segment verification is awaiting the EL (`.child_payload`).
- **Default backend:** `nativeForkChoice: false` (`packages/beacon-node/src/chain/options.ts:138`). TS `protoArray.validateLatestHash` keeps the same early return (`protoArray.ts:1090-1098`), as the PR notes. The two `IForkChoice` backends now give different answers for the same verdict, and no parity test covers that.
- **Impact today is bounded:** the skipped payloads stay `.syncing`. The next fcU to them, or newPayload on top of them, gets a fresh verdict with a syncing start, and the old code already applied that correctly. Optimistic nodes don't attest or propose, so the window is a transient optimistic head and one extra engine round trip.

**Counter-proposal:** Keep the store change, then pick one:
- (a) **Widen the PR.** Remove the fcU short-circuit. The store now returns `already_applied` when nothing changes, and `logNotApplied` already logs that at debug, so keep the error log only for the non-invalid case. In TS, drop the `fromStatus === Invalid` early return and treat `Invalid` as non-conflict in the walk (`protoArray.ts:1116`). `invalidateNodeByIndex` already accepts Invalid to Invalid, since it throws only on Valid and PreMerge.
- (b) **Narrow the description.** Say "the native store drops a wider verdict that races an earlier one", and link a tracking issue for the fcU and TS halves.

**Impact if ignored:** The PR reads as closing the hole while the default backend and the fcU path still have it. Someone debugging a stale optimistic head later will assume it was fixed here.

#### 2. "already_applied only when nothing changes" hides a contradicting EL
**File:** `src/fork_choice/store.zig:1754` (test: `src/fork_choice/store_test.zig:1507`)
**Severity:** suggestion

**Challenge:** `validWalk(lowest)` fails for two different reasons:
- `lowest` is already invalid, so the store already holds the verdict.
- A payload at or below the LVH is invalid, so the EL is now calling a payload the store invalidated valid.

Both cases return `already_applied`. The enum docs (`store.zig:142-145`) define `already_applied` as "The store already holds the verdict" and `contradiction` as "The verdict contradicts a status the engine already resolved". The PR's new criterion, "changes nothing", merges the two.

**Evidence:**
- In the new test with `first = 0x30`, 0x30 is invalid. `onPayloadInvalid(0x50, hash 0x50, lvh = 0x30, .from_block)` then asserts `already_applied` (`store_test.zig:1507`), yet the EL is asserting that 0x30 is the latest valid payload.
- `specs/bellatrix/optimistic-sync.md`, "Transitioning from VALID -> INVALIDATED or INVALIDATED -> VALID": "only possible with a faulty EE. Such a scenario requires manual intervention."
- `logNotApplied` logs `already_applied` at debug and `contradiction` at warn (`forkChoiceExecutionEngine.ts:176-180`), so this faulty-EL signal is silenced.

This misclassification is pre-existing: the old early return did the same. But this PR redefines the contract, and its test now locks the behavior in.

**Counter-proposal:** Split the check:

```zig
if (statuses[lowest] == .invalid) return .already_applied;
_ = self.validWalk(parents[lowest]) catch return .contradiction;
```

`lowest` is always a real payload here, because a pre-merge payload counts as a conflict and truncates `count`. `validWalk(NO_PAYLOAD)` checks `root_base_status`, so an LVH at the root base is covered too. In the test, assert `.contradiction` for `first = 0x30` and keep `.already_applied` for `first = 0x50`. By my trace, every other assertion in the test keeps its result.

**Impact if ignored:** A flip-flopping EL during optimistic sync stays invisible at default log levels.

### Verdict
SOUND: no fundamental issues. The store approach is what the spec requires and matches Lighthouse. Objection 1 is about scope and the PR's claim. Objection 2 is a small change to how one case is classified.
