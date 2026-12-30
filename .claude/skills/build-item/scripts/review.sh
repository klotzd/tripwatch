#!/usr/bin/env bash
# Prepares everything the reviewers get, so that the Builder adds nothing to it.
# Run it from anywhere in the repository. The Builder commits first.
#   review.sh B-001 plan <file>              tasks for the review of a plan
#   review.sh B-001 first                    tasks for the review of the change
#   review.sh B-001 fixes [product]          task for the check of the fixes
#   review.sh B-001 dispute M-002/F-03 ...   task for the Verifier
#   review.sh B-001 log                      adds new messages to team/log/B-001.md
# Works in /tmp/B-001. Files ending in -private.md never get into the log.
set -euo pipefail
trap 'echo "review.sh failed in line $LINENO. Stop and report it." >&2' ERR
stop() { echo "$1" >&2; exit 1; }
item=${1:-} what=${2:-}; shift $(($# < 2 ? $# : 2))
[[ $item =~ ^B-[0-9]+$ ]] || stop "Name the item first, such as B-001."
cd "$(git rev-parse --show-toplevel)"
top=/tmp/$item messages=/tmp/$item/messages log=team/log/$item.md
mkdir -p "$messages"

# If /tmp was lost, take the messages back from the log.
if [ -z "$(ls -A "$messages")" ] && [ -f "$log" ]; then
  awk -v dir="$messages/" '/^<!-- M-[0-9]+-[a-z-]+\.md -->$/ { file = dir $2; next } /^<!-- end -->$/ { file = "" } file { print > file }' "$log"
fi

if [ "$what" = log ]; then
  for file in "$messages"/M-*-task-*.md; do
    [ -e "$file" ] || stop "No messages yet."
    answer=$(sed -n 's/^Expected: .* \(\/tmp\/[^ ]*\)$/\1/p' "$file")
    [ -s "$answer" ] || stop "No answer yet to ${file##*/}: $answer"
  done
  mkdir -p team/log
  [ -f "$log" ] || echo "# Log: $item" > "$log"
  for file in "$messages"/M-*.md; do
    name=${file##*/}
    case $name in *-private.md) echo "Not logged: $name"; continue ;; esac
    grep -qxF "<!-- $name -->" "$log" || { echo; echo "<!-- $name -->"; cat "$file"; echo; echo "<!-- end -->"; } >> "$log"
  done
  echo "Saved: $log"; exit 0
fi

[ -z "$(git status --porcelain)" ] || stop "Commit your work first."
base=$(git merge-base origin/agent-main HEAD) commit=$(git rev-parse HEAD)
entry=$(git show "HEAD:team/BACKLOG.md" | awk -v h="## $item:" '/^## / { on = (index($0, h) == 1) } on && !/^Level:/')
[ -n "$entry" ] || stop "$item is not in team/BACKLOG.md."
# The commit named in the last review task of the finished change.
tasks=$(cat "$messages"/M-*-task-code-reviewer.md 2>/dev/null || true)
last=$(sed -n 's/^Refers to: .*, commit \([0-9a-f]\{40\}\) (change).*/\1/p' <<<"$tasks" | tail -1)
rounds=$(grep -c '(change)' <<<"$tasks" || true)

# A copy of the code without the records that hold the author's side.
n=1; while [ -e "$top/copy-$n" ]; do n=$((n + 1)); done
copy=$top/copy-$n
code=(. ':!team/log' ':!team/STATUS.md' ':!team/BACKLOG.md')
export_to() { # commit, folder
  mkdir -p "$2"
  GIT_INDEX_FILE=$top/index git read-tree "$1"
  GIT_INDEX_FILE=$top/index git ls-files -z -- "${code[@]}" |
    GIT_INDEX_FILE=$top/index git checkout-index -z --stdin --prefix="$2/"
}

task() { # role, kind, text
  local last_number number answer
  last_number=$(ls "$messages" | sed -n 's/^M-0*\([0-9]*\)-.*/\1/p' | sort -n | tail -1)
  number=$((${last_number:-0} + 1))
  if ls "$messages" | grep -q "^M-$(printf %03d "$((number - 1))")-task-"; then number=$((number + 1)); fi
  answer=$messages/M-$(printf %03d $((number + 1)))-answer-$1.md
  file=$messages/M-$(printf %03d "$number")-task-$1.md
  cat > "$file" <<EOF
M-$(printf %03d "$number") | from Builder > to $1 | $(date -u +%F) | $item
Type:       task
Refers to:  SPEC.md, $(sed -n 's/^Version \([^ |]*\).*/version \1/p' SPEC.md | head -1), commit $commit ($2)
Authority:  the approved spec
Content:    $3
The code, the spec and the rules are in $copy/after/, the state before the item in $copy/before/, the difference in $copy/change.diff.

$entry

Expected:   your answer in the file $answer
EOF
  echo "Start $1 with: $file"
}

prepare() {
  export_to "$base" "$copy/before"; export_to "$commit" "$copy/after"
  git diff "$base" "$commit" -- "${code[@]}" > "$copy/change.diff"
}

light=$(grep -cE '^Status:.*Review: light' <<<"$entry" || true)
case $what in
  plan)
    [ -s "${1:-}" ] || stop "Name the file with the plan."
    prepare
    text="Review this plan. Nothing has been built yet."$'\n\n'"$(cat "$1")"$'\n'
    task code-reviewer plan "$text"; task product-critic plan "$text" ;;
  first)
    [ "$rounds" = 0 ] || stop "The change was reviewed already. Use: fixes"
    prepare
    task code-reviewer change "Review the finished change."
    [ "$light" != 0 ] || task product-critic change "Review the finished change." ;;
  fixes)
    [ -n "$last" ] || stop "There was no first review yet."
    [ "$rounds" -lt 3 ] || stop "Three reviews are the limit. Stop and report."
    prepare
    git diff "$last" "$commit" -- "${code[@]}" > "$copy/fixes.diff"
    earlier=$(ls "$messages"/M-*-answer-*.md)
    text="Check the fixes. What changed since the last review is in $copy/fixes.diff. Earlier answers:"$'\n'"$earlier"
    task code-reviewer change "$text"
    [ "${1:-}" != product ] || task product-critic change "$text" ;;
  dispute)
    [ $# -gt 0 ] || stop "Name the disputed findings, such as M-002/F-03."
    list=""
    for ref in "$@"; do
      found=$(grep -l "^[*# ]*${ref#*/} " "$messages/${ref%/*}"-answer-*.md 2>/dev/null | head -1) || true
      [ -n "$found" ] || stop "No such finding: $ref"
      list+=$'\n'"- ${ref#*/} in $found"
    done
    commit=${last:-$commit} # the code the finding is about
    base=$(git merge-base origin/agent-main "$commit")
    prepare
    task verifier disputed "Give a verdict on these findings:$list" ;;
  *) stop "Say what to prepare: plan, first, fixes, dispute or log." ;;
esac
