# #11037 comments-only trim follow-up

Source: Nico issuecomment-7491236228 asks for a PR to see the proposed trim. Prior offer is issuecomment-7491113002. Original #11037 already merged as fef99864eeec222c34b79257b75f7ee2618080b7, so this follow-up targets unstable, not nh/fork-choice-comments.

## Base and scope

- Base: unstable5668102535059d7c037a72f79980565d724ef8bd (verified fresh)
- Worktree: /home/openclaw/lodestar-fc-comment-trim
- Branch: docs/trim-fork-choice-comments
- Allowlist: changed-files-original.txt (10 files from #11037); unchanged files need no synthetic edit
- Comments only. Preserve invariants, lifetime/trust bounds, hidden preconditions, public binding contracts and correctness-critical rationale. Remove numerical examples, tables, historical/TS comparisons and mechanical narration.
- No runtime, declaration, export, test-name or test-logic changes. No tests added.
- Design consult: design-advisor.md. Source implementation delegated to same retained native child after design approval; parent owns validation/publication.

## Verification plan and evidence

- Compiler-scanner equality of exact non-comment token kinds/lexemes, baseline vs final for all 10 allowlisted files. Zig0.17.1 Tokenizer excludes doc/container comments; TypeScript6.0.3 scanner excludes trivia for JS and .d.ts.
- Scanner readiness: Zig helper self-check passes; first JS helper path pointed at root TypeScript7 package without API, corrected to copied TypeScript6.0.3. Those readiness runs compare baseline to baseline, not the final trim.
- Independent root node_modules copied from existing environment; guard and Biome2.6.3 metadata/config readiness pass. No dependency installation, package/config/lock changes or shared-store writes.
- zig-tests-initial.log: 79/79 (57 fork_choice,22 tidy), exit0, while editorial work was underway. This is setup evidence only; final resulting-source checks still required.
- Final: token equality, git diff --check, Zig fmt, tidy/fork_choice tests, root and binding lint. No broad spec suite/download or binding addon rebuild is justified by identical executable/declaration tokens.

## Remaining

Finish source trim, independent reviews of the exact diff, final checks, signed canonical commit, push to lodekeeper fork and open PR against unstable, reply on #11037, reconcile checklist/backlog. No DM/completion ping.
