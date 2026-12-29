# Review Findings — review-linter — 11521

Reviewer: review-linter
Reviewed commit: 8337d66f9d605cab1fa421938b9eaf56497b4a02
Generated at: 2026-12-29 10:26 UTC

# PR #11521 style review (review-linter)

Reviewer: review-linter
Reviewed commit: 8337d66f9d605cab1fa421938b9eaf56497b4a02

Scope: `src/fork_choice/store.zig`, `src/fork_choice/store_test.zig`. I read all of `onPayloadInvalid`, `validWalk`, `payloadChain`, `nearestPayload` and `payloadChainStatus`. No `any`, naming, import, logging or error-type deviations. The new code adds no comment slop, since it adds no comments apart from one test comment (see finding 4). Findings are minor.

## 1. store.zig:1686-1693 (doc comment on `onPayloadInvalid`) — should-fix
- **Convention:** The doc block on a public API describes the verdict outcomes. The sibling `markChainValid` documents its no-write case ("Writes nothing when it meets an `.invalid` payload first.").
- **Deviation:** The block is now stale. It does not say that a start node whose chain is already `.invalid` is still walked, nor when `already_applied` is returned. The last bullet ("With a null or unknown `latest_valid_hash`, `.from_block` invalidates only the start node's own payload") is no longer true when the start is already invalid. In that case the result is `already_applied`.
- **Suggestion:** Add one bullet, e.g. "- A start whose chain is already `.invalid` is widened down to `latest_valid_hash`, and returns `.already_applied` when that marks nothing new."

## 2. store.zig:1754 — should-fix
- **Convention:** Elsewhere a `validWalk` error maps to a specific verdict that matches its meaning (`onPayloadValid`: `catch return .contradiction`), and the result is used (`const walk = ...`).
- **Deviation:** `_ = self.validWalk(lowest) catch return .already_applied;` discards the result and maps `PayloadInvalidToValid` to `.already_applied`. The mapping is not obvious from the name and has no comment. A reader will expect `.contradiction`. The line is a pure "is anything below the range already invalid" probe, but it reads like a leftover.
- **Suggestion:** Add a 1-line comment stating the invariant, e.g. `// An invalid payload below the range means the verdict is already applied.` Alternatively, express it with a named check that does not borrow `validWalk`'s valid-walk error.

## 3. store.zig:1737-1738 — suggestion
- **Convention:** Compute `payloadStatus(payload)` once and reuse it, as in the surrounding loop, where each derived value is a single `const`.
- **Deviation:** `self.payloadStatus(payload)` is called twice back to back (new line 1737 and existing line 1738).
- **Suggestion:** `const status = self.payloadStatus(payload); if (status == .invalid) continue; const conflict = status != .syncing;`

## 4. store_test.zig:182 — suggestion
- **Convention:** A kept comment says something the code can't, in one clear sentence.
- **Deviation:** `// 0x50 is judged first, or is invalid only because it builds on 0x30.` is garbled. The two cases of `first` are not clearly described, and the comment names tags that are already visible in the array literal.
- **Suggestion:** Reword to "`first` is the payload the earlier INVALID verdict names; 0x30 invalidates 0x50 as its child.", or delete it. If it stays, name the loop variable for its role (`first` is fine, but `judged` and `first` together read ambiguously).

## 5. store_test.zig:183-203 — suggestion
- **Convention:** AGENTS.md asks for context on repeated assertions in loops. Zig's `expectEqual` has no message argument, so the closest in-repo pattern is one assertion per case or a labelled `std.debug.print`/`errdefer` on failure.
- **Deviation:** Inside the nested `first` x `judged` loops, a failure does not say which combination failed.
- **Suggestion:** Add `errdefer std.debug.print("first=0x{x} judged={s}\n", .{ first, @tagName(judged) });` at the top of the inner body, if the test file already uses that pattern. If it does not, ignore this finding.

No other deviations from Lodestar conventions found.
