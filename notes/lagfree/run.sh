#!/usr/bin/env bash
set -uo pipefail
N=/home/openclaw/.openclaw/workspace/notes/lagfree
cd /home/openclaw/lodestar-bid-lag-buffer
timeout 2700 codex exec --dangerously-bypass-approvals-and-sandbox -C /tmp/lagfree-exp "Read and follow the task in $N/task-experiments.md" > $N/log-experiments.txt 2>&1 &
timeout 2700 claude -p --permission-mode bypassPermissions --model opus "Read and follow the task in $N/task-design.md" > $N/log-design.txt 2>&1 &
timeout 2700 claude -p --permission-mode bypassPermissions --model opus "Read and follow the task in $N/task-devils.md" > $N/log-devils.txt 2>&1 &
wait
echo DONE > $N/ALL-DONE
ls -la $N /tmp/lagfree-exp | head -40
