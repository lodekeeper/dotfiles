# PR #10745 merge design consult

## Reviewed revisions and scope

- Worktree: `/tmp/lodestar-pr10745`
- Pre-merge PR head: `c4dedd142d5be09fe60c0761dc560a2b57c65c70`
- Merge base: `b6f233b9647ee48517f0fec4d65eed19dc1e723b`
- Incoming unstable: `92f1daa8446c01282bf4eda2d1077a17f9fe9c95`
- Consult was read-only except for this report. No source, index, dependency, BACKLOG, or other git mutation; no tests/install/pnpm invocation.
- Read worktree `AGENTS.md`, workspace `CODING_CONTEXT.md`, relevant continuity, and local Ethereum-reference skill. Inspected all three git stages of both conflicts, the PR changes relative to the merge base, relevant incoming commits, merged builder services/tests and CLI boundaries.

## Verdict

The proposed resolution correctly composes the two branches. Keep both new upstream behaviors without dropping the PR's state reconciliation. One auto-merged test must be adjusted for the PR's changed `poll()` return type before type checking. No additional merge-specific production-code defect found in the inspected builder interactions. This is a source review, not a passing-test or CI claim.

## Conflict resolution

### `packages/builder/src/builder.ts`

Keep the PR initialization and wrapper registration, followed by upstream's separate proposer-duties registration:

```ts
this.builderStatusStale = this.builderStatusTracker.getStatus().balance === undefined;
this.clock.runEveryEpoch((epoch) => this.pollBuilderStatus(epoch));
// Requests of proposers must not wait for their duties to be fetched
this.clock.runEveryEpoch((epoch) => this.proposerDutiesTracker.prefetch(epoch));
```

Rationale:

- Directly registering `builderStatusTracker.poll(epoch)` bypasses the PR's single-in-flight guard, state-root pinning, stale-retry update and ledger settlement. The wrapper must remain the only normal epoch polling entry point.
- The wrapper's `Promise<void>` also preserves the clock callback contract after tracker polling changes from `Promise<void>` to `Promise<boolean>`.
- Keep `builderStatusStale` initialized before `clock.start()`: clock tasks run immediately at startup. This retains failed-initial-poll recovery on non-epoch slots.
- Incoming #10732 intentionally prefetches proposer duties in the background so API authorization does not wait on a duties request. Its separate callback must not disappear or be awaited after status polling inside one callback.
- Real `Clock.start()` launches a separate `runAtMostEvery` task for each registration. The two epoch operations are independent; the serial `ClockMock.tickEpochFns()` helper does not model that scheduling independence.

### `packages/builder/src/services/bidder.ts`

Combine the PR's pending-payment deduction with incoming ceiling conversion and slot context:

```ts
const unsettledGwei = ledger.getUnsettledValueGwei(computeEpochAtSlot(slot));
const coverableGwei = Math.max(balance - MIN_DEPOSIT_AMOUNT - pendingPaymentsGwei - unsettledGwei, 0);
// Round up, a bid below the payload value by less than a gwei can lose against the same payload
const payloadValueGwei = Number((payload.executionPayloadValue + GWEI_TO_WEI - 1n) / GWEI_TO_WEI);
const value = this.modules.policy.computeValue({slot, payloadValueGwei, coverableGwei});
```

Retain the PR's expanded declined-policy log including `pendingPaymentsGwei`.

Rationale:

- Pending payments/withdrawals and post-poll unsettled ledger wins are separate liabilities. Dropping either subtraction regresses the PR's coverage fix.
- Incoming #10902 (`be5a22a9712a0148e8c4c62e3c8a1bd4fce07c84`) fixes payload values being floored below their actual wei value. Keep its exact rounded-up bigint expression, including zero and exact-gwei behavior.
- Incoming #10892 (`9af51a16708cd6128a2d97e42a8f743adb9f027d`) requires the proposal slot for inclusive `subsidyUntilSlot` handling. `computeValue()` must receive `slot`, and its final coverable check remains after subsidy and limits.
- The three changes act on distinct inputs/stages and are compatible: ceiling affects offered payload value, slot affects subsidy eligibility, liabilities affect available collateral.

## Finding: auto-merged test return-type mismatch

**P2 / pre-push type-check blocker, source-inspected (not executed):**

`packages/builder/test/unit/builder.test.ts:307`, test `prefetches proposer duties on epoch ticks`, contains upstream's:

```ts
vi.spyOn(modules.builderStatusTracker, "poll").mockResolvedValue();
```

The PR changes `BuilderStatusTracker.poll()` to `Promise<boolean>`. This void-style mock no longer supplies the required boolean result. Use:

```ts
vi.spyOn(modules.builderStatusTracker, "poll").mockResolvedValue(true);
```

This also models a successful status poll instead of setting `builderStatusStale` from an undefined result. The test only checks duties prefetching, so no additional assertions need changing. No other poll-mock instance of this shape was found in the inspected builder/CLI tests.

## Auto-merge interaction review

- `bidLedger.ts`: incoming `published` state and published-bid lookup are independent of PR `settledSlot`/`paymentSettled` accounting. The merged record initializes both fields. `settlePayments()` only updates settlement; publication does not erase wins or liabilities. Pruning still retains unsettled wins past the retention boundary.
- `bidPublisher.ts` / builder API: upstream marks a recorded bid published only after beacon-node acceptance; the API serves only that accepted signed bid. The PR's collateral reduction can decline creation earlier without bypassing the published-bid gate.
- `builderStatusTracker.ts` / `identity.ts`: no incoming semantic changes conflicted with state-root pinning or atomic balance/pending-payment updates. Wrapper settlement only follows a true result and uses the head snapshot captured before the await.
- `headTracker.ts` / `proposerDutiesTracker.ts`: the same head event updates both trackers. Latest state-root tracking remains independent of proposer-dependent-root tracking and cache invalidation.
- `metrics.ts`: PR pending-payment metric and upstream API metrics coexist without naming/property collisions.
- `revealer.ts`: incoming retry-cutoff guard and selected-bid logging do not alter payment settlement. The PR still reserves wins before polling and releases them only through its reconciliation path.
- Builder/CLI construction: incoming `proposerDutiesTracker` and optional API plumbing survive the merge; no PR-specific manual construction call site was left without the new modules in the inspected diff.
- Known reorg/slot-only settlement limitation is already documented by the PR. This merge consult does not reopen or claim to fix it.

## Exact narrow verification recommended

From the worktree root, after the parent-owned dependency/native/build readiness setup:

```bash
pnpm vitest run --project unit \
  packages/builder/test/unit/builder.test.ts \
  packages/builder/test/unit/identity.test.ts \
  packages/builder/test/unit/services/builderStatusTracker.test.ts \
  packages/builder/test/unit/services/headTracker.test.ts \
  packages/builder/test/unit/services/bidLedger.test.ts \
  packages/builder/test/unit/services/bidder.test.ts \
  packages/builder/test/unit/services/bidPolicy.test.ts \
  packages/builder/test/unit/services/bidPublisher.test.ts \
  packages/builder/test/unit/services/proposerDutiesTracker.test.ts \
  packages/builder/test/unit/api/impl.test.ts \
  packages/builder/test/unit/services/revealer.test.ts
```

This covers PR state-root consistency, pending liability preservation/failure recovery, late win settlement, in-flight poll exclusion, pending-balance bidding refusal, upstream rounding vectors, slot propagation/subsidy boundary, proposer-duties registration/cache behavior, accepted-bid serving and the merged reveal cutoff.

For upstream CLI construction/API integration retained by the merge:

```bash
pnpm vitest run --project unit \
  packages/cli/test/unit/cmds/builder/handler.test.ts \
  packages/cli/test/unit/cmds/builder/apiServer.test.ts \
  packages/cli/test/unit/cmds/builder/options.test.ts
```

Before commit/push, perform the applicable guarded repository lint and TypeScript checks required by `AGENTS.md`/`CODING_CONTEXT.md`. For the earliest focused type signal, builder includes both source and tests:

```bash
pnpm --filter @lodestar/builder check-types
pnpm --filter @lodestar/cli check-types
```

These focused checks do not replace any wider checks the parent concludes are required by the merge or standing pre-push instructions. No full unit/spec suite or devnet run is justified by these two conflict resolutions alone. Inspect the final resolved diff and run `git diff --check` after all markers are removed. During this consult it reported only the six expected unresolved-conflict marker lines in the two assigned source files.
