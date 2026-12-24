# PR #11421 security review: fix: do not download invalid blocks by root again

Reviewer: review-security
Reviewed commit: 11b5a949fc1ed6e88f5b880381ee7ea29694a157

## Summary

No Critical, High or Medium vulnerabilities identified. The change is sound from a security standpoint: the ban is keyed
by the block root, the only ST/signature input the root does not commit to (the proposer signature) is re-verified
before every ban, a failed re-check fails open (no ban), and bans never apply to fork-choice-known roots. Two Low /
informational findings below are about residual cases where a valid root could still be banned. Neither is
attacker-triggerable as far as I could verify.

Ban impact bound (verified): `knownBadBlocks` is in-memory, FIFO-capped at 500 (`unknownBlock.ts:62`, `:2433`), only
consulted by BlockInputSync (`addByRootHex`, `addByBlockInput`, payload adds), and skips roots in fork choice
(`unknownBlock.ts:2419`). Gossip import and range sync ignore it. A false ban stalls following that branch through
unknown-block sync until eviction or restart.

## Findings

### 1. Node-local ST failures other than PoolExhausted/OutOfMemory still ban a valid root

1. **File:Line**: `packages/beacon-node/src/chain/blocks/verifyBlocksStateTransitionOnly.ts:18`, `:72-79`; consumed at
   `packages/beacon-node/src/sync/unknownBlock.ts:1479-1494`
2. **Vulnerability**: CWE-755 (Improper Handling of Exceptional Conditions). The classifier is an allowlist of two
   node-local codes; every other exception from `stateTransition()` is wrapped as `PER_BLOCK_PROCESSING_ERROR`, which
   this PR changes from "drop and retry" to "ban root".
3. **Attack vector**: Not attacker-triggerable that I could find. It needs a local fault, for example:
   - TS state transition (`--chain.nativeStateTransition=false`): `RangeError: Array buffer allocation failed` has no
     `code`, so it is wrapped and banned.
   - Native: errors returned outside `throwStfError` with a non-validation `@errorName`, e.g. `InvalidState` /
     `StateCallDepthExceeded` from `acquireState()` (`bindings/napi/BeaconStateView.zig:2179-2184`),
     `SlashingsCacheUninitialized` (internal invariant), NAPI conversion failures.
   The valid root is then banned and attestations / children referencing it are ignored by BlockInputSync.
   Previously the same misclassification only caused a retry here (range sync already downscores on this code,
   pre-existing).
4. **Severity**: Low
5. **Mitigation**: Make a false ban self-healing instead of widening the allowlist forever. Either ban only after a
   second identical failure of the same root (still bounds the rework this PR targets), or give bans from these four
   codes a TTL (e.g. a few epochs) rather than FIFO-only eviction.

### 2. Ban assumes the ST input bytes are committed by the root (decoder differential)

1. **File:Line**: `packages/beacon-node/src/chain/blocks/verifyBlocksStateTransitionOnly.ts:56`;
   `packages/beacon-node/src/sync/unknownBlock.ts:1483-1493`
2. **Vulnerability**: CWE-436 (Interpretation Conflict). The root is computed from the `@chainsafe/ssz`-decoded value,
   but the native ST re-decodes the raw peer wire bytes from `serializedCache` (set from reqresp responses in
   `network/reqresp/utils/collect.ts:46` and `collectSequentialBlocksInRange.ts:42`). A decode failure in Zig surfaces
   as `PER_BLOCK_PROCESSING_ERROR` (`BeaconStateView.zig:1557-1564`, `operation=decodeBlock`).
3. **Attack vector**: If any encoding exists that TS accepts and Zig rejects (or decodes differently), a peer serves a
   valid block by root with that encoding and the real proposer signature. Download checks pass (root matches,
   signature valid), native decode fails, the proposer re-check passes, and the valid root is banned. Not
   demonstrated: TS ssz is strict on the usual malleability points (bitvector padding, bitlist padding bit, booleans,
   container first offset == fixedEnd, increasing offsets). I did not audit the Zig decoder for parity.
4. **Severity**: Low / informational
5. **Mitigation**: Do not ban on a native block-decode failure of cached bytes (classify it like the allocation
   errors, or retry once with `ssz: undefined` so the bytes are re-serialized from the value). A TS vs Zig
   `SignedBeaconBlock` differential fuzz test would close this properly.

## Maintainer questions, verified against the code

**Can a valid block reach the four banned codes for local reasons?**

- `PER_BLOCK_PROCESSING_ERROR` / `INVALID_STATE_ROOT`: only thrown in `verifyBlocksStateTransitionOnly.ts:75`, `:90`
  (regen ST failures become `PRESTATE_MISSING` via `verifyBlock.ts:95-97`; `importBlock` throws none of these).
  - Abort: `ErrorAborted` is thrown outside the `try` (`:107-109`), never wrapped. OK.
  - Native allocation: excluded by this PR. Other local faults: see finding 1.
  - `hashTreeRoot()` / `getBalance()` failures are outside the `try`, so they propagate raw and become
    `BEACON_CHAIN_ERROR`. OK.
  - Gloas parent payload variants: not a risk. Payload effects are applied by the child
    (`processParentExecutionPayload.ts`), so the pre-state is the same for EMPTY and FULL. A missing FULL variant
    fails earlier with `PARENT_PAYLOAD_UNKNOWN` (`verifyBlocksSanityChecks.ts:113-125`), which is not banned.
  - EL/DA: `EXECUTION_ENGINE_ERROR`, `DATA_UNAVAILABLE` not banned; `EXECUTION_ENGINE_INVALID` was already banned.
    `executionPayloadStatus: valid` and the `Available` DA hack are permissive, so they cannot fail a valid block.
- `INVALID_SIGNATURE`: only produced when a verifier returns `false`. BLS pool/worker failures reject
  (`multithread/index.ts:506-517`, `QueueError` on close), and native lookup failures throw
  (`PubkeyIndexNotFound`, `TooManyIndices`), so they cannot produce a false `INVALID_SIGNATURE`. Every signature
  set except the proposer's is in the body, so it is committed by the root. Undecodable signatures return `false`
  (`bls_verifier.zig:138`), so they are attributable, not generic.
- `BLACKLISTED_BLOCK`: operator blacklist or descendant of one (`verifyBlocksSanityChecks.ts:54-66`), thrown before
  any signature check. Banning is intended. The proposer re-check is redundant here but harmless: an invalid copy is
  dropped, re-downloaded with signature verification, then banned.

**`signaturesPromise.catch` + `stateTransitionPromise` in `Promise.all` (`verifyBlock.ts:180-252`)**

- No unhandled rejections: `.catch` is attached in the same tick the IIFE is created, both derived and raw ST promises
  are `Promise.all` inputs, and the per-block `isValidPromises[i].catch(() => {})` covers the early throw of the new
  sync aggregate check at block i > 0.
- Error precedence: a `BlockError` from signatures rethrows immediately. A generic error waits for ST: if ST rejects,
  both the raw and derived inputs reject with the same ST error object; if ST resolves, the generic error is
  reported (BEACON_CHAIN_ERROR, not banned). If EL/DA rejects first, `finally` aborts ST and the late derived
  rejection is absorbed by `Promise.all`. Shutdown: the pool rejects with `QueueError(QUEUE_ABORTED)`
  (`multithread/index.ts:396`), which skips the wait.
- No DoS amplification: no body tampering survives the ST (any body change alters the post-state root), and a
  garbage proposer signature returns `false` → `INVALID_SIGNATURE` without waiting. The only generic-error-but-ST-
  passes case I found (empty sync aggregate) is now pre-checked.

**Empty sync aggregate pre-check vs spec (`verifyBlocksSignatures.ts:47-49`, `:107-116`)**

Matches `eth_fast_aggregate_verify`: no participants and `signature == G2_POINT_AT_INFINITY` is valid; no
participants and any other signature falls through to `FastAggregateVerify` with zero pubkeys, which is invalid.
"All bytes zero" is equivalent to `intersectValues(committee).length === 0` in `getSyncCommitteeSignatureSet()`.
There are no padding bits (512 / 32 bits), the comparison is exact bytes, it is skipped only when `validSignatures`,
and the batch-mode ST does not check this (verifySignatures=false), so the pre-check is needed. Gossip outcome is
unchanged (it already downscored via the `default` branch on the previous generic error).

**Proposer signature re-check (`unknownBlock.ts:1486`, `:1512-1516`)**

Correct. It is the only uncommitted input to the signature batch, and it is also what
`disableBlsBatchVerify → verifyProposer` reports as `PER_BLOCK_PROCESSING_ERROR`. Verification is deterministic
against the same pubkey cache, so "batch false, re-check true" implies an invalid body signature. Failure modes fail
open: an unknown proposer index throws `PubkeyIndexNotFound`, `wrapError` turns that into `false`, and the block is
not banned. The not-banned path prunes the `seenBlockInputCache` entry (`unknownBlock.ts:2456`), so the poisoned
range-sync copy is replaced by a by-root download that verifies the signature (`downloadByRoot.ts:331-340`). The cost
is one extra BLS verification per failed import, which is bounded by downloads. Descendant bans are correct because
each child root commits to its parent root. During the `await`, a concurrent gossip import is still protected by the
`hasBlockHex` guard.
