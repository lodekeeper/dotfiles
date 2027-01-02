# Review Findings — reviewer-architect — 11031

Reviewer: reviewer-architect
Reviewed commit: d762d75ff2c81568c72f3adbdb8806266f19b78b
Generated at: 2027-01-02 02:38 UTC

## Architecture review of [Lodestar PR #11031](https://github.com/ChainSafe/lodestar/pull/11031)

Four should-fix findings and two suggestions. The main concerns are what survives a rejected restore and how much work grows with the distance from finality.

### 1. Keep speculative checkpoint loads isolated from the shared validator cache

**Severity** should-fix

**Scope** `packages/state-transition/src/stateView/beaconStateView.ts:844-855` and `packages/state-transition/src/stateView/interface.ts:177-184`. The callers are `packages/beacon-node/src/chain/forkChoice/loadPersistedForkChoice.ts:323-327` and `packages/beacon-node/src/chain/stateCache/persistentCheckpointsCache.ts:290-294`.

**Issue and evidence** Both callers pass `skipSyncPubkeys: false`. TypeScript then appends all missing validator keys to the seed state's shared cache, including those from a candidate still awaiting replay. The interface says native always syncs missing keys. From Electra onward, native reload stops at the last validator with an assigned activation epoch.

**Impact** Two branches can assign different keys to the same unactivated index. Releasing a rejected candidate leaves its additions in the append-only cache used by the next candidate or the anchor. The two backends give callers different guarantees about this shared state.

**Recommendation** Let the state view own which keys are safe to share. Publish only the branch-independent prefix and resolve the remaining keys from the candidate state. Test a rejected candidate followed by a different branch at the same index on both backends. `packages/beacon-node/test/unit/chain/forkChoice/restoreForkChoice.test.ts:40,100-104` uses phase0 and native state transition.

### 2. Preserve the distinction between an eligible checkpoint key and verified state bytes

**Severity** should-fix

**Scope** `packages/beacon-node/src/chain/forkChoice/loadPersistedForkChoice.ts:277-297`, `packages/beacon-node/src/chain/stateCache/persistentCheckpointsCache.ts:217-239` and `packages/beacon-node/src/chain/archiveStore/strategies/frequencyStateArchiveStrategy.ts:113-122`.

**Issue and evidence** The loader derives eligibility from block roots and slots. The cache immediately treats every retained key as a normal persisted state. The archive accepts raw bytes on a cache hit and calls regeneration only on a miss. Atomic file replacement protects against partial writes but supplies no binding between a retained key and its contents.

**Impact** During a long finality stall, replay can start from a newer checkpoint and leave older files untouched. If an older eligible file contains stale bytes, archiving that checkpoint can promote those bytes to a future startup anchor, beyond the lifetime of the single-use snapshot.

**Recommendation** Track inherited states as candidates until first use. Check the bytes against a trusted state root or a digest recorded with the checkpoint, including on the raw archive path. Evict and regenerate on mismatch. Extend `packages/beacon-node/test/unit/chain/forkChoice/loadPersistedForkChoice.test.ts:420-443,460-472` with a correct head replay and a mismatched older file subsequently requested for archival.

### 3. Let fork choice describe the distinct blocks a snapshot needs

**Severity** should-fix

**Scope** `packages/beacon-node/src/chain/forkChoice/loadPersistedForkChoice.ts:183-195,212-236` and `packages/fork-choice/src/protoArray/protoArray.ts:187-212`.

**Issue and evidence** The loader reinterprets proto-array parent indices and payload variants. Its pruning predicate includes every parentless Gloas node, while the proto-array excludes PENDING from that classification. It also checks block storage separately for PENDING, EMPTY and FULL. Each repository `has()` fetches the binary value.

**Impact** Storage validation depends on the internal tree layout. In an isolated run of the validation loop with 8,192 hot Gloas roots and all three variants, the repository issued 24,576 block reads and 8,192 envelope reads before replay. A recent checkpoint limits replay but leaves this cost proportional to all unfinalized data. `packages/beacon-node/test/unit/chain/forkChoice/loadPersistedForkChoice.test.ts:106` substitutes a map membership check.

**Recommendation** Have fork choice expose one record per required root with its slot and envelope requirement. Keep hot and archive lookups in beacon-node and use key-only membership checks. Test parentless PENDING, a pruned late FULL, an archived block and a missing required envelope.

### 4. Bound orphan cleanup work per finalized checkpoint

**Severity** should-fix

**Scope** `packages/beacon-node/src/chain/archiveStore/archiveStore.ts:323-336` and `packages/beacon-node/src/chain/archiveStore/utils/archiveBlocks.ts:379-421,464-489`.

**Issue and evidence** Each successful drain leads to a full listing of both hot buckets in the finalization queue. The pending maps save repeat value reads. They still require scanning every key, and the set of retained envelope roots has no expiry. With 8,192 known keys in each bucket, two isolated sweeps made 32,768 membership checks. `packages/beacon-node/test/unit/chain/archiveStore/blockArchiver.test.ts:121-126` checks only repeat body reads.

**Impact** After a long stall and restart, successive finalizations can spend time scanning the same backlog. Envelopes kept because their block was canonical stay exempt from subsequent sweeps even as the history cutoff advances.

**Recommendation** Reconcile in bounded batches with a resumable cursor. Preserve the newest-to-oldest ancestry check across batches before deleting candidates. Revisit kept envelopes as the retained range changes. Test advancing finality with a backlog spanning several batches.

### 5. Budget synchronous snapshot work on the beacon node event loop

**Severity** suggestion

**Scope** `packages/beacon-node/src/chain/chain.ts:2328-2332`, `packages/beacon-node/src/chain/forkChoice/persistForkChoice.ts:61-79` and `packages/fork-choice/src/snapshot/codec.ts:73-85,248-281`.

**Issue and evidence** Each eligible periodic save copies the live tree and votes synchronously, then synchronously encodes the copy before asynchronous compression. The write timer starts after capture. In an isolated Node 24.22.1 run, median encoding CPU time on the calling thread was 53 ms for 64 roots, 246 ms for 8,192 and 455 ms for 32,768. Each size used five timed calls after warm-up, one million votes across 32 distinct pairs, three variants and three 64-byte PTC vectors per root.

**Impact** While finality stalls, the work repeated every four epochs grows with the tree and competes with slot processing.

**Recommendation** Preserve atomic capture, measure its pause separately and give encoding a time budget. Consider yielding between batches of the immutable copy or moving encoding to a worker.

### 6. Keep execution transport details out of chain policy

**Severity** suggestion

**Scope** `packages/beacon-node/src/chain/chain.ts:91,866-870`, `packages/beacon-node/src/execution/engine/jsonRpcHttpClient.ts:387-392` and `packages/beacon-node/src/execution/engine/utils.ts:202-217`.

**Issue and evidence** Chain notification handling imports a predicate from the concrete JSON-RPC client. Both the warning and engine health policy depend on an `ErrorJsonRpcResponse` carrying code `-38006`.

**Impact** Handling a deep-reorg refusal is now tied to one representation of an execution engine error. A change of transport or error wrapping requires knowing how both policies classify it.

**Recommendation** Classify the refusal in the execution layer and expose a transport-neutral error to the chain. Test the classification and the range-sync notification policy independently.

## Verification limits

Reviewed the supplied diff and the 57 matching source and test files. The read counts used extracted production loops with in-memory storage doubles. The timing check used the snapshot capture and codec code with synthetic inputs. These checks measure calls and CPU cost in isolation. They do not establish live node latency. No Vitest or devnet runs were performed for this review.
