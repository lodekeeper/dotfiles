# QUIC 2.1.7 dependency bump — security review

Reviewer: review-security
Reviewed commit: e23e9c93b35f30dd38671c745ccc1ded3788b7b2
Reviewed unstaged diff SHA256: e47e74e698b9446f6c91eee9f4b96050daf139726cae30decbe0297946d0ed25

## Result

No security vulnerabilities identified.

## Scope and evidence

- Reviewed the complete unstaged diff in `packages/beacon-node/package.json` and `pnpm-lock.yaml`; verified its SHA256 matches the supplied review artifact.
- The dependency floor, importer resolution, package records, snapshots, and all seven platform-specific optional dependencies consistently advance from 2.1.6 to 2.1.7.
- Platform selectors, Node requirements, optional status, and non-native dependency graph are unchanged. No unrelated packages, package sources, or install hooks are introduced by this diff.
- The parent supplied independently verified npm integrity/platform metadata and release ancestry. Those checks were not independently repeated in this narrow review.
- Based on the supplied upstream-change characterization, disabling the client-side shared token cache removes cross-peer token reuse; it does not disable server token issuance or Retry/address-validation behavior. No concrete new amplification, validation-bypass, or peer-isolation vulnerability is evidenced by the reviewed dependency/lockfile changes.

## Limitations

This is a review of the dependency declaration and lockfile delta, not a source audit or binary reproducibility audit of the published native addon. Published-addon execution tests are being handled separately by the parent.
