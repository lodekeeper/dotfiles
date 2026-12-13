// pq-cl live reader (script payload of the Discord-created automation "pq-cl live reader").
// Reads Eth R&D #pq-cl + #pq-networking and their active threads after the last-seen ids,
// then hands new messages to scripts/pq/pq_discord_spool.py (spool + health file) for the
// Telegram-created pq-devnet-watch job to classify. No model turn. Throws on any read failure
// so the failure surfaces instead of a silent gap. Baseline run records cursors only.
const GUILD = "595666850260713488";
const CHANNELS = { "pq-cl": "1569690373633216644", "pq-networking": "1569690422010191873" };
const SELF_ID = "1467247836117860547"; // lodekeeper's own posts are not signals
const PAGE = 100;
const CHANNEL_PAGES = 3;
const THREAD_PAGES = 2;
const MAX_THREAD_READS = 12;
const TEXT_MAX = 1500;
const PAYLOAD_MAX = 100000; // stay under the 128 KiB single-argument limit of `sh -c`
const SPOOL_CMD = "python3 /home/openclaw/.openclaw/workspace/scripts/pq/pq_discord_spool.py append";

const prev = (typeof trigger !== "undefined" && trigger && trigger.state) || {};
const now = Date.now();
const nowIso = new Date(now).toISOString();
const baseline = !prev.ch;
const state = { v: 1, startedAt: prev.startedAt || nowIso, lastRunAt: nowIso, ch: {}, th: {} };
const cutoffMs = prev.lastRunAt ? Date.parse(prev.lastRunAt) - 10 * 60 * 1000 : now;
let reads = 0;
let threadsRead = 0;
let deferred = 0;
const out = [];

function cmp(a, b) {
  a = String(a);
  b = String(b);
  if (a.length !== b.length) return a.length - b.length;
  return a < b ? -1 : a > b ? 1 : 0;
}
function maxId(a, b) {
  return cmp(a, b) >= 0 ? a : b;
}
function unwrap(r, what) {
  let v = r;
  for (let i = 0; i < 5 && v != null; i++) {
    if (typeof v === "string") {
      try {
        v = JSON.parse(v);
      } catch (e) {
        throw new Error(what + ": non-JSON result: " + v.slice(0, 200));
      }
      continue;
    }
    if (v.ok !== undefined || v.messages || v.threads) break;
    if (v.details !== undefined) { v = v.details; continue; }
    if (v.result !== undefined) { v = v.result; continue; }
    if (Array.isArray(v.content)) {
      const t = v.content.find((c) => c && c.type === "text");
      if (t) { v = t.text; continue; }
    }
    break;
  }
  if (v == null || typeof v !== "object") throw new Error(what + ": empty result");
  if (v.ok === false || v.error) throw new Error(what + ": " + JSON.stringify(v.error || v).slice(0, 300));
  return v;
}
async function readAfter(channelId, after, pages, what) {
  const msgs = [];
  let cursor = after;
  let more = false;
  for (let p = 0; p < pages; p++) {
    const r = unwrap(await message({ action: "read", channel: "discord", channelId, after: cursor, limit: PAGE }), what);
    reads++;
    const page = (r.messages || []).slice().sort((a, b) => cmp(a.id, b.id));
    msgs.push(...page);
    more = page.length >= PAGE;
    if (!more) break;
    cursor = page[page.length - 1].id;
  }
  return { msgs, more };
}
function norm(m, chan, where, containerId) {
  if (!m || !m.id || !m.author) return null;
  if (m.author.id === SELF_ID) return null;
  let text = String(m.content || "").trim();
  if (m.type === 18) text = "[new thread] " + text;
  else if (m.type !== 0 && m.type !== 19) return null;
  if (!text && m.attachments && m.attachments.length) text = "[attachments: " + m.attachments.map((a) => a.filename).join(", ") + "]";
  if (!text && m.embeds && m.embeds.length) text = "[embed: " + (m.embeds[0].title || m.embeds[0].url || "") + "]";
  if (!text) return null;
  const ref = m.referenced_message && m.referenced_message.author ? m.referenced_message.author.username : null;
  return {
    id: m.id,
    ts: m.timestamp,
    channel: chan,
    where,
    author: m.author.username,
    authorName: m.author.global_name || null,
    text: text.slice(0, TEXT_MAX),
    url: "https://discord.com/channels/" + GUILD + "/" + containerId + "/" + m.id,
    replyTo: ref,
  };
}

// 1) Parent channels.
for (const name of Object.keys(CHANNELS)) {
  const id = CHANNELS[name];
  const seen = prev.ch && prev.ch[id];
  if (!seen) {
    const r = unwrap(await message({ action: "read", channel: "discord", channelId: id, limit: 1 }), "read " + name);
    reads++;
    const latest = (r.messages || [])[0];
    state.ch[id] = latest ? latest.id : "0";
    continue;
  }
  const { msgs } = await readAfter(id, seen, CHANNEL_PAGES, "read " + name);
  let last = seen;
  for (const m of msgs) {
    last = maxId(last, m.id);
    const n = norm(m, name, name, id);
    if (n) out.push(n);
  }
  state.ch[id] = last;
}

// 2) Active threads under those channels (thread-list's last_message_id is the change gate).
const prevTh = prev.th || {};
for (const name of Object.keys(CHANNELS)) {
  const id = CHANNELS[name];
  const r = unwrap(await message({ action: "thread-list", channel: "discord", guildId: GUILD, channelId: id }), "thread-list " + name);
  reads++;
  const list = (r.threads && (Array.isArray(r.threads) ? r.threads : r.threads.threads)) || [];
  for (const t of list) {
    if (!t || t.parent_id !== id) continue;
    const lm = t.last_message_id || t.id;
    const seen = prevTh[t.id];
    const seenId = seen && !String(seen).startsWith("c") ? seen : null;
    if (baseline) { state.th[t.id] = lm; continue; }
    if (seenId && cmp(lm, seenId) <= 0) { state.th[t.id] = seenId; continue; }
    if (threadsRead >= MAX_THREAD_READS) {
      deferred++;
      state.th[t.id] = seen || "c" + cutoffMs; // unseen thread: remember the time cutoff for next run
      continue;
    }
    threadsRead++;
    const minMs = seenId ? 0 : seen ? Number(String(seen).slice(1)) : cutoffMs;
    let msgs;
    let more = false;
    if (seenId) {
      ({ msgs, more } = await readAfter(t.id, seenId, THREAD_PAGES, "read thread " + t.id));
    } else {
      // New or revived thread: newest page only, filtered by time, so old history never replays.
      const rr = unwrap(await message({ action: "read", channel: "discord", channelId: t.id, limit: PAGE }), "read thread " + t.id);
      reads++;
      msgs = (rr.messages || []).slice().sort((a, b) => cmp(a.id, b.id));
    }
    let last = seenId || t.id;
    const where = name + "/" + String(t.name || t.id).slice(0, 48);
    for (const m of msgs) {
      last = maxId(last, m.id);
      const ms = m.timestampMs || Date.parse(m.timestamp);
      if (minMs && ms <= minMs) continue;
      const n = norm(m, name, where, t.id);
      if (n) out.push(n);
    }
    state.th[t.id] = more ? last : maxId(last, lm);
  }
}

// Keep state under the 16 KiB cap: drop the least recently active threads first.
let ids = Object.keys(state.th).sort((a, b) => cmp(String(state.th[a]).replace(/^c/, ""), String(state.th[b]).replace(/^c/, "")));
while (JSON.stringify(state).length > 14000 && ids.length) delete state.th[ids.shift()];

// 3) Hand off to the spool writer (one exec, always, so the health file proves the run).
out.sort((a, b) => cmp(a.id, b.id));
let dropped = 0;
let body = { checkedAt: nowIso, startedAt: state.startedAt, baseline, messages: out, threadsRead, deferred, reads, dropped };
let payload = JSON.stringify(body);
if (payload.length > PAYLOAD_MAX) {
  for (const m of out) m.text = m.text.slice(0, 300);
  payload = JSON.stringify(body);
  while (payload.length > PAYLOAD_MAX && body.messages.length) {
    body.messages.pop();
    body.dropped = ++dropped;
    payload = JSON.stringify(body);
  }
}
const res = await exec({ command: SPOOL_CMD + " <<'PQ_SPOOL_EOF_7f3a'\n" + payload + "\nPQ_SPOOL_EOF_7f3a\n" });
if (res.status !== "completed" || res.exitCode !== 0) {
  throw new Error("spool append failed (exit " + res.exitCode + "): " + String(res.message || res.aggregated || "").slice(-300));
}
return { state };
