# PR #11026 review — wise senior engineer

Reviewer: review-wisdom
Reviewed commit: fd9443cc28afc23ad58f2b738b66657aa862b252

PR: ChainSafe/lodestar#11026 — fix: stop getBlobsV2 buffer-backed proofs (twoeths)

## Overall

Code quality is good. The fix also makes the code simpler: the manual `subarray` offset loop in `deserializeBlobAndProofsV2IntoBytes` is now two `map`/helper lines, and the proof path uses the same `dataToBytes(proof, PROOF_BYTES)` as `deserializeBlobAndProofsV2`. The new docstring (`types.ts:706-710`) states the ownership contract: the blob borrows the buffer and the proofs are owned. Renaming `blobsAndProofsBuffers` to `blobBuffers` makes the name match what the pool now holds. The regression test (`types.test.ts:258-274`, `http.test.ts:257-258`) checks the aliasing property itself, not only the values.

The findings below are all nits. None of them blocks the merge.

---

## Findings

### 1. Proof size is hard-coded as a magic `48` in two test files (nit)

- **File:Line**: `packages/beacon-node/test/unit/execution/engine/types.test.ts:238`, `packages/beacon-node/test/unit/executionEngine/http.test.ts:263`
- **Principle**: DRY / no magic numbers. Tests should get sizes from the same place as production code.
- **Current**: `types.test.ts` declares its own `const PROOF_BYTES = 48;`, and `http.test.ts` computes `BLOB_BYTES + 48 * CELLS_PER_EXT_BLOB`. In production, `PROOF_BYTES` is private to the module (`types.ts:259`). This PR already exports its sibling `BLOB_BYTES` (`types.ts:258`).
- **Suggested**: export `PROOF_BYTES` next to `BLOB_BYTES` and import it in both tests:
  ```ts
  // types.ts
  export const BLOB_BYTES = BYTES_PER_FIELD_ELEMENT * FIELD_ELEMENTS_PER_BLOB;
  export const PROOF_BYTES = 48;
  ```
  ```ts
  // http.test.ts
  const blobAndProofsBytes = BLOB_BYTES + PROOF_BYTES * CELLS_PER_EXT_BLOB;
  ```
- **Why**: the tests then read in the same terms as the code they check. Each size has one source of truth, so a reader no longer has to work out what `48` is.

### 2. Length-validation tests: unpinned `toThrow()` and loop assertions without messages (nit)

- **File:Line**: `packages/beacon-node/test/unit/execution/engine/types.test.ts:304`, `:310-313`, `:269-273`
- **Principle**: a test should fail for the reason it names. Loop assertions need context (Lodestar convention: assertion messages inside loops).
- **Current**:
  - The PR removed the explicit `if (proof.length !== PROOF_BYTES) throw` from the decoder. Proof length is now enforced indirectly by `dataToBytes(proof, PROOF_BYTES)`. The test that documents this guard (`:296-306`) uses a bare `.toThrow()`, so any error would satisfy it. The same applies to the blob-length test (`:308-315`). The two sibling tests in the same `describe` pin their messages (`"Invalid buffer length"`, `"Invalid proofs length"`).
  - The blob-length loop (`:310-313`) passes no assertion message. The proof loop next to it does (`` `proof hex ${badProof.length}` ``).
  - The 128-iteration proof loop in the reuse test (`:269-273`) has three `expect`s and no messages, so a failure won't say which proof index broke.
- **Suggested**:
  ```ts
  // proof length: dataToBytes throws "Wrong data length ..."
  ).toThrow("Wrong data length");

  // blob length: fromHexInto throws "hex string length ... must be exactly double the buffer length ..."
  for (const blob of [...]) {
    expect(
      () => deserializeBlobAndProofsV2IntoBytes({blob, proofs: data.proofs}, new Uint8Array(BLOB_BYTES)),
      `blob hex ${blob.length}`
    ).toThrow("must be exactly double the buffer length");
  }

  for (let i = 0; i < CELLS_PER_EXT_BLOB; i++) {
    expect(first.proofs[i].length, `proof[${i}] length`).toBe(PROOF_BYTES);
    expect(first.proofs[i].buffer, `proof[${i}] buffer`).not.toBe(buffer.buffer);
    expect(first.proofs[i], `proof[${i}] value`).toEqual(firstProofsCopy[i]);
  }
  ```
- **Why**: the explicit proof-length guard became an implicit one, so this test is now the only place that records the guard. Pinning the message keeps an unrelated `TypeError` from passing it as a false green. Per-index messages make a failure among 128 iterations easy to locate.

### 3. `blobBuffers` names two different shapes on the same call path (nit)

- **File:Line**: `packages/beacon-node/src/chain/GetBlobsTracker.ts:42` (with `packages/beacon-node/src/util/execution.ts:64`)
- **Principle**: meaningful names. One name should mean one shape.
- **Current**: in `GetBlobsTracker`, `blobBuffers` is a pool of slots, `{buffers: Uint8Array[]; inUse: boolean}[]`. In `getDataColumnSidecarsFromExecution`, the parameter `blobBuffers` is a flat `Uint8Array[]`. The call site reads `this.blobBuffers[freeIndex].buffers` being passed as `blobBuffers`, which makes you stop and work out which level you are at.
- **Suggested**: since the PR is renaming the field anyway, name it after its role as a pool:
  ```ts
  blobBufferPool: {buffers: Uint8Array[]; inUse: boolean}[] = [];
  ...
  let freeIndex = this.blobBufferPool.findIndex(({inUse}) => !inUse);
  ...
  this.blobBufferPool[freeIndex].buffers
  ```
  Keep `blobBuffers?: Uint8Array[]` for the flat parameter in `util/execution.ts`.
- **Why**: one shape per name means a reader of `GetBlobsTracker` can tell the pool from a single request's buffer set without checking the type. The rename touches the same lines this PR already changes.

### 4. Pool comment doesn't state the ownership invariant this fix depends on (nit, optional)

- **File:Line**: `packages/beacon-node/src/chain/GetBlobsTracker.ts:40-41`
- **Principle**: keep comments for non-obvious invariants, and put them at the owner of the resource.
- **Current**: the comment still says only "Preallocate buffers for getBlobsV2 RPC calls" with a link to #8282. The invariant behind this fix ("nothing that outlives the request may alias pooled memory") is only stated on the decoder in `types.ts`. Someone editing the tracker or `getDataColumnSidecarsFromExecution` won't see it.
- **Suggested**:
  ```ts
  // Reused getBlobsV2 blob buffers (see #8282). A slot is reused as soon as its request settles,
  // so nothing derived from getBlobsV2 that outlives the request may alias these buffers.
  ```
- **Why**: the bug fixed here was this invariant being broken unnoticed. Stating it where the buffers are allocated and released makes it hard to reintroduce the aliasing in a later change, such as a new consumer that keeps the blob.

---

## Not flagged (deliberately)

- Bare `throw Error(...)` in `types.ts:713` / `jsonRpcTransport.ts:211`: the PR keeps the existing pattern of these modules. Moving to `LodestarError` belongs in a separate, file-wide change.
- The buffer-length check is done in both `jsonRpcTransport.ts:210-214` and the decoder. This already existed before the PR and is cheap defence in depth.
