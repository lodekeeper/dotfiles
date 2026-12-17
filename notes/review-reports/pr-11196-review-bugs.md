# Functional review of [Lodestar PR #11196](<https://github.com/ChainSafe/lodestar/pull/11196>)

Reviewer: review-bugs
Reviewed commit: bf838ff095909ee07184d7d7014e3b357029e9c1
Generated at: 2026-12-17 16:26 UTC

## must-fix

### 1. A skipped slot at the start of the scan becomes an archive key

**File and line** `packages/beacon-node/src/chain/forkChoice/index.ts:615` (used at lines 337 and 514)

**Bug** With 32 slots per epoch, state slot 256, finalized epoch 2 and justified epoch 3, the earliest checkpoint considered is slot 160. The scan starts at 127. Skip only slot 127 and both implementations insert the root of block 126 at slot 127. The scan never reads slot 126, even though the state still holds it. Deduplication preserves the incorrect slot.

**Impact** `getCanonicalBlockAtSlot(126)` misses and `getCanonicalBlockAtSlot(127)` returns block 126. On a `--lastPersistedCheckpointState` restart with block 126 still in the hot database, the next finalization past this block passes the incorrect slot to `migrateBlocksFromHotToColdDb`. It reads by root, archives the bytes and indexes under 127, and deletes the hot copy. An in-memory reproduction captured 127 for both the archive key and the slot index.

**Fix** When the clamped first slot is in history, walk back over its repeated root with `getLatestBlockSlotAtOrBefore` before starting either loop. Keep the lower bound at `finalizedSlot + 1`. This adds no distinct roots. Apply the same lookup to a separately seeded justified checkpoint when its block predates the scan and is still in history.

### 2. Classic fork choice reports the anchor’s execution hash for an earlier checkpoint

**File and line** `packages/beacon-node/src/chain/forkChoice/index.ts:527`

**Bug** Start from a post-merge Fulu block at slot 194 with finalized epoch 4, justified epoch 5 and no skips. The new loop inserts the epoch 6 checkpoint at slot 192. Spreading `headBlock` copies the execution hash of 194 onto that node. The two blocks have distinct payloads.

**Impact** With fast confirmation disabled, `getSafeExecutionBlockHash` returns the hash of 194 when 192 becomes justified. When 192 finalizes, `getFinalizedExecutionBlockHash` also returns the hash of 194. The next `engine_forkchoiceUpdated` reports a descendant as finalized before it has finalized.

**Fix** Give reconstructed Fulu ancestors the native path’s unknown-payload representation (`executionPayloadBlockHash: null`, `executionStatus: ExecutionStatus.PreMerge`) unless their actual hashes are available. Keep the anchor’s execution data on the anchor. Preserve the parent linkage required for Gloas children separately.

## should-fix

### 3. Classic fork choice gives pre-Gloas ancestors the wrong payload variants

**File and line** `packages/beacon-node/src/chain/forkChoice/index.ts:527` (also line 497 for the finalized block)

**Bug** Activate Gloas at slot 192, skip 192, and start from block 194 with parent 193. The newly reconstructed Fulu block at 191 inherits the Gloas head’s non-null `parentBlockHash`. That field makes `isGloasBlock` true, so the proto-array creates only PENDING and EMPTY variants. Native initialization checks slot 191’s fork and creates the single FULL variant.

**Impact** A slot-192 attestation with index 1 and both head and target at block 191 refers to its embedded payload. Classic gossip ignores it with `EXECUTION_PAYLOAD_NOT_SEEN`. Passing it directly to `onAttestation` raises `UNKNOWN_PAYLOAD_STATUS`. No separate envelope exists for this Fulu block.

**Fix** Derive each reconstructed block’s variant from its own slot, including the finalized block. Set `parentBlockHash` to `null` and `payloadStatus` to `FULL` for pre-Gloas blocks.

### 4. Classic fork choice discards the genesis head’s state root

**File and line** `packages/beacon-node/src/chain/forkChoice/index.ts:406` (lines 501, 506 and 540)

**Bug** In the empty-first-epoch case at `packages/beacon-node/test/unit/chain/forkChoice/checkpointSync.test.ts:629`, `withGenesisRoot` makes the finalized root equal to the anchor root. Classic seeds the proto-array with the finalized placeholder’s zero state root. `onBlock(headBlock)` then sees a known root and skips the real header.

**Impact** `getHead().stateRoot` and the head node’s `extra_data.state_root` in `/eth/v2/debug/fork_choice` are zero. The fixture’s header and the native anchor retain the 32-byte value filled with `0xaa`.

**Fix** Seed `ProtoArray.initialize` with `headBlock` when the finalized and head roots match. Assert the head state root in the shared empty-epoch test.

## nit

No findings.

## Other checks

No additional findings in finalized startup, history-window bounds, the native ancestor limit, bindings or tests.

Verification used the checked-out TypeScript source in memory with synthetic states and a mock archive database. I compared the native constructor inputs and inspected the Zig store. I did not run the native addon or the repository test suite.
