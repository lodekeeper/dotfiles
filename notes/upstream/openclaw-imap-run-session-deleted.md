### Summary

Since 2026.12.10, an IMAP reader run with `deliver: false` loses its session as soon as the run finishes. After that, none of the APIs I tried can read the reader's output. `sessions.list` doesn't list the run, and `sessions_history`, `chat.history` and `cron.runs` all return "not found".

The likely cause is #202686 (closes #202621), which sets `deleteAfterRun` on isolated hook jobs. In `src/gateway/server/hooks.ts`, the trusted plugin email dispatcher always passes `sessionMode: "isolated"` along with the plugin's `hook:` session key. So every IMAP run gets `deleteAfterRun: true`, with or without `deliver`.

### Why this matters for IMAP

- `docs/automation/imap.md` ("Verify the security boundary") still says to find `hook agent run completed` and then "inspect the run transcript", stored under a generated `cron:…:run:…` key. Once the run ends, that key no longer resolves.
- With `deliver: false`, the run session was the only place to read the reader's summary. Switching to `deliver: true` doesn't help us: the dispatcher announces to `channel: "last"`, and the account config has no `channel`/`to` (#137871), so a fresh isolated reader run has no reliable destination on a multi-channel setup.
- So on 2026.12.10 we have no supported way to get the summary of an accepted email.

The data is still in the database, only unreachable. The run's `session_nodes` row remains with `entry_json = '{}'` and `entry_valid = -1` (via `clearSqliteSessionEntryPreservingWindows`), and its `transcript_events`, final assistant reply included, are kept. The only way we found to read them is the agent's sqlite file.

### Repro (2026.12.10, 0f68edc, Linux)

1. Configure `plugins.entries.imap` with `agentId: "mail_reader"` and `deliver: false`. The reader is sandboxed (`mode: "all"`, `scope: "session"`) on the embedded `openclaw` runtime.
2. Send an allowlisted, DMARC-verified email.
3. The Gateway log shows a normal run, and the second line names the run session key:
   ```
   [plugins] imap: account=<acct> uid=14 domain=<domain> strength=verified run=<runId>
   [agent/embedded] memory audience unavailable: root session agent:mail_reader:cron:<jobId>:run:<sessionId> has no durable chat type
   [hooks] hook agent run completed runId=<runId> status=ok model=gpt-6-luna
   ```
4. After the run:
   - `openclaw gateway call sessions.list --params '{"agentId":"mail_reader"}'` lists neither `agent:mail_reader:cron:<jobId>` nor `…:run:<sessionId>`.
   - `sessions_history` and `chat.history` on `agent:mail_reader:cron:<jobId>:run:<sessionId>` return "not found".
   - `cron.runs` for `<jobId>` returns `CRON_JOB_NOT_FOUND`.
5. In the agent's sqlite, `session_nodes` still has that key with `entry_json='{}'` and `entry_valid=-1`, and the transcript events are intact.

On the release we ran before upgrading to 2026.12.10, the same setup kept the `agent:mail_reader:cron:<jobId>` sessions (runs from 2026-12-03 to 12-05 are still listed), and `sessions_history` could read them.

### Expected

An accepted email's reader output should stay readable through a supported API for some retention window, at least with `deliver: false`. Some options:

- Skip `deleteAfterRun` for the plugin email dispatcher, or set it only when `deliver: true`, and let `cron.sessionRetention` (default 24h) prune these runs instead. That is the first expected behavior #202621 listed.
- Keep the terminal run summary readable via `cron.runs` after the one-shot job is deleted.
- Add `channel`/`to` to the IMAP account config (#137871), so `deliver: true` becomes a real alternative.

Related: #202621 / #202686 (likely introduced this), #137871 (`deliver: true` has no target), #179685 (inspectable per-message outcomes).
