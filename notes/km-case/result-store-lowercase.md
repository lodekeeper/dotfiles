# ValidatorStore pubkey casing

The patch is uncommitted on `fix/keymanager-pubkey-case` at `5864b1e8f5`. It changes four source files and four test files.

`ValidatorStore` now indexes remote signers and initial proposer settings by lowercase pubkey. External sync and the keymanager use that key for comparisons, imports, removals and duty cleanup. The signer and its saved definition retain the submitted spelling. Remote deletion removes all matching filenames regardless of case. The keymanager no longer scans voting keys with `resolvePubkey`.

## Verification

Used Node 24.22.1 and Zig 0.17.1. Skipped install because `node_modules` existed. Stashed only the four source edits, rebuilt, ran the updated tests, then restored and verified the patch and original stash list before rebuilding.

| Check | Source stashed | Patch restored |
| --- | --- | --- |
| `pnpm build` | Exit 0 | Exit 0 |
| Validator store and sync unit tests | Exit 1, 42 passed and 4 failed | Exit 0, 46 passed |
| CLI keymanager and validator unit tests | Exit 1, 51 passed and 5 failed | Exit 0, 56 passed |
| Local import, reload and deletion check | Exit 1, all three spellings imported | Exit 0, one import and two duplicates |

All new regression tests failed on the original source. Four validator failures covered lookup, startup config and both sync paths. Two CLI failures reproduced duplicate imports and missed deletion. Three more came from older tests whose mocks no longer supply methods used by `resolvePubkey`.

With the patch, `pnpm lint` exited 0 with seven warnings in untouched files. Validator and CLI `pnpm check-types` each exited 0. `git diff --check` exited 0.

The local check used the real store and filesystem backend with mocked duty and index removal. One difference from the task rationale is that `getSignature` passes the lookup key to the signing URL. I left that call unchanged and did not contact a live signer.
