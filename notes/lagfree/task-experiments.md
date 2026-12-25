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

## Your role: empirical investigator (Node/undici internals)
Determine with experiments (not reasoning alone) whether deferring the abort by one loop turn
(`setTimeout(() => setImmediate(abort))`) fully prevents false-positive timeouts on the REAL path Lodestar uses, and where it fails.
Cover at least:
1. Plain HTTP and HTTPS (self-signed TLS, keep-alive warmed connection and a cold connection).
2. Body sizes: ~2 KiB (typical SSZ bid), 64 KiB, 1 MiB; chunked transfer; a body that only partly arrived before the stall ends.
3. Stall placements: response fully arrives inside the stall; headers inside the stall but body after; stall ends just after the deadline; stall ends long after; multiple back-to-back stalls (e.g. 2 long tasks queued).
4. Lodestar's actual HttpClient (packages/api) if you can drive it against a local server, not only raw fetch, including how it reads/decodes the body (look at httpClient.ts and response.ts).
5. Alternatives if the single setImmediate is not enough: e.g. a lag-compensated timer (measure how late the timer fired and extend by that lateness or by N more loop turns), aborting only if no response bytes/headers have arrived, re-checking after one poll phase, etc. Measure each.
Run each case enough times to rule out flakiness (>= 20 runs per case) and report counts.
Write your report (method, scripts, results table, conclusion, recommended mechanism with caveats) to /tmp/lagfree-exp/REPORT-experiments.md and print its path at the end.
