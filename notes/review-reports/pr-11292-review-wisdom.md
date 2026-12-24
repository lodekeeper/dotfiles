# PR #11292 review: Wise Senior Engineer

Reviewer: review-wisdom
Reviewed commit: 92f460869a5072e465b44595c3ae450219084275

PR: ChainSafe/lodestar#11292 "feat: add experimental Gloas builder bid streaming"

## Summary

The code is in good shape overall. The comments explain why, not what. Limits are named constants with their reasons. Logging is structured. The new module has one clear entry point (`BuilderBidStreams`) and keeps its per-connection state private (`BidStream`). The tests run against a real WebSocket server and describe behavior, not implementation.

The suggestions below are about expression. They focus on result types, names and labels that a reader or a dashboard user could misread, and a few control-flow shapes that could be more direct. They are ranked by long-term readability impact.

---

## Findings

### 1. Three-way stream result encoded as a flat string union

1. **File:Line**: `packages/beacon-node/src/execution/builder/bidStreams.ts:153`, `bidStreams.ts:211`, consumed at `packages/beacon-node/src/execution/builder/apiClient.ts:155-171`
2. **Principle**: Explicit over implicit. Make illegal states unrepresentable and let the compiler enforce exhaustive handling.
3. **Current**: `takeBid` returns `StreamedBid | "no_bid" | BidStreamFallbackReason`. The caller tells the outcomes apart with `typeof result !== "string"` and then `result === "no_bid"`. The rule "`no_bid` means do NOT fall back to HTTP, every other string means DO fall back" exists only in the order of the `if`s in `apiClient.ts`. The return type is also written out twice. On `BidStream.takeBid` it is wider than what the method can return, since it only ever returns `"not_connected"`.
4. **Suggested**: Name one discriminated result type and switch on it. There is already precedent in the codebase (`sync/unknownBlock.ts:820` uses `{kind: ...}`):
   ```ts
   export type TakeBidResult =
     | {kind: "bid"; bid: StreamedBid}
     | {kind: "no_bid"}
     | {kind: "fallback"; reason: BidStreamFallbackReason};
   ```
   ```ts
   const result = await this.bidStreams.takeBid(context, url, entry.auth.message.data);
   switch (result.kind) {
     case "bid": ...; return;
     case "no_bid": ...; return;
     case "fallback": ...; // fall through to HTTP
   }
   ```
5. **Why**: The "no HTTP request after a connected stream ended without a bid" rule matches Commit-Boost and matters for protocol behavior. With `kind`, the rule lives in the type, not in the order of the checks. If someone adds a new outcome later (for example a new fallback reason or a "stale" result), they get a compile error at every call site instead of a silent fall-through to HTTP.

### 2. The same label means different things in different metrics

1. **File:Line**: `bidStreams.ts:30` and `:360` (`"no_stream"` handshake outcome), `bidStreams.ts:42` and `:160` (`"no_stream"` fallback reason), `bidStreams.ts:37` and `:390` (`"context_mismatch"` message outcome), `bidStreams.ts:42` and `:164` (`"context_mismatch"` fallback reason)
2. **Principle**: One name, one meaning. Use a consistent vocabulary across the code and its observability surface.
3. **Current**:
   - `bid_stream_handshakes_total{outcome="no_stream"}` means the builder answered 2xx without upgrading. `bid_stream_fallbacks_total{reason="no_stream"}` means no stream was ever opened for this builder. A 2xx handshake does not produce a `no_stream` fallback; it produces `not_connected`.
   - `bid_stream_frames_total{outcome="context_mismatch"}` means a streamed bid named a different slot or parent. `bid_stream_fallbacks_total{reason="context_mismatch"}` means block production picked a different parent than the one the stream was opened for.
4. **Suggested**: Give each meaning its own word. For example, handshake 2xx becomes `"declined"` (or `"no_upgrade"`), fallback "no entry" becomes `"not_opened"`, and the fallback parent case becomes `"different_parent"`, which is also the wording of the test that covers it. The message outcome can keep `"context_mismatch"`.
5. **Why**: These labels end up on dashboards and in alerts. Someone who sees `no_stream` going up in one panel and flat in another will assume they are related, and will investigate the wrong thing. In code, a shared word also makes `grep` misleading.

### 3. `isCurrentlyActive()` sounds fresher than `isActive()`, but it is the stale read

1. **File:Line**: `packages/beacon-node/src/chain/builderCircuitBreaker.ts:119`, used at `packages/beacon-node/src/chain/prepareNextSlot.ts:459`
2. **Principle**: Intention-revealing names. A name should not need a doc comment that contradicts its plain reading.
3. **Current**: `isActive(clockSlot, head)` updates and then reads. `isCurrentlyActive()` returns the cached value without updating. In plain English "currently" suggests the more up-to-date of the two, which is the opposite of what it does. The JSDoc ("unlike `isActive` this does not update it") exists to correct the name.
4. **Suggested**: Name it after what it returns, for example `wasActiveAtLastUpdate()` (or `isActiveAsOfLastUpdate()`). Then the JSDoc can go, and the call site in `prepareNextSlot` says out loud that it relies on the earlier `update(clockSlot, ...)` in the same run.
5. **Why**: The two methods sit next to each other and differ in one word. A later contributor picking "the current state" will choose the wrong one with confidence. A name that states the snapshot semantics prevents that without anyone needing to read the body.

### 4. `bidStreamFrames` counts messages, not frames

1. **File:Line**: `packages/beacon-node/src/metrics/metrics/lodestar.ts:2301-2302`, incremented at `bidStreams.ts:322` and `:325`
2. **Principle**: Use accurate domain terms. Names should match what they measure.
3. **Current**: The metric is `bidStreamFrames` / `lodestar_builder_api_bid_stream_frames_total`, but its label type is `BidStreamMessageOutcome`, its help text says "messages", and it is incremented once per reassembled `"message"` event. In WebSocket terms frames and messages are different units, and this module limits both separately (`MAX_FRAGMENTS_PER_MESSAGE` vs `MAX_MESSAGES_PER_STREAM`).
4. **Suggested**: Rename to `bidStreamMessages` / `lodestar_builder_api_bid_stream_messages_total`. This also matches existing `*_gossip_messages_total` metrics in the same file.
5. **Why**: This module enforces a per-message fragment limit, so a reader may reasonably expect a "frames" metric to show fragment counts. Getting the unit right in the name keeps the metric unambiguous when the fragment limit is tuned or debugged. Renaming is cheap now, while the feature is experimental and off by default. Later it would break dashboards.

### 5. Local `BuilderEntry` type shadows a different, widely used `BuilderEntry`

1. **File:Line**: `bidStreams.ts:57` (also `:86`, `getEntryKey` at `:347`)
2. **Principle**: Avoid homonyms. Distinct concepts deserve distinct names, especially in neighboring modules.
3. **Current**: `bidStreams.ts` declares a private `BuilderEntry` (`{url: string; proposerPubkey; auth; stream?}`). Meanwhile `apiClient.ts` and `validateBid.ts` use `routes.validator.BuilderEntry` (`{url: Uint8Array; auth; builderPubkeys; maxExecutionPayment; ...}`) and call it `entry`. In `apiClient.ts:152-172`, `entry` is the routes type and is passed into `bidStreams.takeBid`, which then looks up its own `entry` of the local type.
4. **Suggested**: Rename the local type to what it represents, for example `StreamTarget` (or `BidStreamEntry`), and `getEntryKey` to `getStreamTargetKey`.
5. **Why**: Readers moving between `apiClient.ts` and `bidStreams.ts` will keep both shapes in their head under one name. One field already has a different type in each (`url: string` vs `url: Uint8Array`), and that is exactly where a homonym causes trouble.

### 6. The Gloas-only wire format is spread across three places that are not linked

1. **File:Line**: `bidStreams.ts:13` (`GLOAS_FORK_BYTE`), `:120` (`config.getForkName(slot) !== ForkName.gloas`), `:263` (`"Eth-Consensus-Version": ForkName.gloas`)
2. **Principle**: Single source of truth. Make non-obvious constraints self-explaining.
3. **Current**: Fork-aware code in this codebase normally uses `isForkPostX` guards, and the caller in `prepareNextSlot.ts:459` does exactly that with `isForkPostGloas`. `open()` deliberately uses exact equality instead, because the message format byte and the version header are Gloas-specific. That link is only visible if you read all three lines together. Nothing near the guard says why it differs from the project convention.
4. **Suggested**: Derive all three from one declaration, so the guard explains itself:
   ```ts
   /** Fork the stream message format is defined for, see `[message type][fork]` above */
   const STREAM_FORK = ForkName.gloas;
   const STREAM_FORK_BYTE = 0x07;
   ...
   if (config.getForkName(slot) !== STREAM_FORK) return;
   ...
   "Eth-Consensus-Version": STREAM_FORK,
   ```
   Alternatively, use a small `Partial<Record<ForkName, number>>` fork-byte map and guard on whether the fork has an entry.
5. **Why**: When Heze adds a new fork byte, a single constant or map shows the one place to change. Without it, a well-meaning cleanup could "fix" the exact-equality guard to `isForkPostGloas` to match the rest of the codebase, and quietly send Gloas-tagged headers for a later fork.

### 7. The bid fan-out callback now mixes two transports through an implicit fall-through

1. **File:Line**: `packages/beacon-node/src/execution/builder/apiClient.ts:151-202`
2. **Principle**: Single responsibility per function. Prefer an explicit dispatch over falling out of an `if` block.
3. **Current**: The per-request callback first runs a ~20-line stream branch with three exits, then falls out of the `if (this.bidStreams !== null)` block into the existing ~30-line HTTP request. You only reach the HTTP path when no earlier `return` fires. Also, `const context = {slot, parentHash, parentRoot, proposerPubkey}` is rebuilt inside the callback for every request, even though it is the same for all of them.
4. **Suggested**: Build the context once before `Promise.all`, and move the existing HTTP request into a private method (for example `requestBidOverHttp(url, entry, context): Promise<BuilderApiBid | null>`). The callback then reads as a short dispatcher: try the stream, handle `bid` / `no_bid`, otherwise call the HTTP path. This combines naturally with finding 1.
5. **Why**: Each transport can then be read and tested on its own, and the "when do we fall back" decision fits on one screen. This is the method block production depends on, so making its control flow obvious pays off with every future change to bid sourcing.

### 8. Names inside `BidStream` that do not say what they do

1. **File:Line**: `bidStreams.ts:251` (`private stream()`), `bidStreams.ts:310-328` (`onMessage`)
2. **Principle**: Intention-revealing names. Prefer a verb that describes the action over a doc comment that compensates for the name.
3. **Current**:
   - `stream()` is a noun-like name. Its JSDoc ("Connect to the builder and receive bids until the stream ends") supplies the meaning the name lacks.
   - `onMessage` reads like the handler for the `"message"` event, but it is a counter that enforces `MAX_MESSAGES_PER_STREAM`. It is called from the actual `ws.on("message", ...)` handler and also registered for `ping` and `pong`. So `onMessage()` ends up being called inside the message handler.
4. **Suggested**: Rename `stream()` to `connectAndReceiveBids()` (the JSDoc can then go), and `onMessage` to `countMessage` (or `enforceMessageLimit`).
5. **Why**: `BidStream` is a closure-heavy, event-driven class. In that kind of code, names are the main way to follow the flow. If a function is called `onMessage` but is not the message handler, readers end up tracing the wrong path.

### 9. The retry loop hides a time-based condition in a `for` header

1. **File:Line**: `bidStreams.ts:230-240`
2. **Principle**: Straightforward control flow. Name compound conditions.
3. **Current**:
   ```ts
   for (
     let backoffMs = RETRY_BACKOFF_MS;
     !signal.aborted && auctionEndMs - Date.now() > MIN_STREAM_WINDOW_MS;
     backoffMs *= 2
   ) {
   ```
   A five-line `for` header carries the abort check, a wall-clock window check and the backoff update. The loop is really "retry while there is still time".
4. **Suggested**:
   ```ts
   let backoffMs = RETRY_BACKOFF_MS;
   while (!signal.aborted && this.hasTimeToConnect()) {
     const {retry} = await this.connectAndReceiveBids();
     if (!retry) return;
     await sleep(backoffMs, signal);
     backoffMs *= 2;
   }
   ```
   with `hasTimeToConnect()` returning `this.opts.auctionEndMs - Date.now() > MIN_STREAM_WINDOW_MS`.
5. **Why**: A `while` loop with a named condition reads the same way as the PR description ("retries ... until 250ms before the auction end"). It is also easier to change the retry policy later, for example adding a cap on the backoff, without overloading the `for` header further.

### 10. The log level is chosen with computed member access, behind a vague flag name

1. **File:Line**: `bidStreams.ts:301-306`
2. **Principle**: Explicit over clever. Name the reason for a decision, not its effect.
3. **Current**: `logger?.[isRejected ? "warn" : "debug"](...)` is the only place in `packages/*/src` that picks a logger method dynamically. `isRejected` is true for `bad_request` and `refused`, but in plain English `unsupported` (404/405) is also a rejection. The flag name does not say why only those two deserve a warning.
4. **Suggested**: Name the actual reason (for example `const needsOperatorAttention = outcome === "bad_request" || outcome === "refused";`, since 400/401/403 point at our request or credentials), and use either a plain `if/else` or a typed `const level: "warn" | "debug" = ...` followed by `logger?.[level](...)`.
5. **Why**: Log levels are part of the operator contract. A name that states the policy makes it easy to keep consistent when new outcomes are added, and a plain branch is easier to scan and search than computed method access.

---

## Not flagged (considered and left out on purpose)

- Comments: almost all are rationale or protocol constraints (for example `bidStreams.ts:224`, `:278`, `:280`, `apiClient.ts`'s `openBidStreams` JSDoc). None restate the code.
- Metrics conventions: `_total` / `_seconds` suffixes are correct, and there are no unit suffixes on variable names.
- Tests: the helper return types are inferred, which is reasonable for local test helpers. Test-local copies of limits (`1024`, `64 * 1024 + 1`) pin the protocol limits on purpose.
- `addBuilder` pruning old slots inline: it is short, and the project style prefers inline logic for simple checks.
