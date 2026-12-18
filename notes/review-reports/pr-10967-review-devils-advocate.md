# Review Findings — review-devils-advocate — 10967

Reviewer: review-devils-advocate
Reviewed commit: fa82476267a3c2b81de53f53c75f58fdef0a6335
Generated at: 2026-12-18 06:01 UTC

## Devil's Advocate Review

Reviewer: review-devils-advocate
Reviewed commit: fa82476267a3c2b81de53f53c75f58fdef0a6335

### Overall Assessment
The approach is sound and has close precedent. Lighthouse unstable (`rpc/inbound_limiter.rs`, Nov 2026) does the same thing: delay or reject, no peer penalty. The 4s cap is justified because Prysm still enforces a 5s TTFB (`beacon-chain/sync/rpc_status.go:240` and others). The weak spot is that the cap was never checked against the quotas. Goodbye and ping cause most of the bans, but their token periods (10s and 5s) are above the 4s cap. So for that traffic the PR mostly swaps "ban" for "139 error" and rarely actually delays.

Verification notes (not findings):
- Spec master (`ce7e716e5`, 2026-12-17) still lists only codes 0-3, plus "128 or more" for client-defined errors. RATE_LIMITED 139 has **not** been added to the spec. It is the Lighthouse/Grandine convention, and the PR's errors.ts comment correctly calls it "non-standard". Using 139 is defensible because it matches Lighthouse.
- The spec text is "MAY rate-limit **chunks** by withholding **each chunk** ... MUST NOT respond with an error **or close the stream**". The code comment at `response/index.ts:94` paraphrases this as "withholding the response". Holding back the first chunk is allowed. The error fallback is a deliberate deviation, and Lighthouse makes the same one.
- Lighthouse requesters score a 139 the same as the old SERVER_ERROR (MidToleranceError) for ping and by-range/root requests. They score it harsher (LowToleranceError) for Status, MetaData and Goodbye. Impact is small: a single over-quota status or metadata request is always delayed, never refused (see table).
- Old Lodestar requesters still recognize the new response. Their matcher has used `includes("rate limit")` since #8116, so "Rate limited" maps to RESP_RATE_LIMITED.

Delay-vs-refuse thresholds under this PR. I computed these with a replica of the PR's GCRA: the bucket is drained, then one more request arrives `dt` ms later.

| Protocol | quota | ms per token | 1st over-quota request refused if `dt` < |
|---|---|---|---|
| Goodbye | 1 / 10s | 10000 | **6000 ms** |
| Ping | 2 / 10s | 5000 | **1000 ms** |
| LC finality/optimistic (12s slot) | 2 / slot | 6000 | **2000 ms** |
| Status | 5 / 15s | 3000 | never |
| Metadata | 2 / 5s | 2500 | never |

### Objections

#### 1. 🟡 Goodbye should skip the limiter instead of being delayed or refused
**File:** `packages/reqresp/src/response/index.ts:98` (the `reserve()` call, which also runs for goodbye). The fix goes in `packages/beacon-node/src/network/reqresp/rateLimit.ts:14`.

**Challenge:** Goodbye is one of the two main ban sources, and the new delay path almost never helps it. A second goodbye within 6s is refused with 139. That means `onGoodbye` never runs, so `peerManager.onGoodbye` never calls `disconnect(peer)` or records the `peerGoodbyeReceived` reason. A goodbye 6-10s after the previous one is held for up to 4s, keeping open a connection the peer asked to close. Neither result is useful. Rate limiting goodbye also protects nothing: each processed goodbye disconnects the peer, so a peer cannot spam it.

**Evidence:** Lodestar copied the 1/10s quota from Lighthouse (`DEFAULT_GOODBYE_QUOTA = Quota::one_every(10)`). Lighthouse's new inbound limiter no longer applies it:
```rust
// Goodbye requests expect no response and must be processed immediately, so that the
// disconnection is handled promptly.
if matches!(request_type.protocol(), Protocol::Goodbye) {
    return Admission::Execute(request_type);
}
```

**Counter-proposal:** A one-line change. `InboundRateLimitQuota` fields are optional, and `reserve()` returns 0 when no limiter is registered for the protocol.
```ts
[ReqRespMethod.Goodbye]: {
  // Not rate limited: it is followed by a disconnect and must be processed promptly
},
```
This fixes about half of the motivating traffic at the root, instead of turning a ban into a dropped goodbye.

**Impact if ignored:** Most over-quota goodbyes become 139 errors and are never processed. The PR description ("delay instead of ban") does not describe what actually happens to the largest ban source.

#### 2. 🟡 For ping and LC updates, the time per token exceeds `MAX_RATE_LIMIT_DELAY_MS`, so a single request over quota can still get an error
**File:** `packages/reqresp/src/rate_limiter/ReqRespRateLimiter.ts:15`. The fix goes in `packages/beacon-node/src/network/reqresp/rateLimit.ts:18` and `:91`.

**Challenge:** The PR caps delay at 4s but leaves quotas that need more than 4s to free up one token. Ping costs 5s per token: a third ping within 1s of the first two is refused, not held. LC finality and optimistic updates cost 6s per token at 12s slots. Ping is the other main ban source, and answering an over-quota ping costs nothing (we return a uint64). Yet every refused ping gets an error, and the requester can score that against **us**: Lighthouse applies MidToleranceError for RateLimited on Ping, and Prysm increments BadResponses. Before this PR that didn't matter because we banned the peer anyway. Now the connection stays open, so our own reputation with that peer pays for it.

**Evidence:** See the table above. The invariant "a single request over quota is always held, never refused" holds only if `quotaTimeMs / quota <= MAX_RATE_LIMIT_DELAY_MS` for protocols charged 1 token per request. That is true for status and metadata, and false for goodbye, ping and LC updates.

**Counter-proposal:** Bring the quotas in line with the cap and add a test that keeps them there:
```ts
[ReqRespMethod.Ping]: {
  // ms per token must stay <= MAX_RATE_LIMIT_DELAY_MS so a single request over quota is delayed, not refused
  byPeer: {quota: 2, quotaTimeMs: 8_000},
},
// LightClientFinalityUpdate / LightClientOptimisticUpdate: quota 3 per slot (4s per token at 12s slots)
```
Then add a beacon-node unit test that iterates `rateLimitQuotas(fork, config)` for every method without `getRequestCount` and asserts `byPeer.quotaTimeMs / byPeer.quota <= MAX_RATE_LIMIT_DELAY_MS`, with the method name as the assertion message. That stops a future quota or cap change from silently undoing the delay path.

**Impact if ignored:** Bans stop, but part of the motivating ping traffic still gets errors, and the new histogram `beacon_reqresp_incoming_request_rate_limit_delay_seconds` will show less delay activity than the change was meant to produce.

#### 3. 🟢 The penalty is removed entirely instead of downgraded
**File:** `packages/beacon-node/src/network/reqresp/ReqRespBeaconNode.ts:88-90`

**Challenge:** The problem was false-positive **Fatal** bans. The fix removes all feedback from rate limiting into peer scoring. Even with the delay path, a peer whose requests are refused thousands of times keeps its peer slot forever. The request that motivated the PR is "stop banning on the first overrun", which does not require "never penalize".

**Evidence:** Prysm downscores on every inbound rate-limit hit (`beacon-chain/sync/rate_limiter.go:142`, `downscorePeer`, which feeds BadResponsesScorer). Lighthouse applies no penalty, but it caps active plus delayed requests at `MAX_CONCURRENT_REQUESTS` (2) per peer and protocol, and Lodestar's inbound path has no such cap. Lodestar scoring math: HighToleranceError is -1, and scores decay with a 10-minute half-life. Holding a score at the disconnect level (-20) takes at least 1 refusal every ~43s, sustained; the ban level (-50) takes 1 every ~17s. Hoodi's honest rate is about 2k/day across 55 nodes, roughly 36 per node per day spread over all peers, which never comes close.

**Counter-proposal:** Keep a mild penalty that fires only on the refused path:
```ts
onRateLimit(peerId, method) {
  logger.debug("Do not serve request due to rate limit", {peerId: peerId.toString()});
  peerRpcScores.applyAction(peerId, PeerAction.HighToleranceError, "rate_limit_rpc");
  metrics?.reqResp.rateLimitErrors.inc({method});
},
```
With #1 and #2 applied, refusals only happen when a peer overruns its quota by several requests, which is exactly when a small penalty makes sense. If maintainers prefer to match Lighthouse exactly, dropping the penalty is acceptable, but then say so explicitly in the PR description.

**Impact if ignored:** A persistently over-quota peer is never pruned for it. Low severity, since refusals are cheap to serve.

### Verdict
SOUND. Delay-or-reject with no ban matches Lighthouse and the spec's intent, and the 4s cap is well chosen for Prysm's TTFB. Apply #1 and #2 so the protocols that motivated the PR actually go through the delay path. #3 is optional.
