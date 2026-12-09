# PR #11026 — Style review (review-linter)

Reviewer: review-linter
Reviewed commit: fd9443cc28afc23ad58f2b738b66657aa862b252

PR: ChainSafe/lodestar#11026 — fix: stop getBlobsV2 buffer-backed proofs (author twoeths)
Scope: the 8 files listed in the task. Style/convention only; no functional, security or architecture findings.

## Summary

The source change is stylistically clean: renames are applied consistently (`blobBuffers`, `BLOB_BYTES`), no leftover references to the removed `BLOB_AND_PROOF_V2_RPC_BYTES` / `blobsAndProofsBuffers` / `blobAndProofBuffers` in the touched files, `throw Error(...)` matches the surrounding code in `types.ts` and `jsonRpcTransport.ts`, no `any`, named exports only, `.js` import extensions present, constants are `UPPER_SNAKE_CASE`. The new `http.test.ts` comment and the `Uint8Array.from(Buffer.from(..., "hex"))` pattern match the sibling test in the same file (line 248), so neither is flagged.

4 findings, all low severity (2 convention deviations, 2 nits).

## Findings

### 1. Loop assertions without messages — `types.test.ts:269-273` (low, convention deviation)

- **File:Line** — `packages/beacon-node/test/unit/execution/engine/types.test.ts:269-273` (expects at 270, 271, 272)
- **Convention** — Assertions inside loops carry a message with the loop context (`expect(x).equals(y, \`context: ${i}\`)`). The same PR follows this at `getBlobsTracker.test.ts:81` (`buffer[${i}] length`) and in this file at 281, 291, 303.
- **Deviation** — The `for (let i = 0; i < CELLS_PER_EXT_BLOB; i++)` loop in "should keep proofs of a previous response when the buffer is reused" has three bare `expect`s. A failure reports no proof index among 128.
- **Suggestion**
  ```ts
  for (let i = 0; i < CELLS_PER_EXT_BLOB; i++) {
    expect(first.proofs[i].length, `proof ${i} length`).toBe(PROOF_BYTES);
    expect(first.proofs[i].buffer, `proof ${i} must not alias pooled buffer`).not.toBe(buffer.buffer);
    expect(first.proofs[i], `proof ${i} unchanged after buffer reuse`).toEqual(firstProofsCopy[i]);
  }
  ```

### 2. Loop assertion without message — `types.test.ts:310-314` (low, convention deviation)

- **File:Line** — `packages/beacon-node/test/unit/execution/engine/types.test.ts:310-314` (expect at 311-313)
- **Convention** — Same as above. The three sibling "should throw if ..." loops in this describe (278-283, 288-293, 298-305) all pass a message to `expect`.
- **Deviation** — The "should throw if the blob is not BLOB_BYTES long" loop is the only one without a message, so it is inconsistent with its neighbours and a failure doesn't say which blob length failed.
- **Suggestion**
  ```ts
  expect(
    () => deserializeBlobAndProofsV2IntoBytes({blob, proofs: data.proofs}, new Uint8Array(BLOB_BYTES)),
    `blob hex length ${blob.length}`
  ).toThrow();
  ```

### 3. JSDoc longer than needed, and "owned copies" is loose — `types.ts:706-710` (low, comment nit)

- **File:Line** — `packages/beacon-node/src/execution/engine/types.ts:706-710`
- **Convention** — A kept comment is 1-2 lines and says only what the code can't (repo `AGENTS.md#comments`). The aliasing rule (blob borrows `buffer`, proofs outlive the request) is worth keeping because it is the regression guard for this bug.
- **Deviation**
  - The block is 3 lines of body. The first sentence ("decodes the blob into a preallocated buffer of BLOB_BYTES") restates the signature and the `buffer.length !== BLOB_BYTES` check right below it. "The same to" is pre-existing grammar that was re-touched.
  - "Proofs are owned copies" is slightly off. `dataToBytes` → Node `fromHex` returns a `Uint8Array` view over `Buffer.from(hex, "hex")`, which for 48-byte proofs comes from Node's shared Buffer pool slab. That is safe (never overlaps the pooled blob buffer, pool slices aren't recycled), but it is not strictly "own memory". The behavior the comment needs to convey is "not backed by `buffer`".
- **Suggestion** — 2 lines:
  ```ts
  /**
   * Like deserializeBlobAndProofsV2, but the blob is decoded into the reused `buffer` and is only valid until reuse.
   * Proofs are decoded separately (not backed by `buffer`) because they outlive the request in `DataColumnSidecar.kzgProofs`.
   */
  ```

### 4. `PROOF_BYTES` duplicated / magic `48` in tests next to a newly exported `BLOB_BYTES` — `types.test.ts:238`, `http.test.ts:263` (low, pattern-consistency nit)

- **File:Line**
  - `packages/beacon-node/test/unit/execution/engine/types.test.ts:238` — `const PROOF_BYTES = 48;` redeclared locally
  - `packages/beacon-node/test/unit/executionEngine/http.test.ts:263` — `BLOB_BYTES + 48 * CELLS_PER_EXT_BLOB` (magic number)
- **Convention** — Shared sizes come from one definition. The PR itself exports `BLOB_BYTES` from `types.ts` (line 258) and imports it in 4 test files rather than recomputing it. `PROOF_BYTES` is the matching constant at `types.ts:259` but stays module-private.
- **Deviation** — Tests copy the value (`PROOF_BYTES = 48` locally, `48` inline) instead of importing it, so the test constant can silently diverge from the source one. `http.test.ts:263` also reintroduces what the removed `BLOB_AND_PROOF_V2_RPC_BYTES` computed, under the local name `blobAndProofsBytes`.
- **Suggestion** — `export const PROOF_BYTES = 48;` in `types.ts` (next to `BLOB_BYTES`) and import it in both tests. Drop the local declaration at `types.test.ts:238`, and in `http.test.ts` use `BLOB_BYTES + PROOF_BYTES * CELLS_PER_EXT_BLOB`. If the maintainers prefer a smaller export surface, ignore this. It does not affect behavior.

## Not flagged (checked)

- Rename consistency: `GetBlobsTracker.blobBuffers`, `blobBuffers` param in `util/execution.ts`, `buffers` param in `jsonRpcTransport.getBlobsV2` / `http.ts` / `transport.ts` / `interface.ts` are coherent. The pre-existing comment above `blobBuffers` ("Preallocate buffers for getBlobsV2 RPC calls") and the one in `jsonRpcTransport.ts` ("Callers preallocate one buffer per max blobs ...") are unchanged and still accurate.
- Error handling: bare `Error(...)` with an interpolated message matches the surrounding functions (`deserializeBlobAndProofsV2IntoBytes` proofs-length check, `getBlobsV2` buffer checks). Not flagged as inconsistent.
- Test naming: new tests follow each file's local style ("should ..." in `types.test.ts`; descriptive verbs in `getBlobsTracker.test.ts`; `getBlobsV2 ...` in `http.test.ts`).
- Comments: the `http.test.ts:257` line is a single-line regression guard that states why (proofs cached in sidecars must not alias the pooled buffer). Keep.
- Imports: ordering/`.js` extensions look correct (Biome would catch otherwise).
