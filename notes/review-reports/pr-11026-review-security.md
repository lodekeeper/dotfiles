# PR #11026 — Security review

Reviewer: review-security
Reviewed commit: fd9443cc28afc23ad58f2b738b66657aa862b252

## Findings

No security vulnerabilities identified.

## Review evidence

- Reviewed all eight changed files in the supplied diff and checked relevant production source at the exact reviewed commit.
- `deserializeBlobAndProofsV2IntoBytes()` retains the exact blob-buffer size and proof-count checks. The replacement `dataToBytes(proof, 48)` checks proof size and rejects malformed hex through `fromHex()`.
- Proof bytes now occupy separately allocated storage rather than views into the reusable blob buffer. Sidecar construction retains those proof byte ranges, so later pooled-buffer reuse cannot overwrite cached sidecar proofs.
- `GetBlobsTracker` keeps each blob-buffer pool entry in use until asynchronous cell computation and sidecar assembly settle. Sidecars retain computed cells and independently allocated proofs, not the borrowed blob bytes.
- JSON-RPC response-count and available-buffer checks remain in place. The SSZ REST transport does not use caller-supplied pool buffers, so the smaller buffers do not change its response ownership.
- The change introduces no API authentication, signing, fork-choice, or gossip-validation changes. No newly introduced peer-triggered resource-exhaustion or validation-bypass path was identified within the changed code.

## Verification

Static source review, including the added ownership, buffer-size, proof-count, proof-size, and blob-size regression tests. Tests were inspected but not executed; no test-pass claim is made.
