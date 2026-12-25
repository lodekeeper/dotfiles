# Brief: make event loop lag unable to cause false-positive builder bid timeouts

Asked by Nico (Lodestar maintainer) on ChainSafe/lodestar#11441 (2026-12-24 20:26Z):
"can we improve our code so the event loop lag buffer is no longer needed? i.e that event loop can't cause false positive timeouts?"

## Background (verified)
- Gloas builder bid requests: `packages/beacon-node/src/execution/builder/apiClient.ts` calls
  `client.getExecutionPayloadBid({..., dateMilliseconds: Date.now(), timeoutMs: this.bidDeadline}, {timeoutMs: this.bidDeadline + BUILDER_BID_LAG_BUFFER_MS})`.
  `BUILDER_BID_LAG_BUFFER_MS` is 250 on unstable (the #11441 branch currently has 150, which Nico rejected without data).
  `bidDeadline` defaults to 500 ms and is advertised to builders as `X-Timeout-Ms`; builder-specs#205 gives builders until
  `Date-Milliseconds + X-Timeout-Ms` to provide a bid.
- The HTTP client (`packages/api/src/utils/client/httpClient.ts` ~L351-415) implements timeouts as
  `const timeout = setTimeout(() => controller.abort(), init.timeoutMs)` around native `fetch` (undici).
- History: #7151 strict getHeader timeout, #7420 added the 250 ms EVENT_LOOP_LAG_BUFFER (mainnet false timeouts, pre-Gloas
  `packages/beacon-node/src/execution/builder/http.ts`), #9832 carried it into Gloas, #10422 uses it to bound
  `--builder.bidDeadline` against the block production race cutoff (cli handler.ts ~L251), #11311 (open) adds a separate
  50 ms receive allowance at the cutoff for the `Promise.race` in `produceBlockV4`
  (`packages/beacon-node/src/api/impl/validator/index.ts`).
- Mechanism of false positives: after a main-thread stall, Node's event loop runs expired timers (timers phase) before it
  polls sockets (poll phase). If the abort timer expired during the stall, a response that arrived on the socket during the
  same stall is aborted. Reproduced: /tmp/lagfree-exp/baseline-repro.mjs (Node 24.22.1, plain http, 1 KiB body):
  server answers at 400 ms, abort at 500 ms, main thread busy 300-650 ms -> plain `setTimeout(abort)` = AbortError;
  `setTimeout(() => setImmediate(abort))` = OK.
- Bid streams (`packages/beacon-node/src/execution/builder/bidStreams.ts` ~L231) already use
  `setTimeout(() => setImmediate(() => this.cancel()), ...)` with the comment "If the event loop lagged, bids that arrived in
  time are read from the socket before the immediate runs".
- Hoodi data (23 nodes, 7 days): max event loop lag per 24 s scrape window exceeds 100 ms in 11.4% of windows, 150 ms 1.3%,
  200 ms 0.28%, 250 ms 0.13%.

## Environment
- A built Lodestar checkout with node_modules: /home/openclaw/lodestar-bid-lag-buffer (branch of #11441). Treat it as
  READ-ONLY: do not edit, commit, push or install anything there. Import built packages from it if needed (e.g.
  `packages/api/lib/...`, `packages/utils/lib/...`).
- Node: `source ~/.nvm/nvm.sh && nvm use 24`. Write any experiment scripts/output under /tmp/lagfree-exp/<your-name>/.
- No network installs into shared stores. No git push anywhere.

## Your role: devil's advocate
Challenge the premise that code can make the lag buffer unnecessary. Find failure modes of the setImmediate deferral and of
any "lag-tolerant timer" idea: TLS records split across reads, undici scheduling its own work via setImmediate/nextTick so our
immediate runs first, responses whose body needs several loop turns, very long stalls (seconds), stalls that start after the
timer fired but before the immediate, worker threads, GC pauses, the Promise.race cutoff in produceBlockV4 also being a timer,
and whether accepting a late-processed response can ever violate the block production cutoff or the spec
(builder-specs#205). Also consider: what is the cost of keeping 250 ms? (an unresponsive builder holds bid selection until
request + 750 ms; on Hoodi pk910 times out on ~96% of requests.) Is there a better way to bound unresponsive builders
(e.g. dropping builders that keep timing out, circuit breakers per builder) that makes the buffer size matter less?
Verify claims against the code (file:line) and, where cheap, with small experiments under /tmp/lagfree-exp/devils/.
Write your report to ~/.openclaw/workspace/notes/lagfree/REPORT-devils.md (or print it in full at the end).
