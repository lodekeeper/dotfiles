# Review Findings — review-wisdom — 11070

Reviewer: review-wisdom
Reviewed commit: 91788d1d8d1c4fbc672f447fe02ed4ddade2aa76
Generated at: 2026-12-10 05:35 UTC

# PR #11070 — Wise Senior Engineer review (fix: archive finalized blocks in one atomic batch)

Reviewer: review-wisdom
Reviewed commit: 91788d1d8d1c4fbc672f447fe02ed4ddade2aa76

## Summary

The change is small and does one thing: it puts the archive writes and the hot-bucket delete into one `db.batch`. It reuses the `batchArchiveAndDeleteHot` name from `ExecutionPayloadEnvelopeArchiveRepository`, so a reader who knows the envelope path will recognize the pattern right away. Things that work well:
- `.filter((entry) => entry !== null)` relies on inferred type predicates and drops the hand-written `entry is ...` guard. It is simpler and can't drift from the mapped type.
- `expect(dbStub.block.batchDelete).toHaveBeenCalledOnce()` captures the intent: canonical blocks no longer go through `block.batchDelete`.
- The new repository test runs against a real LevelDB and checks both sides of the atomic operation: the hot block is gone, and the archive value plus all three indexes are present.

There are 3 suggestions and 1 optional item below. None are blocking. I did not re-report the `dbReqOpts` metrics-label issue for hot deletes that is already under discussion.

---

### 1. Name the "archive item + hot key" type instead of repeating the intersection

- **File:Line** — `packages/beacon-node/src/db/repositories/blockArchive.ts:100`, `packages/beacon-node/src/chain/archiveStore/utils/archiveBlocks.ts:330`
- **Principle** — DRY / meaningful names / explicit types
- **Current** — `BlockArchiveBatchPutBinaryItem & {hotKey: Uint8Array}` is written inline twice: in the repository method signature and in the `map` callback return type in `migrateBlocksFromHotToColdDb`. At the call site it makes a ~120-char line, `Promise<(BlockArchiveBatchPutBinaryItem & {hotKey: Uint8Array}) | null>`, that a reader has to unpack.
- **Suggested** — Export a named type next to the existing `BlockArchiveBatchPutBinaryItem` and use it in both places:
  ```ts
  // blockArchive.ts
  export type BlockArchiveMigrateItem = BlockArchiveBatchPutBinaryItem & {
    /** Pre-encoded key of the block in the hot `allForks_block` bucket */
    hotKey: Uint8Array;
  };

  async batchArchiveAndDeleteHot(items: BlockArchiveMigrateItem[]): Promise<void> { ... }

  // archiveBlocks.ts
  canonicalBlocks.map(async (block): Promise<BlockArchiveMigrateItem | null> => { ... })
  ```
- **Why** — The type is the contract between the archiver and the repository. Naming it once gives one place to document what `hotKey` must be, and it lets the next change (a new field, a different hot bucket) update one definition instead of two inline shapes that must stay identical by convention.

### 2. Document the atomicity and the pre-encoded `hotKey` invariant on the new method

- **File:Line** — `packages/beacon-node/src/db/repositories/blockArchive.ts:100`
- **Principle** — Keep comments for non-obvious invariants / consistency with the sibling pattern
- **Current** — `batchArchiveAndDeleteHot` has no doc comment. Its envelope twin (`executionPayloadEnvelopeArchive.ts:52`) has a one-liner that states both its reason for existing (one atomic batch) and its precondition (`hotKey` is already encoded). This method needs both facts more: it is the reason for this PR, and it is the one method in `BlockArchiveRepository` that writes a key from another bucket. The repository can't check that key, so the caller has to encode it correctly.
- **Suggested** —
  ```ts
  /** Archive blocks with all indexes and delete their hot counterparts (`hotKey` pre-encoded) in one atomic batch */
  async batchArchiveAndDeleteHot(items: BlockArchiveMigrateItem[]): Promise<void> {
  ```
- **Why** — A future reader might "simplify" this back into `batchPutBinary` plus `block.batchDelete` under `Promise.all`, which is exactly what this PR removed. The one-line rationale prevents that and matches the existing envelope method, so the two read as one pattern.

### 3. Give the `encodeKey` mock an output you can tell apart, so the assertion checks the wiring

- **File:Line** — `packages/beacon-node/test/unit/chain/archiveStore/blockArchiver.test.ts:44` and `:93`
- **Principle** — Testability / tests should document intent
- **Current** — `vi.spyOn(dbStub.block, "encodeKey").mockImplementation((root) => root)` is an identity mock. As a result the expectation reads `hotKey: fromHexString(summary.blockRoot)`, which is byte-for-byte the same as `blockRoot` on the line above. Readers will think `hotKey` is meant to equal the block root. The assertion also can't tell `hotKey: db.block.encodeKey(block.root)` apart from `hotKey: block.root`.
- **Suggested** — Make the mock's output recognizable and use the same function in the expectation:
  ```ts
  const toHotKey = (root: Uint8Array): Uint8Array => Buffer.concat([Buffer.from("hot:"), root]);
  vi.spyOn(dbStub.block, "encodeKey").mockImplementation(toHotKey);
  // ...
  hotKey: toHotKey(fromHexString(summary.blockRoot)),
  ```
  You could also assert `expect(dbStub.block.encodeKey).toHaveBeenCalledWith(...)` for each canonical root.
- **Why** — An identity mock turns the test into "the archiver passes something", when the intent is "the archiver passes the hot-bucket key". A distinct transformation makes the expected data explain itself and keeps the test meaningful if the key derivation changes.

### 4. (Optional, low priority) Share setup and assertions with the existing "store block and all indexes" cases

- **File:Line** — `packages/beacon-node/test/unit/db/api/repositories/blockArchive.test.ts:139-164`
- **Principle** — DRY in tests / avoid magic numbers
- **Current** — The new test copies the block fixture setup and all four archive/index assertions from the `it.each([...])("should store block and all indexes with %s")` block just above it, including the literal `10` five times.
- **Suggested** — Pull out a small helper that both tests call, and name the slot:
  ```ts
  async function expectArchivedWithIndexes(slot: Slot, bytes: Uint8Array, root: Root, parentRoot: Root): Promise<void> {
    expect(await blockArchive.getBinary(slot)).toEqual(Buffer.from(bytes));
    expect(await blockArchive.getSlotByRoot(root)).toBe(slot);
    expect(await blockArchive.getSlotByParentRoot(parentRoot)).toBe(slot);
    expect(await db.get(encodeKey(Bucket.index_mainChain, slot))).toEqual(Buffer.from(root));
  }
  ```
  The new test would then only contain what is specific to it: seeding the hot block and checking that it was deleted.
- **Why** — If someone adds a fourth index, they update one helper and every write path is checked for it, instead of finding out later that one test was missed. This copies the style of the existing test, so treat it as a nice-to-have, not a request.

---

No other readability, naming, or structure concerns. The production change is minimal, keeps the original control flow, and the guard clauses (`if (!blockBuffer) return null`, `if (canonicalBlockEntries.length === 0) continue`) are unchanged.
