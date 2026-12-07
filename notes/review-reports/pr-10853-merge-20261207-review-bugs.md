# PR #10853 merge-resolution functional review

Reviewer: review-bugs
Reviewed commit: 59a88c9f57881b6c52375e6591ab22b8724ea0dc
Previously approved parent: 3fb01c15d504b06dc5629789f6454101dae8b742
Merged upstream parent: 7815add7a2bebb3959168cecf3872dbce4f477a3

No functional bugs found.

Scope was the exact seven-file builder feature allowlist. Read the full remerge conflict resolution, the feature delta, the allowlisted changes against the previously approved parent, and every saved discussion body (6 issue comments, 11 inline comments, 13 reviews).

- The execution-payload bid conflict resolution preserves all substantive payload checks: slot, parent/block hash, prevRandao, timestamp, withdrawals, empty transactions, bid value, and safely representable gas limit. Removed Heze inclusion-list-bit requirements match the upstream FOCIL removal and are not regressions.
- Newly accepted Heze attributes retain their actual fork through the build request, engine handle and built payload. The bidder no longer rewrites the built fork to Gloas; `createExecutionPayloadBid` hashes execution requests with `sszTypesFor(payload.fork)`. The current SSZ type layering gives Heze the inherited Gloas bid and execution-request schemas, while signing/publication select the slot's configured fork. No serialization or missing-field failure was found.
- Both prior cancellation fixes survive: obsolete pending variants are removed for the same slot/beacon parent root, and active supersession runs before submitted-bid dedupe while excluding the matching build ID. Token checks after awaits and identity-guarded cleanup remain intact. Different beacon-parent-root work and retained signed offers/payloads are not removed.
- Late-build scheduling, proposal-slot/head checks, and the actual post-retrieval attestation cutoff check remain intact. Per-job orchestrator abortion and same-ID replacement handling are unchanged from the approved parent.
- The adjusted tests remove only obsolete Heze inclusion-bit coverage and add the Heze bid path; sanity and cancellation regressions remain present.

This persona performed source review only. No tests, source edits, GitHub writes, or further agents. Parent owns focused test and prior-regression runtime verification; no CI-passing claim is made here.
