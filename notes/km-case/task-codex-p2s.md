# Task: address 3 codex P2 findings on ChainSafe/lodestar PR #11491

Worktree: ~/lodestar-km-case (branch fix/keymanager-pubkey-case, head 5b3b395c98). Do NOT commit or push. Read ~/.openclaw/workspace/CODING_CONTEXT.md and the repo AGENTS.md (comments: default zero, 1-2 lines max).

Context: this PR keys every validator by lower-case pubkey in ValidatorStore, and the keymanager normalizes pubkeys (`normalizePubkey` in packages/cli/src/cmds/validator/keymanager/impl.ts). Files persisted earlier can still be named in mixed case.

## 1. Proposer config files (packages/cli/src/cmds/validator/keymanager/persistedKeys.ts)
`writeProposerConfig(pubkeyHex, config)` / `deleteProposerConfig(pubkeyHex)` only touch `proposerDir/<pubkeyHex>`. A legacy file saved under another case (e.g. a remote signer added in mixed case before this PR) survives a delete, and since `ValidatorStore.init` now lower-cases proposer config keys, it comes back on restart. Fix: both methods also remove every other-case variant of the filename in `proposerDir` (case-insensitive match, excluding the exact name being written). Write the new file under the given (lower-case) pubkey.

## 2. Keystore import duplicate check (impl.ts importKeystores)
`getPubkeyHexFromKeystore(keystore)` returns the keystore's own spelling; `hasVotingPubkey(pubkeyHex)` with a mixed-case value misses a loaded key, so a duplicate is reported as imported and the keystore file is written. Fix: use the lower-cased pubkey for the duplicate check (keep writing the keystore under its own spelling, as today).

## 3. Remote key deletion cost (persistedKeys.ts deleteRemoteKey)
It currently reads the whole remoteKeysDir and lower-cases every filename for each key, quadratic for a batch delete. Fix: keep a lazily built index `Map<lowerCasePubkey, Set<filename>>` of remoteKeysDir in PersistedKeysBackend (built on first use with one readdirSync), updated by writeRemoteKey and deleteRemoteKey. deleteRemoteKey removes every filename in the index entry for the key (all case variants). Keep behaviour when the dir does not exist.

## Tests (must fail without the respective change; verify by temporarily reverting src)
- persistedKeys.test.ts: deleteProposerConfig removes a mixed-case legacy file; writeProposerConfig with a lower-case key removes a mixed-case legacy file and leaves only the lower-case one.
- persistedKeys.test.ts: deleteRemoteKey removes both spellings when two legacy files exist; a batch of deletes reads the directory once (spy on fs.readdirSync, or count calls).
- impl.test.ts: importKeystores with a keystore whose pubkey field is upper/mixed case and a voting key already loaded under lower case returns `duplicate` and does not write.

## Verify (report exit codes)
source ~/.nvm/nvm.sh && nvm use 24; export PATH=$HOME/.local/share/zig-0.17.1:$PATH
(cd packages/cli && npx vitest run --project unit test/unit/cmds/validator/keymanager/)
(cd packages/validator && npx vitest run --project unit test/unit/validatorStore.test.ts test/unit/services/externalSignerSync.test.ts)
pnpm lint ; (cd packages/cli && pnpm check-types)
Write a short summary (diff summary, test results with/without, doubts) to ~/.openclaw/workspace/notes/km-case/result-codex-p2s.md.
