#!/usr/bin/env bash
# Merge a PR only when it is safe: CI green on the reviewed commit, reviewed by another agent, no human decision pending.
# Usage: scripts/pr-merge.sh [pr-number]   (default: the PR of the current branch)
set -euo pipefail
pr="${1:-}"

read -r num st draft sha <<<"$(gh pr view $pr --json number,state,isDraft,headRefOid --jq '"\(.number) \(.state) \(.isDraft) \(.headRefOid)"')"
[[ "$st" == "OPEN" ]]     || { echo "PR #$num is $st, nothing to merge."; exit 1; }
[[ "$draft" == "false" ]] || { echo "PR #$num is a draft."; exit 1; }

labels=$(gh pr view "$num" --json labels --jq '.labels[].name')
if grep -qx "needs Aleksi" <<<"$labels"; then echo "PR #$num is labelled 'needs Aleksi': Aleksi merges it."; exit 2; fi
grep -qx "review: passed" <<<"$labels" || { echo "PR #$num has no 'review: passed' label: get the reviewer agent to review it (again, if commits were pushed after the review)."; exit 1; }

# Checks can take a few seconds to register after a push.
checks(){ gh pr checks "$num" 2>&1 || true; }
for _ in {1..12}; do
  grep -q "no checks reported" <<<"$(checks)" || break
  sleep 10
done
if grep -q "no checks reported" <<<"$(checks)"; then
  echo "PR #$num has no CI checks: CI must run on pull_request before anything merges."; exit 1
fi

echo "Waiting for CI on PR #$num (${sha:0:7})…"
gh pr checks "$num" --watch --fail-fast --interval 15 || { echo "CI failed on PR #$num: fix it, do not merge."; exit 1; }

# GitHub computes mergeability lazily (UNKNOWN right after another merge): give it up to a minute.
for _ in {1..12}; do
  mergeable=$(gh pr view "$num" --json mergeable --jq .mergeable)
  [[ "$mergeable" != "UNKNOWN" ]] && break
  sleep 5
done
case "$mergeable" in
  CONFLICTING) echo "PR #$num conflicts with main: rebase on origin/main, push, get it reviewed again."; exit 1;;
  UNKNOWN) echo "GitHub still hasn't computed mergeability for PR #$num: run again shortly."; exit 1;;
esac

# The review label may have been removed while CI ran (review-reset on a new push): check again right before merging.
gh pr view "$num" --json labels --jq '.labels[].name' | grep -qx "review: passed" \
  || { echo "PR #$num lost 'review: passed' while waiting (new commits?): get it reviewed again."; exit 1; }
gh pr view "$num" --json labels --jq '.labels[].name' | grep -qx "needs Aleksi" && { echo "PR #$num is now labelled 'needs Aleksi': Aleksi merges it."; exit 2; }

# --match-head-commit: refuse if anything was pushed after the commit that was reviewed and tested.
gh pr merge "$num" --squash --delete-branch --match-head-commit "$sha"
echo "Merged PR #$num."
