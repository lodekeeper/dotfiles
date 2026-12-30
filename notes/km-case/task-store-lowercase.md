# Task: move keymanager pubkey lowercasing into ValidatorStore (ChainSafe/lodestar PR #11491, option 1)

Worktree: ~/lodestar-km-case (branch fix/keymanager-pubkey-case, head 5864b1e8f5). Do NOT commit, push, or touch other worktrees. Read ~/.openclaw/workspace/CODING_CONTEXT.md and the repo AGAINTS.md/AGENTS.md first (comment rules: default zero comments, 1-2 lines max when needed).

## Why
Reviewer (twoeths) on #11491: the root cause is ValidatorStore keeping a remote signer's pubkey in the spelling it was given. Duty filters (attestationDuties.ts, blockDuties.ts, ptcDuties.ts) look up `toPubkeyHex(duty.pubkey)` (lowercase) with `hasVotingPubkey`, so a remote signer stored in mixed case gets no duties, and two spellings of one key become two entries. Fix it in the store so every validator has exactly one lowercase key, and drop `resolvePubkey` from the keymanager.

Reference: matthewkeil's draft PR #11209 makes the same store-side change; its diff is at /tmp/pr11209.diff (read-only). Copy only the lowercasing parts listed below, NOT its duplicate-key / pendingSigners / isDuplicateImport / logger changes.

## Changes
1. packages/validator/src/services/validatorStore.ts
   - `getSignerPubkeyHex`: for `SignerType.Remote`, return `signer.pubkey.toLowerCase()` (keep the isValidatePubkeyHex check). Do not modify `signer.pubkey` itself (it is used for external signer requests).
   - `ValidatorStore.init`: lowercase the keys of `valProposerConfig.proposerConfig` before the initial `addSigner` calls, so `proposerConfig?.[pubkey]` lookups with the lowercase key work for a config written in mixed case (see #11209 hunk "Signers are looked up by lowercase pubkey").
   - `getRemoteSignerPubkeys`: return the store key (lowercase) instead of `signer.pubkey`.
2. packages/validator/src/services/externalSignerSync.ts: compare in lowercase. Lowercase the external pubkeys for the set/membership checks against `getRemoteSignerPubkeys` and for `removeSigner`; keep registering signers with the pubkey as the signer returned it (the store lowercases the key). Keep it minimal.
3. packages/cli/src/cmds/validator/keymanager/impl.ts
   - Remove `resolvePubkey`. `assertValidKnownPubkey` returns `normalizePubkey(pubkey)` (lowercase) after checking `hasVotingPubkey`.
   - `deleteKeys`: use the lowercase key directly where `resolvePubkey` was used.
   - `importRemoteKeys`: duplicate check with the lowercase key (`hasVotingPubkey(pubkey.toLowerCase())`, and any in-request import map keyed lowercase). Persist with the pubkey as sent.
   - `deleteRemoteKeys`: look up/remove with the lowercase key (validate first as today), remove duties with the lowercase key.
4. packages/cli/src/cmds/validator/keymanager/persistedKeys.ts: `deleteRemoteKey` must find a definition file saved under another case (case-insensitive match over the remote keys dir, like the existing `getPersistedKeystorePubkey` for keystores / #11209's deleteRemoteKey hunk).

## Tests
- Update existing tests that relied on resolvePubkey/mixed-case store keys (packages/cli/test/unit/cmds/validator/keymanager/impl.test.ts, persistedKeys.test.ts).
- Add: validator unit test that a remote signer added with a mixed-case pubkey is found by `hasVotingPubkey` with the lowercase key and a second spelling does not add a second entry (packages/validator/test/unit/validatorStore.test.ts or the closest existing file).
- Add: externalSignerSync unit test where the external signer returns a mixed-case pubkey that is already registered: no duplicate add, no removal.
- Add: keymanager deleteRemoteKeys removes a mixed-case remote signer and its persisted file saved in mixed case.
- New tests must fail without the change (verify by stashing src changes only, then restore).

## Verify (report exit codes)
source ~/.nvm/nvm.sh && nvm use 24; export PATH=$HOME/.local/share/zig-0.17.1:$PATH
pnpm install --frozen-lockfile --store-dir ~/.cache/pnpm-store-dupcols (only if node_modules missing)
pnpm build
(cd packages/validator && npx vitest run --project unit test/unit/validatorStore.test.ts test/unit/services/externalSignerSync.test.ts)
(cd packages/cli && npx vitest run --project unit test/unit/cmds/validator/keymanager/ test/unit/validator/)
pnpm lint ; (cd packages/validator && pnpm check-types) ; (cd packages/cli && pnpm check-types)

Write a short summary of the diff, test results (with and without the src change) and anything you were unsure about to ~/.openclaw/workspace/notes/km-case/result-store-lowercase.md.
