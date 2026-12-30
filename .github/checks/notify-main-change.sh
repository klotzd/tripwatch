#!/usr/bin/env bash
# Opens an issue about every change to main that has no notice yet.
# Needs a full clone, the gh tool and these variables:
#   GH_TOKEN, GITHUB_REPOSITORY, GITHUB_SERVER_URL, MAIN, WORK, NOTIFY
# and, after a push, BEFORE, AFTER and PUSHED_BY. Without them (daily run) it
# looks for changes that the notice after the push has missed.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
repo=$GITHUB_REPOSITORY

# Text from commits is data: no line breaks, no way out of a code block.
clean() { tr -d '`\r' | cut -c1-200; }

now=${AFTER:-$(git rev-parse "origin/$MAIN")}
last=$(gh api -X GET "repos/$repo/issues" -f state=all -f per_page=100 -f creator='github-actions[bot]' \
  --jq '.[].body // ""' | sed -nE "s|^<!-- change-notice $MAIN ([0-9a-f]{40}) -->\r?$|\1|p" | sed -n 1p)

if [ -z "${AFTER:-}" ] && [ "$now" = "$last" ]; then
  echo "Nothing new: the last notice covers $now."
  exit 0
fi

from=${last:-${BEFORE:-}}
nl=$'\n'
known() { [ -n "$1" ] && git cat-file -e "$1^{commit}" 2>/dev/null; }
warnings="" alarm=""
if ! known "$from"; then
  warnings+="- **The previous state of \`$MAIN\` is unknown** (first notice, or history was replaced). Only the newest commit is listed."$'\n'
  from=$(git rev-parse --verify --quiet "$now^1" || git hash-object -t tree /dev/null)
elif ! git merge-base --is-ancestor "$from" "$now"; then
  warnings+="- **History was rewritten:** \`${from:0:7}\` is no longer part of \`$MAIN\`."$'\n'
  alarm=yes
fi
if [ -z "${AFTER:-}" ]; then
  warnings+="- **Found by the daily run.** The notice after the push did not appear. It may have been skipped, removed or failed."$'\n'
fi

if [ "$(git cat-file -t "$from")" = commit ]; then range="$from..$now"; else range=$now; fi
total=$(git rev-list --first-parent --count "$range")
commits="" direct=0
while read -r sha; do
  [ -n "$sha" ] || continue
  pr=$(gh api "repos/$repo/commits/$sha/pulls" \
    --jq "[.[] | select(.merged_at != null and .base.ref == \"$MAIN\")][0].number // empty")
  if [ -n "$pr" ]; then
    via="pull request #$pr, merged by $(gh api "repos/$repo/pulls/$pr" --jq '.merged_by.login // "unknown"')"
  else
    via="NO PULL REQUEST"; direct=$((direct + 1))
  fi
  commits+="$sha"$'\n'"  $(git log -1 --format=%s "$sha" | clean)"$'\n'"  author: $(git log -1 --format=%an "$sha" | clean)"$'\n'"  came through: $via"$'\n'
  approval=$("$here/check-approval.sh" "$sha" "$pr" "origin/$WORK" "$now" 2>&1) ||
    { alarm=yes; approval=${approval:-ALARM: the approval check failed.}; warnings+="- **\`${sha:0:7}\`** ${approval//\`/}"$'\n'; }
  commits+="  approval: $approval"$'\n'
done < <(git rev-list --first-parent --max-count=30 "$range")
[ "$total" -le 30 ] || { commits+="... and $((total - 30)) more"$'\n'; alarm=yes; warnings+="- **Too many changes at once:** the approval of $((total - 30)) commit(s) was not checked."$'\n'; }
[ "$direct" -eq 0 ] || warnings+="- **$direct commit(s) reached \`$MAIN\` without a pull request.**"$'\n'
[ "$direct" -eq 0 ] || alarm=yes

count=$(git diff --no-renames --name-only "$from" "$now" | wc -l)
files=$(git diff --no-renames --name-status "$from" "$now" | sed -n 1,100p | clean)
[ "$count" -le 100 ] || files+=$'\n'"... and $((count - 100)) more"

rules=$("$here/compare-rules.sh" "$now" "origin/$WORK" 2>&1) || true
case $rules in
  *"Changed outside main"*) warnings+="- **Rule files were changed on \`$WORK\`** without going through \`$MAIN\`. See the comparison below."$'\n' ;;
  "NOT CHECKED"*) warnings+="- **The rule files could not be compared.** See below."$'\n' ;;
esac

if [ -n "$alarm" ]; then title="ALARM: $MAIN changed (${now:0:7})"
elif [ -n "$warnings" ]; then title="Check: $MAIN changed (${now:0:7})"
else title="$MAIN changed (${now:0:7})"; fi
body=$(cat <<EOF
@$NOTIFY, \`$MAIN\` changed. If you did not approve this, tell the Lead or revert it.

${warnings:-No irregularities found.$nl}
**Pushed by:** ${PUSHED_BY:-unknown (daily run)}. Agents use the same account as you, so this name does not show who acted.
**Compare:** $GITHUB_SERVER_URL/$repo/compare/${from}...${now}

**Commits, newest first**
\`\`\`text
${commits:-none}
\`\`\`

**Files changed: $count**
\`\`\`text
${files:-none}
\`\`\`

**Rule files on \`$WORK\` compared with \`$MAIN\`**
\`\`\`text
$(printf '%s\n' "$rules" | tr -d '`' | sed -n 1,60p)
\`\`\`

Close this issue once you have looked at it.

<!-- change-notice $MAIN $now -->
EOF
)
# The notice matters more than the assignment: try again without it.
gh api "repos/$repo/issues" -f title="$title" -f body="$body" -f "assignees[]=$NOTIFY" --jq .html_url ||
  gh api "repos/$repo/issues" -f title="$title" -f body="$body" --jq .html_url
