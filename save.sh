#!/usr/bin/env bash
# Saves the results, sends queued emails (as GitHub issues, which GitHub emails to you), then records what was sent.
# Saving comes first: if it fails nothing is sent, and the next run starts again from the last saved state. If the last step
# fails, an email could be repeated, but never lost.
set -euo pipefail
git config user.name tripwatch
git config user.email tripwatch@users.noreply.github.com

save() {
  for f in watches.json resolved.json prices.sqlite STATUS.md; do if [ -e "$f" ]; then git add -f "$f" || return 1; fi; done
  if git diff --cached --quiet; then return 0; fi
  git commit -qm "$1" || return 1
  # The watch list can change while a scan runs, so a refused push is retried on top of the newest version.
  for i in 1 2 3 4 5 6 7 8; do
    if git pull -q --rebase; then
      if git push -q; then return 0; fi
    else
      git rebase --abort 2> /dev/null || true
    fi
    sleep "$((RANDOM % 3 + i))"
  done
  echo "The results could not be saved." >&2
  return 1
}

save "Trip Watch $(date -u +%F)" || exit 1
failed=0
python tripwatch.py send || failed=1
save "Trip Watch $(date -u +%F): emails sent" || exit 1
exit "$failed"
