#!/usr/bin/env bash
# Checks that a merge into main names the owner's approval, and that it fits.
# Usage: check-approval.sh <commit> <pull-request-number or ""> <ref with DECISIONS.md> <main-ref>
# The entry names the pull request and the exact version (commit) the owner approved.
# Prints one line. Exit code: 0 = fits, or older than this rule; 1 = alarm.
# It finds missing and mismatched approvals. It cannot tell a false entry in
# DECISIONS.md from a true one, because agents can write to that file.
set -euo pipefail

# The last commit on main before the rule on exact versions. It and all earlier ones are exempt.
start=${APPROVAL_START:-06dce3c6a49bbdfec760374ddf8aa8d07c889a27}
commit=$(git rev-parse --verify "$1^{commit}") pr=$2 decisions=$3 main=$4

alarm() { echo "ALARM: $1"; exit 1; }
tag() { git log -1 --format=%B "$2" | tr -d '\r' | sed -nE "s/^$1:[[:space:]]*(.*[^[:space:]])[[:space:]]*$/\1/p"; }

if git merge-base --is-ancestor "$commit" "$start" 2>/dev/null; then
  echo "Not checked: older than the rule on approval tags."
  exit 0
fi

by=$(tag Merged-by "$commit") id=$(tag Approval "$commit")
if [ -z "$by$id" ]; then
  alarm "no agent tag. If you merged this yourself, all is well. If not, an agent merged it without naming your approval: tell the Lead."
fi
[ "$by" = agent ] && [[ "$id" =~ ^D-[0-9]{3,}$ ]] ||
  alarm "the agent tag is incomplete or wrong. It must have one line \"Merged-by: agent\" and one line \"Approval: D-xxx\"."

list=team/APPROVALS.md
file=$(git show "$decisions:$list" 2>/dev/null) || alarm "$list could not be read, so $id was not checked."
# The entry runs from its heading to the next heading.
entry=$(tr -d '\r' <<<"$file" | awk -v h="## $id:" '/^#/ { on = (index($0, h) == 1) } on')
[ -n "$entry" ] || alarm "$id does not exist in $list."
[ "$(grep -c '^## ' <<<"$entry")" = 1 ] || alarm "$id appears more than once in $list."
grep -qE '^[0-9-]+ \| Decided by the owner \| Status: valid' <<<"$entry" || alarm "$id is not a valid decision by the owner."

# Only a line of its own counts, such as "- **Merge:** PR 17". Text is not searched.
approved=$(sed -nE 's/^(- \*\*)?Merge:(\*\*)?[[:space:]]+PR ([0-9]+)[[:space:]]*$/\3/p' <<<"$entry")
[ -n "$approved" ] || alarm "$id does not approve a merge. It has no line \"Merge: PR <number>\"."
[[ "$approved" =~ ^[0-9]+$ ]] || alarm "$id names more than one pull request."
[ -n "$pr" ] || alarm "$id approves PR $approved, but this change came without a pull request."
[ "$approved" = "$pr" ] || alarm "$id approves PR $approved, not PR $pr."

version=$(sed -nE 's/^(- \*\*)?Commit:(\*\*)?[[:space:]]+([^[:space:]].*)$/\3/p' <<<"$entry" | sed 's/[[:space:]]*$//')
[ -n "$version" ] || alarm "$id does not name the approved version. It has no line \"Commit: <40 characters>\"."
[[ "$version" =~ ^[0-9a-f]{40}$ ]] || alarm "$id must name exactly one version, with all 40 characters."
read -r -a parents <<<"$(git log -1 --format=%P "$commit")"
[ "${#parents[@]}" = 2 ] || alarm "PR $pr was not merged with a merge commit, so the approved version cannot be checked."
[ "${parents[1]}" = "$version" ] || alarm "$id approves version ${version:0:7}, but ${parents[1]:0:7} was merged."
plain=$(git merge-tree --write-tree "${parents[0]}" "${parents[1]}" 2>/dev/null) || plain=conflict
[ "$plain" = "$(git rev-parse "$commit^{tree}")" ] || alarm "the merge of PR $pr contains changes that are not in the approved version."

while read -r other; do
  [ "$other" != "$commit" ] || continue
  if grep -qx "$id" < <(tag Approval "$other"); then alarm "$id was already used for the merge ${other:0:7}."; fi
done < <(git rev-list --first-parent "$main")

echo "OK: $id approves PR $pr in version ${version:0:7}."
