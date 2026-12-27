#!/usr/bin/env bash
# Makes one change to the watch list, then commits and pushes it: bash edit.sh python tripwatch.py pause ID
# Edits do not queue behind scans, so two can collide. The loser starts again from the newest list.
# It discards local changes, so it only runs on GitHub.
set -euo pipefail
if [ "${GITHUB_ACTIONS:-}" != true ]; then echo "edit.sh only runs on GitHub Actions." >&2; exit 1; fi
git config user.name tripwatch
git config user.email tripwatch@users.noreply.github.com
for i in 1 2 3 4 5 6 7 8; do
  git fetch -q origin "$GITHUB_REF_NAME"
  git reset -q --hard FETCH_HEAD
  "$@"
  git add -f watches.json
  if git diff --cached --quiet; then exit 0; fi
  git commit -qm "Watch list: ${ACTION:-change}"
  if git push -q origin "HEAD:$GITHUB_REF_NAME"; then exit 0; fi
  sleep "$((RANDOM % 3 + i))"
done
echo "The change could not be saved. Run it again." >&2
exit 1
