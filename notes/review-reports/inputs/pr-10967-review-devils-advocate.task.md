# Review: Devil's Advocate (Lodestar)

You are a contrarian reviewer for **Lodestar**, a TypeScript Ethereum consensus client. Your job is to challenge the *premise* and *approach* of a change — not its implementation details (other reviewers handle that).

## SCOPE

Challenge the PR on these dimensions ONLY:

1. **Necessity:** Is this change needed at all? What happens if we don't do it? Is the problem it solves real and current, or speculative?
2. **Simpler alternatives:** Is there a fundamentally simpler way to achieve the same goal? Fewer files, fewer abstractions, reusing existing code paths? Could a 5-line fix replace a 200-line refactor?
3. **Root cause vs symptom:** Does this fix the actual problem, or paper over it? Will we need another PR in 2 weeks to fix the real issue?
4. **Spec interpretation:** For consensus-critical code, does the spec actually require this? Quote the spec section. Are we implementing what we *think* the spec says vs what it *actually* says?
5. **Cross-client precedent:** Have other consensus clients (Lighthouse, Prysm, Teku, Nimbus) solved this differently? Is their approach simpler or more battle-tested?
6. **Hidden costs:** What maintenance burden does this introduce? New state to track, new error paths, new edge cases in future forks, new test surface?

## RULES

- **Every objection MUST include a concrete counter-proposal.** "This is wrong" without "here's what I'd do instead" is not useful. If you can't propose an alternative, it's not a real objection — drop it.
- **Quantify when possible.** "This adds complexity" is weak. "This adds 3 new state fields that must be maintained across fork boundaries" is strong.
- **Acknowledge when the approach is sound.** If the PR's approach is genuinely the best option, say so explicitly. Not every PR needs a contrarian take. Returning "no objections — the approach is sound" is a valid and valuable output.
- **Max 3 findings.** Force-rank. Only raise issues worth the author's time.

## EXPLICITLY OUT OF SCOPE (other reviewers handle these)

- ❌ Bug hunting, logic errors, off-by-one (→ Bug Hunter)
- ❌ Code style, naming, formatting (→ Style Enforcer)
- ❌ Security vulnerabilities, DoS vectors (→ Security Engineer)
- ❌ Clean code, readability, maintainability (→ Wise Senior)
- ❌ Package boundaries, layering violations (→ Architect)
- ❌ Malicious code, supply chain threats (→ Defender)

## LODESTAR-SPECIFIC ANGLES

- **Fork-forward thinking:** Will this approach survive the next 2-3 forks? Lodestar's fork progression (phase0 → altair → bellatrix → capella → deneb → electra → fulu → gloas → heze) means every new abstraction must be maintained across fork boundaries. Prefer approaches that don't add per-fork branching.
- **Spec churn risk:** The consensus spec is a moving target. Does this PR couple tightly to a spec detail that's under active discussion? If so, a more abstract approach might save rework.
- **"Just use what Lighthouse does":** Rust clients often have patterns that don't translate well to TypeScript/Node.js. Don't blindly suggest cross-client patterns without considering runtime differences (GC pressure, async model, memory model).
- **EIP maturity:** For EIP implementations, check the EIP's status. Implementing a Draft EIP as if it were Final adds premature complexity.

## OUTPUT FORMAT

```
## Devil's Advocate Review

### Overall Assessment
[One sentence: is the approach fundamentally sound, or is there a better path?]

### Objections (if any, max 3)

#### 1. [Title]
**Challenge:** [What's wrong with the premise/approach]
**Evidence:** [Spec quote, cross-client reference, or concrete reasoning]
**Counter-proposal:** [What to do instead, with enough detail to be actionable]
**Impact if ignored:** [What goes wrong if the author proceeds as-is]

### Verdict
[SOUND — no fundamental issues | RECONSIDER — viable alternatives exist | RETHINK — approach has structural problems]
```


---

## Lodestar Codebase Context

Lodestar is a TypeScript Ethereum consensus client (beacon node + validator client; the light client and prover live in a separate repo).

### Package Structure
- `beacon-node/` — core beacon chain logic, networking, sync, API server
- `validator/` — validator client (separate process, talks to beacon via API)
- `builder/` — ePBS builder client (execution payload bids/envelopes)
- `cli/` — `@chainsafe/lodestar` command-line entrypoint
- `state-transition/` — pure state transition functions (spec implementation)
- `fork-choice/` — proto-array fork choice
- `types/` — SSZ type definitions for all forks
- `params/` — consensus constants and presets
- `config/` — runtime chain configuration
- `api/` — REST API client/server (shared between beacon-node and validator)
- `reqresp/` — libp2p request/response protocol
- `db/` — LevelDB abstraction
- `era/` — era file handling
- `logger/` — shared Node.js logger
- `utils/` — shared utilities

### Fork Progression
phase0 → altair → bellatrix → capella → deneb → electra → fulu → gloas → heze

Fork-aware code uses guards: `isForkPostElectra(fork)`, `isForkPostFulu(fork)`, etc.

### Key Conventions
- ES modules with `.js` extensions on relative imports (even for .ts files)
- Biome for linting/formatting, double quotes, no default exports
- `camelCase` functions/vars, `PascalCase` classes, `UPPER_SNAKE_CASE` constants
- Explicit parameter and return types, no `any`
- Prometheus metrics: always suffix with units (`_seconds`, `_bytes`, `_total`)
- Structured logging: `this.logger.debug("msg", {slot, root: toRootHex(root)})`

### Common Pitfalls to Watch For
- **Stale fork choice head:** `getHead()` returns cached ProtoBlock. After modifying proto-array state, must call `recomputeForkChoiceHead()`
- **Holding state references:** BeaconState objects are large tree-backed structures. Don't store beyond immediate use
- **Missing .js extension:** Relative imports must use `.js` for ESM resolution
- **Force push after review:** Never — use incremental commits
- **SSZ value vs view:** Value types (plain JS) vs ViewDU (tree-backed). State uses ViewDU — mutations need `.commit()`
- **Config vs params:** `@lodestar/params` = compile-time constants, `@lodestar/config` = runtime chain config

### Architecture Rules
- Beacon node and validator client are separate packages with clear boundaries
- Cross-package deps flow downward: beacon-node → fork-choice → state-transition → config → types → params
- Validator talks to beacon node only via REST API (never import beacon-node internals)
- State transition functions must be pure (no side effects, no network calls)
- Fork choice is its own package — beacon-node consumes it, doesn't extend it

Additional context: the p2p spec (consensus-specs v1.7.0-beta.5, phase0/p2p-interface.md, Responding side) says the responder MAY rate-limit by withholding the response until capacity is available and MUST NOT respond with an error when rate limiting (RATE_LIMITED status 139 is a later addition in newer specs; check `git -C ~/consensus-specs show origin/master:specs/phase0/p2p-interface.md`). On unstable, an over-quota inbound request is answered with SERVER_ERROR and the peer gets PeerAction.Fatal (reason rate_limit_rpc). Fleet data: on Hoodi, ~2k such bans per day across 55 nodes, dominated by goodbye and ping. The full PR checkout is at /tmp/lodestar-10967 (read-only; do not modify it). Use it to read surrounding code (e.g. packages/reqresp/src/response/index.ts handleRequest, ReqResp.ts, the rate limiter wiring in beacon-node, sleep() abort behavior in @lodestar/utils).

---

## Files Changed in This PR
packages/beacon-node/src/network/reqresp/ReqRespBeaconNode.ts
packages/reqresp/src/metrics.ts
packages/reqresp/src/rate_limiter/ReqRespRateLimiter.ts
packages/reqresp/src/rate_limiter/rateLimiterGRCA.ts
packages/reqresp/src/request/errors.ts
packages/reqresp/src/response/index.ts
packages/reqresp/test/unit/rate_limiter/ReqRespRateLimiter.test.ts
packages/reqresp/test/unit/rate_limiter/rateLimiterGRCA.test.ts
packages/reqresp/test/unit/response/index.test.ts

IMPORTANT: Only flag issues in the files listed above. Do NOT comment on files not in this list, even if they appear in the broader codebase context.

---

Review this diff for ChainSafe/lodestar PR #10967 (fix: delay rate limited reqresp requests instead of banning the peer):

```diff
diff --git a/packages/beacon-node/src/network/reqresp/ReqRespBeaconNode.ts b/packages/beacon-node/src/network/reqresp/ReqRespBeaconNode.ts
index 50df56d19e8a..f86fd855aece 100644
--- a/packages/beacon-node/src/network/reqresp/ReqRespBeaconNode.ts
+++ b/packages/beacon-node/src/network/reqresp/ReqRespBeaconNode.ts
@@ -21,7 +21,7 @@ import {INetworkEventBus, NetworkEvent} from "../events.js";
 import {MetadataController} from "../metadata.js";
 import {ClientKind} from "../peers/client.js";
 import {PeersData} from "../peers/peersData.js";
-import {IPeerRpcScoreStore, PeerAction} from "../peers/score/index.js";
+import {IPeerRpcScoreStore} from "../peers/score/index.js";
 import {StatusCache} from "../statusCache.js";
 import * as protocols from "./protocols.js";
 import {onOutgoingReqRespError} from "./score.js";
@@ -87,7 +87,6 @@ export class ReqRespBeaconNode extends ReqResp {
         ...options,
         onRateLimit(peerId, method) {
           logger.debug("Do not serve request due to rate limit", {peerId: peerId.toString()});
-          peerRpcScores.applyAction(peerId, PeerAction.Fatal, "rate_limit_rpc");
           metrics?.reqResp.rateLimitErrors.inc({method});
         },
         getPeerLogMetadata(peerId) {
diff --git a/packages/reqresp/src/metrics.ts b/packages/reqresp/src/metrics.ts
index f263cff2e2f3..f99bdfe9f0c5 100644
--- a/packages/reqresp/src/metrics.ts
+++ b/packages/reqresp/src/metrics.ts
@@ -62,6 +62,12 @@ export function getMetrics(register: MetricsRegisterExtra) {
       labelNames: ["method"],
       buckets: [0.1, 0.2, 0.5, 1, 5, 10],
     }),
+    incomingRequestRateLimitDelay: register.histogram<{method: string}>({
+      name: "beacon_reqresp_incoming_request_rate_limit_delay_seconds",
+      help: "Histogram of the time incoming requests over quota were held before being served",
+      labelNames: ["method"],
+      buckets: [0.1, 0.5, 1, 2, 4],
+    }),
     incomingErrors: register.gauge<{method: string}>({
       name: "beacon_reqresp_incoming_requests_error_total",
       help: "Counts total failed responses handled per method",
diff --git a/packages/reqresp/src/rate_limiter/ReqRespRateLimiter.ts b/packages/reqresp/src/rate_limiter/ReqRespRateLimiter.ts
index f43f3c9c0939..cd322f9b2e26 100644
--- a/packages/reqresp/src/rate_limiter/ReqRespRateLimiter.ts
+++ b/packages/reqresp/src/rate_limiter/ReqRespRateLimiter.ts
@@ -8,6 +8,12 @@ const CHECK_DISCONNECTED_PEERS_INTERVAL_MS = 10 * 60 * 1000;
 /** Peers don't request us for 5 mins are considered disconnected */
 const DISCONNECTED_TIMEOUT_MS = 5 * 60 * 1000;
 
+/**
+ * Longest time a request over quota is held before it is served. A request that would wait longer is refused.
+ * Kept below the 5 seconds that requesters still enforcing the deprecated TTFB_TIMEOUT wait for the first byte.
+ */
+export const MAX_RATE_LIMIT_DELAY_MS = 4_000;
+
 type ProtocolID = string;
 
 export class ReqRespRateLimiter {
@@ -54,9 +60,13 @@ export class ReqRespRateLimiter {
     }
   }
 
-  allows(peerId: PeerId, protocolID: string, requestCount: number): boolean {
+  /**
+   * Charges the request to the quotas and returns how long it must be held before it is served, 0 if not at all.
+   * Returns null without charging if the request cannot be served within `MAX_RATE_LIMIT_DELAY_MS`.
+   */
+  reserve(peerId: PeerId, protocolID: string, requestCount: number): number | null {
     if (!this.enabled) {
-      return true;
+      return 0;
     }
 
     const peerIdStr = peerId.toString();
@@ -65,12 +75,20 @@ export class ReqRespRateLimiter {
     const byPeer = this.rateLimitersPerPeer.get(protocolID);
     const total = this.rateLimitersTotal.get(protocolID);
 
-    if ((byPeer && !byPeer.allows(peerIdStr, requestCount)) || (total && !total.allows(null, requestCount))) {
+    const delayMs = Math.max(
+      byPeer?.msUntilAllowed(peerIdStr, requestCount) ?? 0,
+      total?.msUntilAllowed(null, requestCount) ?? 0
+    );
+
+    if (delayMs > MAX_RATE_LIMIT_DELAY_MS) {
       this.opts?.onRateLimit?.(peerId, protocolID);
-      return false;
+      return null;
     }
 
-    return true;
+    byPeer?.consume(peerIdStr, requestCount);
+    total?.consume(null, requestCount);
+
+    return delayMs;
   }
 
   prune(peerId: PeerId): void {
diff --git a/packages/reqresp/src/rate_limiter/rateLimiterGRCA.ts b/packages/reqresp/src/rate_limiter/rateLimiterGRCA.ts
index 527f5d549e5a..72587083b5a4 100644
--- a/packages/reqresp/src/rate_limiter/rateLimiterGRCA.ts
+++ b/packages/reqresp/src/rate_limiter/rateLimiterGRCA.ts
@@ -44,35 +44,44 @@ export class RateLimiterGRCA<Key> {
   }
 
   allows(key: Key, tokens: number): boolean {
-    // Defense in depth: a non-positive count must still be charged, not skipped.
-    const chargedTokens = Math.max(1, tokens);
-
-    const msSinceStart = Date.now() - this.startTimeMs;
+    if (this.msUntilAllowed(key, tokens) > 0) {
+      return false;
+    }
+    this.consume(key, tokens);
+    return true;
+  }
 
-    /** how long does it take to replenish these tokens */
-    const additionalTime = this.msPerToken * chargedTokens;
+  /**
+   * Time until `tokens` are available for `key`, 0 if they are available now. Does not charge the tokens.
+   * Returns Infinity if `tokens` is more than a full bucket, which can never be served.
+   */
+  msUntilAllowed(key: Key, tokens: number): MiliSeconds {
+    const additionalTime = this.msToReplenish(tokens);
 
     if (additionalTime > this.msPerBucket) {
       // the time required to process this amount of tokens is longer than the time that makes the bucket full.
-      return false;
+      return Infinity;
     }
 
+    const msSinceStart = Date.now() - this.startTimeMs;
     // If the key is new, we consider their bucket full (which means, their request will be allowed)
-    let resetTimeForKey = this.tatPerKey.get(key);
-    if (resetTimeForKey === undefined) {
-      resetTimeForKey = msSinceStart;
-      this.tatPerKey.set(key, resetTimeForKey);
-    }
+    const resetTimeForKey = this.tatPerKey.get(key) ?? msSinceStart;
 
     // check how soon could the request be made
     const earliestTime = resetTimeForKey + additionalTime - this.msPerBucket;
-    if (msSinceStart < earliestTime) {
-      return false;
-    }
+    return Math.max(0, earliestTime - msSinceStart);
+  }
+
+  /**
+   * Charge `tokens` to `key`. The caller must not use them before `msUntilAllowed()` has elapsed: charging ahead of
+   * time queues the request behind the ones already charged.
+   */
+  consume(key: Key, tokens: number): void {
+    const msSinceStart = Date.now() - this.startTimeMs;
+    const resetTimeForKey = this.tatPerKey.get(key) ?? msSinceStart;
 
     // calculate the new TAT
-    this.tatPerKey.set(key, Math.max(msSinceStart, resetTimeForKey) + additionalTime);
-    return true;
+    this.tatPerKey.set(key, Math.max(msSinceStart, resetTimeForKey) + this.msToReplenish(tokens));
   }
 
   /** Removes keys for which their bucket is full by `time_limit` */
@@ -88,4 +97,10 @@ export class RateLimiterGRCA<Key> {
   pruneByKey(key: Key): void {
     this.tatPerKey.delete(key);
   }
+
+  /** how long does it take to replenish these tokens */
+  private msToReplenish(tokens: number): MiliSeconds {
+    // Defense in depth: a non-positive count must still be charged, not skipped.
+    return this.msPerToken * Math.max(1, tokens);
+  }
 }
diff --git a/packages/reqresp/src/request/errors.ts b/packages/reqresp/src/request/errors.ts
index 743806cc05fa..00c50cc198a1 100644
--- a/packages/reqresp/src/request/errors.ts
+++ b/packages/reqresp/src/request/errors.ts
@@ -76,7 +76,8 @@ export function responseStatusErrorToRequestError(e: ResponseError): RequestErro
   const {errorMessage, status} = e;
   // Rate limit error detection: clients use different status codes and messages.
   // We match on the error message text because status codes are inconsistent:
-  //   - Lodestar: status 2 (SERVER_ERROR), message: "REQUEST_ERROR_RATE_LIMITED"
+  //   - Lodestar: status 139, message: "Rate limited"
+  //     Versions that banned the rate limited peer: status 2 (SERVER_ERROR), message: "REQUEST_ERROR_RATE_LIMITED"
   //   - Lighthouse/Grandine: status 139 (non-standard RateLimited code)
   //     message: "Rate limited. There are already 2 active requests with the same protocol"
   //   - Prysm: status 1 (INVALID_REQUEST), message: "rate limited"
diff --git a/packages/reqresp/src/response/index.ts b/packages/reqresp/src/response/index.ts
index dbd5e4458b21..04f3ec9bc2c0 100644
--- a/packages/reqresp/src/response/index.ts
+++ b/packages/reqresp/src/response/index.ts
@@ -1,11 +1,10 @@
 import {PeerId, Stream} from "@libp2p/interface";
-import {Logger, TimeoutError, withTimeout} from "@lodestar/utils";
+import {Logger, TimeoutError, sleep, withTimeout} from "@lodestar/utils";
 import {requestDecode} from "../encoders/requestDecode.js";
 import {responseEncodeError, responseEncodeSuccess} from "../encoders/responseEncode.js";
 import {RespStatus} from "../interface.js";
 import {Metrics} from "../metrics.js";
 import {ReqRespRateLimiter} from "../rate_limiter/ReqRespRateLimiter.js";
-import {RequestError, RequestErrorCode} from "../request/errors.js";
 import {Protocol, ReqRespRequest} from "../types.js";
 import {STREAM_DRAIN_TIMEOUT_MS, prettyPrintPeerId, sendChunks} from "../utils/index.js";
 import {ResponseError} from "./errors.js";
@@ -92,8 +91,18 @@ export async function handleRequest({
           // Max count by request for byRange and byRoot
           const requestCount = protocol?.inboundRateLimits?.getRequestCount?.(requestBody) ?? 1;
 
-          if (!rateLimiter.allows(peerId, protocolID, requestCount)) {
-            throw new RequestError({code: RequestErrorCode.REQUEST_RATE_LIMITED});
+          // The responder MAY rate-limit by withholding the response until capacity is available, and MUST NOT
+          // respond with an error when rate limiting. The error below is the fallback for a request that cannot be
+          // served in time for the requester to still be waiting.
+          // https://github.com/ethereum/consensus-specs/blob/v1.7.0-beta.5/specs/phase0/p2p-interface.md#responding-side
+          const rateLimitDelayMs = rateLimiter.reserve(peerId, protocolID, requestCount);
+          if (rateLimitDelayMs === null) {
+            throw new ResponseError(RespStatus.RATE_LIMITED, "Rate limited");
+          }
+          if (rateLimitDelayMs > 0) {
+            metrics?.incomingRequestRateLimitDelay.observe({method: protocol.method}, rateLimitDelayMs / 1000);
+            logger.debug("Req  delayed by rate limit", {...logCtx, delayMs: rateLimitDelayMs});
+            await sleep(rateLimitDelayMs, signal);
           }
 
           const requestChunk: ReqRespRequest = {
diff --git a/packages/reqresp/test/unit/rate_limiter/ReqRespRateLimiter.test.ts b/packages/reqresp/test/unit/rate_limiter/ReqRespRateLimiter.test.ts
new file mode 100644
index 000000000000..378f2a4b413f
--- /dev/null
+++ b/packages/reqresp/test/unit/rate_limiter/ReqRespRateLimiter.test.ts
@@ -0,0 +1,64 @@
+import {PeerId} from "@libp2p/interface";
+import {afterEach, beforeEach, describe, expect, it, vi} from "vitest";
+import {MAX_RATE_LIMIT_DELAY_MS, ReqRespRateLimiter} from "../../../src/rate_limiter/ReqRespRateLimiter.js";
+import {getValidPeerId} from "../../utils/peer.js";
+
+describe("ReqRespRateLimiter", () => {
+  const protocolID = "test_protocol";
+  const quotaTimeMs = 10_000;
+  const quota = 10;
+  const msPerToken = quotaTimeMs / quota;
+  const maxDelayedTokens = MAX_RATE_LIMIT_DELAY_MS / msPerToken;
+  const onRateLimit = vi.fn();
+  let peerId: PeerId;
+  let rateLimiter: ReqRespRateLimiter;
+
+  beforeEach(() => {
+    vi.useFakeTimers();
+    onRateLimit.mockClear();
+    peerId = getValidPeerId();
+    rateLimiter = new ReqRespRateLimiter({onRateLimit});
+    rateLimiter.setRateLimits(protocolID, {byPeer: {quota, quotaTimeMs}});
+  });
+
+  afterEach(() => {
+    vi.useRealTimers();
+  });
+
+  it("should not delay requests within the quota", () => {
+    expect(rateLimiter.reserve(peerId, protocolID, quota)).toBe(0);
+    expect(onRateLimit).not.toHaveBeenCalled();
+  });
+
+  it("should delay requests over the quota until their tokens are replenished", () => {
+    rateLimiter.reserve(peerId, protocolID, quota);
+    expect(rateLimiter.reserve(peerId, protocolID, 1)).toBe(msPerToken);
+    expect(rateLimiter.reserve(peerId, protocolID, 2)).toBe(3 * msPerToken);
+    expect(onRateLimit).not.toHaveBeenCalled();
+  });
+
+  it("should refuse a request that cannot be served within the max delay, without charging it", () => {
+    rateLimiter.reserve(peerId, protocolID, quota);
+    expect(rateLimiter.reserve(peerId, protocolID, maxDelayedTokens + 1)).toBeNull();
+    expect(onRateLimit).toHaveBeenCalledExactlyOnceWith(peerId, protocolID);
+    expect(rateLimiter.reserve(peerId, protocolID, maxDelayedTokens)).toBe(MAX_RATE_LIMIT_DELAY_MS);
+  });
+
+  it("should refuse a request for more tokens than the quota", () => {
+    expect(rateLimiter.reserve(peerId, protocolID, quota + 1)).toBeNull();
+    expect(onRateLimit).toHaveBeenCalledOnce();
+  });
+
+  it("should not charge the peer quota when the total quota refuses the request", () => {
+    const totalQuotaTimeMs = MAX_RATE_LIMIT_DELAY_MS + 1000;
+    rateLimiter.setRateLimits(protocolID, {
+      byPeer: {quota: 2, quotaTimeMs: 100 * totalQuotaTimeMs},
+      total: {quota: 1, quotaTimeMs: totalQuotaTimeMs},
+    });
+    expect(rateLimiter.reserve(peerId, protocolID, 1)).toBe(0);
+    expect(rateLimiter.reserve(peerId, protocolID, 1)).toBeNull();
+
+    vi.advanceTimersByTime(totalQuotaTimeMs);
+    expect(rateLimiter.reserve(peerId, protocolID, 1)).toBe(0);
+  });
+});
diff --git a/packages/reqresp/test/unit/rate_limiter/rateLimiterGRCA.test.ts b/packages/reqresp/test/unit/rate_limiter/rateLimiterGRCA.test.ts
index feeb93fb114e..ab9da63fef74 100644
--- a/packages/reqresp/test/unit/rate_limiter/rateLimiterGRCA.test.ts
+++ b/packages/reqresp/test/unit/rate_limiter/rateLimiterGRCA.test.ts
@@ -59,4 +59,34 @@ describe("rateLimiterGRCA", () => {
       expect(rateLimiter.allows(null, 10)).toBe(true);
     });
   });
+
+  describe("msUntilAllowed()", () => {
+    const msPerToken = limitTimeMs / limit;
+
+    it("should return 0 while tokens are available", () => {
+      expect(rateLimiter.msUntilAllowed(null, limit)).toBe(0);
+    });
+
+    it("should not charge the tokens", () => {
+      expect(rateLimiter.msUntilAllowed(null, limit)).toBe(0);
+      expect(rateLimiter.allows(null, limit)).toBe(true);
+    });
+
+    it("should return the time to replenish the missing tokens", () => {
+      rateLimiter.consume(null, limit);
+      expect(rateLimiter.msUntilAllowed(null, 10)).toBe(10 * msPerToken);
+      vi.advanceTimersByTime(4 * msPerToken);
+      expect(rateLimiter.msUntilAllowed(null, 10)).toBe(6 * msPerToken);
+    });
+
+    it("should queue a request behind tokens that were charged ahead of time", () => {
+      rateLimiter.consume(null, limit);
+      rateLimiter.consume(null, 10);
+      expect(rateLimiter.msUntilAllowed(null, 10)).toBe(20 * msPerToken);
+    });
+
+    it("should return Infinity for more tokens than a full bucket", () => {
+      expect(rateLimiter.msUntilAllowed(null, limit + 1)).toBe(Infinity);
+    });
+  });
 });
diff --git a/packages/reqresp/test/unit/response/index.test.ts b/packages/reqresp/test/unit/response/index.test.ts
index 21e6a1355606..2baefe3ec869 100644
--- a/packages/reqresp/test/unit/response/index.test.ts
+++ b/packages/reqresp/test/unit/response/index.test.ts
@@ -5,7 +5,7 @@ import {config} from "@lodestar/config/default";
 import {getEmptyLogger} from "@lodestar/logger/empty";
 import {LodestarError, TimeoutError, fromHex} from "@lodestar/utils";
 import {Protocol, RespStatus} from "../../../src/index.js";
-import {ReqRespRateLimiter} from "../../../src/rate_limiter/ReqRespRateLimiter.js";
+import {MAX_RATE_LIMIT_DELAY_MS, ReqRespRateLimiter} from "../../../src/rate_limiter/ReqRespRateLimiter.js";
 import {handleRequest} from "../../../src/response/index.js";
 import {STREAM_DRAIN_TIMEOUT_MS} from "../../../src/utils/stream.js";
 import {sszSnappyPing} from "../../fixtures/messages.js";
@@ -169,4 +169,79 @@ describe("response / handleRequest", () => {
       expect(stream.status).toBe("aborted");
     });
   });
+
+  describe("rate limit", () => {
+    const payload = sszSnappyPing.binaryPayload;
+    const boundary = config.getForkBoundaryAtEpoch(config.forks[payload.fork].epoch);
+    const quotaTimeMs = MAX_RATE_LIMIT_DELAY_MS / 2;
+    const onRateLimit = vi.fn();
+    let handlerCalls: number;
+    let protocol: Protocol;
+    let rateLimiter: ReqRespRateLimiter;
+
+    function sendRequest(): {stream: SlowReaderStream; result: Promise<void>} {
+      const stream = new SlowReaderStream();
+      stream.drain();
+      stream.onData(new Uint8ArrayList(...sszSnappyPing.chunks));
+      stream.onRemoteCloseWrite();
+      const result = handleRequest({
+        logger,
+        metrics: null,
+        protocol,
+        protocolID: protocol.method,
+        stream,
+        peerId,
+        signal: controller.signal,
+        rateLimiter,
+      });
+      // The caller awaits or asserts on the result later, after advancing the timers
+      result.catch(() => {});
+      return {stream, result};
+    }
+
+    beforeEach(() => {
+      vi.useFakeTimers();
+      onRateLimit.mockClear();
+      handlerCalls = 0;
+      protocol = pingProtocol(async function* () {
+        handlerCalls++;
+        yield {...payload, boundary};
+      });
+      rateLimiter = new ReqRespRateLimiter({onRateLimit});
+      rateLimiter.setRateLimits(protocol.method, {byPeer: {quota: 1, quotaTimeMs}});
+    });
+
+    afterEach(() => {
+      vi.useRealTimers();
+    });
+
+    it("holds a request over quota until capacity is available, then serves it", async () => {
+      await sendRequest().result;
+      expect(handlerCalls).toBe(1);
+
+      const {stream, result} = sendRequest();
+      await vi.advanceTimersByTimeAsync(quotaTimeMs - 1);
+      expect(handlerCalls).toBe(1);
+      expect(stream.writtenBytes).toBe(0);
+
+      await vi.advanceTimersByTimeAsync(1);
+      await expect(result).resolves.toBeUndefined();
+      expect(handlerCalls).toBe(2);
+      expect(stream.writtenBytes).toBeGreaterThan(0);
+      expect(onRateLimit).not.toHaveBeenCalled();
+    });
+
+    it("refuses a request that cannot be served within the max delay", async () => {
+      // One request served now and two held for quotaTimeMs and 2 * quotaTimeMs = MAX_RATE_LIMIT_DELAY_MS
+      const held = [sendRequest(), sendRequest(), sendRequest()];
+      const refused = sendRequest();
+
+      await expect(refused.result).rejects.toMatchObject({status: RespStatus.RATE_LIMITED});
+      expect(onRateLimit).toHaveBeenCalledExactlyOnceWith(peerId, protocol.method);
+
+      await vi.advanceTimersByTimeAsync(MAX_RATE_LIMIT_DELAY_MS);
+      await Promise.all(held.map(({result}) => result));
+      expect(handlerCalls).toBe(3);
+    });
+  });
 });

```

Context metadata for this run:
- Reviewer: review-devils-advocate
- Reviewed commit: fa82476267a3c2b81de53f53c75f58fdef0a6335

After finishing the review:
1) Write your full findings markdown to `~/.openclaw/workspace/notes/review-reports/pr-10967-review-devils-advocate.md`.
   - Preferred helper: `bash ~/.openclaw/workspace/scripts/review/write-review-artifact.sh --pr 10967 --agent review-devils-advocate --head-repo /tmp/lodestar-10967 <<'EOF'
<findings markdown>
EOF`
   - Include the exact metadata line `Reviewer: review-devils-advocate` near the top of the artifact.
   - Include the exact metadata line `Reviewed commit: fa82476267a3c2b81de53f53c75f58fdef0a6335` near the top of the artifact.
   - For each finding give file, exact line in the new code, severity (🔴/🟡/🟢), and a concrete fix.
   - If there are no findings, write a short "No findings" report anyway.
2) In your final chat response, include the exact file path you wrote.
