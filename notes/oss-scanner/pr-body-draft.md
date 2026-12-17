> **Review copy for Lodestar maintainers. Do not open upstream as-is, and only open upstream if Anthropic invites a replacement (see the gist).** OSS Scanner requires the enrolment PR to be opened by a core maintainer with push access to ChainSafe/lodestar (triage row changed in anthropics/oss-scanner#643). Open it from a maintainer account and tick the checklist yourself. Strategy and prep checklist: https://gist.github.com/lodekeeper/4f150b8243f8a95066b3abc1ae51337e

---

## Enrol `projects/lodestar`

I have verified each of the following before submitting this project (tick each box by changing `[ ]` to `[x]`):

- [ ] I am a core maintainer of this project.
- [ ] I accept the [OSS Scanner terms](https://red.anthropic.com/oss-scanner/terms/).
- [ ] I confirm that I believe my project meets the inclusion criteria and is an established project that users depend on.
- [ ] `project.yaml` follows the README (one project per PR; `tools/validate.py` passes locally).
- [ ] `tools/check <name>` builds the project, and its tests run in the shell that follows.
- [ ] `primary_contact` must be the email address of the primary security contact.
- [ ] There is a `Dockerfile` that builds the project (required) in one of two places: in the project's repository at the path `dockerfile:` names, or next to `project.yaml` in this repo.
- [ ] `threat_model.md` is written for this project (recommended but optional), placed in the same way: in the repository at the path `threat_model:` names, or next to `project.yaml` in this repo.

<!-- Only after a repo admin adds oss-scanner as a trusted reporter (otherwise set github_security_advisory.min_severity: none and delete this): -->
I have added oss-scanner as a trusted reporter on ChainSafe/lodestar

Context:

Lodestar is an independently developed Ethereum consensus client used in production by node operators and validators. Its native Zig core, loaded into Node.js through NAPI, decodes untrusted peer data: SSZ blocks, attestations, signatures and proofs arriving over gossip and req/resp. This replaces #481 (closed 2026-12-06). Since then Lodestar has joined OSS-Fuzz (google/oss-fuzz#16772), the `SECURITY.md` contact matches `primary_contact` (ChainSafe/lodestar#11014), and the build, threat model and report/patch guidelines live in the repository under `.oss-scanner/` (ChainSafe/lodestar#11046). Reports go to the team alias and GitHub private vulnerability reporting; Lodestar is in scope of the Ethereum Foundation bug bounty.

Validation:

- `tools/validate.py` passes.
- `tools/check --no-shell lodestar` builds Lodestar `unstable` at `711431958b` (2026-12-16).
- In the finished image with `--network none --cpus 2 --memory 8g`, the targeted tests from `.oss-scanner/README.md` pass: 49 Vitest cases (SSZ/Snappy decoding, slashing protection, a minimal-preset fork-transition spec test, the execution-proof verifier) plus `zig build test:ssz` and `zig build test:fork_choice`.
