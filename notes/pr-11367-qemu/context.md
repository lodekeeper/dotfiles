# Context: follow-up to ChainSafe/lodestar#11367 (QEMU smoke test)

Suggestion (march-fatcat, https://github.com/ChainSafe/lodestar/pull/11367#issuecomment, 2026-12-24T03:16Z):
"I tried running the GNU artifact from this PR under QEMU with the crypto feature flags masked and traced the
instructions while creating a BeaconConfig and signing/verifying a BLS message. Both hashtree and blst correctly
fell back to their portable implementations. Would it make more sense to test that behavior directly? We could
start with a smoke test on pushes to unstable, reusing the arm64 artifacts we already build there."
spiral-ladder (maintainer) asked: "open a followup PR for the qemu suggestion".

Existing: scripts/ci/check_native_portability.mjs statically scans arm64 bindings for AES/SHA/SHA3 instructions and
passes if the binary imports getauxval (per-binary guard, cannot catch an unguarded call in a binary that imports
getauxval anyway). On push, job `bindings-artifacts` ("Native platform builds") builds all 6 targets x 3 presets and
uploads artifact `native-platform-bindings` (bindings/artifacts/<triple>/bindings-<preset>.node).
ubuntu-latest = Ubuntu 26.04 (qemu-user 10.2.1). restore-build = setup-node(26, check-latest) + pnpm install + built lib/.

Constraint found: stock QEMU TCG cannot mask AES/SHA1/SHA2. Every qemu-aarch64 10.2.1 model reports AES/SHA1/SHA2 in
AT_HWCAP (a64fx, a35, a53, a55, a57, a72, a76, a78ae, n1 lack SHA3/SHA512; a710, n2, v1, max have all). The only
knob that clears AES/SHA2 is neon=off, which AArch64 ties to vfp=off ("AArch64 CPUs must have both VFP and Neon or
neither") so Node can't run. So the job uses -cpu cortex-a76 (Pi 5 / RK3588 class), which lacks SHA3 and SHA512 for
real (eor3 and sha512h raise SIGILL exit 132; sha256h runs; under -cpu max all run).

Local validation (ubuntu:26.04 container, the job's own run: blocks extracted from the YAML, x64 Node 26.15.1 stand-in
for setup-node, sudo passthrough, artifact from push run 51605779775 @ c5ee19f2ee):
  CPU without SHA3 and SHA512 (AT_HWCAP 0x119ffb)
  OK:   created a BeaconConfig
  OK:   signed and verified a BLS message
  steps exit=0 total=18s (node run itself ~3.2s)
Negative control -cpu max: script refuses (AT_HWCAP has SHA3/SHA512) exit 1.
actionlint 1.7.12: no new findings vs baseline (only pre-existing warp runner label warnings).
shellcheck 0.11: SC2164 on `cd "$RUNNER_TEMP"` (Actions default shell is bash -e).
pnpm lint exit 0 (scripts/ci/*.mjs is outside biome includes; stdin check under an included name: no diagnostics,
format identical).

Job runs only on push to unstable (literal to the suggestion), so it is skipped on the PR itself.
