Checked on `6a59eb3`. No, Lodestar hasn't used these tags outside the SSZ containers before, so dropping them matches unstable.

**Tags:** on unstable, the only `[New in …]`/`[Modified in …]` tags left under `packages/` are in `types/src/*/sszTypes.ts`, plus one quoted spec pseudo-code line (`epochTransitionCache.ts:314`). `git log -S` over `beacon-node/src`, `state-transition/src` and `fork-choice/src` on unstable shows `[New in` was never in any of them. `[Modified in` shows up twice: that maxEB spec line (#6539), and a Heze FOCIL comment in `upgradeStateToHeze.ts` (#9505) that was removed along with FOCIL in #10996. After this PR, orb-devnet-1 has the same set plus the Izar ssz types and the Zig mirror of the epochTransitionCache line.

**The check under this tag:** not a duplicate either. It's the only block-wide signature-count check in `validateGossipBlock`, and it maps 1:1 to `[REJECT] The block's signature counts are within the limits` in `validate_beacon_block_gossip#izar` (`specrefs/functions.yml:19827`). The other places that enforce the same limit are intended:
- req/resp: `downloadByRange.ts:738` and `downloadByRoot.ts:366` (#11410) reuse `hasValidSignatureCounts` from `block.ts`
- STF: `process_operations.zig:57` → `assertValidSignatureCounts`, which is `assert has_valid_signature_counts(body)` from `process_operations#izar`

A gossip block that reaches `process_operations` gets checked at both stages, the same layering the spec uses. The gossip check is cheap and rejects before regen and the main proposer signature check (L346), so I'd keep it. The per-attester check below follows the same pattern (STF: `process_attestation_altair.zig:289`, `validate_indexed_attestation.zig:55`).
