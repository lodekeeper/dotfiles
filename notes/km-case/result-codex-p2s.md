# Keymanager pubkey case fixes

Local diff on `fix/keymanager-pubkey-case` at `5b3b395c98` for [#11491](<https://github.com/ChainSafe/lodestar/pull/11491>). Four CLI files changed. No commit or push.

- Proposer config writes keep the requested lowercase file and remove other spellings. Deletes remove every spelling.
- Keystore imports lowercase the duplicate lookup and preserve the original keystore for new imports.
- Remote deletion indexes filenames on the first delete and removes all matching spellings. Writes update the index. Failed writes invalidate it so a later delete can find partial files.

## Verification

Node 24.22.1, Zig 0.17.1. Temporarily reversed only the source edits, kept the tests in place and verified file hashes after restoration.

| Unit tests | Original source | Fixed source |
| --- | --- | --- |
| CLI keymanager | Exit 1, 17 passed and 4 failed | Exit 0, 21 passed |
| ValidatorStore and external signer sync | Exit 0, 46 passed | Exit 0, 46 passed |

All four new tests failed on the original source. Both proposer operations left a stale file, the duplicate returned `imported`, and three remote deletes read the directory three times. The fixed batch reads it once, including a key written after the first delete.

`pnpm lint` exited 0 with seven warnings in untouched files. CLI `pnpm check-types` and `git diff --check` exited 0. Local filesystem checks also passed for a missing directory, partial writes and retrying an interrupted delete.

The index tracks writes through the same backend instance. External additions after the scan can go unseen until the index is rebuilt. The case-preserving rename path was simulated on Linux.
