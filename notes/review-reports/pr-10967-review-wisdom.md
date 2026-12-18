# Review Findings — review-wisdom — 10967

Reviewer: review-wisdom
Reviewed commit: fa82476267a3c2b81de53f53c75f58fdef0a6335
Generated at: 2026-12-18 05:55 UTC

# PR #10967 review: wisdom

Reviewer: review-wisdom
Reviewed commit: fa82476267a3c2b81de53f53c75f58fdef0a6335

Overall the change is clean. Splitting GCRA into `msUntilAllowed()` and `consume()` is the right way to check both quotas before charging either. `reserve()` reads well at the call site, and the tests build their values from `MAX_RATE_LIMIT_DELAY_MS` and `msPerToken` instead of hardcoding numbers. Three findings, all about keeping the error path tidy now that the responder no longer throws `REQUEST_RATE_LIMITED`.

---

## 🟡 1. Lodestar-to-Lodestar refusal is detected only by matching message text

- **File:Line**: `packages/reqresp/src/request/errors.ts:88-91` (works together with `packages/reqresp/src/response/index.ts:100`)
- **Principle**: Explicit over implicit. Lodestar convention: identify errors by code, not by string matching.
- **Current**: The responder now sends `new ResponseError(RespStatus.RATE_LIMITED, "Rate limited")`. On the requesting side, `responseStatusErrorToRequestError` only recognizes it because the free text contains `"rate limit"`. The `switch (status)` below has no `RATE_LIMITED` case, so status 139 on its own maps to `UNKNOWN_ERROR_STATUS`. The status code is typed, yet the only thing linking our responder to our requester is an English string. If someone rewords it (for example to "Too many requests"), Lodestar peers silently lose `RESP_RATE_LIMITED` backoff and no type error or test catches it.
- **Suggested**: Key detection on the status code and keep the text matching for other clients:
  ```ts
  if (
    status === RespStatus.RATE_LIMITED ||
    errorMessageLowercase.includes("rate limit") ||
    (status === RespStatus.SERVER_ERROR && errorMessage === RequestErrorCode.REQUEST_RATE_LIMITED)
  ) {
  ```
  The comment entry `Lodestar: status 139, message: "Rate limited"` can then say the match is by status. Lighthouse and Grandine already send 139 with a matching message, so nothing changes for them. A round-trip test (`responseStatusErrorToRequestError(new ResponseError(RespStatus.RATE_LIMITED, "x"))` → `RESP_RATE_LIMITED`) would lock it in.
- **Why**: Both sides of the protocol live in this repo. Linking them through a typed value instead of message text means a harmless-looking wording change can't break backoff between Lodestar peers.

## 🟢 2. `RateLimiterGRCA.allows()` no longer has a production caller

- **File:Line**: `packages/reqresp/src/rate_limiter/rateLimiterGRCA.ts:46-52`
- **Principle**: Simplicity. Keep no dead API surface.
- **Current**: `ReqRespRateLimiter.reserve()` now calls `msUntilAllowed()` and `consume()` directly. `RateLimiterGRCA` is not exported from the package index, so `allows()` is only reached from `rateLimiterGRCA.test.ts`. The class now has two ways to do the same job, and the older tests cover the wrapper rather than the API production uses.
- **Suggested**: Delete `allows()` and port the existing `allows()` tests to `msUntilAllowed()` plus `consume()`. For example, the zero-token clamp test becomes `expect(rl.msUntilAllowed(null, 0)).toBe(0); rl.consume(null, 0);` in the loop, then `expect(rl.msUntilAllowed(null, 0)).toBeGreaterThan(0)`. If you want to keep it as a convenience, add a one-line JSDoc saying it is an atomic check-and-charge used by tests.
- **Why**: With one public way to check and charge, readers don't wonder which one production relies on, and tests cover the real code path.

## 🟢 3. `RequestErrorCode.REQUEST_RATE_LIMITED` is now only a legacy wire string

- **File:Line**: `packages/reqresp/src/request/errors.ts:29-30` (enum member) and `:51` (union variant)
- **Principle**: Meaningful names and docs. Code should say what it is still used for.
- **Current**: This PR removes the only place that constructed `new RequestError({code: REQUEST_RATE_LIMITED})`. The member's remaining job is to be the message older Lodestar responders sent, matched at line 90. Its JSDoc still says `/** Request rate limited */`, and the `{code: REQUEST_RATE_LIMITED}` union variant can no longer be produced. That leaves dead `case` branches for downstream switches to handle.
- **Suggested**: At minimum, update the JSDoc so the member's purpose is clear:
  ```ts
  /** Error message sent with SERVER_ERROR by Lodestar responders that banned rate limited peers. Only matched on the wire, never thrown. */
  REQUEST_RATE_LIMITED = "REQUEST_ERROR_RATE_LIMITED",
  ```
  Follow-up option: move the string to a named constant (for example `LEGACY_LODESTAR_RATE_LIMITED_MESSAGE`), then drop the enum member, the union variant and the now-unreachable `case RequestErrorCode.REQUEST_RATE_LIMITED` branches in `beacon-node/src/sync/unknownBlock.ts`. That touches files outside this PR, so a separate PR fits better.
- **Why**: A value that is never thrown shouldn't look like a live error code. Otherwise readers think the path still exists, and switches keep handling cases that can't happen.

---

### Note (outside this reviewer's scope, for the orchestrator)
The review brief says status 139 `RATE_LIMITED` was added in newer specs. On `ethereum/consensus-specs` master (commit dated 2026-12-17), `specs/phase0/p2p-interface.md` still lists only codes 0-3, and the responder text is now "MAY rate-limit chunks by withholding each chunk ... MUST NOT respond with an error or close the stream". So 139 is still the Lighthouse-specific code described in the existing errors.ts comment. Nothing in this report depends on that, but whoever checks spec conformance should know.
