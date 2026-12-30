#!/usr/bin/env bash
# Compares the rule files of a commit with those on main.
# Usage: compare-rules.sh <main-ref> <ref> [<pull-request-head>]
# With a third argument, the result of merging that head into <ref> is compared.
# Exit code: 0 = identical, 1 = different, 2 = the comparison was not possible.
set -euo pipefail

stop() { echo "NOT CHECKED: $1"; exit 2; }

list=.github/checks/rule-files.txt
main=$(git rev-parse --verify --quiet "$1^{commit}") || stop "cannot find $1."
other=$(git rev-parse --verify --quiet "$2^{commit}") || stop "cannot find $2."

content=$(git show "$main:$list" 2>/dev/null) || stop "main has no $list."
mapfile -t rules < <(tr -d '\r' <<<"$content" | sed 's/[[:space:]]*$//' | grep -Ev '^(#|$)' || true)
[ "${#rules[@]}" -gt 0 ] || stop "$list on main names no files."

if [ -n "${3:-}" ]; then
  head=$(git rev-parse --verify --quiet "$3^{commit}") || stop "cannot find $3."
  tree=$(git merge-tree --write-tree "$other" "$head" 2>/dev/null) ||
    stop "the pull request conflicts with its target branch. Resolve the conflicts first."
  # A local commit that is never pushed, so that the rest works on one commit.
  other=$(git -c user.name=check -c user.email=check@invalid \
    commit-tree "$tree" -p "$other" -p "$head" -m "merge result")
fi

differs() { git --literal-pathspecs diff --no-renames --no-ext-diff --name-only "$@" -- "${rules[@]}"; }

all=$(differs "$main" "$other")
if [ -z "$all" ]; then
  echo "OK: the rule files match main (${main:0:7})."
  exit 0
fi

# Which side changed since the two last had a common commit?
changed="$all"
if base=$(git merge-base "$main" "$other"); then
  changed=$(comm -12 <(sort <<<"$all") <(differs "$base" "$other" | sort))
fi
behind=$(comm -23 <(sort <<<"$all") <(sort <<<"$changed"))

echo "DIFFERENT: the rule files do not match main (${main:0:7})."
if [ -n "$changed" ]; then
  echo
  echo "Changed outside main. Rule files change only through a pull request to main:"
  sed 's/^/  /' <<<"$changed"
fi
if [ -n "$behind" ]; then
  echo
  echo "Newer on main. This is expected after a rule change, until main has been merged into agent-main:"
  sed 's/^/  /' <<<"$behind"
fi
exit 1
