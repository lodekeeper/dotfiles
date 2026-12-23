# Functional review of [Lodestar PR #11365](https://github.com/ChainSafe/lodestar/pull/11365)

Reviewer: review-bugs
Reviewed commit: f78e2431a6f3d20853935b80e9f7bb239ea11cd9
Generated at: 2026-12-23 13:06 UTC

## Fork-choice compliance download fails checksum verification

1. **File:Line** `build.zig.zon:126`
2. **Bug** The shared version now selects `v1.7.2/comptests.tar.gz`, but `spec_test_comptests_sha256` on line 146 still pins the [v1.7.1 digest](https://github.com/ethereum/consensus-specs/releases/expanded_assets/v1.7.1) (`991aebc5…`).
3. **Impact** On a cache miss, `zig build run:download_comptests` fails with `ArchiveDigestMismatch` before extraction. Both the TypeScript and Zig jobs in the nightly fork-choice compliance workflow stop before running their tests.
4. **Fix** Set `spec_test_comptests_sha256` to the [published v1.7.2 digest](https://github.com/ethereum/consensus-specs/releases/expanded_assets/v1.7.2) for `comptests.tar.gz`, `b7eb9f764aa9342d0e2a5cb19c5d0a1c400fe703debf55d1b46a4dd4b52eac22`.
