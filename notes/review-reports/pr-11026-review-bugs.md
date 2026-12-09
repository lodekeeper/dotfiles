# PR #11026 — Functional Bug Review

Reviewer: review-bugs
Reviewed commit: fd9443cc28afc23ad58f2b738b66657aa862b252

## Findings

No functional bugs found.

## Review evidence

- Reviewed the supplied changes across all eight scoped files against exact-commit source. Traced pooled-buffer acquisition/release, JSON-RPC buffer validation, blob decoding, and proof ownership through data-column construction.
- Blob buffers remain reserved until asynchronous cell computation and sidecar construction finish. Proof decoding now allocates memory separate from those reusable buffers; retained sidecar proofs are not overwritten by later requests.
- Isolated execution of the exact production decoder, transport, and Node hex-helper functions passed: ordinary/pooled decoding parity, 20 buffer reuses, nonzero-offset buffer bounds, 10 malformed-size/count cases, and transport reuse/null-response/response-count/buffer validation.
- Inspected the added regression tests and the REST transport buffer-independent path. The full repository test suite was not run; verification used isolated exact-source checks.
