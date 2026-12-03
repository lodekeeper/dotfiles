# Security Engineer follow-up review — Lodestar #10898

Reviewed base: `f38d2fa556c7fd2e56bb48271d3a99c6b91ab41c`

Reviewed overlay: `follow-up.patch`, SHA256 `0406aa5774712e6c1fff6480dfacd671dc46085e962ad567f64b6309016497e5`.

Scope: only the four specified changed source/test files in the patch. Source-only review; no tests executed, no live PoC performed. No source, dependency, test, or GitHub mutations performed.

**No security vulnerabilities identified.**

- Existing-root promotion deletes only the eviction-priority marker and returns the identical payload-input object. It neither allocates another entry nor refreshes insertion order; a later unvalidated observation cannot downgrade an ordinary entry. Existing hard-cap pruning remains effective for both priority classes.
- The explicit `unvalidated: false` repeat-proposal caller changes retention priority, not validation or import eligibility. The unchanged branch requires the signature-verified retained-root gate, known parent, and (for Gloas) known parent payload, and still rethrows IGNORE so the message is not forwarded. It dispatches the existing full block import immediately; the existing one-alternate-per-proposer/slot constraint is not expanded by this patch. No new validation bypass or unbounded admission is introduced by this small change.
- Added cache tests meaningfully cover promotion and non-downgrade in both observation orders, including explicit false. They assert object identity and behavior under actual cap pressure (ordinary entry retained, oldest low-priority entry evicted), rather than merely inspecting a private marker.
- Added handler assertion verifies that the accepted repeat-proposal path passes explicit ordinary priority while still importing and throwing IGNORE. Nearby existing negative-path tests cover unknown parent and unknown parent payload. These are unit-level source checks, not an end-to-end cryptographic proof.
