# Review: ChainSafe/lodestar#11056 — clear syncnets metadata bits on sync committee subscription expiry

- PR head: `90438b2` (rome-xi), fixes #11052 (reported by dknopik)
- Read against: `origin/unstable` @ `0b19c60cdc`
- Scope: read-only review. I didn't run the tests (see the Tests section).

## Verdict: APPROVE (optional nits below)

The fix is correct and minimal. It matches the pattern attnets already uses: unsubscribe, then call `updateMetadata()` (`attnetsService.ts:369-370`). It closes the real gap. The VC only calls `prepareSyncCommitteeSubnets` when it has a non-empty subscription list (`validator/src/services/syncCommitteeDuties.ts:258`). So once a validator leaves the sync committee, no call ever recomputes `syncnets`, and the stale bits stayed in METADATA and the ENR until a restart.

## Correctness check

| Concern | Result |
|---|---|
| METADATA cleared | `updateMetadata()` rebuilds from `subscriptionsCommittee.getAll()`. `getExpired()` has already deleted the expired entries (`subnetMap.ts:73-82`), so the bitvector excludes them. |
| ENR cleared | The `MetadataController.syncnets` setter calls `onSetValue(ENRKey.syncnets, …)` (`metadata.ts:83-87`), which is wired to `discv5.setEnrValue` (`networkCore.ts:168-170`). Both are updated. |
| Overlapping or extended subs | `SubnetMap.request` keeps `max(toSlot)` (`subnetMap.ts:30-33`). The VC subscribes to the next period early (SUBSCRIPTIONS_LOOKAHEAD_EPOCHS), so a validator that stays on the same subnet across periods never expires and never flaps. |
| Multiple subnets expiring in one epoch | One `getExpired` batch is followed by one `updateMetadata()`, so there is a single seq bump. |
| Unnecessary seq bumps | The `expired.length > 0` guard plus the `SyncSubnets.equals` check in `updateMetadata` (`syncnetsService.ts:112`) mean no write or seq bump on epochs where nothing changed. |
| Subnet change at period boundary | Two bumps: one when the new subnet is added (early), one when the old subnet expires. This is correct and expected. |
| `subscribeAllSubnets` | Gossip stays subscribed to all sync topics (`topic.ts:290-298`), but the ENR now drops expired duty bits. This under-advertises, which is harmless. It is consistent with attnets, where the ENR advertises only long-lived subnets even with `subscribeAllSubnets`. Before this PR the bits were just never cleared. Not a regression. |

## Findings (most severe first)

None are blocking.

1. **nit: error path can still leave stale bits** (`syncnetsService.ts:98-103` @ PR head). `getExpired()` deletes entries before `unsubscribeSubnets()` runs. If `unsubscribeTopic` throws, `updateMetadata()` is skipped, and later epochs never return those subnets again. Unlikely in practice, but calling `updateMetadata()` unconditionally after the try would make it self-healing at no cost, because the equals check already prevents spurious writes:
   ```ts
   private onEpoch = (epoch: Epoch): void => {
     try {
       const slot = computeStartSlotAtEpoch(epoch);
       this.unsubscribeSubnets(this.subscriptionsCommittee.getExpired(slot));
     } catch (e) {
       this.logger.error("Error on SyncnetsService.onEpoch", {epoch}, e as Error);
     }
     // Keep METADATA/ENR syncnets in sync with subscriptionsCommittee, no-op if unchanged
     this.updateMetadata();
   };
   ```
   The PR's version is also fine as is.

2. **nit (test): the ENR side of the bug isn't asserted** (`syncnetsService.test.ts:45`). `onSetValue: () => null` means the tests only check METADATA. The issue covers both METADATA and the ENR. Suggestion:
   ```ts
   const onSetValue = vi.fn();
   metadata = new MetadataController({}, {networkConfig, logger, onSetValue});
   // after expiry
   expect(onSetValue).toHaveBeenLastCalledWith(
     ENRKey.syncnets,
     ssz.altair.SyncSubnets.serialize(ssz.altair.SyncSubnets.defaultValue())
   );
   ```

3. **nit (test): no check that epochs without expiry leave the seq number alone.** The `expired.length > 0` guard is untested:
   ```ts
   it("does not bump metadata seqNumber when no subscription expires", () => {
     service.addCommitteeSubscriptions([
       {validatorIndex: 0, subnet: 3, slot: computeStartSlotAtEpoch(10), isAggregator: false},
     ]);
     const seq = metadata.seqNumber;
     vi.advanceTimersByTime(config.SLOT_DURATION_MS * SLOTS_PER_EPOCH * 3);
     expect(metadata.seqNumber).toBe(seq);
   });
   ```
   Test 2 (`:67-80`) mostly covers test 1 (`:54-65`). The two could be merged, with the seq-number check added.

4. **nit (test): weak or unrealistic setup.**
   - `:63`: `expect(gossipStub.unsubscribeTopic).toHaveBeenCalled()` doesn't check which subnet was unsubscribed. Prefer `toHaveBeenCalledWith(expect.objectContaining({type: GossipType.sync_committee, subnet: 3}))`.
   - `:22`: `createBeaconConfig({}, ZERO_HASH)` is pre-Altair at epochs 0-3, so the test subscribes to sync topics on a phase0 boundary. It doesn't matter with mocked gossip, but `{ALTAIR_FORK_EPOCH: 0}` would be more realistic.

5. **nit: Codex P1 on `{} as any`** (`:37`) is overstated. Biome has `noExplicitAny: "off"` for tests (`biome.jsonc:301`), and the line is copied verbatim from `attnetsService.test.ts`. A typed stub would be cleaner, because `SyncnetsService` only needs `GossipSubscriber` (`interface.ts`):
   ```ts
   const gossip = {subscribeTopic: vi.fn(), unsubscribeTopic: vi.fn(), mesh: new Map()} satisfies GossipSubscriber;
   ```
   This also removes the need for `vi.mock(gossipsub.js)`. Fine either way; the author should still reply to the bot thread.

## Tests

- New file `test/unit/network/subnets/syncnetsService.test.ts` (81 lines, 2 cases).
- **Would they fail on old code? Yes.** Old `onEpoch` (`syncnetsService.ts:94-102` on unstable) never touches metadata, so `metadata.syncnets.get(3)` stays `true` after expiry. Both cases fail at the `toBe(false)` assertion, which matches the PR's RED/GREEN claim.
- Timing is sound. Clock emits `ClockEvent.epoch` through chained `setTimeout` (`clock.ts:183-202`). Advancing 3 epochs fires `onEpoch(3)`. Start slot of epoch 3 is greater than `toSlot` = start of epoch 2, so the subscription expires.
- I didn't run the tests: no checkout of the PR in `~/lodestar` (read-only rule). No CI checks have run on the PR yet (`statusCheckRollup` empty). The workflow probably needs maintainer approval for an external contributor.

## Out of scope (pre-existing, possible follow-up)

- Expiry timing. The VC sends `untilEpoch = (period + 1) * EPOCHS_PER_SYNC_COMMITTEE_PERIOD`, the first epoch of the next period (`syncCommitteeDuties.ts:240`). The BN then subscribes until `computeStartSlotAtEpoch(untilEpoch + 1)` (`api/impl/validator/index.ts:2088`), and `getExpired` uses a strict `<`. Net effect: topics and bits are held about 2 epochs past the period end. This is harmless, but worth checking against the beacon-API "exclusive" `until_epoch` semantics if anyone touches this.
