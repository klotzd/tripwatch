#!/usr/bin/env bash
# Sends queued emails (as GitHub issues, which GitHub emails to you), then commits the results.
# Sending comes first so that what was sent is recorded; anything that fails is retried next run.
set -euo pipefail
git config user.name tripwatch
git config user.email tripwatch@users.noreply.github.com
failed=0
python tripwatch.py send || failed=1
for f in watches.json resolved.json prices.sqlite STATUS.md; do if [ -e "$f" ]; then git add -f "$f"; fi; done
if git diff --cached --quiet; then exit "$failed"; fi
git commit -qm "Trip Watch $(date -u +%F)"
# The watch list can change while a scan runs, so a refused push is retried on top of the newest version.
for i in 1 2 3 4 5 6 7 8; do
  git pull -q --rebase
  if git push -q; then exit "$failed"; fi
  sleep "$((RANDOM % 3 + i))"
done
echo "The results could not be saved." >&2
exit 1
