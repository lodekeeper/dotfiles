# Review Findings — review-linter — 10967

Reviewer: review-linter
Reviewed commit: fa82476267a3c2b81de53f53c75f58fdef0a6335
Generated at: 2026-12-18 05:53 UTC

Reviewer: review-linter
Reviewed commit: fa82476267a3c2b81de53f53c75f58fdef0a6335

# PR 10967 style review

Style is mostly consistent. Imports, double quotes, `.js` extensions, naming, structured logging, and the metric name (`_seconds`, no unit suffix on the variable) all match the codebase. Findings are minor.

## 🟡 1. Comment too long
**packages/reqresp/src/response/index.ts:94-97**
- Convention: AGENTS.md says to keep comments to 1-2 lines and say only what the code can't.
- Deviation: this is a 4-line comment. Line 3 narrates the fallback branch, which the code already shows, and the spec link sits on its own line.
- Fix: cut it to two lines.
```ts
// Spec: responder MAY rate-limit by withholding the response and MUST NOT respond with an error.
// https://github.com/ethereum/consensus-specs/blob/v1.7.0-beta.5/specs/phase0/p2p-interface.md#responding-side
```

## 🟡 2. Stale log message in beacon-node
**packages/beacon-node/src/network/reqresp/ReqRespBeaconNode.ts:89**
- Convention: log messages describe what actually happens.
- Deviation: `onRateLimit` now fires only for requests that are refused outright because the delay would exceed the max. The message "Do not serve request due to rate limit" still fits, but the peer is no longer penalized and the same `rateLimitErrors` metric name now means "refused after the max delay", not "banned".
- Fix: optional. Reword to "Refusing request, rate limit delay exceeds max", or check that the `rateLimitErrors` help text still matches.

## 🟢 3. `allows()` may now be dead code in src
**packages/reqresp/src/rate_limiter/rateLimiterGRCA.ts:46**
- Deviation: the only src caller of `RateLimiterGRCA.allows` was `ReqRespRateLimiter.allows`, which this PR replaced with `reserve`. A grep over `packages/*/src` shows no remaining caller. `selfRateLimiter.allows` is a different class.
- Fix: if only existing tests use it, either keep it deliberately or drop it and port those tests to `msUntilAllowed` and `consume`. This is not a style violation, so ignore it if you want to keep the public surface.

## 🟢 4. Test comment narrates the code
**packages/reqresp/test/unit/response/index.test.ts (`sendRequest`)**
- Deviation: `// The caller awaits or asserts on the result later, after advancing the timers` explains why `result.catch(() => {})` exists. This is a legitimate ordering reason, so it can stay if trimmed to one line.
- Deviation: the comment in the "refuses a request" test, `// One request served now and two held for quotaTimeMs and 2 * quotaTimeMs = MAX_RATE_LIMIT_DELAY_MS`, is a worked example. It is borderline useful, but a 1-line form is enough.
- Fix: "Avoid unhandled rejection; awaited after advancing timers." and "3 held requests fill the max delay window."

## 🟢 5. Log message format
**packages/reqresp/src/response/index.ts:104**
- `"Req  delayed by rate limit"` uses a double space to match `"Req  received"` on line 89, so it is consistent. No change needed.

## Checked, no issues
- **`errors.ts` comment:** it correctly documents status 139 plus the legacy SERVER_ERROR message. `REQUEST_RATE_LIMITED` is still used for the legacy-message match and by `unknownBlock.ts`.
- **Error type:** `ResponseError(RespStatus.RATE_LIMITED, "Rate limited")` fits the surrounding `ResponseError` usage. It replaces a `RequestError` that was semantically wrong on the responding side.
- **Metric buckets and naming:** `beacon_reqresp_incoming_request_rate_limit_delay_seconds` follows the Prometheus conventions in the neighbouring metrics.
- **Tests:** assertions are not in loops, so no per-iteration messages are needed. The one loop-like use (`held.map`) is awaited as a group.
