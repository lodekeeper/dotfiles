import assert from "node:assert/strict";
import fs from "node:fs";
const {getNetworkCachedStateBytes} = await import("/home/openclaw/lodestar-retry-test-download/packages/test-utils/lib/testFileCache.js");
const realFetch = globalThis.fetch;
const dir = "/tmp/retry-dl/cache";
const payload = new Uint8Array([1, 2, 3, 4]);

// Case 1: socket error, then a body-read error, then success
fs.rmSync(`${dir}/state_mainnet_1.ssz`, {force: true});
let calls = 0;
globalThis.fetch = (async () => {
  calls++;
  if (calls === 1) throw new TypeError("fetch failed", {cause: Object.assign(new Error("other side closed"), {code: "UND_ERR_SOCKET"})});
  if (calls === 2) return {ok: true, arrayBuffer: async () => { throw new TypeError("terminated"); }};
  return new Response(payload);
}) as typeof fetch;
const t0 = Date.now();
const {bytes} = await getNetworkCachedStateBytes("mainnet", 1, dir);
assert.deepEqual(new Uint8Array(bytes), payload);
assert.equal(calls, 3);
assert.deepEqual(new Uint8Array(fs.readFileSync(`${dir}/state_mainnet_1.ssz`)), payload);
console.log(JSON.stringify({case: "recovers", calls, ms: Date.now() - t0}));

// Case 2: HTTP 503 every time -> 4 attempts, single prefix
fs.rmSync(`${dir}/state_mainnet_2.ssz`, {force: true});
calls = 0;
globalThis.fetch = (async () => { calls++; return new Response("x", {status: 503, statusText: "Service Unavailable"}); }) as typeof fetch;
await assert.rejects(getNetworkCachedStateBytes("mainnet", 2, dir), (e: Error) => {
  console.log(JSON.stringify({case: "exhausted", calls, message: e.message}));
  assert.equal(calls, 4);
  assert.match(e.message, /^Error downloading https:\/\/\S+state_mainnet_2\.ssz: 503 Service Unavailable$/);
  return true;
});
assert.equal(fs.existsSync(`${dir}/state_mainnet_2.ssz`), false);

// Case 3: real download of a small file through the real fetch
globalThis.fetch = realFetch;
const blockSlot = 3766821;
const {getNetworkCachedBlockBytes} = await import("/home/openclaw/lodestar-retry-test-download/packages/test-utils/lib/testFileCache.js");
fs.rmSync(`${dir}/block_mainnet_${blockSlot}.ssz`, {force: true});
const real = await getNetworkCachedBlockBytes("mainnet", blockSlot, dir);
console.log(JSON.stringify({case: "real", bytes: real.bytes.length}));
assert.ok(real.bytes.length > 0);
