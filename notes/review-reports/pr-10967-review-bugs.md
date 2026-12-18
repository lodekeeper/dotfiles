# Functional review of [Lodestar #10967](https://github.com/ChainSafe/lodestar/pull/10967)

Reviewer: review-bugs
Reviewed commit: fa82476267a3c2b81de53f53c75f58fdef0a6335
Generated at: 2026-12-18 05:59 UTC

## 1. 🟡 `packages/reqresp/src/response/index.ts:105` A delayed Goodbye disconnects a replacement connection

**Bug** The delay listens for ReqResp shutdown only. If the original stream resets during the wait, the handler still runs. It queues the Goodbye event before the first write detects the closed stream.

**Impact** With the default quota, a Goodbye at 0 s makes a second Goodbye from the same peer at 7 s wait three seconds. I reset the second stream at 8 s and reconnected the peer at 9 s. At 10.001 s the peer manager called `hangUp(peer)` on the new connection.

**Fix** Cancel the wait on full stream closure or reset. Recheck that the stream is writable before calling the handler, and return without dispatching a stale request. Keep the requester's normal write-side half-close valid.

## 2. 🟡 `packages/reqresp/src/response/index.ts:100` The fallback sends an error for a valid rate-limited request

**Bug** Three sequential Pings from one peer at 0, 200 and 400 ms returned status bytes `0, 0, 139`. The third Ping needs 4.6 seconds for its token to refill. The fallback immediately sends an error and closes the stream. Both the [cited spec](https://github.com/ethereum/consensus-specs/blob/v1.7.0-beta.5/specs/phase0/p2p-interface.md#responding-side) and [checked master revision](https://github.com/ethereum/consensus-specs/blob/ce7e716e50f4337cd40038257d9517ed2bd9b950/specs/phase0/p2p-interface.md#responding-side) prohibit both actions solely for rate limiting.

**Impact** The requester receives a failed Ping even though capacity returns within five seconds. Lodestar maps the response to `RESP_RATE_LIMITED` and backs off for two seconds.

**Fix** For valid requests with a finite wait, withhold the response until capacity is available or the requester cancels. Handle requests that exceed an entire bucket separately. Update the refusal test to assert that no error bytes are sent during a finite wait.

## 3. 🟢 `packages/reqresp/src/rate_limiter/ReqRespRateLimiter.ts:88-89` Combined quotas allow two service starts too close together

**Bug** Both buckets are charged at arrival even when one bucket delays service. With one token per peer and two total tokens per four seconds, simultaneous one-token requests from B, C, A and A started their handlers at 0, 0, 2 and 4 seconds. A's bucket began refilling two seconds before its first handler ran.

**Impact** A receives service twice in two seconds despite a four-second minimum interval. This affects protocols using both quotas. The built-in beacon protocols use only per-peer quotas.

**Fix** Reserve the same service time in both buckets, accounting for earlier reservations. In this example A's second request first qualifies at 6 seconds.

## 4. 🟢 `packages/reqresp/src/response/index.ts:103` Cancelled waits inflate the delay histogram

**Bug** The histogram records the planned delay before `sleep()` completes. I stopped ReqResp 10 ms into a three-second Ping delay. The stream aborted with zero response bytes, yet the histogram exported a count of 1 and a sum of 3 seconds.

**Impact** The histogram counts a request that never reached its handler and reports the full planned wait.

**Fix** Start a timer before sleeping and record elapsed seconds only after the wait completes and the stream is still writable.

## Verification

All 78 targeted tests in 10 ReqResp unit test files passed in an isolated copy of the reviewed commit. Separate reproductions used fake timers, the registered request handlers, mock libp2p streams and connections, and the Prometheus registry. The original checkout remained unchanged.
