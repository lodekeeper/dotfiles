# Review Findings — review-wisdom — 11547

Reviewer: review-wisdom
Reviewed commit: fbb93588e00205335d132338cba212580093814b
Generated at: 2026-12-30 12:01 UTC

Reviewer: review-wisdom
Reviewed commit: fbb93588e00205335d132338cba212580093814b

## Summary

The production change is small and well placed. In TS the vote is skipped with a guard clause at the one place where votes are grouped (`ensureVoteMaps`). In Zig it is skipped at the one place where block scores are built (`blockScores`). Both comments name the protocol rule rather than narrating the change, and the Zig doc points at `head.zig` as the reference behavior. The tests include valid controls next to the invalidated cases.

No must-fix items. One should-fix: the TS test mock now contradicts the contract this PR documents. The rest are suggestions, mostly about how readable and faithful the tests are.

Tests were not run. This checkout has no built workspace packages (`lib/`), so vitest cannot resolve `@lodestar/*`. Building them would write files, which this review was told not to do.

## Findings

### 1. Test mock derives execution status per block, not per voted node (should-fix)

- **File:Line**: `packages/fork-choice/test/unit/forkChoice/fastConfirmationTestUtils.ts:206` (and the `latestMessages` param type at `:163`)
- **Principle**: Testability / test doubles honor the interface contract
- **Current**: `executionStatus: blocksByRoot.get(message.root)?.executionStatus ?? ExecutionStatus.PreMerge`. Every message on a root gets the block's status, whatever its `payloadStatus` is. The contract added in `types.ts:155` says "The statuses are those of the node the message supports". Existing `makeContext` tests already put FULL, EMPTY and PENDING votes on the same root (`fastConfirmation.test.ts:425-428`), so this mock cannot express the Gloas case the PR is about ("FULL invalid, EMPTY valid"). It would silently treat both the same.
- **Suggested**: mirror the existing optional `payloadStatus` override:
  ```ts
  latestMessages: Map<
    ValidatorIndex,
    {root: RootHex; epoch: Epoch; payloadStatus?: PayloadStatus; executionStatus?: ExecutionStatus}
  >,
  ...
  executionStatus:
    message.executionStatus ?? blocksByRoot.get(message.root)?.executionStatus ?? ExecutionStatus.PreMerge,
  ```
  With that in place, a focused `getAttestationScore` unit test (same root, FULL message `Invalid`, EMPTY message `Valid`) costs only a few lines. The full `ForkChoice` setup would then only be needed for the integration case.
- **Why**: A mock that drifts from the documented semantics turns future tests into false positives. It also forces each new Gloas invalidation test to build a full `ForkChoice`.

### 2. Name the latest-message shape instead of growing an inline literal (suggestion)

- **File:Line**: `packages/fork-choice/src/forkChoice/fastConfirmation/types.ts:155-158`
- **Principle**: Code expression / single definition of a concept
- **Current**: `getLatestMessage(...)` returns a four-field anonymous object type, and its invariant is a JSDoc on the method. The same shape is retyped in `makeContext` (`fastConfirmationTestUtils.ts:163`) and rebuilt in `forkChoice.ts:2501-2506`.
- **Suggested**:
  ```ts
  /** A validator's latest message. The statuses are those of the node the message supports */
  export type FastConfirmationLatestMessage = {
    root: RootHex;
    payloadStatus: PayloadStatus;
    executionStatus: ExecutionStatus;
    epoch: Epoch;
  };

  getLatestMessage(validatorIndex: ValidatorIndex): FastConfirmationLatestMessage | null;
  ```
  The mock can then use `Pick<FastConfirmationLatestMessage, "root" | "epoch"> & Partial<Pick<...>>`.
- **Why**: The invariant has one home. The next field (this PR already added one) is a single edit, and mocks stay in sync through the compiler instead of by hand.

### 3. The `warn` assertion carries the test; say so (suggestion)

- **File:Line**: `packages/fork-choice/test/unit/forkChoice/fastConfirmationInvalidVotes.test.ts:90`
- **Principle**: Explicit over implicit / preventing future regressions in tests
- **Current**: In the `FULL, invalidated: true` case the expected `confirmedRoot` is `genesisRoot`. That is also the finalized root the rule falls back to when it throws (`forkChoice.ts` "Fast confirmation failed, reverting to finalized"). Only `expect(warn).not.toHaveBeenCalled()` separates "the rule ran and did not confirm" from "the rule crashed". Without context it reads like incidental noise, and someone tidying the test could remove it.
- **Suggested**: one line of rationale, which AGENTS.md allows ("Rationale needed to prevent a future regression"):
  ```ts
  // The finalized root is both an expected result and the fallback when the rule throws
  expect(warn).not.toHaveBeenCalled();
  ```
- **Why**: It keeps the invalidated case meaningful over time. (The Zig tests do not need this: `try fcr.onFastConfirmation` already propagates a failure.)

### 4. Redundant table columns and a magic `index` (suggestion)

- **File:Line**: `packages/fork-choice/test/unit/forkChoice/fastConfirmationInvalidVotes.test.ts:23-27`
- **Principle**: DRY / avoid magic numbers
- **Current**: Each row has `votes: "FULL", index: 1` or `votes: "EMPTY", index: 0`. The two columns encode the same fact and have to be kept in agreement by hand. `index` is the Gloas attestation encoding of payload presence, which is not obvious from a bare `0` or `1`.
- **Suggested**:
  ```ts
  const ATTESTATION_INDEX = {EMPTY: 0, FULL: 1} as const;
  it.each([
    {votes: "FULL", invalidated: false, confirmedRoot: blockRoot},
    {votes: "FULL", invalidated: true, confirmedRoot: genesisRoot},
    {votes: "EMPTY", invalidated: true, confirmedRoot: blockRoot},
  ] as const)("$votes votes, payload invalidated: $invalidated", ({votes, invalidated, confirmedRoot}) => {
    ...
    index: ATTESTATION_INDEX[votes],
  ```
- **Why**: A row can no longer say "EMPTY" while voting FULL, and the encoding is named where it is used.

### 5. Unnamed timeline offsets in a timing-sensitive test (suggestion)

- **File:Line**: `packages/fork-choice/test/unit/forkChoice/fastConfirmationInvalidVotes.test.ts:48, 66, 88`
- **Principle**: Meaningful names / tests read as scenarios
- **Current**: `fcStore.currentSlot = blockSlot + 2`, `slot: blockSlot + 1`, `forkChoice.updateTime(blockSlot + 3)`. The reader has to work out that the attestation must be from a past slot to apply at once, and that the rule runs on the next tick. The whole scenario is about 60 inline lines in the `it.each` body.
- **Suggested**: name the moments, and optionally pull out small helpers the way the sibling `nativeFastConfirmationReset.test.ts` does (`importBlock`, `vote`):
  ```ts
  const attestationSlot = blockSlot + 1;
  const confirmationSlot = attestationSlot + 2;
  fcStore.currentSlot = attestationSlot + 1;
  ...
  forkChoice.updateTime(confirmationSlot);
  ```
- **Why**: The fast confirmation rule depends on slot ranges (`parent.slot + 1 .. current - 1`). Named moments make it clear which votes are in range and keep the test correct when someone shifts a slot.

### 6. Zig tests: prefer case tables over conditional expectations (suggestion)

- **File:Line**: `src/fork_choice/store_test.zig:868/881` and `:888/897/903`
- **Principle**: Table-driven tests / explicit expected values
- **Current**: `for ([_]bool{ false, true }) |invalidated|` with `expectEqual(if (invalidated) tagRoot(1) else tagRoot(0x20), ...)`, and `for ([_]u64{ 0, 1 }) |payload_index|` with `if (payload_index == 0) tagRoot(0x20) else tagRoot(1)`. The expected result is computed inside the assertion, and `0`/`1` stand in for EMPTY/FULL. The same file already uses case structs (the `isHeadWeak` test at `:1147`), and the TS mirror lists `confirmedRoot` per row.
- **Suggested**:
  ```zig
  for ([_]struct { payload_present: bool, confirmed: u8 }{
      .{ .payload_present = false, .confirmed = 0x20 },
      .{ .payload_present = true, .confirmed = 1 },
  }) |case| {
      ...
      vote.data.index = @intFromBool(case.payload_present);
      ...
      try testing.expectEqual(tagRoot(case.confirmed), fcr.confirmed_root);
  }
  ```
  Do the same for the `invalidated` test.
- **Why**: Expected outcomes become data that can be read and extended (for example, a Gloas FULL-valid control). Both implementations' tests then have the same shape.

### 7. Document what `FastConfirmationProvider` makes degenerate (suggestion)

- **File:Line**: `src/fork_choice/store_test.zig:849`
- **Principle**: Make test preconditions visible / match the file's pattern
- **Current**: The new provider has no doc comment, while its purpose-built neighbors do (`VaryingProvider` `:327`, `SlashedEquivocatorProvider` `:1123`). It reuses `Provider.slotCommitteeMembers` (`:861`), which returns no members. So `maximum_support` and the adversarial weight collapse to the 1-increment floor, and the safety threshold is about half the proposer score (~13.5 ETH against 2048 ETH of votes). That is a reasonable design for isolating vote filtering, but nothing tells the reader, and the assertions look like they exercise the full inequality.
- **Suggested**:
  ```zig
  /// Uniform balances and no committee members, so the safety threshold is about half the
  /// proposer score and these tests isolate which votes count toward a block.
  const FastConfirmationProvider = struct {
  ```
- **Why**: Whoever later tightens these tests, or reuses the provider for a threshold test, learns about the degenerate threshold without having to work it out.

### 8. `node` holds a `NodeId` here but a `ForkChoiceNode` elsewhere in the file (suggestion)

- **File:Line**: `src/fork_choice/fast_confirmation.zig:281-283`
- **Principle**: Meaningful names / one meaning per name within a module
- **Current**: `|message, node, weight|` binds a `NodeId`, so the next line reads `store_mod.nodeAt(node)`, which looks like converting a node to a node. In the same file `node` is a `ForkChoiceNode` (`nodeSupportBetweenSlots` `:368`, `supportDiscount` `:416-417`), and NodeIds are named `vote_nodes` (`:364`).
- **Suggested**:
  ```zig
  for (votes.messages.items, votes.nodes.items, vote_weights) |message, vote_node, weight| {
      if (weight == 0 or message.block == NO_BLOCK) continue;
      if (try self.store.executionStatus(store_mod.nodeAt(vote_node)) == .invalid) continue;
  ```
  Keep the `NO_BLOCK` guard first. Pruned entries carry `NO_NODE` (`distinct_votes.zig:24`), so that order is what keeps `nodeAt` in range.
- **Why**: A name that matches the type makes it clear at the call site that this is the vote's supported node, which is the whole point of the change.

## Requested checks (outside this reviewer's scope, recorded for completeness; no findings)

**Rule inequalities stay consistent, and the change only makes them more conservative.**
- `is_one_confirmed`: `support > threshold`. The change only lowers `support`. Every threshold term is independent of votes: `maximum_support` (committee weight), `proposer_score`, `adversarial_weight` (committee weight minus equivocators). Invalid voters stay inside `maximum_support`, so they count as weight that is not support for the block. Fork choice gives that weight to no node, so this is the safe direction, and no inequality becomes easier to satisfy.
- `support_discount` (`getNodeSupportBetweenSlots` / `nodeSupportBetweenSlots`) counts votes for `PENDING(parent)` and the parent node the block extends. It is only reached after `isOneConfirmed` has required the block's PENDING node to be VALID or PRE_MERGE. That implies both parent nodes are valid, so the discount cannot contain invalid votes, and leaving it unfiltered is correct. Votes for the parent's other payload node, possibly invalid, are not in the discount set.
- FFG (`get_current_target_score`): the estimate is of attestations with target T that can be included on chain. Whether they count toward justifying T depends on the target matching the including state's block root at that epoch, not on whether the head payload they voted for is valid. Keeping them matches what justification will count, as the PR says. The `willNoConflicting…` and `willCurrentTarget…` denominators (`total_active`) do not depend on votes.

**TS/Zig parity holds.** TS filters per validator before grouping by root (`utils.ts:461`). Zig filters per distinct vote before the child-to-parent accumulation (`fast_confirmation.zig:283`). Both use the supported node's execution status, so EMPTY and FULL votes for one root are separated before they merge into a per-root or per-block score. The other vote sums are unchanged in both implementations.

**Gloas EMPTY/FULL.** TS `invalidateNodeByIndex` flips EMPTY only together with PENDING. Zig sets `exec[empty] = base`, the parent chain, and `exec[full] = with_own`. So invalidating only the payload leaves EMPTY votes counted in both, which matches the tests. One optional alignment: the TS matrix is Gloas only (FULL valid, FULL invalid, EMPTY with an invalidated payload), while the Zig matrix has pre-Gloas valid/invalid and Gloas EMPTY/FULL-invalidated but no Gloas valid control. Mirroring the cases (see finding 6) would pin both implementations to the same scenarios.
