# Task: fix ChainSafe/lodestar#11485 (Keymanager API pubkeys must be case-insensitive)

Work ONLY in /home/openclaw/lodestar-km-case (branch fix/keymanager-pubkey-case, off origin/unstable). Do not commit, push,
or touch any other directory. Node: `source ~/.nvm/nvm.sh && nvm use 24`. node_modules are installed.

## Problem (verified)
`packages/cli/src/cmds/validator/keymanager/impl.ts`: `ValidatorStore` keys signers and per-validator config by lower-case
hex, but `KeymanagerApi` passes the caller's raw pubkey string. The Keymanager API allows upper/mixed-case hex
(`^0x[a-fA-F0-9]{96}$`). Results:
- `deleteKeys` with upper-case hex returns `not_found`, leaves the key loaded and on disk, and still returns its slashing
  protection data (the `notFoundPubkeys` filter compares against lower-case interchange keys).
- per-key routes using `assertValidKnownPubkey` (fee recipient, graffiti, gas limit, builder boost factor, builder config,
  proposer config, voluntary exit) return 404 for a loaded key given in upper case.
- `deleteBuilderBoostFactor` skips `assertValidKnownPubkey` and throws a plain Error (500) for an unknown key.

## Scope
- Validate with `isValidatePubkeyHex` first (keep `0X...` prefixes rejected), then use the lower-cased key everywhere in
  `deleteKeys` (signer lookup, removal, duties, deleteKeystore, slashing protection export/filter, statuses keep input order).
- Make `assertValidKnownPubkey` return the normalized lower-case key and use the returned key in every per-key route
  (pass it to validatorStore getters/setters, persisted config, signVoluntaryExit). Add the check to
  `deleteBuilderBoostFactor` so an unknown key is a 404 like the other routes.
- Do NOT change `importRemoteKeys`, `deleteRemoteKeys` or the import path: open PR #11209 changes those hunks; avoid
  conflicts with it. Keep the diff minimal and in Lodestar style (read AGENTS.md and the surrounding code first; near-zero
  comments, no em dashes).
- Tests in `packages/cli/test/unit/cmds/validator/keymanager/impl.test.ts` (extend the existing patterns there):
  deleteKeys with an upper-case key returns `deleted` and the key is gone, and a not_found key gets no slashing protection
  entry; a per-key getter (e.g. getFeeRecipient/listFeeRecipient) works with upper-case; deleteBuilderBoostFactor for an
  unknown key throws ApiError 404. Show that the new tests fail without the src change (stash, run, unstash).
- Run: `cd packages/cli && npx vitest run --project unit test/unit/cmds/validator/keymanager/impl.test.ts`, then
  `pnpm biome check <changed files>` and `cd packages/cli && npx tsc -p tsconfig.json --noEmit`.

Report at the end: the diff summary, test results (with and without fix), and anything you chose not to change and why.
