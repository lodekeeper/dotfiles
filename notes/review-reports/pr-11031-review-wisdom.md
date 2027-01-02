# Review Findings — review-wisdom — 11031

Reviewer: review-wisdom
Reviewed commit: d762d75ff2c81568c72f3adbdb8806266f19b78b
Generated at: 2027-01-02 02:35 UTC

Scope: code quality, readability and maintainability only (wise senior engineer lens). No functional bug claims. Line numbers refer to the PR head.

Summary: the PR is carefully written. Invariants are documented next to the code, the fcU options object is a good pattern, and the tests cover the risky restore paths with realistic fixtures. The main improvement areas are (a) duplicated logic that this PR introduces side by side (orphan deletion, "pruned payload variant" predicate, `.part-` cleanup, binary helpers), (b) error typing that diverges from the `LodestarError` convention already used elsewhere in the same PR, and (c) a few signatures that are hard to read at the call site (boolean positional flags, long positional parameter lists).

4 should-fix, 12 suggestions. No must-fix.

---

## 1. should-fix: orphan deletion logic duplicated between `deleteOrphanedBlocks()` and `sweepUnknownHotBlocks()`

- **File:Line**: `packages/beacon-node/src/chain/archiveStore/utils/archiveBlocks.ts:278-344` and `:426-447` (also `:392`, `:417`)
- **Principle**: DRY, single responsibility, consistent patterns
- **Current**: Both functions run the same four steps: delete Fulu+ data columns (sidecars first), delete Gloas envelopes, optionally persist orphaned blocks to `persistOrphanedBlocksDir ?? "orphaned_blocks"`, then `db.block.batchDelete`. The copies already drift: `deleteOrphanedBlocks` persists in parallel (`Promise.all`) and logs each persisted/missing block, while the sweep persists sequentially and stays silent when a block is missing. The two "sidecars first" comments (`:297`, `:429`) state the same ordering rule in different words. `sweepUnknownHotBlocks` also declares `{root: Uint8Array; slot: Slot}[]` inline twice even though `BlockRootSlot` in the same file (`:45`) has exactly that shape.
- **Suggested**: Extract one helper, e.g. `deleteHotBlockData(config, db, logger, {blocks: BlockRootSlot[], payloads: BlockRootSlot[]}, persistOpts)`, that owns the ordering rule and the persist step. Both callers only decide *which* roots are orphaned and then delegate. Use `BlockRootSlot` for the local arrays.
- **Why**: The crash-safe ordering (sidecars, then envelopes, then blocks) is a correctness invariant. With one owner it cannot drift between the finality path and the sweep path, and `sweepUnknownHotBlocks` (~90 lines) shrinks to classification plus migration.

## 2. should-fix: typed errors, `RestoreRejected` reimplements `LodestarError`

- **File:Line**: `packages/beacon-node/src/chain/forkChoice/loadPersistedForkChoice.ts:79-86`; `packages/beacon-node/src/chain/forkChoice/index.ts:137-140`; `packages/fork-choice/src/snapshot/codec.ts:360`, `:397`; `packages/beacon-node/src/chain/forkChoice/snapshotStore.ts:171`
- **Principle**: Lodestar convention, error codes via the `LodestarError` type system
- **Current**: `class RestoreRejected extends Error` carries a `result` code and a `detail` record, which is what `LodestarError<{code, ...}>` already provides (including structured metadata for logging). The same PR uses `LodestarError` properly for `ForkChoiceSnapshotError` and `ForkChoiceSnapshotFileError`. `initializeForkChoiceFromSnapshot` throws a bare `Error` with a concatenated message, and the u64/raw-length guards in the codec and store throw bare `Error` in modules that define a typed error next to them.
- **Suggested**: `export class ForkChoiceRestoreError extends LodestarError<{code: ForkChoiceRestoreResult} & Record<string, string | number>> {}` and use it for the rejections and for the head mismatch in `initializeForkChoiceFromSnapshot` (e.g. code `chainInitFailed`, with `{headRoot, headStateRoot, replayedRoot, replayedStateRoot}` as fields). Use the existing `malformed()` helpers for the codec and store guards.
- **Why**: One error idiom across the PR. Callers and tests can match on `type.code` instead of message text, and the metadata reaches the logger as structured fields.

## 3. should-fix: `.part-` cleanup depends on `atomicWrite()` internals through a copied magic string

- **File:Line**: `packages/beacon-node/src/chain/forkChoice/snapshotStore.ts:62-65`; `packages/beacon-node/src/chain/stateCache/datastore/file.ts:31-33`
- **Principle**: Cohesion, avoid magic strings, encapsulation
- **Current**: Both modules find leftover temp files with `name.includes(".part-")`. That suffix is an implementation detail built inside `db/flatFileStore/atomicWrite.ts` (`${targetPath}.part-${pid}-...`).
- **Suggested**: Export the knowledge from `atomicWrite.ts`, e.g. `export async function removeAtomicWriteLeftovers(dir: string): Promise<void>` (or at least `isAtomicWritePartFile(name)`), and call it from both places.
- **Why**: If the temp naming ever changes, both cleanups would silently stop matching and the directories would grow. Keeping the producer and the cleanup of the temp format in one module prevents that.

## 4. should-fix: "pruned payload variant" and "is Gloas" predicates written two different ways

- **File:Line**: `packages/fork-choice/src/protoArray/protoArray.ts:190`, `:198-199`, `:200-210`; `packages/beacon-node/src/chain/forkChoice/loadPersistedForkChoice.ts:190`, `:217`, `:227`
- **Principle**: Explicit over implicit, DRY, one definition per concept
- **Current**: `ProtoArray.fromSnapshot` defines a pruned payload variant as `node.parent === undefined && isGloasBlock(node) && node.payloadStatus !== PENDING`. `validateSnapshot` defines the same concept as `node.parent === undefined && node.parentBlockHash !== null`, and in two more places uses raw `node.parentBlockHash !== null` / `=== null` where `isGloasBlock(node)` exists for that purpose. Inside `fromSnapshot`, `isGloasBlock(node) && payloadStatus !== PENDING` is computed as `isPayloadVariant` (`:190`) and then recomputed for `isPrunedPayloadVariant`; the following `if (isGloasBlock && !pruned) ... else if (!isGloasBlock)` leaves the third case implicit.
- **Suggested**: Export `isPrunedPayloadVariant(node: SnapshotNode): boolean` from `snapshot/` and use it in both packages. Use `isGloasBlock(node)` instead of raw `parentBlockHash` checks. In `fromSnapshot`, hoist `isPayloadVariant` once and order the branches as guards: `if (!isGloasBlock(node)) {...} else if (!isPrunedPayloadVariant) {...}` with the skipped case named.
- **Why**: The restore path and the proto-array rebuild must agree on which nodes are "data-less leftovers". A single predicate makes that agreement structural instead of coincidental, and readers do not have to prove two expressions equivalent.

## 5. suggestion: boolean positional flag `skipIfBusy`

- **File:Line**: `packages/beacon-node/src/chain/chain.ts:875`, `:2331`; `packages/beacon-node/src/chain/interface.ts:199`; `packages/beacon-node/src/chain/forkChoice/persistForkChoice.ts:40`; `packages/beacon-node/test/unit/chain/forkChoice/persistForkChoice.test.ts:102`
- **Principle**: Intention-revealing call sites
- **Current**: `void this.persistForkChoice(PersistForkChoiceReason.nonFinality, true)` and `persister.persist(forkChoice, reason, durable, true)`. The reader has to open the signature to learn what `true` means.
- **Suggested**: `{skipIfBusy: true}` as an options object, the way `notifyHeadToExecutionEngine(head, {fromRangeSync, finalizedAdvanced})` already does in this PR. Alternatively derive it from the reason: only `nonFinality` uses it, so `const skipIfBusy = reason === PersistForkChoiceReason.nonFinality` inside the persister would remove the parameter.
- **Why**: Self-documenting call sites, and one less parameter to thread through the interface, the chain and the persister.

## 6. suggestion: `validateSnapshot()` does far more than validate

- **File:Line**: `packages/beacon-node/src/chain/forkChoice/loadPersistedForkChoice.ts:157-270`
- **Principle**: Single responsibility, names that match behavior
- **Current**: ~110 lines that check meta and network, decode, check anchor and justified invariants, dry-run a throwaway fork choice, probe the DB for every node, pick a replay base, load states from disk and replay blocks to build `RestoredForkChoice` with live states that the caller must own.
- **Suggested**: Rename to reflect that it builds state (e.g. `restoreFromSnapshot`), and split into named phases: `checkSnapshotMatchesAnchor(meta, snapshot, anchor)`, `dryRunHead(snapshot, ...)`, `checkSnapshotDataStored(db, snapshot)`, `rebuildHeadState(...)`. The top-level function then reads as the restore algorithm.
- **Why**: "validate" suggests no side effects, but this allocates states that must be released on failure. Phase-level functions are also easier to unit test in isolation than the current end-to-end `load()` fixture.

## 7. suggestion: finalized node looked up twice, unreachable fallback hides the invariant

- **File:Line**: `packages/beacon-node/src/chain/forkChoice/loadPersistedForkChoice.ts:180`, `:214`
- **Principle**: Fail fast, avoid silent defaults
- **Current**: `snapshot.nodes.some(node => node.blockRoot === finalized.rootHex)` is the guard, then 35 lines later `snapshot.nodes.find(...)?.slot ?? 0` searches again. The `?? 0` can never apply, but it reads as if a missing finalized node were tolerated (and `0` would make every node "above finality").
- **Suggested**: `const finalizedNode = snapshot.nodes.find(...); if (finalizedNode === undefined) throw ...missingFinalizedNode;` and later use `finalizedNode.slot`.
- **Why**: One lookup, and the type system carries the invariant instead of a misleading default.

## 8. suggestion: repeated bookkeeping in `loadPersistedForkChoice()`

- **File:Line**: `packages/beacon-node/src/chain/forkChoice/loadPersistedForkChoice.ts:106`, `:126`, `:129-134`, `:142`
- **Principle**: DRY, single exit for cross-cutting concerns
- **Current**: `timer?.()` is called separately on each of the three exit paths. In the catch block `e instanceof RestoreRejected` is evaluated three times to build `result`, `detail` and the error argument.
- **Suggested**: Wrap the body in `try { ... } finally { timer?.(); }`. In the catch, narrow once: `const rejected = e instanceof RestoreRejected ? e : null;` and derive the three values from it.
- **Why**: A future early return cannot forget the timer, and the catch block reads in one pass.

## 9. suggestion: snapshot file layout uses unnamed offsets, and "slot" means two things

- **File:Line**: `packages/beacon-node/src/chain/forkChoice/snapshotStore.ts:99-136` (layout), `:61`, `:73`, `:89`, `:92` (slot files)
- **Principle**: Avoid magic numbers, unambiguous domain naming
- **Current**: The header size is `2 + 3 + 8 + 8 + 32 + 1 + preset.length + 4`, the decode guard is `need(5 + 16 + 32 + 1)`, and `MAGIC.length + 4` (CRC position) appears five times. Encode and decode each restate the layout. Separately, the A/B files are called "slots" (`slotPath(slot)`, `for (const slot of [0, 1])`, `generation % 2`, `slot_0.ldfc`) in a module whose metadata also has `createdAtSlot: Slot`.
- **Suggested**: Name the pieces (`CRC_SIZE = 4`, `HEADER_START = MAGIC.length + CRC_SIZE`, `FIXED_HEADER_SIZE`), or reuse a small cursor-style writer/reader like `codec.ts` does. Rename the A/B concept to something like `fileIndex` with `SNAPSHOT_FILE_COUNT = 2` (and `snapshot_0.ldfc`), since the format is not released yet.
- **Why**: In an Ethereum client "slot" has a strong meaning, and overloading it in code that also handles consensus slots costs readers time. Named offsets make layout changes a one-place edit.

## 10. suggestion: codec magic numbers and duplicated binary helpers

- **File:Line**: `packages/fork-choice/src/snapshot/codec.ts:275`, `:278`, `:296` (vote id size), `:117`, `:314` (PTC entry size), `:147` (`NODE_MIN_SIZE` declared after first use at `:110`); `packages/fork-choice/src/protoArray/protoArray.ts:2479` vs `codec.ts:327`; `snapshotStore.ts:170-180` vs `codec.ts:359`, `:443`
- **Principle**: Named constants, DRY, consistent helpers
- **Current**: Vote id widths are written as literal `2` / `4` on both the writer and reader side. The PTC minimum entry size `32 + 3 * 4` is repeated in decode and in `estimateSize`. `codec.ts` has `malformed()` that throws, while `protoArray.ts` adds `malformedSnapshot()` that returns an error for the same code, so the two call styles differ (`malformed(x)` vs `throw malformedSnapshot(x)`). The u64 split/join with the `2 ** 21` safe-integer guard is written twice in `codec.ts` and twice more in `snapshotStore.ts`.
- **Suggested**: `VOTE_ID_SIZE_U16 = 2`, `VOTE_ID_SIZE_U32 = 4`, `PTC_VOTES_MIN_SIZE = 32 + 3 * 4`, and group the size constants at the top of the file. Export a single `malformedSnapshot()` from `codec.ts` for both modules. Share the u64 helpers, or let `snapshotStore` reuse the codec writer/reader.
- **Why**: Each format fact then lives in one place, so a format bump cannot update the writer and forget the reader.

## 11. suggestion: restore state in `BeaconChain` is spread over four fields and an inline constructor block

- **File:Line**: `packages/beacon-node/src/chain/chain.ts:244-248`, `:507-562`, `:913-922`
- **Principle**: Cohesion, meaningful names, small functions
- **Current**: `isForkChoiceRestored`, `restoredFinalizedEpoch`, `restoredPersistedCheckpoints` and `finalizedEpochBeforeInit` all come from `restored` and are set together, and `isForkChoiceRestored` duplicates `restoredFinalizedEpoch !== null`. `restoredFinalizedEpoch` holds `snapshot.unrealizedFinalized.epoch`, yet it is logged next to `finalizedEpoch` at `:887`, which invites misreading. `restoredPersistedCheckpoints` is kept for the chain's lifetime but only read once in `init()`. The ~55-line restore branch (try snapshot fork choice, fall back, seed caches) sits inline in an already very long constructor.
- **Suggested**: One `private readonly restore: {unrealizedFinalizedEpoch: Epoch; persistedCheckpoints: CheckpointHex[]} | null` (or rename the field to `finalizedEpochWithoutNewVotes`), and extract the constructor branch into a function like `initForkChoiceFromRestoreOrAnchor(...)` that returns `{forkChoice, restored}`.
- **Why**: The "use once, re-persist only after new finality" rule is the heart of the recovery design. Keeping its inputs in one named object and the wiring in one function makes that rule easy to find and review.

## 12. suggestion: `hotDbWritePoisoned` is a public mutable flag with two meanings

- **File:Line**: `packages/beacon-node/src/chain/chain.ts:240`, `:823`, `:878-881`; `packages/beacon-node/src/chain/blocks/writeBlockInputToDb.ts:93`; `packages/beacon-node/src/chain/blocks/writePayloadEnvelopeInputToDb.ts:37`
- **Principle**: Encapsulation, accurate logs
- **Current**: A public undocumented field is set from two free functions and from `persistToDisk()` when a drain times out. After a timeout, `persistForkChoice` logs "Not persisting fork choice after a failed hot DB write", which describes a different cause.
- **Suggested**: Make it private behind a method such as `markHotDbIncomplete(cause: "write_failed" | "drain_timeout")`, store the cause, and log it in the refusal. A name like `hotDbMayMissImportedData` states the consequence that matters for persistence.
- **Why**: Operators get an accurate reason, and the invariant "never snapshot over missing data" has one owner instead of three writers.

## 13. suggestion: checkpoint datastore choice and snapshot store built in two places

- **File:Line**: `packages/beacon-node/src/node/nodejs.ts:242`, `:260-263`; `packages/beacon-node/src/chain/chain.ts:475-479`, `:564`
- **Principle**: Single source of truth
- **Current**: `nHistoricalStatesFileDataStore ?? true ? FileCPStateDatastore : DbCPStateDatastore` is decided in `BeaconNode.init()` for the loader and again in the `BeaconChain` constructor. `new ForkChoiceSnapshotStore(dataDir)` is also created in both.
- **Suggested**: A small factory (e.g. `createCPStateDatastore(opts, dataDir, db)`) used by both, or pass the instances created in `nodejs.ts` into the chain.
- **Why**: The loader must read the same datastore the chain writes. If the two conditions ever diverge, the restore silently finds no persisted states.

## 14. suggestion: index-based constructor type for store events

- **File:Line**: `packages/fork-choice/src/forkChoice/store.ts:142`
- **Principle**: Explicit types on public APIs
- **Current**: `events?: ConstructorParameters<typeof ForkChoiceStore>[7]`.
- **Suggested**: Extract the inline events shape of the constructor (`:99-104`) into an exported `ForkChoiceStoreEvents` type and use it in both places.
- **Why**: Adding or reordering a constructor parameter would silently change what `[7]` refers to. A named type also documents the events for `initializeForkChoiceFromSnapshot`.

## 15. suggestion: small repeated rules worth naming

- **File:Line**: `packages/beacon-node/src/chain/forkChoice/loadPersistedForkChoice.ts:246`, `:316`; `:410` vs `packages/beacon-node/src/chain/regen/regen.ts:208`
- **Principle**: DRY
- **Current**: The replay-reach check `x - y <= MAX_EPOCH_TO_PROCESS * SLOTS_PER_EPOCH` is written twice with different operands. The "hot DB, else archive" block lookup is written as `getStoredBlock()` in the loader and inline again in regen (and already once in `chain.getBlockByRoot`).
- **Suggested**: A local `isWithinReplayReach(fromSlot, toSlot)` in the loader, and a shared hot-then-archive block getter used by regen and the loader.
- **Why**: Both rules encode why restore can or cannot succeed. Naming them makes the connection to regen's limit visible.

## 16. suggestion: testability of the recovery rule and of rejection reasons

- **File:Line**: `packages/beacon-node/src/chain/chain.ts:913-922`; `packages/beacon-node/test/unit/chain/forkChoice/restoreForkChoice.test.ts:208-210`; `packages/beacon-node/test/unit/chain/forkChoice/loadPersistedForkChoice.test.ts:205-209`; `packages/beacon-node/test/unit/chain/archiveStore/blockArchiver.test.ts:754`
- **Principle**: Code that is easy to test in isolation
- **Current**: `isForkChoiceProven()` is only reachable through a full `BeaconChain`, so the test fakes its inputs by mutating the cached head (`Object.assign(chain.forkChoice.getHead(), {executionStatus})`) and spying on `getFinalizedCheckpoint`. Rejection reasons are asserted by filtering logger calls for the exact message "Ignoring persisted fork choice". The `archiveBlocksAndDeleteOrphans` helper pulls arguments out of `archiveBlocks`' positional list with holes (`[config, db, , , logger, finalizedCheckpoint, currentEpoch]`).
- **Suggested**: Extract the rule as a pure exported function, e.g. `canPersistForkChoice({finalizedEpoch, restoredUnrealizedFinalizedEpoch, headExecutionStatus})`, and table-test it directly. Keep one chain-level test for the wiring. Assert rejection reasons through the typed error code (see finding 2) or a metrics stub rather than log text. An options object for the archive helpers (finding 1) removes the positional destructuring.
- **Why**: The recovery rule is the safety net of the feature. A pure function makes every branch cheap to pin down, and tests stop breaking when log wording or parameter order changes.

---

Comment hygiene: new comments are almost all rationale or invariants (ordering constraints, crash windows, why verdicts are dropped), which is what the project guidelines ask for. I found no narrating comments that need removing. Metrics follow the unit-suffix convention (`_seconds`, `_bytes`, `_total`).
