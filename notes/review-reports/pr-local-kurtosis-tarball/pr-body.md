**Motivation**

Between 2026-11-14 and 11-23 the Kurtosis apt repo index at `sdk.kurtosis.com` (GitHub Pages) returned 503s, and `apt-get install kurtosis-cli` failed 12 nightly jobs: 8 engine interop, 3 consensus client interop and 1 builder smoke. The apt source is also `[trusted=yes]`, so nothing was verified.

**Description**

- install Kurtosis from the release tarball on GitHub (`kurtosis-tech/kurtosis-cli-release-artifacts`), with retries, and check it against a pinned sha256
- move the install into a shared `setup-kurtosis` action that holds the single version pin (1.23.0, unchanged) used by `nightly-builder-smoke.yml`, `cl-interop.yml` and `engine-interop.yml`
- `kurtosis.yml` is unchanged, the ethpandaops action it uses installs Kurtosis itself

Tested the install step locally: it installs `kurtosis` 1.23.0, fails before extracting on a checksum mismatch, and fails on an unknown version. None of these workflows run on pull requests, so they first run here on the next nightly or a manual dispatch.
