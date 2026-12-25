# Design: event loop lag must not cause false-positive builder bid timeouts

Answers Nico on #11441: "can we improve our code so the event loop lag buffer is no longer needed?"

Checkout `/home/openclaw/lodestar-bid-lag-buffer` @ `18d7a798ce` (`BUILDER_BID_LAG_BUFFER_MS = 150`; unstable has 250).
Node 24.22.1, undici 7.30.1, libuv 1.52.1. Scripts and raw output: `/tmp/lagfree-exp/design/`.

## TL;DR

- **Yes, for lag.** Two timers decide whether a bid that is already on the socket gets used:
  - the HTTP abort timer (`httpClient.ts:355`)
  - the API-bid wait race in `produceBlockV4` (`validator/index.ts:1061`)

  Both are plain `setTimeout`s. After a main-thread stall, Node runs them before it polls sockets.
- **Fix: defer both by one loop turn.** `setTimeout(() => setImmediate(fn))` is the pattern `bidStreams.ts:232` already uses, and undici
  uses it for its own connect timeout. Also send `Accept-Encoding: identity` on bid requests. With that, a bid that reached the kernel
  before the deadline is no longer discarded because of lag.
- **Measured**, poll- or check-phase stall spanning the deadline, real Lodestar builder client, 30 runs per case:

  | Timer | Today | With the fix |
  |---|---|---|
  | HTTP abort | false timeout 30/30 | bid kept 30/30 |
  | Race cutoff | false cutoff 30/30 | bid kept 30/30 |

- **A buffer still remains, but it is no longer for lag.** It is a small receive allowance for response transit and builder clock skew.
  I propose **50 ms**, the same value as #11311's receive margin, and making them one constant. Unresponsive builders stay bounded at
  deadline + 50 ms + one loop turn, which is about 200 ms less than unstable today.
- **Scope:** about 40 changed lines in `utils`, `api`, `beacon-node` and `cli`, plus tests. The HTTP client change should be generic for
  all routes. It is strictly better semantics and costs one loop turn on real timeouts only.

## 1. Mechanism (verified)

- libuv runs `poll → check (immediates) → timers` per iteration.
- If a timer expires while the main thread is blocked in an I/O callback, a check-phase callback, microtasks or GC, the timer runs first
  after the stall. A response that arrived on the socket during the stall is only read in the *next* poll phase, so the abort wins.
- A callback queued with `setImmediate` from the timer runs in the check phase, which comes after that poll. Any response already in the
  kernel has been read and, for bid-sized uncompressed bodies, fully processed (undici completes on microtasks) by then.

Nuance that matters for tests: **a stall inside a timer callback does not reproduce it.** Node's `processTimers` keeps the `now` it
captured at phase start, so the overdue abort waits for the next iteration and the poll runs first. My `[timers]` rows below show plain
abort passing 30/30. The sibling reports found the same. The brief's baseline repro fails for a different reason: there the server's
write timer and the abort timer both run in one timers phase.

## 2. Deadline map (Gloas `produceBlockV4`)

| # | Deadline | Where | What a main-thread stall does | False positive from lag? | Action |
|---|---|---|---|---|---|
| 1 | HTTP bid request abort, `bidDeadline + BUILDER_BID_LAG_BUFFER_MS` from request start | `apiClient.ts:176-188`, timer `httpClient.ts:353-355`, covers headers **and** body (`:374-386`), cleared `:412` | The abort timer runs before the poll that would read a response that arrived during the stall. The request is aborted (`TimeoutError` before headers, raw `AbortError` during body, `:396-408`) | **Yes** (prototype: 30/30 poll, 30/30 check) | Defer the abort past the next poll (generic in `HttpClient`) |
| 1a | Compressed bid body | undici pipes `Content-Encoding: gzip` through zlib on the threadpool. Default request header is `accept-encoding: gzip, deflate` (verified) | Decoding finishes after the check phase, so even a deferred abort kills it | **Yes, even with deferral** (mine 0/30, experiments 0/80) | `Accept-Encoding: identity` on bid requests (verified 30/30). Bids are about 0.3 to 4 KiB, so compression buys nothing |
| 1b | 415 → JSON retry | `httpClient.ts:331-337` (bid route uses SSZ request wire format, `routes.ts:353-355`) | Second `_request` gets a fresh full timeout while `dateMilliseconds` is reused. Not lag, but the unresponsive bound doubles once per builder | No | Pre-existing, out of scope. The race (#3) backstops it |
| 2 | p2p bid deadline `sleep(min(bidDeadline, msToCutoff()))` | `validator/index.ts:1043-1045`, pool read `:1065-1067` | Lag only makes it fire later, never earlier. Gossip bids still in validation (network worker, BLS worker) at the deadline are missed, but one turn cannot fix that | No timeout false positive. Lag-proof p2p would need queue draining | Leave as is |
| 3 | API-bid wait race `Promise.race([builderApiBidsPromise, sleep(msToCutoff())])` | `validator/index.ts:1060-1063`, fallback `:1078-1079` | `sleep` wins against a response read in the next poll. If a p2p bid exists, the API bids are dropped (`[]`). Otherwise the race waits | **Yes** (prototype: 30/30 poll, 30/30 check). Only binds when the HTTP timer outlives the cutoff: late production start, the #11311 cap, or 415 | Use the deferred sleep |
| 4 | Block production race `resolveOrRacePromises(..., {resolveTimeoutMs: msToCutoff()})` | `validator/index.ts:1230-1234` → `promise.ts:129` | At the cutoff the engine block wins if the bid block is not ready. The bid block is main-thread CPU work (`produceBlock` with the bid), so a stall really delays it | Not in the "data arrived in time" sense | Leave as is: it is the hard bound protecting proposal timeliness, and it is shared with pre-Gloas. Deferring it is optional and of marginal value |
| 5 | Bid stream auction end | `bidStreams.ts:232` `setTimeout(() => setImmediate(cancel))` | Frames read in the poll are processed before cancel. This works because ws clients default to `allowSynchronousEvents: true` (`ws@8.23.4 websocket.js:655`, `receiver.js:681`) | No | Already lag-safe, no buffer. Optionally switch to the shared helper |
| 6 | `getOrCreateClient` auth check | `apiClient.ts:269-308` (BLS verify `:286`) | No timer. A stall or BLS queueing delays the request start. `dateMilliseconds` is taken after it (`:183`), so the builder's window is unaffected. #11311 recomputes the remaining time after it | No | None |
| 7 | Request write | undici writes a request on a reused keep-alive socket in its own idle-check `setImmediate` (devils report, exp. R) | Sync work queued before that immediate (for example regen in `baseAttrsPromise`) delays the request on the wire after `Date-Milliseconds` was stamped. The builder's window shrinks | Not a false positive at our end. A compliant builder still meets the absolute deadline | Out of scope. Optional: yield one turn after dispatching bid requests |
| 8 | Pre-Gloas `getHeader` | `http.ts:111-117,204-207` (1000 + `EVENT_LOOP_LAG_BUFFER` 250) | Same as #1 | Yes | Gets the generic fix for free. Keep its constant in this change (different spec, live mainnet path) |
| 9 | CLI bound | `cli/src/cmds/beacon/handler.ts:244-256` | Static: `bidDeadline + BUILDER_BID_LAG_BUFFER_MS >= raceCutoffMs` is rejected | n/a | Use the receive allowance instead (§4) |
| 10 | #11311 (open) | adds `bidCutoff = cutoff − 100` (advertised cap), `bidWaitCutoff = cutoff − 50` (plain `sleep`, race #3), HTTP timer still `timeout + LAG_BUFFER` | On a capped request the HTTP timer outlives `bidWaitCutoff`, so race #3 decides, and its 50 ms "receive and event loop lag allowance" is a plain timer, still exposed to lag | Yes, via #3 | Defer the race. The HTTP allowance and `BUILDER_BID_RECEIVE_MARGIN_MS` become one constant |

## 3. Proposed change

### 3a. Shared helper, `packages/utils/src/sleep.ts`

```ts
const runAfterIo: (fn: () => void) => () => void =
  typeof setImmediate === "function"
    ? (fn) => {
        const immediate = setImmediate(fn);
        return () => clearImmediate(immediate);
      }
    : // Browsers have no setImmediate, keeps the plain timeout behavior there
      (fn) => {
        const timeout = setTimeout(fn, 0);
        return () => clearTimeout(timeout);
      };

/**
 * Same as `setTimeout` but the callback runs only once the event loop polled for I/O after the timer expired.
 * Node runs expired timers before it polls sockets, a plain timer that expires while the main thread is blocked
 * fires before I/O that arrived in time is read. Use it for deadlines that race I/O. Returns a cancel function.
 */
export function setTimeoutAfterIo(callback: () => void, ms: number): () => void {
  let cancelDeferred: (() => void) | null = null;
  const timeout = setTimeout(() => {
    cancelDeferred = runAfterIo(callback);
  }, ms);
  return () => {
    clearTimeout(timeout);
    cancelDeferred?.();
  };
}

/** Same as `sleep`, resolves via `setTimeoutAfterIo` */
export async function sleepAfterIo(ms: number, signal?: AbortSignal): Promise<void> {
  return new Promise((resolve, reject) => {
    if (signal?.aborted) return reject(new ErrorAborted());
    const onAbort = (): void => {
      cancel();
      reject(new ErrorAborted());
    };
    const cancel = setTimeoutAfterIo(() => {
      signal?.removeEventListener("abort", onAbort);
      resolve();
    }, Math.max(0, ms));
    signal?.addEventListener("abort", onAbort, {once: true});
  });
}
```

(`@lodestar/api` and `@lodestar/utils` are isomorphic, and utils has a browser test project, hence the fallback. If native Windows
matters, undici defers twice on win32 in `setupConnectTimeout`. The same switch could go into `runAfterIo`.)

### 3b. `packages/api/src/utils/client/httpClient.ts`, generic for all routes

```diff
     const controller = new AbortController();
-    const timeout = setTimeout(() => controller.abort(), init.timeoutMs);
+    const clearRequestTimeout = setTimeoutAfterIo(() => controller.abort(), init.timeoutMs);
 ...
     } finally {
       timer?.();
-      clearTimeout(timeout);
+      clearRequestTimeout();
```

### 3c. `packages/beacon-node/src/api/impl/validator/index.ts:1061`

```diff
-          Promise.race([builderApiBidsPromise, sleep(msToCutoff()).then(() => null)]),
+          Promise.race([builderApiBidsPromise, sleepAfterIo(msToCutoff()).then(() => null)]),
```

(#11311's `msToBidWaitCutoff()` equivalent. Leave `bidDeadlinePromise` and `resolveOrRacePromises` as they are, see map rows 2 and 4.)

### 3d. `packages/beacon-node/src/execution/builder/apiClient.ts`

```diff
 /**
- * Allows for network and event loop lag past the advertised deadline while bounding how long
- * an unresponsive builder delays bid selection
+ * Allows for response transit and builder clock skew past the advertised deadline while bounding
+ * how long an unresponsive builder delays bid selection
  */
-export const BUILDER_BID_LAG_BUFFER_MS = 150;
+export const BUILDER_BID_RECEIVE_ALLOWANCE_MS = 50;
 ...
-            // Event loop lag must not discard bids that arrived in time
-            {timeoutMs: this.bidDeadline + BUILDER_BID_LAG_BUFFER_MS}
+            // A compressed body is decoded off the main thread and can complete only after the timeout
+            {timeoutMs: this.bidDeadline + BUILDER_BID_RECEIVE_ALLOWANCE_MS, headers: {"Accept-Encoding": "identity"}}
```

Also update the re-export at `beacon-node/src/node/options.ts:6,29`. Local `headers` are merged last in `createApiRequest`
(`request.ts:112`), and I verified that undici sends `identity` unchanged.

### 3e. CLI bound, `handler.ts:244-256`

- Without #11311: `bidDeadline + BUILDER_BID_RECEIVE_ALLOWANCE_MS >= raceCutoffMs` is an error. On 12 s slots the max deadline goes
  from 1749 (unstable) / 1849 (branch) to 1949 ms. Comment: "Bids received up to the deadline plus the receive allowance must still have
  a chance to win the block production race".
- With #11311: bound on its `bidCutoffMs`, that is reject `bidDeadline >= cutoff − PROCESSING_MARGIN − RECEIVE_ALLOWANCE` (max 1899 ms).
  Export the constants from one place. #11311 caps each request dynamically, so the CLI check becomes a sanity check that the configured
  deadline is reachable at all.

### 3f. #11311 under this design

| #11311 piece | Today | With this design |
|---|---|---|
| Advertised `X-Timeout-Ms` | capped at `bidCutoff` | unchanged |
| HTTP abort | `timeout + 250` | `timeout + 50`, deferred, so it ends at `bidWaitCutoff` |
| Race at `bidWaitCutoff` | plain timer | deferred; backstop for 415 retries and late-started requests |
| `BUILDER_BID_RECEIVE_MARGIN_MS` (50) | separate constant | same constant as `BUILDER_BID_RECEIVE_ALLOWANCE_MS` |
| `BUILDER_BID_PROCESSING_MARGIN_MS` (50) | CPU budget for bid validation and the bid block | unchanged, not lag-related |
| Fake-timer tests that advance to an exact boundary (`advance(149)` then `advance(1)`) | pass | need one more ms, see §6 |

## 4. What buffer remains, and why

- **Lag: none needed.** With the deferral, a response that reached the kernel before the deadline is processed no matter how long the
  stall was.
- **Receive allowance, 50 ms: network and clock, not lag.**
  - builder-specs#205 (merged 2026-12-21) gives builders "until `Date-Milliseconds` plus `BUILDER_PROPOSAL_DELAY_TOLERANCE` to provide" a
    bid.
  - The API yaml says "the builder MUST respond by `Date-Milliseconds` plus `X-Timeout-Ms`, and the proposer discards later responses".
    It adds that `Date-Milliseconds` lets the builder estimate transit.
  - Read strictly, the proposer may abort exactly at the deadline (allowance 0).
  - Builders that treat it as a *send* deadline arrive one-way latency plus clock skew later. A small allowance avoids penalizing them for
    a spec ambiguity. It is worth asking builder-specs to say "received by".
  - 50 ms covers same-continent one-way latency plus NTP-level skew. It is a policy number, so collect data (§7).
- **Processing margin (#11311, 50 ms):** CPU time to validate the bid and build the bid block. Not a false-positive buffer.
- **Unresponsive builder bound:** request start + `bidDeadline` + 50 ms + one poll phase. That is about 550 to 600 ms after production
  start, vs about 750 ms on unstable. The extra loop turn only costs time after a stall that already happened.

## 5. Exact guarantee and its limits

A bid response is kept if, at the moment the abort timer callback ran:

- all of its bytes were in the kernel receive buffer, and
- it can be completed in one poll pass plus the following microtasks and nextTicks.

Verified for:

- uncompressed bid-sized bodies over HTTP and TLS, cold and warm, up to 64 KiB (experiments report: 160/160)
- poll- and check-phase stalls, back-to-back stalls, and stalls of any length

Limits:

- **Compressed bodies.** Covered by `Accept-Encoding: identity`, unless a builder ignores it.
- **Bodies above about 64 KiB on TLS.** Backpressure needs several polls. Not a realistic bid.
- **Leniency.** A response that arrives *during* the stall but after the deadline is also accepted. This is nondeterministic and
  harmless, because the stall already cost that time. Never assert it in tests.
- **Request-side lag** (map row 7) and **p2p bids** (row 2) are not covered. Neither is a false timeout at our end.
- Do not add a "reject if `receivedMs` > deadline" check later. `receivedMs` (`apiClient.ts:196`) is processing time and would
  reintroduce the false positive.

The experiments report suggests a worker that owns the request. That is not needed for bid-sized bodies. It also still needs a
synchronous `receiveMessageOnPort` at the cutoff, because the overdue cutoff timer runs before the port listener. That is the same
timers-first issue. Keep it as a fallback if field data shows residual misses.

## 6. Test plan (prototyped, deterministic)

The key is to inject the stall **from an I/O or check-phase callback, after the response bytes are written**. Loopback writes reach the
peer's receive buffer synchronously. The stall then blocks until past the deadline, so the abort timer has always expired by the time the
loop resumes. Nothing depends on scheduler timing.

1. **`packages/api/test/unit/client/httpClient.test.ts`: "keeps a response that arrived before the timeout while the event loop was
   blocked"**
   - The fastify handler (an I/O callback) does `reply.raw.writeHead(200, ...)`, `reply.raw.end(body)`, then `blockEventLoop(deadline +
     100)`.
   - The client uses `timeoutMs: 200` on a warmed keep-alive connection. Assert `handledAt < deadline` (a precondition guard turns a
     pathological CI delay into a clear message instead of a flake), then `res.ok` and the decoded value.
   - Prototype `/tmp/lagfree-exp/design/vt/stall.test.mjs` against the built current client and a patched copy of
     `lib/utils/client/httpClient.js`: current `TimeoutError`, patched OK. **10/10 runs with 4 CPU burners in the background.**
2. **Same file: "still times out an unresponsive server"**. The handler never responds, `timeoutMs: 50`. Assert `TimeoutError` within
   `50 + 100` ms (bounded by deadline + one turn). Passes on both.
3. **Bid route: "requests bids uncompressed".** In the `apiClient.test.ts` mock, assert that `getExecutionPayloadBid` is called with
   `{timeoutMs: bidDeadline + BUILDER_BID_RECEIVE_ALLOWANCE_MS, headers: {"Accept-Encoding": "identity"}}`. This updates the existing
   `{timeoutMs: 950}` assertion at `apiClient.test.ts:68`.
4. **`packages/utils/test/unit/sleep.test.ts`: `sleepAfterIo` vs ready I/O.**
   - Use a `net` socket pair. In a `setImmediate` callback, the server side writes one byte and then blocks past the deadline.
   - `Promise.race([onData, sleepAfterIo(50)])` must resolve to the data. Add a cancel/abort test, and a test that it resolves without
     I/O.
   - Prototype `/tmp/lagfree-exp/design/vt/race.test.mjs`: plain `sleep` loses, `sleepAfterIo` wins, **10/10 runs**.
5. **`produceBlockV4.test.ts`:** keep the existing tests. The race helper is covered by (4).
   - Gotcha (verified): with vitest 4 default fake timers (`setImmediate` faked), `advanceTimersByTime(ms)` fires the timeout but **not**
     the immediate it schedules. `advance(ms + 1)`, a second `advance(1)` or `runAllTimersAsync()` does.
   - So boundary assertions in fake-timer tests (#11311's) need +1 ms. `httpClientRetries.test.ts` uses `runAllTimersAsync` and is
     unaffected. `bidStreams.test.ts` fakes only `setTimeout`/`Date`, so real immediates run.
6. **CLI:** a bound test at `bidDeadline = cutoff − allowance` (rejected) and `− 1` (accepted).

Don'ts:

- No `setTimeout(() => busy())` stalls. They pass on unfixed code.
- No fake timers to emulate lag. They cannot model poll ordering.
- No assertions on leniency, that is late responses being accepted.

## 7. Data instead of a guessed number

The bid response histogram cannot answer the question. `lodestar_builder_http_client_request_time_seconds` has buckets
`[0.01, 0.1, 1, 5]` (`lodestar.ts:2228`), which cannot resolve 500 to 750 ms.

Optional, in `apiClient.ts`:

- On success, observe `Date.now() − (dateMilliseconds + timeoutMs)` in a histogram, for example
  `lodestar_builder_api_bid_response_deadline_offset_seconds` with buckets `[-0.2, -0.1, -0.05, -0.025, 0, 0.025, 0.05, 0.1, 0.25]`.
  This is an upper bound, because lag inflates it.
- Add a counter for bids completed after the abort deadline. These are exactly the bids the old code would have dropped without a
  buffer.

These tune the 50 ms with field data. They also show whether builders such as pk910 answer late or not at all.

## 8. Scope and PR shape

Smallest change that removes lag as a failure mode for builder bids: §3a to §3e. Generic or opt-in:

- **Generic `HttpClient` (recommended).** One line. All routes benefit: VC→BN, remote signer, pre-Gloas `getHeader`. No new API. It only
  moves real timeouts one loop turn later.
- **Opt-in.** It would need a new init flag and would leave the same false positive everywhere else.

Commits, following "one concern per commit":

1. `fix: defer request timeouts until pending I/O is processed` (`utils` helper, `HttpClient`, tests 1, 2, 4)
2. `fix: keep builder bids that arrived before the bid wait cutoff` (race §3c, `Accept-Encoding: identity`, test 3)
3. `fix: replace the builder bid lag buffer with a 50ms receive allowance` (constant, re-export, CLI bound and test 6, comments)

Follow-ups, not in this change:

- the engine API clients (`jsonRpcHttpClient.ts:250`, `restHttpClient.ts:156`), which use the same abort pattern
- the 415 retry's fresh timeout (`httpClient.ts:331-337`)
- mapping a body-phase abort to `TimeoutError` (`httpClient.ts:396-408`; today it is a raw `DOMException AbortError`, verified)
- the per-URL "stop waiting for builders that keep timing out" idea from the devils report

## 9. Prototype evidence (`/tmp/lagfree-exp/design/proto.mjs`, real `@lodestar/api/builder` client, 500 ms timeout, N=30 each)

| Case (in-process server writes at 400 ms, then main thread blocked to 700 ms) | Plain timer | Deferred |
|---|---|---|
| HTTP abort, stall in a timer callback | 30/30 ok | 30/30 ok |
| HTTP abort, stall in an I/O (poll) callback | **0/30** (TimeoutError) | 30/30 ok |
| HTTP abort, stall in a check-phase callback | **0/30** (TimeoutError) | 30/30 ok |
| Race cutoff 500 ms vs bid request, poll stall | **0/30** (cutoff wins) | 30/30 bid |
| Race cutoff 500 ms vs bid request, check stall | **0/30** (cutoff wins) | 30/30 bid |
| Unresponsive builder | TimeoutError at 500-504 ms | TimeoutError at 500-507 ms |
| Gzip body, poll stall (`identity.mjs`, 100 ms timeout) | n/a | **0/30** with `gzip, deflate`; 30/30 with `Accept-Encoding: identity` |
| Response written after the stall ends (late), poll/check stall | 0/30 | 30/30 accepted (the leniency, §5) |

Both sibling reports (`/tmp/lagfree-exp/REPORT-experiments.md`, `REPORT-devils.md`) reproduce the same picture independently: the
one-turn deferral works for uncompressed bids on HTTP and TLS, gzip fails, the race must be deferred too, and timer-callback stalls do
not reproduce the issue.

## 10. Open questions for Nico

1. Is a 50 ms receive allowance OK, or should it be 0 to match "the proposer discards later responses" literally? Should we ask
   builder-specs to clarify "respond by" as received-by?
2. Should this land in #11441 (repurposed) or in #11311, which already introduces the 50 ms margin?
3. Should the deferral also be applied to `resolveOrRacePromises` for symmetry? I'd skip it: it guards CPU-bound bid block production
   and is shared with pre-Gloas.
