# PR #11292 style review

Reviewer: review-linter
Reviewed commit: 92f460869a5072e465b44595c3ae450219084275

Overall the style is consistent: double quotes, `.js` imports, named exports, structured logging, `_total`/`_seconds` metric suffixes, no `any`, no underscore-prefixed private fields. Findings below are minor, except #1.

## 1. Docs say "Post-Gloas only" but the code is Gloas only (comment contradicts code)

1. **File:Line**: `packages/beacon-node/src/execution/builder/http.ts:35`, `packages/cli/src/options/beaconNodeOptions/builder.ts:80` (new description text)
2. **Convention**: Fork wording matches the guard used. The surrounding options say "Post-gloas only" where the code uses `isForkPostGloas` (e.g. `builder.banSlots`, `prepareNextSlot.ts:459`).
3. **Deviation**: `BuilderBidStreams.open` (`bidStreams.ts:120`) uses `config.getForkName(slot) !== ForkName.gloas`, so no streams are opened in heze or later. The unit test "does not open streams for other proposers, slots or forks" asserts this. The caller in `prepareNextSlot.ts:459` uses `isForkPostGloas(fork)`, which is true for heze. "Post-Gloas" in the doc comment and CLI help therefore overstates the support: with `--builder.bidStreaming` in heze, bids silently fall back to HTTP.
4. **Suggestion**: Reword both to "Gloas only" (and say why, e.g. the message format uses the gloas fork byte `0x07`). Alternatively align the guards if heze is meant to be supported.

## 2. Metric and type naming mix "frames" and "messages"

1. **File:Line**: `packages/beacon-node/src/metrics/metrics/lodestar.ts` (`bidStreamFrames`, `lodestar_builder_api_bid_stream_frames_total`)
2. **Convention**: Names match what they count. The same PR uses "message" everywhere else: `BidStreamMessageOutcome`, `MAX_MESSAGES_PER_STREAM`, `parseBidMessage`, and the metric's own help text ("messages received on builder bid streams").
3. **Deviation**: The metric is named "frames", which in WebSocket terms is a different unit (`MAX_FRAGMENTS_PER_MESSAGE` limits fragments). Pings and pongs are not counted in it, but are counted in `MAX_MESSAGES_PER_STREAM`.
4. **Suggestion**: Rename to `bidStreamMessages` / `lodestar_builder_api_bid_stream_messages_total`. Dashboards do not exist yet, so renaming is cheap.

## 3. `BuilderEntry` type name collides with an existing API type

1. **File:Line**: `packages/beacon-node/src/execution/builder/bidStreams.ts:240`
2. **Convention**: A type name refers to one concept. `routes.validator.BuilderEntry` already exists and is used in `apiClient.ts` (`entry: BuilderEntry`) and in `bidStreams.test.ts`.
3. **Deviation**: The local, unexported `BuilderEntry` (url, pubkey, auth, stream) is a different shape and it sits in the same file area as `entry.auth` in `apiClient.ts`. It is easy to confuse.
4. **Suggestion**: Rename to something like `StreamTarget` / `BidStreamEntry`.

## 4. Comments that only restate the code (suggest deletion)

AGENTS.md: default is zero comments, do not restate what the code does.

- `bidStreams.ts:~433` `/** Connect to the builder and receive bids until the stream ends */` on `private stream()`. This restates the name and body. Suggest deleting.
- `apiClient.ts:123` `/** Open bid streams for an upcoming proposal, does nothing unless bid streaming is enabled */` on `openBidStreams`. The `?.` already says it. Suggest deleting, or shorten to nothing beyond what the name conveys.
- `bidStreams.ts:260-266` the 4-line class JSDoc for `BuilderBidStreams` is the only design doc in the module, so it is acceptable, but it can be cut to the 1-2 line lifecycle summary (builders are registered on preference submission, streams open at slot start - 1s, latest valid bid is used). Same size concern for the `takeBid` doc (3 lines). Suggest trimming.
- `bidStreams.ts:221` `/** A bid is at most a few KB */` on `MAX_MESSAGE_SIZE`. This is a rationale but vague. Either state the real bound or drop it.

The remaining comments (event-loop-lag note in `run`, "Closing emits an error if the handshake is not completed", "Do not wait for the builder to confirm the close", the Commit-Boost / Lighthouse links) carry non-obvious correctness reasoning and are fine.

## 5. Dynamic logger method selection

1. **File:Line**: `bidStreams.ts:485` `logger?.[isRejected ? "warn" : "debug"]("Builder did not accept bid stream", ...)`
2. **Convention**: The codebase calls `this.logger.warn(...)` / `.debug(...)` directly with a literal level (see `AGENTS.md` logging section).
3. **Deviation**: Computed property call hides the level from grep and from the type of the call site.
4. **Suggestion**: Use an explicit `if (isRejected) logger?.warn(...) else logger?.debug(...)`. Low priority.

## 6. Test: magic bytes duplicated from source constants

1. **File:Line**: `bidStreams.test.ts` `getBidMessage(signedBid, type = 0x01, fork = 0x07)` and `Buffer.alloc(64 * 1024 + 1)`, `maxMessages = 1024`
2. **Convention**: Tests for protocol constants usually import or name them.
3. **Deviation**: Values are duplicated literals, so a source change would not fail loudly with a clear message. Not blocking, an independent literal is also a valid choice for a wire-format test.
4. **Suggestion**: Optional, add a one-line name for each literal (the test already names `maxMessages`).

## Not flagged

- Imports are sorted as Biome would, all relative imports use `.js`, no default exports of project code (`import WebSocket from "ws"` is the library's API).
- No `any`, no bare `new Error`, no string concatenated logs, metric names have unit suffixes, `Sec`/`Ms` suffix on code variables is `Ms` consistent with surrounding code (`receivedMs`, `slotStartMs`).
- Test loops contain no assertions without messages.
- No em dashes in added comments or help text.
