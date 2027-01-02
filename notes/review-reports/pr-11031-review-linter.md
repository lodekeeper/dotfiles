# Review Findings — review-linter — 11031

Reviewer: review-linter
Reviewed commit: d762d75ff2c81568c72f3adbdb8806266f19b78b
Generated at: 2027-01-02 02:31 UTC

Reviewer: review-linter
Reviewed commit: d762d75ff2c81568c72f3adbdb8806266f19b78b

# Style review, PR #11031

Overall the code is consistent with the codebase: double quotes, `.js` imports, named exports only, no `any`, structured logging, Prometheus names with unit suffixes, and `LodestarError` with codes for the snapshot file errors. Findings below are mostly comment volume, plus a few convention deviations. Line numbers refer to the new code.

## should-fix

1. **packages/beacon-node/src/metrics/metrics/lodestar.ts:351** (`sizeBytes`, also used in `persistForkChoice.ts` / `snapshotStore.ts` as `sizeBytes: size`)
   - Convention: metric names carry the unit, code variables do not (AGENTS.md "Metrics": "Do NOT suffix code variables with units"). Neighbours use `length`, `duration`.
   - Deviation: the metrics key `forkChoiceSnapshot.sizeBytes` has a unit suffix. The metric name `lodestar_fork_choice_snapshot_size_bytes` is correct.
   - Suggestion: rename the key to `size` (and the returned field at `persistForkChoice.ts`/`snapshotStore.ts` around the `sizeBytes: size` usage).

2. **packages/beacon-node/src/chain/forkChoice/loadPersistedForkChoice.ts:79** (`class RestoreRejected extends Error`, thrown at lines 163-508)
   - Convention: typed errors with codes via `LodestarError` (same PR does this right in `snapshotStore.ts:36` `ForkChoiceSnapshotFileError extends LodestarError<{code: ...}>`).
   - Deviation: `RestoreRejected` extends bare `Error` and carries a `ForkChoiceRestoreResult` value plus a metadata object. It is internal control flow and always caught, so impact is low, but it is inconsistent with the sibling error in the same folder.
   - Suggestion: `extends LodestarError<{code: ForkChoiceRestoreResult; ...}>`, or add a one-line note that it never escapes the module.

3. **packages/beacon-node/test/unit/chain/archiveStore/archiveStore.test.ts:35 and :80**
   - Convention: AGENTS.md says tests should use public APIs rather than reach into private fields (`as unknown as {jobQueue: ...}` is the same escape hatch as `as any`).
   - Deviation: `(archiveStore as unknown as {jobQueue: {push(...)}}).jobQueue = {push}` overwrites a private field.
   - Suggestion: inject the queue through the constructor or a test seam, or mock the public method that feeds it.
   - (Other `as unknown as X` casts at `loadPersistedForkChoice.test.ts:89`, `persistForkChoice.test.ts:40`, `regen/queued.test.ts:19`, `regen.test.ts:206` are partial-mock casts and match existing test style; fine.)

## suggestion (comment slop, AGENTS.md "default is zero comments")

The PR adds a very large number of multi-line JSDoc and `//` blocks, many on private/internal helpers. Several are 3-6 lines, longer than the code they explain, and describe call flow or history rather than a precondition. Specific ones worth trimming to 1-2 lines or deleting:

4. **packages/beacon-node/src/chain/forkChoice/snapshotStore.ts:41-50**: ASCII byte-layout diagram in a doc block. The layout is already encoded by the reader/writer functions in the same file. Delete, or keep one line ("two slot files written alternately, checksummed, so a crash mid-write leaves the previous generation").
5. **packages/beacon-node/src/chain/chain.ts:834-839**: 5-line doc on the fcU-once-per-epoch method. Keep the rationale in one line ("EL that already validated the head does not need each intermediate head during range sync; send one fcU per head epoch unless finality moved").
6. **packages/beacon-node/src/chain/chain.ts:736-757, 824-825, 2325-2328**: multi-line `//` narration of ordering. Only the correctness-critical parts are worth keeping (archive store must start after the head regen, because archiving prunes fork choice below the new finalized block; fcU last because INVALID can move the head). Trim to those two statements.
7. **packages/beacon-node/src/chain/chain.ts:909-912**: 4-line doc for the "persist only after new finality + EL-validated head" predicate. Keep the first sentence, drop the rationale sentence (it is already in the PR description and `loadPersistedForkChoice.ts:92`). Rationale duplicated in two places will drift.
8. **packages/beacon-node/src/chain/forkChoice/loadPersistedForkChoice.ts:36-39, 46-50, 272-276, 300-303, 337-341, 352-355, 413-416, 455-458, 482-485**: each private helper has a 3-5 line doc that walks through behavior. Examples: 352-355 "Replay the stored blocks between the base checkpoint state and the head. Also returns the state of each checkpoint in between, which the replay goes through anyway" restates the function name and return type; 455-458 restates the signature. Reduce to one line, or keep only the non-obvious invariant (272-276 on why only block-confirmed checkpoint states are trusted is worth keeping, trimmed).
9. **packages/beacon-node/src/chain/forkChoice/loadPersistedForkChoice.ts:116**: `// Counted as restored by the chain once it rebuilds the fork choice` narrates flow; delete.
10. **packages/beacon-node/src/chain/forkChoice/loadPersistedForkChoice.ts:364, 465**: `// The head is the base block itself, whose checkpoint state serves as head state like for a fresh anchor` and `// Only roots are kept, each block is read again when replayed to bound memory`: restate the code; delete or reduce to the memory reason.
11. **packages/fork-choice/src/snapshot/codec.ts:146**: `/** slot + 4 roots + 4 checkpoints + flags + proposer + 3 enums + parent */` restates the arithmetic on the next line. Replace with a named-term constant breakdown or delete.
12. **packages/fork-choice/src/snapshot/codec.ts:244-247, 308, 450**: doc blocks restate the encoder/decoder. Keep one line each at most.
13. **packages/beacon-node/src/chain/archiveStore/utils/archiveBlocks.ts:266-270, 356-366, 460-463**: 5-11 line docs. The 356-366 block is a walkthrough of three cases (orphan, canonical not yet migrated, restart anchor); keep the precondition line ("hot DB writes of imported blocks have completed") and one line on intent.
14. **packages/beacon-node/src/chain/stateCache/persistentCheckpointsCache.ts:242**: `// other checkpoint states from the last run are not trusted, remove them` restates the code below it; delete.
15. **packages/beacon-node/src/chain/forkChoice/persistForkChoice.ts:20-22, 30-35**: class doc and method doc both enumerate skip conditions that the code shows; trim to the `awaitDurable` ordering precondition, which is the non-obvious part.
16. **packages/fork-choice/src/forkChoice/forkChoice.ts:222-225, 250-253 and packages/fork-choice/src/protoArray/protoArray.ts:173-179**: public-ish API docs are acceptable as JSDoc, but the protoArray one mixes the contract with justification. Keep the "EL verdicts are not restored, every post-merge node becomes Syncing" line, which is a real semantic contract, and drop the rest.
17. **packages/beacon-node/src/chain/chain.ts:202, packages/beacon-node/src/chain/chain.ts:196-199**: constants docs fine but 196-199 ("Above BLOB_AVAILABILITY_TIMEOUT so a column write ... can finish") could be 1 line.
18. **packages/state-transition/src/stateView/interface.ts:176-180**: the existing doc block is extended with a second sentence in a mixed format (`/** ... */` with ` *  ` continuation and closing `*/` on the last text line). Reformat to the normal multi-line JSDoc shape while editing it.

## Comment vs code consistency

No comment found that contradicts the code or names a wrong fork. The Gloas comments (`chain.ts:642-647`, `loadPersistedForkChoice.ts:183-184`, `protoArray.ts:190-198`) are consistent with the guards they sit next to.

## Checked and fine

- Logging uses structured metadata objects throughout the new code; no string concatenation or template literals in logger calls found.
- Relative imports use `.js`; no default exports; no underscore-prefixed private fields; no `any` / `as any` in src.
- Metric names: `_seconds`, `_bytes`, `_total` suffixes are correct, help strings end with units.
- Test loops I checked (`persistentCheckpointsCache.test.ts:1501`, `restoreForkChoice.test.ts:243`) carry assertion messages. Setup loops in `loadPersistedForkChoice.test.ts:190`, `blockArchiver.test.ts:91-105` have no assertions in the body.
