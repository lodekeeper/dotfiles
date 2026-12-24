# PR #11292 security review: experimental Gloas builder bid streaming

Reviewer: review-security
Reviewed commit: 92f460869a5072e465b44595c3ae450219084275

Scope: how well the beacon node holds up against untrusted builder input over WebSocket (size, fragment and count limits, malformed or slow frames, reconnect storms, resource leaks, slot timing), plus the beacon API path that feeds the stream entries.

Result: 2 Low findings. Nothing Critical, High or Medium. The WebSocket limits do what they claim with `ws` 8.23.4 (checked against the published 8.23.4 source), and block production never waits on a stream longer than the HTTP path would.

---

## Finding 1: stream entries keep builder auth that was never verified, and a full cap silently drops the VC's entries

1. **File:Line**
   - `packages/beacon-node/src/execution/builder/apiClient.ts:216` (`addBuilder` runs after `getOrCreateClient` and before `assertOk()`)
   - `packages/beacon-node/src/execution/builder/bidStreams.ts:110-113` (first-come 64-entry cap, overwrite keyed without the signature)
2. **Vulnerability:** CWE-345 (insufficient verification of data authenticity), with bounded resource retention (CWE-400).
3. **Attack vector:**
   - `getOrCreateClient` checks the `SignedBuilderRequestAuth` signature only the first time it sees a URL. After that, any auth for that URL passes.
   - `addBuilder` then stores `request.auth` before the builder's response is checked. The Lodestar builder rejects bad auth with a 400 (`packages/builder/src/api/impl.ts` `assertValidRequestAuth`), but the entry is already stored.
   - The beacon API is unauthenticated. The handler (`api/impl/validator/index.ts` `submitBuilderPreferences`) only checks that `proposerPubkey` is the proposer for `auth.message.slot`, and proposer pubkeys are public.

   So anyone who can reach the beacon API and knows a builder URL the node already registered (for example a well-known public builder) can submit entries with the real proposer pubkey, any slot in the current or next epoch, distinct `auth.message.data` values and garbage signatures:
   - **Crowd-out:** filling the 64-entry cap for one of our proposal slots before the VC submits (the VC submits once per upcoming proposal) makes `addBuilder` silently `return` for the VC's real entries. The API still reports success. At block production the real entry gets `no_stream`, so streaming is off for that proposal. At prepare time the node also opens up to 64 handshakes to the builder carrying bogus `X-Request-Auth`. If the builder answers 429, each one retries about 4 times, which could get the node's IP rate-limited by that builder and also hurt its HTTP bid request.
   - **Auth overwrite:** an entry with the same `data` as the real one replaces the stored `auth` but keeps the key. A stream opened afterwards (at prepare, or when the parent changes) sends the invalid auth, gets refused (warn log), and falls back to HTTP.
   - **Memory:** 64 slots x 64 entries x about 12 KiB each (a key holding up to 8 KiB of hex `data`, plus the 4 KiB `data` itself) is about 50 MB of heap. It is only pruned for slots before `currentSlot`, so it can be kept topped up.

   The root cause (signature checked once per URL) predates this PR. The PR is new in storing the unverified auth long-term and opening connections with it.
4. **Severity:** Low. It needs beacon API access (localhost by default, but often exposed to remote VCs). The impact is losing streaming and its latency advantage, extra load on the builder, and bounded memory. Bids still arrive over HTTP.
5. **Mitigation:**
   - Call `addBuilder` only after `client.submitBuilderPreferences(...).assertOk()` succeeds, so the builder has verified the auth. This also stops entries the builder rejected from being streamed.
   - Better still, verify the auth signature for every entry rather than once per URL, caching by signing root plus signature to keep BLS cost down.
   - Add a metric or debug log when the cap drops an entry, so crowd-out shows up.

## Finding 2: a dropped connection after the handshake counts as "builder declined", with no reconnect and no HTTP fallback

1. **File:Line**
   - `packages/beacon-node/src/execution/builder/bidStreams.ts:336` (`end({retry: !this.connected})`)
   - `bidStreams.ts:339-342` (the `close` handler ends the stream without retry)
   - `bidStreams.ts:213-218` (`takeBid` returns `no_bid` once `connected` was ever true)
   - `apiClient.ts:165-169` (`no_bid` skips HTTP)
2. **Vulnerability:** CWE-754 (improper handling of an exceptional condition). This is a reliability gap.
3. **Attack vector / scenario:**
   - The stream connects about 1 s before the slot.
   - In `ws` 8.23.4 a socket error after `open` does not emit `error` on the WebSocket. `socketOnError` just destroys the socket, and only `close` fires, with code 1006.
   - So any abnormal drop before the builder sends a bid ends in `end()` with no retry, and `connected` stays `true`. Causes include a TCP reset from a load balancer or proxy, a builder restart or deploy, a network blip, or an on-path party injecting a single RST instead of having to block the path.
   - `takeBid` then returns `no_bid` and the builder is never asked over HTTP. That happens even when the drop came well before block production, when an HTTP request would cost no extra time because it gets the full `bidDeadline` from request time anyway.
   - Impact: that builder's bid is lost for the slot, and the proposer falls back to its local payload or p2p bids, losing MEV revenue. It does not cause a missed slot.

   The tests (`connection drops without a bid` with `terminate()`, and `builder goes away without a bid` with 1001) treat this as intentional Commit-Boost parity. Commit-Boost's rule is about a builder *deliberately* ending the stream. An abnormal close with code 1006 carries no such signal.
4. **Severity:** Low.
5. **Mitigation:** count only a clean close (close frame received, code other than 1006) as "builder declined". On an abnormal close with no bid yet, either:
   - set `connected = false` and let the retry loop reconnect within the window, or
   - have `takeBid` return a fallback reason (for example `dropped`) so block production uses HTTP.

   Errors raised by `ws` itself after `open` (max payload, too many fragments, protocol violations) are builder misbehaviour, and the current no-retry, no-fallback handling is right for them.

---

## Checked, no issue

- **Message limits (`ws` 8.23.4 source):**
  - `maxFragments` exists and counts data frames only, empty ones included. Control frames are excluded.
  - `maxPayload` limits the total size of a fragmented message.
  - `perMessageDeflate: false` rules out decompression bombs.
  - Client defaults `followRedirects: false`, `maxPendingAutoPongs: 60` and `maxBufferedChunks: 262144` cover redirect-based SSRF and ping/pong backpressure.
  - Control frames are capped at 125 bytes by the protocol.
- **Malformed frames:** `parseBidMessage` cannot build a negative-length view (1- and 2-byte messages are rejected by the type and fork checks, or fail to decode). Decoding runs inside `try`. No BLS work is done per message. The bid finally used still goes through the full `validateBuilderApiExecutionPayloadBid` (slot, parent, blob count against `maxBlobsPerBlock`, builder state, `builderPubkeys`, signature).
- **CPU and bandwidth:** I measured 1024 decodes of a maximum-size 64 KiB bid (1358 commitments) at about 120 ms on Node 24, so the per-stream cost is bounded. I found no response-size limit in the `@lodestar/api` HTTP client, so the existing HTTP bid path is already less bounded than the stream.
- **Slow or hung builders:**
  - There is no `handshakeTimeout`, but the auction timer cancels the stream.
  - `takeBid` returns `not_connected` at once for a stream that is not connected, and HTTP still gets the full `bidDeadline`.
  - A connected stream is awaited at most until `slotStart + bidDeadline`, which is never later than the HTTP path. Block production also races bids against `BLOCK_PRODUCTION_RACE_CUTOFF_GLOAS_BPS`.
- **Retry storms:** exponential backoff from 100 ms, within `slotStart - 1000 .. auctionEnd - 250`, allows about 4 attempts per entry with the default 500 ms deadline. There is no retry after a connection succeeds or after a 4xx response. Parent-change replacements only happen on reprepare, which needs changed inputs and is dropped once the slot has started.
- **Lifecycle and leaks:**
  - `end()` removes all listeners, adds a no-op `error` handler and is effectively idempotent, so there is no unhandled `error` crash.
  - `close()` and `terminate()` while connecting go through `abortHandshake` (request aborted, socket destroyed).
  - An unconsumed `unexpected-response` body does not emit `error` without a listener.
  - The auction timer is cleared in `finally`.
  - The `bidStreamsActive` gauge increments and decrements in pairs (one `open` per `BidStream`).
  - `close()` on shutdown cancels all streams.
- **Headers and URL:** the stream path segments are hex. Builder URLs are already ASCII-validated (`decodeBuilderUrl`). Credentials in the URL are only logged through `toPrintableUrl`. Using `ws://` for `http://` builders exposes the same plaintext `X-Request-Auth` as the existing HTTP path.
