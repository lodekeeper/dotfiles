# Review Findings — review-security — 10967

Reviewer: review-security
Reviewed commit: fa82476267a3c2b81de53f53c75f58fdef0a6335
Generated at: 2026-12-18 05:58 UTC

# PR #10967 security review

Reviewer: review-security
Reviewed commit: fa82476267a3c2b81de53f53c75f58fdef0a6335

Scope: inbound reqresp rate limiting (hold-then-serve, refuse past 4s, Fatal ban removed).

The hold path is fine. Held tokens are charged up front in `reserve()`. A peer can only queue `MAX_RATE_LIMIT_DELAY_MS` of work beyond its bucket, so its sustained served rate is still its quota. Holding a stream for up to 4s is no new capability: a peer can already hold one for 5s by trickling the request body (`REQUEST_TIMEOUT`). libp2p's default `maxInboundStreams` (32 per protocol per connection) still caps concurrency. `reserve()` is synchronous, so check-then-charge has no race.

## 🟡 1. Refused over-quota requests are now free and unpenalized, so a peer can flood them indefinitely

- **File:Line:** `packages/beacon-node/src/network/reqresp/ReqRespBeaconNode.ts:88` (`onRateLimit`), with `packages/reqresp/src/rate_limiter/ReqRespRateLimiter.ts:83`
- **Vulnerability:** CWE-799 (Improper Control of Interaction Frequency) / CWE-770 (Allocation of Resources Without Limits or Throttling)
- **Severity:** Medium

**Attack vector.** Before this PR, the first over-quota request got `PeerAction.Fatal`, which bounded abuse to one request per peer ID. Now, when `reserve()` returns `null`:
- the request is not charged to the quota (by design, "without charging")
- no score action is applied (the `applyAction` call is removed)
- the thrown `ResponseError` is not a `RequestError`, so `onIncomingRequestError` is not reached either

Once a peer has more than 4s of work queued beyond its bucket, every further request costs it nothing and costs us the following:
- libp2p stream open and multistream-select
- `requestDecode`: snappy decompress plus SSZ deserialize, bounded by the type max. For `DataColumnSidecarsByRoot` that is about 136 KB (128 identifiers × 128 columns), and zero-filled roots compress well on the wire.
- a second full SSZ deserialize in `getRequestCount`
- encoding and closing the error response
- three log lines: `Req  received` (debug), `Do not serve request due to rate limit` (debug), and `Resp error` (verbose, with the error object). The file log defaults to `logFileLevel=debug` with daily rotation and no `maxSize`, so a sustained flood also grows disk usage without limit for the day.

Throughput is limited only by RTT × concurrency (32 streams per protocol per connection × about 16 protocols) and attacker bandwidth. All of it runs on the network thread, alongside gossip handling.

A standalone run of the new GCRA logic confirms it: with a 16384/10s quota and 10,000 back-to-back full-bucket requests from one key, 1 was served, 0 held and 9,999 refused, and none of the refused ones were charged.

The no-penalty choice is deliberate per the PR body. It is right for the **hold** path, since the spec forbids penalizing a peer for something it cannot know. It is too lenient for the **refuse** path: that path is only reached after the peer has ignored 4s of back-pressure.

**Mitigation.** Keep no penalty on the hold path. Apply a small graduated penalty on refusal so sustained flooding ends in a disconnect while occasional bursts decay away:

```ts
onRateLimit(peerId, method) {
  logger.debug("Do not serve request due to rate limit", {peerId: peerId.toString()});
  peerRpcScores.applyAction(peerId, PeerAction.HighToleranceError, "rate_limit_rpc");
  metrics?.reqResp.rateLimitErrors.inc({method});
},
```

With -1 per refusal and a 10 min half-life, a peer needs roughly 1.4 refusals/min sustained to reach the disconnect threshold (-20) and about 3.5/min to be banned (-50). The Hoodi baseline (~2k events/day across 55 nodes, about 36 per node per day spread across peers) stays far below that. A refusal counter inside `ReqRespRateLimiter` that triggers `onRateLimit` only after N refusals per window would also work. Add a unit test asserting that repeated refusals do invoke the penalty hook.

## 🟢 2. NaN token count fails open and permanently disables the limiter for that key (hardening, not reachable today)

- **File:Line:** `packages/reqresp/src/rate_limiter/rateLimiterGRCA.ts:104` (`msToReplenish`), with `packages/reqresp/src/rate_limiter/ReqRespRateLimiter.ts:83` (`if (delayMs > MAX_RATE_LIMIT_DELAY_MS)`)
- **Vulnerability:** CWE-1287 (Improper Validation of Specified Type of Input) / fail-open check
- **Severity:** Low

**Attack vector.** The "defense in depth" floor `Math.max(1, tokens)` does not cover NaN, because `Math.max(1, NaN)` is `NaN`. With `requestCount = NaN`:
- `msUntilAllowed` returns `NaN`
- `NaN > MAX_RATE_LIMIT_DELAY_MS` is false, so the request is not refused
- `consume` stores `NaN` as the TAT
- every later request for that key then gets `NaN` delay (`NaN > 0` is false), so it is served immediately and never limited
- `pruneByTime` never drops a NaN entry, because `NaN < x` is false

The same run confirmed it: after one `NaN` reserve, five back-to-back full-bucket requests all returned `NaN` and were all admitted.

This is not exploitable through current `getRequestCount` implementations. `UintNum64` has no `clipInfinity`, so `count * columns.length` stays finite. It is one future `getRequestCount` hook (or an `Infinity * 0`) away from a per-peer rate-limit bypass on the most expensive protocols. The old `allows()` had the same fail-open behavior; this PR rewrote those lines.

**Mitigation.** Fail closed in `msToReplenish`:

```ts
private msToReplenish(tokens: number): MiliSeconds {
  // Defense in depth: a non-positive count must still be charged, not skipped; a non-finite count is never served.
  return Number.isFinite(tokens) ? this.msPerToken * Math.max(1, tokens) : Infinity;
}
```

Optionally also write the comparison in `reserve()` as `if (!(delayMs <= MAX_RATE_LIMIT_DELAY_MS))`. Add a `msUntilAllowed(null, NaN) === Infinity` test.

## Notes (not findings)

- The held `sleep(rateLimitDelayMs, signal)` uses the global ReqResp signal, not the stream's lifetime. If the requester resets the stream or the peer is disconnected or banned during the hold, the handler still runs once the delay ends, until the first write fails. The tokens are already charged and the same work runs immediately without the delay, so this adds no amplification. Tying the sleep to stream close would only free the slot sooner.
- A request whose token count exceeds a full bucket (`msUntilAllowed` returns `Infinity`, for example `BeaconBlocksByRange` with `count` > 128 after Deneb) is answered `RATE_LIMITED`. That invites the requester to back off and retry a request that can never succeed. This is a functional issue, not a security one; `INVALID_REQUEST` would be more accurate.
- Pre-existing and unchanged here: `responseStatusErrorToRequestError` treats any error message containing "rate limit" as `RESP_RATE_LIMITED`, which `score.ts` never penalizes. So a responder can dodge outgoing-request penalties by phrasing its errors that way. The PR only edits the comment.
