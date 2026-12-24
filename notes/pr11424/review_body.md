Reviewed 672c5aa against the pinned v1.7.3 minimal vectors (bundle sha256 matches `build.zig.zon`). `networking.test.ts` on this head: 1543 cases, 1481 pass, 62 skipped, 0 fail. To see what each adaptation carries, I turned them off one at a time with local env toggles (not committed):

- `hasBlockHex` stub off: 136 fail (17 cases x 8 forks), every zero root case that expects valid or reject. The zero root cases that expect ignore pass either way
- proposer seen `clear()` off: 9 fail, only `reject_slot_not_higher_than_parent` (reject -> ignore)
- envelope verdict cache off: 94 fail, the seeding envelope in 47 of the 48 bid cases on gloas and heze (valid -> ignore)
- `setStateFinalizedCheckpoint` swapped for the fork choice override the other topics use: 82 fail, the seeding preferences of the bid cases (valid -> ignore)
- `GLOAS_FORK_EPOCH: 0` off: the 2 preferences fork epoch vectors crash during setup
- `createAnchorStateForBlock` off: 0 of the 1481 executed cases fail
- `late` off: 2 fail. `precomputeEpochTransition` off: 2 fail
- skip list off: 62 fail as described, except the data column one (inline)

**Verdict:** agree with the rework plan from 14:33. I did not find an adaptation that hides a current Lodestar production bug, apart from the known limitation that failed blocks are not kept (the runner REJECTs stand in for that, see inline at L987). Four adaptations make broken vectors pass instead of skipping them: the sync committee stub, the proposer `clear()`, the envelope cache and the fork epoch override. The stub also switches off a production check for two whole topics, so a later regression there would not show up. Marked blocking inline. The state finalized patch follows the fixture format but only half of it, which needs a call (inline). The anchor rewrite is not needed by any executed vector and can go.

Fine as is: `late` (maps the meta flag onto production timeliness), `pending` (blocks we do not keep in fork choice, same IGNORE through the unknown block check instead of the missing state one), the epoch precompute (preferences use a sync only checkpoint state lookup, so this mirrors `PrepareNextSlotScheduler`) and the network processor future slot drop for Gloas sidecars.

Correctly skipped Lodestar deviations, each for its own fix PR: `reject_bid_not_on_parent_execution_head` (Lodestar ignores an unknown parent payload hash, a rule v1.7.3 no longer has; the spec rejects when the parent is empty and the hash is not the parent's `latest_block_hash`), the epoch window boundary, and far future slots and epochs (values above 2^53 fail Lodestar's number decoding, see [#10241](https://github.com/ChainSafe/lodestar/pull/10241); this PR adds proposer preferences to that skip for the same reason).

**codex P2 (L769):** correct in substance. `envelopeResults` is keyed by message name and `??` returns the setup time verdict for every occurrence. It is computed at the setup clock, before the finalized checkpoint and any preceding messages are applied, and it skips `validateGossipExecutionPayloadEnvelopeSerialized`. No v1.7.3 vector gets a wrong result from it: the 94 cached occurrences each appear once and all expect valid, and the only time dependent envelope rule (finalized slot) does not change any of them. A synthetic control (a local copy of gloas `bid__valid` that sends the envelope twice, second one expected ignore) fails on this head with valid where ignore is expected, so the duplicate case is real. A better cache does not fix it. Validating in sequence and importing on valid fixes the duplicate and 42 of the 47 affected bid cases, but 5 need the payload during setup because a later setup block builds on it. The root cause is in the vectors (inline at L570).

**[nflaig/consensus-specs#4](https://github.com/nflaig/consensus-specs/pull/4) (re 14:45):** yes, fixing this on the spec side makes sense, and v1.7.3 still needs it. The fixture format (`tests/formats/networking/gossip_validation.md`, step 2) says a `failed: true` block fails the state transition, and these vectors break that:

- 5 vectors still mark a valid block as failed: phase0 `beacon_block__reject_parent_failed_validation`, `beacon_attestation__reject_block_failed_validation` and `beacon_aggregate_and_proof__reject_block_failed_validation`, bellatrix `beacon_block__reject_parent_consensus_failed_execution_not_verified` and `beacon_block__ignore_parent_consensus_failed_execution_known`
- `reject_slot_not_higher_than_parent` (the proposer `clear()` here)
- pre-electra `wrong_subnet` and `committee_index_out_of_range` use multi participant attestations, so a client can reject them on aggregation bits instead of the rule under test. #4 makes them single participant and adds a valid follow-up message

Upstream already adopted `setup_store_with_failed_block` for the Gloas vectors, so the direction is accepted. #4 is based on Sep 2 master and now conflicts with upstream master in the phase0 attestation and aggregate test files, and its new cases still use the old `compute_time_at_slot_ms(store, ...)` helper, so it needs a rebase before it goes up. With #4 the bellatrix `failed` + `VALID` parent becomes a genuinely invalid block, which this head's runner would throw on when it computes the post-state, so that case needs the [#9372](https://github.com/ChainSafe/lodestar/pull/9372) handling.

Spec side fixes #4 does not cover:

1. Fulu `data_column_sidecar__reject_parent_failed_validation` also marks a valid parent as failed (the Deneb blob and Fulu partial column equivalents too, both skipped here)
2. sync committee vectors sign `spec.Root()`: sign known block roots instead (the anchor, as `missed_period_boundary_slot` already does, plus a second imported block where a case like `ignore_duplicate_aggregator` needs two roots). Expected results stay the same under the current spec and under [consensus-specs#4015](https://github.com/ethereum/consensus-specs/pull/4015)
3. bid vectors import the head payload and then gossip the same envelope to seed `seen.execution_payloads`: seed it from the imported payload instead. `ignore_parent_block_hash_unknown` should not import the payload it calls unknown
4. `activate_builders` finalizes epoch 1 with the head in epoch 2 and writes that into the head post-state without re-rooting: use organic finalization, `setup_store_finalized_with_pending_payment` already does this
5. `proposer_preferences__ignore_pre_gloas_epoch` and `__valid_at_gloas_fork_epoch` use Gloas states and blocks before `GLOAS_FORK_EPOCH`: build them on a real Fulu to Gloas transition (the runner then needs per slot fork types during setup)
6. the `ignore_finalized_not_ancestor` and `reject_(non_ancestor_finalized_checkpoint|finalized_checkpoint_not_ancestor)` vectors finalize epoch 0 at a fake root. #4 adds real branch variants for attestations and aggregates only

@nflaig should I open these upstream? My proposal: rebase #4 together with 1 and open it, then one PR for 2 and 3, and one for 4 to 6. I have not opened anything yet.

Not covered here: mainnet preset (not run), the 62 skipped cases and skipped handlers, and CI status (not checked).
