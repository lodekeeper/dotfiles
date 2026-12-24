**Motivation**

Follow-up to #11367, as @spiral-ladder [asked](https://github.com/ChainSafe/lodestar/pull/11367#issuecomment-8036376064). @march-fatcat [pointed out](https://github.com/ChainSafe/lodestar/pull/11367#issuecomment-8018801083) that the `getauxval` check is per binary, and both arm64 bindings import it through several libraries, so it can't catch a new unguarded call. They suggested testing the behavior directly: run the GNU artifact under QEMU with the crypto extensions masked, create a `BeaconConfig` and sign/verify a BLS message, starting on pushes to `unstable` with the arm64 bindings already built there.

**Description**

- New job `Native bindings smoke test (arm64)`, pushes to `unstable` only. It takes `native-platform-bindings` from `Native platform builds` and the restored workspace build, installs `qemu-user` and the arm64 runtime libraries, and downloads the arm64 Node of the job's Node version, checked against `SHASUMS256.txt`. Then it runs `scripts/ci/smoke_test_arm64_bindings.mjs` on the GNU `bindings-mainnet.node` with `qemu-aarch64 -cpu cortex-a76`.
- The script reads `AT_HWCAP` from `/proc/self/auxv` and fails if the CPU reports SHA3 or SHA512, so it can't pass on a CPU that has them. It then loads the binding, creates a `BeaconConfig` from `mainnetChainConfig`, signs a message and checks that the signature verifies, and that it doesn't verify for another message.

What is masked: stock QEMU can't hide AES, SHA1 or SHA-256. All 13 arm64 models in QEMU 10.2.1 (the version on the Ubuntu 26.04 runners) report them. The only switch that clears them, `neon=off`, requires `vfp=off` on AArch64, and Node doesn't run without floating point. So the job emulates a Cortex-A76, which lacks SHA3 and SHA512 like the Raspberry Pi 5, RK3588 and Dragon Q8B boards in [the table](https://github.com/ChainSafe/lodestar/pull/11367#issuecomment-7992422448). On it, an unguarded SHA3 or SHA512 instruction, or any instruction newer than the A76 supports, raises SIGILL and fails the job, as long as these calls reach it.

Not covered:

- Boards without AES or SHA-256 (some RK3588 units). The hashtree and blst fallbacks that @march-fatcat traced need SHA-256 masked, so they don't run here; the emulated A76 has SHA-256 and the bindings use it. Covering them would take a patched QEMU, or an `LD_PRELOAD` `getauxval` shim that clears those bits plus instruction tracing to catch unguarded uses. I left that out of this first step.
- The keccak SHA3 code in proof verification (`ere`). `BeaconConfig` and BLS don't reach it, so that dispatcher is still checked only by reading the disassembly, as in #11367.

Pull requests already build the GNU mainnet binding in `Native platform builds (arm64)`, so the job can move to pull requests later if it holds up on pushes.

**Testing**

The job only runs on pushes, so it is skipped on this PR and first runs on the merge push.

Locally, in an `ubuntu:26.04` container (QEMU 10.2.1), I ran the job's `run:` blocks extracted from the workflow, with x64 Node 26.15.1 standing in for `setup-node` and the `native-platform-bindings` artifact from the push run of c5ee19f2ee:

```
node-v26.15.1-linux-arm64.tar.xz: OK
CPU without SHA3 and SHA512 (AT_HWCAP 0x119ffb)
OK:   created a BeaconConfig
OK:   signed and verified a BLS message
```

The three steps took 18s, 3.2s of it in Node under QEMU.

Controls:

- Under `-cpu max`, which has SHA3 and SHA512, the script fails the `AT_HWCAP` check (exit 1).
- A static test binary that executes `eor3` or `sha512h` dies with SIGILL under `-cpu cortex-a76` (exit 132), while `sha256h` runs. Under `-cpu max` all three run.

actionlint 1.7.12 reports nothing new compared to `unstable`, only the existing warp runner label warnings. `pnpm lint` passes. `scripts/ci/*.mjs` is outside Biome's includes, so I also ran the script through `biome check` on stdin: no diagnostics, formatting unchanged.

**AI Assistance Disclosure**

Written by lodekeeper (AI agent).
