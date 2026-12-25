Assertoor master pins `go-eth2-client` v0.1.13, whose heze types predate the FOCIL removal and the post-quantum registration requests: the heze bid is not the gloas bid and the execution requests have five fields. Blocks and payload envelopes from a Lodestar heze devnet then fail to decode:

```
failed to decode heze signed beacon block
unexpected end of SSZ: not enough data for fixed fields (have 224, needed 226)
failed to decode heze signed execution payload envelope
Deposits:o: incorrect offset: first offset 28 does not match expected 20
```

so the block based checks stop after the fork and `stability-check` never finishes. Seen in Lodestar's nightly kurtosis run through gloas and heze: https://github.com/ChainSafe/lodestar/actions/runs/51691146025

- bump `github.com/ethpandaops/go-eth2-client` to v0.1.15, which has the heze types of consensus-specs v1.7.0 (gloas bid, seven execution request fields, 80 byte validator and 40 byte builder `pq_data`)
- follow its rename of the pq fork to izar: `spec/pq` to `spec/izar`, `DataVersionPQ` to `DataVersionIzar` and `PQ_FORK_EPOCH` to `IZAR_FORK_EPOCH`
- take the XMSS public key size in the pubkey test from `izar.XMSSPubKeySize`, which is now 40 bytes

v0.1.14 would also fix the decoding with empty registration lists but still has the beta.6 `pq_data` sizes, and dependabot's #265 fails on the hard-coded key size.

Checked by encoding a heze `SignedBeaconBlock` and `SignedExecutionPayloadEnvelope` with Lodestar's types, both carrying a withdrawal, a validator and a builder PQ registration request. v0.1.13 fails with the two errors above, v0.1.15 decodes both and the message roots match Lodestar's. `go vet`, `go test ./...`, `staticcheck` and `golangci-lint` v2.11.3 pass.
