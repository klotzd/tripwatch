#!/usr/bin/env bash
# Sends queued emails (as GitHub issues, which GitHub emails to you), then commits the results.
# Sending comes first so that what was sent is recorded; anything that fails is retried next run.
set -euo pipefail
git config user.name tripwatch
git config user.email tripwatch@users.noreply.github.com
failed=0
python tripwatch.py send || failed=1
for f in watches.json resolved.json prices.sqlite STATUS.md; do if [ -e "$f" ]; then git add -f "$f"; fi; done
git diff --cached --quiet || { git commit -qm "Trip Watch $(date -u +%F)"; git pull -q --rebase; git push -q; }
exit $failed
