# PR #10853 follow-up functional review

Reviewer: review-bugs
Reviewed commit: 3fb01c15d504b06dc5629789f6454101dae8b742
Compared commit: 2426cc7d29daccc405dd535971f322920fa3b78c

No functional bugs found.

Both prior P2s are resolved in the source lifecycle:

- **54fd55, stale pending replay:** the pending scan removes other hashes for the same `(proposalSlot,parentBlockRoot)` before any await or dedupe return (`bidder.ts:108-118`). A-to-B-to-A therefore retains only the latest A. A pending then B awaiting duties clears A before B waits, so preference replay cannot resurrect A. A superseded root-lookup continuation still fails the existing active-token check before inserting a pending entry.
- **9d831b, submitted dedupe:** supersession now runs before `ledger.hasSubmitted()` (`:100-121`), so restoring signed A cancels active B even though A itself is not rebuilt. Excluding the current build ID preserves an active matching job during duplicate notifications. Signed offers, retained payloads, and different beacon-parent-root builds are untouched.

The token-checked post-await exits and identity-checked `finally` cleanup remain intact. Cleanup also precedes the late cutoff return, so an obsolete build is cancelled even when no replacement can be started. No concrete regression found in the two-file fix.

Read the current saved discussion, fix patch, and exact-head source; prior full discussion bodies were read in the immediately preceding review. The only discussion update shown is the coverage bot. This persona performed no tests, source edits, GitHub writes, or further delegation. Parent owns existing-suite and exact-regression runtime verification.
