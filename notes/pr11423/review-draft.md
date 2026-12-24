Checked against [consensus-specs v1.7.3](https://github.com/ethereum/consensus-specs/releases/tag/v1.7.3), matches.

- [consensus-specs#6069](https://github.com/ethereum/consensus-specs/pull/6069): request types 0x07/0x08, both preset values, the containers, `process_voluntary_exit_request`, `process_set_sweep_threshold_request` and the pre-fork root path are all gone in TS and Zig, with nothing left on the branch. Aliasing Izar `ExecutionRequests` to Heze is right since Izar's request containers only rename `BLSPubkey` to `Bytes48`, so the SSZ is the same. `process_parent_execution_payload` now hashes the requests directly and PQ registrations are still only processed in Heze. The sweep threshold from deposits and the upgrade stays, as the spec keeps it.
- [consensus-specs#6072](https://github.com/ethereum/consensus-specs/pull/6072): `ATTESTER_SLASHINGS_DISABLED_EPOCH` is checked in block gossip, slashing gossip and block import, and stops at Izar.
- [consensus-specs#6073](https://github.com/ethereum/consensus-specs/pull/6073): dropping the mainnet skip is fine, the writer template and args still line up.
- [consensus-specs#6076](https://github.com/ethereum/consensus-specs/pull/6076): `hasOneSignaturePerAttester` from [#11399](https://github.com/ChainSafe/lodestar/pull/11399) covers both REJECT rules.
- [consensus-specs#6077](https://github.com/ethereum/consensus-specs/pull/6077): the packer checks source, target epoch and inclusion delay, and gossip/API validation already covers `data.index` and target vs slot epoch.

`zig build test:execution_block_hash` (the one test failing on the earlier heads) passes locally at 3a1f07b.
