# PR #11292 review: Devil's Advocate

Reviewer: review-devils-advocate
Reviewed commit: 92f460869a5072e465b44595c3ae450219084275

PR: ChainSafe/lodestar#11292 "feat: add experimental Gloas builder bid streaming"

Sources compared:
- Lighthouse: sigp/lighthouse#10418, merged at `6d952a22fe` (`beacon_node/builder_client/src/bid_streams.rs`, `builders.rs`)
- Commit-Boost: Commit-Boost/commit-boost-client#509, merged at `49ca5c3ce1` (`crates/pbs/src/routes/execution_payload_bid_ws.rs`, `docs/docs/get_started/epbs.md`)
- ethereum/builder-specs `main`: no streaming endpoint is defined. `specs/gloas/validator.md` only says proposers SHOULD set `X-Timeout-Ms` to `BUILDER_PROPOSAL_DELAY_TOLERANCE` (500 ms) on bid requests.
- Author's PR comments (Kurtosis runs, and the df640af927 rationale)

## Devil's Advocate Review

### Overall Assessment

The architecture is sound, and it fits Lodestar better than copying either reference would. Opening the stream at T-1s from `preparePayload` keeps the WebSocket handshake out of the bid deadline. Ending the auction at `slotStart + bidDeadline` instead of at slot start (Lighthouse) is also right, because `produceBlockV4` already waits `min(bidDeadline, cutoff)` for p2p bids. Ending at slot start would take time away from builders and save no latency. One policy taken from Commit-Boost does not fit the pre-open timing, see objection 1.

### Objections

#### 1. A stream that connects and then dies before block production loses the builder's bid, even though the full HTTP deadline is still unused

**Challenge:** Once a stream has connected, `BidStream.takeBid` (`bidStreams.ts:211-218`) returns `"no_bid"`, and `apiClient.ts:165` then skips HTTP. A `close` or `error` after connecting ends `run()` with no retry (`bidStreams.ts:336`, `:339`). Take a stream that opens at T-1s and drops at T-0.9s (TCP reset, builder restart, proxy or LB recycle). That builder gets no reconnect and no HTTP request for the slot. Block production has not started yet and none of the `bidDeadline` has been used.

**Evidence:**
- Commit-Boost's rule is "a handshake still unanswered at the deadline, or a stream that breaks before a bid, is no bid" (`epbs.md`, "Bid streaming"). It applies to streams that CB opens *when the bid request arrives*, so a break always happens inside the deadline. Lodestar opens 1 s earlier, so the same rule now also covers breaks that happen with 100% of the deadline left.
- The author's own reason for not refetching an invalid streamed bid (PR comment on df640af927) is "there is no time left for another request". That holds at auction end. It does not hold for a stream that died before `takeBid` was called.
- Lighthouse behaves like this PR (`StreamFallback::NoBid` in `builders.rs::bid_for_entry`). But Lighthouse takes stream bids at slot start and waits for nothing after that, so an HTTP fallback there can add up to its 400 ms bid wait to block production. In Lodestar that cost mostly doesn't exist. `produceBlockV4` already sleeps `min(bidDeadline, msToCutoff())` (`api/impl/validator/index.ts:1043`), and the fallback request starts at the same moment. The fallback can only extend the wait by the response's transit time, capped by `BUILDER_BID_LAG_BUFFER_MS` (250 ms). The race cutoff (`BLOCK_PRODUCTION_RACE_CUTOFF_GLOAS_BPS`, 2 s on mainnet) is far away.
- The retry logic covers the low-value case and skips the high-value one. A failed handshake is retried up to about 4 times (100/200/400 ms backoff before T) and still falls back to HTTP, so retries only turn an HTTP bid into a streamed bid. A failure after connecting loses the whole bid, and it gets neither a retry nor a fallback.
- The Kurtosis restart test (builder down for 2.5 min) showed failover to a *different* builder (the HTTP one). It did not test a short blip on the same builder inside the 1 s pre-slot window.

**Counter-proposal:** Treat "ended without a bid before block production asked" the same way as "not connected". In `BidStream`, set `this.ended = true` in the `finally` of `run()`, and in `takeBid`:

```ts
if (!this.connected || (this.ended && this.latestBid === null)) {
  this.cancel();
  return this.connected ? "ended_early" : "not_connected";
}
```

Add `"ended_early"` to `BidStreamFallbackReason`. Keep `"no_bid"` for streams that are still open when `takeBid` starts waiting. That is exactly the situation the Commit-Boost rule was written for. This is about 5 lines, plus changing the "builder closes / connection drops without a bid" cases to drop before `getBidValues` and expect the HTTP bid. A builder that closed the stream on purpose answers the HTTP request with 204, so its choice is still respected. (Another option: resolve `{retry: true}` for a post-connect end before `slotStartMs` and reset `connected`, so the existing loop reconnects. It's more code for the same result.)

If you'd rather keep parity with CB and Lighthouse, at least add a label to `lodestar_builder_api_bid_stream_no_bid_total` (`phase: "before_production" | "during_auction"`). Then the planned Hoodi run can show whether this case actually happens.

**Impact if ignored:** Any builder deploy, connection reset or proxy recycle that lands in the roughly 1 s pre-slot window costs that builder's bid for the proposal. With a single configured builder, the proposal falls back to a p2p bid or a local block and loses the MEV premium. The same node with streaming off would have received the bid over HTTP. Streaming would then be less reliable than the path it is meant to improve, which argues against ever enabling the flag by default.

#### 2. Gloas is hard-coded in 4 places while the HTTP bid path is fork-agnostic, so streaming silently turns off at Heze (low priority)

**Challenge:** The stream path has Gloas hard-coded:
- it returns early unless `config.getForkName(slot) === ForkName.gloas` (`bidStreams.ts:120`)
- it sends `Eth-Consensus-Version: gloas` (`:263`)
- it only accepts fork byte `GLOAS_FORK_BYTE = 0x07` (`:13`, `:373`)

`bidStreams.test.ts:414` locks in "no streams at Heze". The HTTP path instead sends `config.getForkName(slot)` as the version header (`api/src/builder/routes.ts:283`) and keeps working at Heze. That's per-fork branching that someone has to remember to update at the next fork.

**Evidence:** Commit-Boost's ePBS wire mapping already numbers forks in sequence (`fork_from_wire`: `7 => Gloas`, `8 => Heze`), which matches `ForkSeq` in `@lodestar/params`. `packages/types/src/heze/sszTypes.ts` does not redefine `ExecutionPayloadBid`, and the HTTP path already uses the Gloas bid type for every post-Gloas fork.

**Counter-proposal:** Use the HTTP path's rule. Gate with `isForkPostGloas(fork)`, send `Eth-Consensus-Version: fork`, and check `data[1] !== ForkSeq[fork]`. The stream and HTTP paths then change together if a later fork changes the bid type. If you want unknown forks to fail closed on purpose, log once in `open()` when the flag is on but the fork isn't supported, so operators can see it.

**Impact if ignored:** Low, and only at the next fork. At Heze, nodes that opted in quietly go back to HTTP. The only sign is `bid_source_total{source="stream"}` dropping to 0. Heze devnets won't exercise streaming until someone finds the 4 call sites.

### Challenged, no objection

- **Opening streams 1 s before slot start: keep it.** Lighthouse does the same (`STREAM_LEAD`). Opening at request time like Commit-Boost would remove the `preparePayload` hook, `entriesBySlot`, parent replacement and `isCurrentlyActive()` (roughly 80 to 100 lines). The cost is TCP + TLS + upgrade (2 to 3 RTT, about 150 ms at 50 ms RTT, so about 30% of a 500 ms deadline) inside the auction. `checkBuilderStatusBeforeSlot` only warms the HTTP pool, and `ws` opens its own socket. Because `BidStream` sleeps until T-1s before connecting, parent flips between T-4s and T-1s cost no connections. A fixed ms value (not BPS) is right here, since handshake RTT doesn't scale with slot duration.
- **Retrying until 250 ms before the auction end: fine, and mostly never reached.** `takeBid` cancels any stream that isn't connected when block production starts (around T). In the normal flow, retries stop at slot start, and `MIN_STREAM_WINDOW_MS` only matters when `produceBlockV4` is late or never called. Retrying 408/429/5xx is narrower than Lighthouse and broader than Commit-Boost. Lighthouse retries everything except 2xx/400/401/403/404/405, with backoff capped at 1.6 s and a 500 ms minimum window. Commit-Boost doesn't retry and goes to HTTP with the time left. If the builder stays down, all three end up on HTTP, so the difference is only streamed vs HTTP bid, never bid vs no bid.
- **No HTTP refetch for an invalid streamed bid: agree with the author.** By `slotStart + bidDeadline`, a second 500 ms request would push publishing to about T+1 s.
- **Auction end at `slotStart + bidDeadline` instead of slot start: agree** (see Overall Assessment). All three implementations close the stream at the deadline they advertise, so builders already have to allow for transit time. Lodestar is consistent with the others here.
- **`ws` dependency: justified.** The standard WebSocket API in Node doesn't expose the handshake HTTP status, which the 404 vs 503 handling needs. It also has no `maxPayload` or `maxFragments`. `ws@8.18.3` is already in the lockfile as a transitive dependency, so there are now two copies (8.18.3 and 8.23.4). That's acceptable given the 8.23.0 advisories the PR cites.
- **Necessity:** The endpoint is not in builder-specs. But Commit-Boost and Lighthouse both merged it in October 2026, the flag is off by default, and all the code sits in one file plus a one-line hook. Spec churn risk is limited to `bidStreams.ts`.

### Verdict

**SOUND**, no fundamental issues. Objection 1 is a targeted policy change within the current design (about 5 lines), not a redesign. Objection 2 is low priority.
