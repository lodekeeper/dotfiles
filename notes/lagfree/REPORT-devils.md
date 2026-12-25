# Devil's advocate: can code make the builder bid lag buffer unnecessary?

Checkout: `/home/openclaw/lodestar-bid-lag-buffer` (branch of #11441, `BUILDER_BID_LAG_BUFFER_MS = 150`, unstable has 250).
Node v24.22.1, bundled undici 7.30.1. Scripts and raw output: `/tmp/lagfree-exp/devils/`.

## Bottom line

- **Partly yes.** Deferring the abort by one loop turn removes the timers-before-poll false positive for responses the size of a bid. It
  only covers the whole path if the block production cutoff timers are deferred too. Deferring only the HTTP abort still loses the bid
  at the race cutoff (measured 20/20, below).
- **"No buffer at all" is not reachable**, for reasons unrelated to lag:
  - builder-specs#205 gives builders "until `Date-Milliseconds` plus `BUILDER_PROPOSAL_DELAY_TOLERANCE` to *provide*" a bid. A builder
    that sends at the deadline arrives one-way latency later, plus any clock skew.
  - Main-thread lag *before the request is on the wire* shrinks the builder's window. Receive-side deferral cannot fix that (measured).
  - p2p bids reach the pool only after async BLS validation, so no single deferral makes them lag-proof.
- **What is realistic:** rename the 250 ms "lag buffer" into a small, explicit *network allowance* (#11311 already uses 50 ms near the
  cutoff). Justify it with latency, not lag. Back it with a timer-lateness metric instead of the 24 s window max.
- **The buffer's cost is mostly an unresponsive-builder problem.** `Promise.all` gates bid selection on the slowest builder. A per-URL
  health rule that stops *waiting* for builders that keep timing out makes the allowance size matter much less than the size debate
  implies.

## 1. What the setImmediate deferral actually guarantees

Precise statement (Linux/macOS, single main thread):

> The response wins if all of its bytes were in the kernel receive buffer before the abort timer callback ran, and it can be processed
> in one poll pass plus the microtasks and nextTicks that follow.

Nothing is guaranteed for bytes that arrive after the timer callback ran, and nothing is guaranteed for bodies that need more than one
poll pass.

Why it works: Node runs expired timers before it polls sockets, and immediates run in the check phase *after* that poll. The response
path from socket to Lodestar's `apiResponse.rawBody()` → `arrayBuffer()` (`packages/api/src/utils/client/httpClient.ts:374-386`,
`response.ts:75`) only uses microtasks and nextTicks in undici 7.30.1 (`queueMicrotask` at bundled `undici.js:13465-13511`). So a
bid-sized response finishes inside that poll pass. The experiments agent is measuring this on TLS and the real HttpClient; I did not
duplicate that.

Precedent and a warning in undici itself (`/tmp/lagfree-exp/devils/undici-bundled.js`, extracted from Node 24's
`internal/deps/undici/undici`):

- `setupConnectTimeout` (`undici.js:1950-1980`) uses exactly this pattern: `setFastTimeout(() => setImmediate(onConnectTimeout))`.
- **On win32 it needs two nested setImmediates.** Upstream explains this as Windows socket implementation differences. One turn is a
  platform-specific guarantee, not a law of Node.

## 2. Failure modes checked

| # | Claim / scenario | Verdict | Evidence |
|---|---|---|---|
| 1 | Deferring only the HTTP abort makes bids lag-proof | **False.** The race cutoff in produceBlockV4 is a plain `setTimeout` | Exp. A-C below |
| 2 | Stall begins right after the abort timer fired, before the immediate | Not a false positive, but **deferral accepts truly late bids**, without bound | Exp. E2: 17/20 accepted a bid 150 ms late, 16/20 accepted 1.4 s late |
| 3 | Very long stall (seconds) | HTTP request is fine with deferral. Cutoff timers drop the bid (#1). The block is late anyway | Exp. B, `promise.ts:127-132` |
| 4 | Body needs several loop turns | Not an issue for bids (a few KiB). Real for large bodies above the stream/socket high-water mark (64 KiB in Node 24), where reads stop and restart on a later poll | undici `highWaterMark` uses (`undici.js:3335,3354`). See experiments report for measurements |
| 5 | TLS records split across reads | Not a lag false positive. TLSWrap decrypts all complete records in the read callback. A record that is still incomplete when the stall ends means bytes were still in flight after the deadline | Reasoning. Experiments agent covers HTTPS |
| 6 | undici schedules its own setImmediate so ours runs first | Not on the response path (microtasks only). **It is on the request path:** a reused keep-alive socket defers the request write by one immediate (idle socket validation) | `undici.js:7925-7950`, Exp. R |
| 7 | Lag before the request is written | **Not fixable on the receive side.** `Date-Milliseconds` is captured before the write, so the builder's window shrinks by the stall. A compliant builder still meets the absolute deadline. A builder that measures `X-Timeout-Ms` from receipt overshoots and looks like a timeout | Exp. R: 200 ms immediate queued before `fetch()` delays the request on the wire by 200-205 ms (20/20) |
| 8 | p2p bids | **Cannot be made lag-proof by deferral.** Gossip arrives from the network worker (`network.ts:173`, always `WorkerNetworkCore`) and goes through `await validateGossipExecutionPayloadBid` with a BLS worker verify (`gossipHandlers.ts:1406-1411`, `executionPayloadBid.ts:425`) before `executionPayloadBidPool.add`. The pool is read once a plain `sleep` resolves (`validator/index.ts:1043-1045,1065-1067`). A bid seen in the worker before the deadline can still be in the validation queue | Code |
| 9 | Worker threads | Network worker stalls do not affect the main loop. Builder HTTP runs on main. Moving HTTP to a worker would not help, since the result still has to cross to the stalled main thread where the race is decided | Code |
| 10 | GC pauses | Same mechanics as a busy loop (main isolate pause). Nothing special, also covered by deferral | Reasoning |
| 11 | Accepting a late-processed response breaks the cutoff or spec | **No.** The spec only says proposers SHOULD set `X-Timeout-Ms` and gives builders until `Date-Milliseconds + tolerance`. Nothing forbids using a later bid. The cutoff is enforced by its own timers. Deferral can only move decisions later by one turn after a stall that already happened | builder-specs `specs/gloas/validator.md:151-153` |
| 12 | Enforcing exactly `bidDeadline` (allowance 0) | **Arguably violates #205** if "provide" means *send*: a builder sending at deadline minus epsilon is cut off by the one-way latency. A residual allowance (latency plus builder clock skew) remains a policy and spec question | Spec text |
| 13 | Bid streams already safe | Yes, but only because ws clients default `allowSynchronousEvents: true` (`ws/lib/websocket.js:693`). With `false`, each message is deferred via `setImmediate` (`receiver.js:681-690,779-786`) and the cancel immediate queued in the timers phase (`bidStreams.ts:232`) runs first | Code |
| 14 | `receivedMs` as a timeliness signal | HTTP `receivedMs` is processing time (`apiClient.ts:196`), so lag inflates it. **Do not add "reject if receivedMs > deadline"** as a later safeguard: that brings the false positive back | Code |

### Experiments (20 runs per case, `/tmp/lagfree-exp/devils/`)

**race-poll-stall.mjs**:
- Setup: server in a child process; stall triggered from an IPC message, so it runs in the poll phase like a worker message or an
  incoming request.
- Timings: response at 400 ms, HTTP abort at 500, race cutoff at 600, main thread busy 350-900.
- The race mirrors `validator/index.ts:1061`: `Promise.race([bids, sleep(cutoff)])`.

| Case | Result |
|---|---|
| A plain abort, plain race | `AbortError` 20/20 (today's false positive) |
| B deferred abort, plain race | race=`cutoff`, http=`bid` 20/20: **the HTTP request kept the bid, the race dropped it** |
| C deferred abort, deferred race | `bid` 20/20 |
| D deferred abort, plain race, stall 350-550 (spans only the abort) | `bid` 20/20 |
| E plain abort, stall 350-550 | `AbortError` 20/20 |
| F deferred abort, unresponsive server | aborted 20/20 (still bounded) |

In produceBlockV4, B only drops API bids when a pooled p2p bid exists. Otherwise it falls through to `await builderApiBidsPromise`
(`validator/index.ts:1078-1079`). The `resolveOrRacePromises` resolve timer (`validator/index.ts:1230-1233` → `promise.ts:127-132`) is
also a plain `sleep`.

**race-and-leniency-oop.mjs, E2**: server responds at 650 ms (150 ms *after* the 500 ms deadline). A timer with the same expiry as the
abort timer busies the main thread for 300 ms. Results:
- plain abort: aborted 20/20
- setImmediate abort: bid accepted 17/20
- 2 s stall, response 1.4 s late: accepted 16/20

The 3-4 aborts per case come from timer ordering. This leniency is nondeterministic: never assert it in tests.

**Test-design trap.** In `race-and-leniency-oop.mjs`, E1 injects the stall *inside a timer callback*, and the plain race returned the
bid 20/20. Node's `processTimers` keeps the `now` it captured at phase start, so timers that expire during a timer-callback stall wait
for the next iteration and the poll phase runs first. A unit test that injects lag with `setTimeout(() => busy(ms))` can pass on unfixed
code. Inject the stall from an I/O callback (socket data, IPC or a MessagePort), as `race-poll-stall.mjs` does.

**request-write-delay.mjs, R**: request on a reused keep-alive socket, server stamps its receive time.

| Case | Request reached the server after (min / median / max) |
|---|---|
| no stall | 0 / 1 / 5 ms |
| 200 ms immediate queued *before* `fetch()` | 200 / 201 / 205 ms |
| 200 ms immediate queued after `fetch()` | 0 / 1 / 7 ms |

The write happens in undici's idle-validation immediate. `checkStatus()` pre-warms every builder before proposals
(`prepareNextSlot.ts:709`), so bid requests always take this path.

## 3. The cost of keeping 250 ms

- Only paid when some builder does not answer. `getExecutionPayloadBids` waits for every request (`Promise.all`, `apiClient.ts:149`), and
  selection waits for that or the cutoff (`validator/index.ts:1060-1063`). One unresponsive builder holds bid selection until request
  start + `bidDeadline` + buffer (about 750 ms). With pk910 on Hoodi timing out on ~96% of requests (from the brief, not re-verified),
  nearly every proposal with pk910 configured pays the full 250 ms.
- When all builders answer, the buffer costs nothing.
- Budget: race cutoff 2 s (`BLOCK_PRODUCTION_RACE_CUTOFF_GLOAS_BPS = 1667`), attestation due 3 s (`ATTESTATION_DUE_BPS_GLOAS: 2500`,
  mainnet.ts:105). 250 ms is a real but non-fatal slice. After selection we still need bid validation, `produceBlock`, the VC
  round-trip, signing and propagation.
- Hidden side effect: because the p2p pool is read only after the HTTP requests settle, an unresponsive HTTP builder currently gives
  p2p bids up to 250 ms extra (`validator/index.ts:1060-1067`). Shrinking the buffer shortens p2p collection in those slots back to
  `bidDeadline`. That matches the stated intent ("same time as API bids") but is a behavior change worth calling out.
- Incentive: a reliable +250 ms acceptance window becomes the de facto deadline for low-latency builders playing timing games, which
  disadvantages builders that honor `X-Timeout-Ms`. A smaller allowance plus deferral keeps the effective deadline closer to the
  advertised one.

## 4. Bounding unresponsive builders so the buffer size matters less

Per-URL health in `BuilderApiClient`, which already keys clients by URL (`apiClient.ts:75`):

1. **Stop waiting, not stop asking.** After K consecutive timeouts from a URL, still send the request (to detect recovery and respect the
   VC's builder config), but do not let it gate selection. Either give it `timeoutMs = bidDeadline` (deferred, no allowance), or race
   it against the moment the healthy requests settle. A persistently unresponsive builder then costs 0 ms past the deadline. Healthy
   builders keep the allowance, which is what it exists for.
2. **Per-builder allowance from measured RTT.** `checkStatus()` already round-trips each builder before proposals
   (`prepareNextSlot.ts:709`). Allowance = clamp(RTT/2 + margin, 0, cap), so co-located builders get almost none and distant ones get
   what their latency needs.
3. Bid streams already sidestep this for builders that support them.

Caveats:
- Proposals are rare per node, so history is sparse and stale. Time-decay it, or reset it on a successful status check.
- A rare lag false positive can count as a timeout, so require K consecutive timeouts, not a rate.
- Log and add a metric whenever a configured builder is no longer waited on.
- Nothing changes in what is advertised to builders (`X-Timeout-Ms` stays `bidDeadline`), so this stays spec-compliant.

This is a separate, existing concept from `builderCircuitBreaker`, which bans builder *indices* for unrevealed payloads.

## 5. Recommendations

1. Defer the HTTP abort (`httpClient.ts:355`) **and** the cutoff timers: the race `sleep(msToCutoff())` (`validator/index.ts:1061`) and
   `resolveOrRacePromises`' resolve sleep (`promise.ts:129`). Optionally defer `bidDeadlinePromise` too, so p2p bids already decoded on
   main get one turn. Doing only the first leaves Exp. B. Making the HTTP deferral generic is harmless: it only moves aborts later by one
   check phase. Document that it protects responses processed in one poll pass, not large bodies (row 4), and not Windows (two turns in
   undici's own code).
2. Keep a named residual allowance for network latency and clock skew, not lag. 50 ms (consistent with #11311's
   `BUILDER_BID_RECEIVE_MARGIN_MS`) is defensible for co-located builders. Ask builder-specs to clarify whether "provide" means sent or
   received. The CLI bound (`handler.ts:251`) then uses that allowance, and #11311's 50 ms becomes a pure receive margin once the race
   timer is deferred.
3. Measure the right thing before choosing numbers. Record how late the abort timer callback ran (`Date.now() - (start + timeoutMs)`) as
   a histogram on bid requests. The Hoodi number is the max per 24 s window, not conditioned on bid time. Lag at slot start (block
   production, imports) is likely correlated with the bid window, and the window max says nothing about that.
4. Add per-URL "stop waiting" health (section 4) if the unresponsive-builder delay is the real cost Nico cares about. It decouples that
   cost from the allowance size.
5. Leave pre-Gloas `http.ts` (`EVENT_LOOP_LAG_BUFFER = 250`, `:111,117,206`) alone in this change: live path, different spec,
   1000 ms tolerance.
6. Tests: inject the stall from an I/O callback (see the test-design trap above). Assert only the false-positive direction (an in-time
   bid is kept and an unresponsive builder is still aborted within deadline + one turn), never the leniency.

## Not verified

- TLS, the real Lodestar HttpClient, large bodies and back-to-back stalls on the deferral path: left to the experiments agent.
- macOS (kqueue) and Windows behavior.
- pk910's actual response-time distribution: I don't know whether it is unresponsive or answering at the deadline plus large latency.
  Worth checking in Hoodi logs before designing around it.
- Whether `produceCommonBlockBody` or regen run synchronous work between the bid dispatch and the next check phase (that would make
  Exp. R's request-side delay happen on the real path).
