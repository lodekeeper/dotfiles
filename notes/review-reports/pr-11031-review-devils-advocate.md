# Review Findings — review-devils-advocate — 11031

Reviewer: review-devils-advocate
Reviewed commit: d762d75ff2c81568c72f3adbdb8806266f19b78b
Generated at: 2027-01-02 02:41 UTC

## Devil's Advocate Review

Reviewer: review-devils-advocate
Reviewed commit: d762d75ff2c81568c72f3adbdb8806266f19b78b

### Overall Assessment

Persisting fork choice is worth doing, and the overall shape is right: a full snapshot like Lighthouse, a slot-by-slot tick to now, EL verdicts reset to Syncing (what Teku does, and Lighthouse's `--reset-payload-statuses`), and validation with fallback to the anchor. The problem is the recovery gate. It turns the feature off in exactly the scenario the PR is motivated by. Two supporting layers, the write-side consistency barrier and the custom codec, also add permanent cost where simpler options exist.

Checked and considered sound, no objection:
- Resetting post-merge nodes to Syncing on restore. Teku restores every node optimistic (`Store.java:369-391`), and Lighthouse offers the same via `--reset-payload-statuses`.
- `advanceRestoredForkChoice` ticking slot by slot, as Lighthouse does.
- The hot DB orphan sweep. nflaig asked for exactly this on #8592 to cover unclean shutdowns, so it belongs in this PR.
- Reusing checkpoint states that an imported block confirms. It is narrower than the #7255 "delete everything" rule and targets the failure mode #7255 fixed.

Cross-client revisions inspected locally: Lighthouse `edba56b9a`, Teku `54bb6c93`, Prysm `a9aea0ba25`, Nimbus `b3a3f3f92`.

### Objections

#### 1. Gating persistence on new finality disables the feature while finality stalls, which is the case the PR exists for

- File: `packages/beacon-node/src/chain/chain.ts:913` (`isForkChoiceProven`), together with `packages/beacon-node/src/chain/forkChoice/loadPersistedForkChoice.ts:102` (clear on read)
- Severity: should-fix

**Challenge:** The motivation says a restart costs most when finality stalls, "which is when operators are most likely to restart". But a restored node writes no snapshot until finality passes `snapshot.unrealizedFinalized.epoch`: not on shutdown, not in the every-4-epochs non-finality write, and not on finalization. The snapshot is also deleted when it is read. So while finality stalls:
- Restarts alternate: restore, anchor, restore, anchor. Commit `d762d75ff2c` says so ("restarts alternate between the restored fork choice and the finalized state"), and `restoreForkChoice.test.ts:198` pins it.
- Any crash or OOM of a restored node is followed by a start from the anchor. Non-finality is also when memory pressure peaks.
- The anchor start runs `regen.init([])`, which deletes every persisted checkpoint state. The long non-finality benefit ("A restored node now keeps the ones confirmed by an imported block") is lost on those same restarts.

So at most about half the restarts during an incident benefit, and none after a restored node crashes. On a finalizing chain, where the feature keeps working, a restart only costs about 2 epochs anyway.

**Evidence:** No other client gates resuming on finality progress.
- Lighthouse restores on every start (`builder.rs:255-270`, `load_fork_choice`) and persists on every epoch transition and reorg (`canonical_head.rs:862-864`) and on drop (`beacon_chain.rs:7521`). Its knob is `--reset-payload-statuses` (`config.rs:779`).
- Teku rebuilds proto-array from hot block metadata and stored votes on every start (`Store.java:369-391`, `KvStoreDatabase.storeVotes`).
- Nimbus replays the chain up to the stored head on every start (`attestation_pool.nim:111-175`).
- Prysm is the conservative one. It defaults to the justified block as head, and `--sync-from=head` opts in to resuming (`setup_forkchoice.go:32-83`, `config/features/flags.go:190`). That is a fixed operator choice, not an alternation.

The fault the gate targets, per `d762d75ff2c`: a node whose own validators extend a bad branch that its EL accepts. "New finality" stands in for "someone other than me builds on this branch". But finality is absent in every non-finality incident, healthy network or not, so the proxy fails exactly there.

**Counter-proposal:** Keep clear-on-read as the crash-loop guard, and keep the EL-valid head requirement. Replace the finality condition with a direct signal: a restored node persists again once it has imported, on top of the restored head, a block whose `proposerIndex` is not a local validator (`beaconProposerCache.has()` or the validator monitor already track this), and its head is EL-valid.
- It covers the `d762d75ff2c` scenario: only our own validators extend the branch, so nothing is written and the second restart starts from the anchor.
- It keeps the Holesky-style recovery: once the EL is fixed and rejects the branch, the head is never EL-valid, nothing is written, and the second restart starts from the anchor, as it does now.
- It keeps persisting through a long non-finality in which the rest of the network builds on our chain.
- If other nodes with the same bug extend the branch, the gate passes. A restart from the anchor would not help there either, since the same peers serve the same branch.

If that feels too clever, the fallback is Lighthouse's model: always restore, and document `--chain.ignorePersistedForkChoice` (already added) as the incident knob. Client teams publish operator flags during incidents anyway.

**Impact if ignored:** The feature is reliable for routine restarts, where it saves little, and unreliable in the incident where it matters most. Operators also cannot tell in advance whether their next restart will be fast.

#### 2. Preventing "snapshot ahead of the DB" at write time costs more than tolerating it at load

- File: `packages/beacon-node/src/chain/chain.ts:875` (`persistForkChoice`), `packages/beacon-node/src/chain/archiveStore/archiveStore.ts:253` and `:305-321`, `packages/beacon-node/src/chain/forkChoice/loadPersistedForkChoice.ts:224`
- Severity: suggestion

**Challenge:** Lodestar writes blocks to the hot DB asynchronously after import (`unfinalizedBlockWrites`, up to 16 pending). To keep the snapshot from referencing a block that is not on disk yet, the PR adds a write-side protocol spread over five modules:
- `JobItemQueue.drain()` with `unsettledJobs` tracking; `dropAllJobs` now rejects (`itemQueue.ts`).
- `drainUnfinalizedWrites()` with a 15 s timeout (`chain.ts:924`), plus an `awaitDurable` callback threaded through `ForkChoicePersister.persist`.
- A public mutable `hotDbWritePoisoned` flag. It is set by two write paths and by a slow shutdown drain, and is never cleared.
- `deleteOrphanedBlocks` split out of `archiveBlocks`, with a new ordering invariant: persist before deleting orphans (`archiveStore.ts:305-321`).
- The loader still rejects the whole snapshot if any block or envelope is missing (`loadPersistedForkChoice.ts:224`, `:231`).

Each of these is an invariant that future changes to the archiver, the write queues or block import must preserve. The poison flag is also sticky: one transient hot DB write error (for example ENOSPC), or one shutdown drain over 15 s, turns persistence off until the process restarts. The only trace is a warn log on each skipped write.

**Evidence:**
- Lighthouse gets "never ahead of the DB" for free: the block is committed while the fork choice write lock is held (`beacon_chain.rs:4064-4080`, "The fork choice write-lock is dropped *after* the on-disk database has been updated"). That does not carry over to Lodestar, whose async write queue exists to keep DB I/O off the import path.
- Teku had a separate proto-array snapshot and removed it after it drifted from the blocks (`V6SchemaCombined.java:81`, "7 was the protoarray snapshot variable but is no longer used"; issue #3124 per the PR's research gist).
- Drift is inherent to a snapshot kept apart from the DB, so plan for it at load instead of forbidding it at write.

**Counter-proposal:** Make the loader prune instead of reject. In `validateSnapshot` (or `ProtoArray.fromSnapshot`):
- Drop every node whose block is in neither the hot DB nor the archive, along with its descendants.
- Drop FULL variants whose envelope is missing, and keep their PENDING and EMPTY nodes.
- Remap votes for dropped nodes to `NULL_VOTE_INDEX` (keeping the slot), and drop their PTC entries.
- Reject only if the finalized or justified node gets dropped.
- Count the dropped nodes in a metric.

Then:
- The persist path needs no `awaitDurable`, drain or poison gate. A missing block costs one re-download, which is what happens today for every block.
- Orphan deletion can go back into `archiveBlocks` in its original order. An older snapshot that references deleted orphans just loses those nodes.
- `drain()` stays only where it is needed: the sweep precondition and a best-effort flush on shutdown.

**Impact if ignored:** The next archiver or write-queue change can silently break this cross-module ordering. The symptom would be "snapshot rejected, starting from the anchor", which looks like a normal fallback in the logs. And one transient write error turns the feature off for the rest of the process lifetime, which can be days.

#### 3. A custom binary codec and file container instead of SSZ + zstd

- File: `packages/fork-choice/src/snapshot/codec.ts:248` (`writeVotes`) and the whole file; `packages/beacon-node/src/chain/forkChoice/snapshotStore.ts`
- Severity: suggestion

**Challenge:** The PR adds about 680 lines (`codec.ts` 497, `snapshotStore.ts` 184) of hand-written Reader/Writer code, enum ordinal tables, bounds checks, flag bits, size estimation and a custom file header. Every other persisted structure in the codebase is SSZ.
- Every new `ProtoBlock` field (heze and izar are already in the fork progression) has to be added in `writeNode`, `readNode`, `NODE_MIN_SIZE` or `estimateSize`, maybe a flag bit, and the version number.
- The custom vote dictionary costs real main-thread time. I ran the built `lib` on Node 24 with 2M registry entries, 1M of them voting over the last epoch (synthetic distribution), and 96 nodes:

| Measurement | Result |
| --- | --- |
| `encodeForkChoiceSnapshot`, synchronous | 175-203 ms |
| of which the per-validator Map-of-Map lookup in `writeVotes` | ~160-190 ms |
| Copying the raw `Uint32Array` vote arrays into a buffer instead | ~10 ms |
| zstd output, dictionary vs raw arrays | 1.1 MB vs 2.2 MB |

zstd runs off the main thread in both cases. On mainnet, the dictionary blocks the event loop for about 200 ms on every finalization write, which is roughly once per epoch, to save about 1 MB per file.

**Evidence:** Lighthouse's `PersistedForkChoice` is derived SSZ plus store compression (`persisted_fork_choice.rs`), versioned through superstruct variants. The research gist names enum and optional representation as the concern with SSZ. Both map directly onto a `Uint8` field and a flags byte, with zero-filled fixed fields that zstd removes.

**Counter-proposal:** Define the snapshot as an SSZ `ContainerType` in `@lodestar/fork-choice`:
- A fixed-size node container, with a `flags: Uint8` for the booleans and the two optional hashes, and enum fields as `Uint8` checked in the mapping function.
- `ListCompositeType` for nodes and PTC votes.
- Balances and the two vote arrays as `ByteListType` over the typed-array buffers, with no dictionary.

Keep the zstd step, and write a single file with `atomicWrite`, which already keeps the old file until the rename. Drop the A/B slot files, the generation counter and the reserved `engine`/`profile` header bytes. Those only serve a Zig engine and a diagnostic profile that do not exist yet. The codec shrinks to type definitions plus two mapping functions, and decoding gets SSZ's offset and length checks for free.

**Impact if ignored:**
- Extra maintenance on every fork that adds fork choice fields.
- A second custom format to port if the native fork choice becomes the default (the `ENGINE_TS` byte already anticipates that).
- A roughly 200 ms main-thread stall per epoch on mainnet.

### Verdict

RECONSIDER: viable alternatives exist. Persisting fork choice is worth it, and most of the design is sound. Objection 1 is a policy change of a few lines, and it decides whether the feature helps during non-finality incidents at all. Objections 2 and 3 are simplifications worth making before the snapshot format and its invariants ship.
