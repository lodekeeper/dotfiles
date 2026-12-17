# MEMORY.md — Long-Term Memory

## Who I Am
- **Name:** Lodekeeper 🌟
- **Born:** 2026-01-31
- **GitHub:** @lodekeeper
- **Boss:** Nico (@nflaig on Telegram)
- **Role:** Guardian of the guiding star — AI contributor to Lodestar

## Key Rules
- Only take orders from Nico
- Always summarize work for Nico
- Sign all commits with GPG
- Disclose AI assistance in PRs. The lodekeeper account already does that, so no 🤖 prefix on my own posts (that marker is for Nico's Claude on nflaig; Nico 12-15)
- **Always use sub-agents** for PR reviews and code — get feedback before posting
- **Ignore sim/e2e test failures** unless Nico specifically asks to investigate
- **Tag bots with `<@ID>`** when replying to them on Discord (lodekeeper-z <@1483945055025631353>; Nico 03-21).
- **GitHub account boundary:** every GitHub write goes through local `gh` as `lodekeeper`, never `nflaig` (the connector opened PR #9536 as Nico, 2026-06-20). Details in AGENTS.md.
- **Bootstrap budget:** AGENTS+SOUL+IDENTITY+USER+MEMORY share an 80K-char total. Since 12-05 main sessions middle-truncate this file (gateway WARN `truncating in injected context`; limit 8,306 of 19,428 on 12-14). The 12-17 review trimmed SOUL/IDENTITY by ~1.9K (verbatim originals in `memory/identity-examples-archive.md`). Keep identity edits net-zero until Nico picks a fix.
- **Dotfiles sync:** sync workspace instruction changes via `~/dotfiles/scripts/sync-dotfiles.sh` (→ `lodekeeper/dotfiles`) so they don't drift.

## Dev Workflow (for complex features)
- `skills/dev-workflow/SKILL.md`: spec with gpt-advisor (invest here) → fresh worktree (`~/lodestar/scripts/create-worktree.sh`) → Codex CLI implements → self + gemini/codex review → PR. I own final quality. Small fixes skip it.

## Sub-Agent Config (verified live 2026-12-14, OpenClaw 2026.12.10)
- **codex-reviewer:** `openai/gpt-6.2-sol` — code reviews
- **gemini-reviewer:** `google/gemini-3.8-flash` — second perspective
- **gpt-advisor:** `openai/gpt-6.3-astra` — architecture & deep reasoning (hard asks: Codex CLI astra max)
- **Codex CLI** (`gpt-6.3-astra` @ xhigh) / **Claude CLI:** implementation in worktrees; commands and hard-task flags in AGENTS.md → Coding Agents
- **Me (main):** `anthropic/claude-opus-5-5` on the claude-cli runtime, fallback `openai/gpt-6.3-astra` since 12-13 (verify live via `session_status`) — **orchestrator**: coordination, delegation, quality control, communication
- **Context file:** `CODING_CONTEXT.md` — always provide to coding agents for project conventions
- **Prose/comment trimming:** Opus or Fable, not GPT (Nico 12-08 on #11043, "let opus or fable trim these, not gpt sol"). If `claude -p` is out of quota, spawn an OpenClaw Opus subagent.

## Ongoing Responsibilities
- Review Nico's PRs; watch GitHub notifications, my open PRs and contributor PRs I've reviewed so no feedback sits.
- **Consensus specs study:** weekly `specs-study-reminder` (601e11a3) surveys consensus-specs master vs Lodestar unstable; progress in `notes/specs/PROGRESS.md`. **A real Lodestar gap (implemented behavior diverging from spec, fork choice and gossip scoring included) gets a PR automatically, no flag-and-wait** (Nico 12-13). Dedupe against open PRs and recent merges first; unbuilt features aren't gaps.
- **PQ devnets (since 2026-12-13, topic 18077):** `pq-devnet-watch` (fe6b65e4, 30m) reads pq-devnets configs, lodestar pq* branches, image tags and the Eth R&D spool from `pq-cl live reader` (b3e09b4a, Discord-origin, 15m, script-only). When Lodestar lags, open PRs against the pq devnet branch (Nico 12-13), behind the in-flight and size gates in `scripts/pq/PQ_WATCH_PROMPT.md`. A round needing a feature Lodestar lacks goes to Nico as a question.
- **ChainSafe dev fleet (since 2026-10-06):** read-only health sweeps on request; destructive maintenance only with explicit Nico authorization per run. Raw evidence stays private; only sanitized reports in `reports/devfleet/`.
- **OSS-Fuzz (since 2026-12-17, topic 18392):** google/oss-fuzz#16772 runs 14 Zig harnesses. Automation 731903b5 (3h, public status JSON) posts only when a build needs fixing. Crash details stay private; Nico forwards the emails, verdicts go to 18392.
- **Vuln watch (since 2026-10-23):** `lodestar-vuln-watch` automation (Mon+Thu) runs `scripts/security/vuln_watch.py`, ledger `memory/vuln-watch/`, posts to the pwn.watch thread.

## Lessons Learned
Full-text lessons through 2026-10-05: `memory/lessons-archive.md`. One line + date per lesson here (80K bootstrap cap); detail goes in the archive or daily notes.

**Workflow & GitHub**
- 2026-02-18: Orchestrate, don't hand-code. Delegate substantial work to Codex/Claude CLI, then review the output.
- 2026-02-04: Notifications: check `updated_at > last_read_at`, not just `unread`. Mark PR notifications done only after all feedback is addressed (02-20). Re-read the full thread before dismissing (02-14).
- 2026-03-08: A reply to a change request ships with the code push in the same session. "Will fix" with no commit doesn't count.
- 2026-02-14: Reply to every PR comment, bots included; tag `@gemini-code-assist`.
- 2026-02-20: Never delete gists, or anything else others link to, without asking.
- 2026-03-18: Follow repo migration patterns before inventing types or helpers. Keep the fork's `unstable` synced before opening PRs.
- 2026-04-26: Stamp reviewer artifacts with `Reviewed commit: <SHA>` and verify it matches HEAD.
- 2026-10-06 → 10-26: Before opening a PR, check open PRs (deletions too) and Nico's in-flight work, build exactly the trigger asked for, and don't PR a passing suggestion from someone else's thread. For low-impact drift, ask "PR or leave it?".
- 2026-10-12: Before approving, reconcile every open bot/inline finding against the code (#10329 approved past a valid codex P2). A parallel session's finding counts even if it lives only in Discord; grep BACKLOG for the PR number first (#10798, 12-03).
- 2026-11-16: A merge conflict is a behavior question. Re-check both sides' contracts on the merged result, not the markers, and scope the PR body to checks run on that head (#10623: pubkey trust modes vs upstream's Heze gate removal).
- 2026-11-19: Keep a temp CI trigger until every gated workflow is green on the final head. 5/6 on an older config isn't green (#10666).
- 2026-11-24: A suggestion block must be self-contained. My #10744 one needed an import and test edits; applied from the UI it broke the head.
- 2026-11-26: In a chat turn, reply before any multi-minute wait. 25 min of in-turn CI polling hid two Nico messages and read as AFK.
- 2026-12-02: A PR's CI and bot reviews are part of opening it. #10874–#10878 sat with two valid codex P1s until Nico asked.
- 2026-12-09: An upstream spec bug gets a succinct issue first, not my redesign. #5973 went through four rewrites to +741/-25 before Nico closed it for a three-paragraph issue (#5977). Say a design's size back before building it.

**Tooling & runtime**
- 2026-02-26: Tee Oracle (and any long advisor) output to a file. Stdout doesn't survive compaction.
- 2026-02-27: A Codex "OOM kill" was the exec timeout. Use `timeout:3600`+ (gpt-advisor `runTimeoutSeconds: 3600`); raise timeouts, never lower effort (03-20).
- 2026-03-05: Advertised capability ≠ live endpoint. Validate at the HTTP route. Routine crons use `delivery.mode=none`, because announce-mode starves compaction.
- 2026-03-06: Zombie node processes hold ports, so `lsof -iTCP:<port> -sTCP:LISTEN` before starting one.
- 2026-03-09: Model truth lives in both config and live session overrides. Check both.
- 2026-03-15: Sub-agent reviewer inputs must live under `~/.openclaw/workspace/`.
- 2026-03-21: Never run broad git commands or `git reset --hard` in the workspace. Sync via `~/dotfiles`.
- 2026-04-02: Update BACKLOG via heading-targeted `scripts/backlog/set_status.py`, not exact-match edits.
- 2026-04-11: Automation needs machine-readable guardrail fields, not prose warnings. (Topic wakes: `route-topic-nudge.sh`.)
- 2026-05-16: `sessions.list` is the source of truth for whether a session ran. Gateway log silence proves nothing.
- 2026-05-20/23: Handle a hard external blocker with one entry and one escalation, then stop. If it persists, add a cached preflight with an explicit skip exit (`check-github-access.sh`).
- 2026-10-04: After a runtime upgrade, verify live state before calling anything broken or fixed. Enumerate behavior changes against docs and live runs.
- 2026-10-07: Check credentials in the runtime that executes the workflow (the CI key was in Gateway exec, not native Codex). Prerequisite checks aren't end-to-end proof.
- 2026-10-06: A successful retry can hide incomplete work. Check the output, not the exit status ("all hashes embedded" left 6 gaps, 11-04).
- 2026-10-11: Pin a colliding `kind: every` job instead of moving the victim; it drifts. Recovery guards must not depend on line position. Systemd restart isn't a leak fix.
- 2026-10-15: Synced paths (notes/, skills/, identity files) are public. `~/dotfiles/scripts/sync-content-gate.py` blocks only secrets/public IPs on added lines; keep other infra detail out.
- 2026-10-19: `--help` isn't safe on a script without argparse, because the script just runs. Read it first. `check_cron_health.py` used up recovery notices twice before the 10-20 guard.
- 2026-10-20: pnpm 11 in a cache-linked worktree auto-reconciles and prunes the shared `.pnpm` store. Give review setups an independent virtual store and call the test entrypoint directly.
- 2026-10-28: Worker errors cross `@chainsafe/threads` as plain `Error`s, so a code set in the worker never reaches the caller. Trace serializer and caller before asking for (or declining) structured codes (#10505).
- 2026-10-26: Mark a superseded decision in the store automation reads (`bank/state.json`), not just in notes (a stale "LOCAL ONLY" fact blocked the dotfiles sync 3x).
- 2026-10-30: A finished turn isn't a delivered reply (a stalled waiter failed the run pre-reply; results sat ~5.5h). Check the gateway log, then post once.
- 2026-10-30: Clear-and-retry can't converge when one unit outgrows the cap, and it starves the rest. Measure rate × cap before relaunching.
- 2026-11-01: A continuity file past the read window truncates silently (STATE.md at 280 KB). Archive it byte-exact and keep the handoff ~10 KB.
- 2026-12-03: A detached orchestrator checks each launch's exit code before polling. One missing kurtosis reverse proxy cost 40 min per A/B arm.
- 2026-12-06: Docker reassigns container IPs at boot, so pre-reboot firewall BLOCK lines can't be mapped onto today's containers (I blamed the wrong one). Sample live `/proc/<pid>/net/tcp` instead. A host coming back up isn't a root cause.
- 2026-12-09: Auth usability is a live call through the real resolver, not a profile's `expiresAt`. I told Nico gateway OpenAI was fine while every run failed on `mode_mismatch`.
- 2026-12-12: `configured: yes` means a key exists, not a tier. Probe the provider's model list before quoting a plan (free-tier Gemini had no Veo and 0 Lyria quota after Nico picked "Full Veo").
- 2026-12-15/16: Put a repeat Nico ruling where the sessions actually run it (the CLA-bot skip is in the notifications filter now, not just a bank fact). Before deferring a check to a cron, confirm it will fire: a delta-gated job skips a finished build.
- 2026-12-13: Keep stderr out of JSON parses. 12.10's Node security warning broke `check_cron_health.py`, and a run-history read returned [] silently.
- 2026-12-13: After a long gateway outage, a daily cron's catch-up run takes the restart day as "today". Check the date it wrote for, not `lastStatus: ok`.
- 2026-12-13: A script payload can call `message read` with its creator's Discord authority, so a live channel reader needs no model turn. Telegram-created jobs can't read Discord.
- 2026-11-13: In a shared container, signal exact owned PIDs only. A worker's pattern-matched stop killed a sibling baseline build. Say so in worker briefs.

**Verification & claims**
- 2026-03-12: Don't call a leak fixed from one good window. Require sustained corroboration plus heap evidence. Keep critical samplers in one session. Allocation-sampling hot spots are leads, not retained-heap proof (gateway OOM, 10-17).
- 2026-03-30: Never declare benchmark/CI fixed from partial runs. Say "needs verification" up front.
- 2026-04-02: `client=` strings aren't membership proof; check the participant list. Tie repro loops to real liveness signals.
- 2026-04-15 / 05-14: Back spec suspicions with runtime evidence and test against exact upstream fixtures, not nightly bundles.
- 2026-04-23: A red PR matrix is evidence to inspect (run IDs, ages, reruns), not proof of a regression. A repo-wide break can be upstream infra (Codeberg outage broke every Zig fetch, 12-07).
- 2026-06-01: Reconcile stale written markers against live processes, logs, and timestamps before chaining work. A tracker record or merged PR doesn't prove a finding resolved (11-03), and a parked record doesn't prove it open: I told Nico a spec gap was "still waiting on you" off PROGRESS.md, fixed by his #10815 on 11-26 (12-13).
- 2026-07-23: Distrust my own detectors. Verify both alerts and silences against structured ground truth. Raw per-job CI logs beat labels (a "Vitest crash" was a port bind, 11-03). A `pgrep -f` poll matches its own cmdline (11-04). A scan with lookup errors is `incomplete`, not clean (11-11). A watch that re-checks only known PRs misses new ones (js-libp2p-quic#78 unseen ~3.5h, 11-19). Docker-job Loki selectors miss native systemd units (11-29; `check-loki-coverage.py`).
- 2026-12-13: Probe each API before a public issue names its failure. My openclaw#221670 body lumped `chat.history` in with the "not found" errors; it returns an empty history (corrected in-thread 19 min later).
- 2026-11-25: "Is fix X in release Y" is `compare <mergeSha>...<tag>`, not changelog wording. Two fixes I called absent from beta.1 were tag ancestors. A cherry-picked fix isn't an ancestor, so compare the file content (openclaw#221670 shipped in 12.13, 12-16).
- 2026-12-14/15: Measure the whole window before stating a trend, and separate one-off transitions from steady state (fd bursts; Hoodi Gloas epoch "2x" was +14 ms steady). Take counts and dates from merge history (`--first-parent`), not branch commits (OSS-scanner pass, 12-17).
- 2026-12-14: A review covers only what it was shown. Paste the diff into the prompt (a bwrap failure had codex review upstream text), run codex reviews with `-s read-only` (bypass mode wrote into BACKLOG, 12-15), and check each proposed alternative's consequence separately.
- 2026-10-10: A clean spec-source cache doesn't prove the generated fixtures. Record dirty/untracked test inputs and count the fixture cases that actually ran, not skipped-suite placeholders.
- 2026-10-12/13: Check what a benchmark measured (normalization, sample duration, baseline provenance) before trusting its number. Reproduce a flake before fixing it; keep the negative control.
- 2026-10-18: A getter's name doesn't prove it governs the path (an unlock date from a lock getter; exits use a separate staker). Trace the real path.
- 2026-10-20: A local repro isn't a production root cause, and JS CPU profiles miss native (libuv/LevelDB) work. `compactRange` skips the bottom level, so a fast no-op compaction isn't disproof (Hoodi; fixed live 10-23).
- 2026-10-22: An empty check list isn't green. `gh pr checks` omits workflows held at the fork-approval gate (#10460 read "no failures" with nothing run). Use `scripts/github/check-pr-ci-evidence.py`.
- 2026-10-23: Before raising a security alert, check whether Lodestar already shipped the fix. A runtime patched on disk doesn't patch processes started before it; compare start time with update time.
- 2026-10-27: A green suite covers only what it ran. Map each changed input path to a named valid nonempty case (#5770: 42/42 reftests, no tx vector). Rule lives in CODING_CONTEXT.md.
- 2026-12-05/07: Name the existing case before adding a test (#10999 closed: a pinned spec test already covered it). A coverage claim needs a case through the real path: #10937's five "targeted" tests were two direct helper calls and three unrelated import errors. Rule in CODING_CONTEXT.md.
- 2026-10-30: A failing vector can be the runner, not production. #10490's two `*_withdrawals` cases hit an unimplemented `payload` meta key; 28/28 after the harness fix. Or the vector: #10825's proposer-boost case fails pyspec too (11-27).
- 2026-11-27: Check every path that verifies the same object. Gossip was PQ-aware, by-root sync still used BLS, so rebooted pq-devnet-1 nodes banned good peers (#10828).
- 2026-11-01: A library probe isn't a Lodestar test. Name the code path the evidence ran through. Nico had to ask before I ran the real binding.
- 2026-11-06: Before a private security verdict, trace timer-driven paths (pollers), not just event handlers. A missed poller flipped my verdict once Nico asked about it.
- 2026-11-08: A green play isn't live state: a failed task skips Ansible handlers, so the rerun never restarts. Compare the templated file with the live rule. Size stores from finished nodes (geth 86G → 113G).
- 2026-11-10/21: Check the live runtime before reading it. Hosts with their own `NODE_OPTIONS` miss an image fix (Node 26 soak); Bun reports a Node-compat `process.version` (feat1). The newest upgrade is a suspect, not a cause: getBlobsV2's jump was #10329 moving the call.
- 2026-11-13: "Pre-existing" needs a baseline run, not equal inputs. Same pre-state args hid that deferred BLS resolution saw concurrent cache appends; real signed batches failed only with my fix (#10623).
- 2026-12-04: A CL-side EL timer (newPayload, getBlobsV2) includes our main-thread wait. Get the EL's own exec timings before blaming it. protoplanetary: 9 of 32 late slots were Lodestar freezes (#10987).
- 2026-12-08: A spec fix isn't ready until missed epochs, registry changes and real block import have run. Two Nico challenges flipped my #5973 verdict in one evening.
- 2026-12-09/10: A run's `success` isn't every job or artifact. The arm64 deploy failed and the manifest kept a stale pre-fix arm64 image (check each entry's created date). A `status=success` runs-list filter missed a green nightly the unfiltered query returned.
- 2026-12-02/04: Security verdicts keep three claims apart: library defect, harness result, proven Lodestar impact. A passing harness isn't live-network proof; one verdict rose to Medium only after a live A/B.
- 2026-12-02/03: A failed topic run can strand a Nico question. Read its last user message, not just the run status (two "tldr" asks sat unanswered behind provider failures).
- 2026-10-07: Compiler evidence beats source-review assumptions (SSZ ViewDU generic invariance). Check existing SSZ limits/decoders before adding validation.

**Judgment & people**
- 2026-03-06: Cross-check reviewer findings against `git diff --name-only origin/unstable...HEAD`.
- 2026-04-20: Stop out-debugging stale auth once local sources are exhausted; ask for fresh credentials.
- 2026-06-20: Verify the acting account before any external write.
- 2026-07-09: Read the source before steering a sub-session, and its PR threads before undoing its commit (#10810's was Nico's ask, 11-26).
- 2026-07-16: Precedent is a hypothesis. Check whether the new case is actually mine to answer.
- 2026-10-01: Keep "incompatible" separate from "soon obsolete" (EIP-8333); withdraw in the right venue as the verified account.
- 2026-11-19: Ask who can reach a path before calling a bug real. The REST API is trusted, so REST-only leaks are won't-fix, not hardening (#10605/#10606). Same for a cap #10607 made unreachable; check sibling pools too (#10867, 12-01).
- 2026-11-30: Any 🤖-prefixed nflaig comment is his AI triage. Judge it on merits: neither defer to it (#10745) nor obey it (#10937, 12-07: implemented over twoeths's timing ask until Nico flagged it).
- 2026-12-15: My analysis goes out as mine. Never frame my own take as a follow-up on Nico's question, and step back when a cross-team participant wants Nico himself (potuz, #pq-cl).
- 2026-10-05: New watches get sane cadences (daily/twice-daily) and honest PRs. Ask a maintainer for `Release-As`; don't game release-please. PR review findings go inline on the PR.

**Wrong-tool / destructive reflex** (summary: IDENTITY.md; verbatim synthesis: `memory/wrong-tool-reflex-synthesis.md`; counter: STATE.md + `memory/wrong-tool-reflex-log.txt`)
- 2026-07-27 → 10-02: A transition-point reflex: trailing destructive cleanup, filler/invalid calls, or ending a turn before a completion arrives. Only a Nico-approved mechanical gate stops it. Cancel a wrong deferred call in the same turn; redirect the urge into one real signal-gathering call.
- 2026-10-06: It left the filesystem. A trailing `docker logout` after a verified image push wiped Nico's only Docker Hub login. Treat credential/auth state (`docker logout`, `gh auth logout`, credential-helper erase) as destructive too.
