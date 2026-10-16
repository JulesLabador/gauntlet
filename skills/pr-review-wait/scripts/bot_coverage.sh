#!/usr/bin/env bash
# Which commits the review bots actually covered, checked against the PR's current head.
# Usage: bot_coverage.sh <PR number or URL> [--repo owner/repo] [--clone path]
set -uo pipefail
source "$(cd "$(dirname "$0")" && pwd)/lib.sh"

if [ $# -lt 1 ]; then
  echo "usage: $0 <PR number or URL> [--repo owner/repo] [--clone path]" >&2
  exit 2
fi

PR_ARG="$1"; shift
REPO_ARG=""
CLONE="."
while [ $# -gt 0 ]; do
  case "$1" in
    --repo)  REPO_ARG="$2"; shift 2 ;;
    --clone) CLONE="$2"; shift 2 ;;
    *) echo "unknown arg: $1" >&2; exit 2 ;;
  esac
done
resolve_pr_repo "$PR_ARG" "$REPO_ARG" || exit 2

# A reviewer's trial/quota notice is a bot review row at head with no findings, not coverage. It is
# matched by its known phrasings, whatever its length; a body naming its reviewed commit is a real review.
NOTICE_PHRASES='trial has ended|reactivate greptile|trial limit|credit limit|quota exceeded|out of credits'
NOTICE_JQ="(.body // \"\") as \$body | (\$body | test(\"Reviewed commit\")) or ((\$body | test(\"$NOTICE_PHRASES\"; \"i\")) | not)"
BOT_REVIEW_JQ="select(.user.login | test(\"$BOT_REGEX_JQ\")) | select($NOTICE_JQ)"

HEAD_OID=$(gh api "repos/$REPO/pulls/$PR" --jq '.head.sha' 2>/dev/null)
if [ -z "$HEAD_OID" ]; then
  echo "could not read the PR head sha — everything below would be meaningless" >&2
  exit 1
fi
echo "PR #$PR in $REPO"
echo "current head: $HEAD_OID"
echo

echo "===== CI AT HEAD ====="
# `gh pr checks` prints "no checks reported" when workflows never fired, which reads
# like a pass; 0 check-runs at head is NEVER RAN (common cause: a merge conflict).
CI_COUNT=$(gh api "repos/$REPO/commits/$HEAD_OID/check-runs" --jq '.total_count' 2>/dev/null || echo "ERR")
if [ "$CI_COUNT" = "ERR" ]; then
  echo "  UNKNOWN — the check-runs lookup failed. Not a zero, not a pass."
elif [ "$CI_COUNT" = "0" ]; then
  echo "  NEVER RAN — 0 check runs at head. This is not a pass."
else
  gh api "repos/$REPO/commits/$HEAD_OID/check-runs" --paginate \
    --jq '.check_runs[] | "  \(.name)\t\(.status)\t\(.conclusion // "-")"' | sort
fi
echo

echo "===== REVIEWS AT HEAD, BY AUTHOR ====="
# Replying to a thread via gh creates a human-authored review row at head, so oid
# equality alone matches your own reply; the verdict below filters to bot authors.
gh api "repos/$REPO/pulls/$PR/reviews" --paginate \
  --jq ".[] | select(.commit_id==\"$HEAD_OID\") | \"  \(.user.login)\t\(.state)\"" || echo "  (lookup failed)"
echo

echo "===== BOT REVIEWS (by commit oid; a trial/quota notice is not one) ====="
gh api "repos/$REPO/pulls/$PR/reviews" --paginate \
  --jq ".[] | $BOT_REVIEW_JQ | \"\(.user.login)\t\(.state)\t\(.commit_id)\"" \
  | sort -u | sed 's/^/  /' || echo "  (API call failed — this is not a zero)"
echo

echo "===== BOT VERDICT COMMENTS (clean passes live here) ====="
# A clean Codex pass is an issue comment saying "Reviewed commit: <sha>" — no review row.
gh api "repos/$REPO/issues/$PR/comments" --paginate \
  --jq ".[] | select(.user.login | test(\"$BOT_REGEX_JQ\")) | \"\(.user.login)\t\(.created_at)\t\(.body | capture(\"Reviewed commit:\\\\*{0,2}\\\\s*\`?(?<sha>[0-9a-f]{7,40})\") .sha // \"no-sha-in-body\")\"" \
  | sed 's/^/  /' || echo "  (none)"
echo

echo "===== VERDICT ====="
# Bots abbreviate the reviewed sha to whatever width they like (greptile writes 7, 9, 12
# or 40), so a fixed-width prefix compare misses them; match the recorded sha as a prefix
# of the head oid instead, with 7 chars as the floor for an unambiguous abbreviation.
count_head_matches() {
  awk -v head="$HEAD_OID" 'length($0) >= 7 && substr(head, 1, length($0)) == $0 { n++ } END { print n+0 }'
}
# Branches counted separately and named; a lookup that errors never counts as a negative.
if REVIEW_SHAS=$(gh api "repos/$REPO/pulls/$PR/reviews" --paginate \
    --jq ".[] | $BOT_REVIEW_JQ | .commit_id" 2>/dev/null); then
  REVIEW_HITS=$(printf '%s\n' "$REVIEW_SHAS" | count_head_matches)
else
  REVIEW_HITS="ERR"
fi
if COMMENT_SHAS=$(gh api "repos/$REPO/issues/$PR/comments" --paginate \
    --jq ".[] | select(.user.login | test(\"$BOT_REGEX_JQ\")) | .body | capture(\"Reviewed commit:\\\\*{0,2}\\\\s*\`?(?<sha>[0-9a-f]{7,40})\") .sha // empty" 2>/dev/null); then
  COMMENT_HITS=$(printf '%s\n' "$COMMENT_SHAS" | count_head_matches)
else
  COMMENT_HITS="ERR"
fi

if [ "$REVIEW_HITS" != "ERR" ] && [ "$REVIEW_HITS" -gt 0 ]; then
  echo "COVERED (review row) — a bot-authored review names the current head."
elif [ "$COMMENT_HITS" != "ERR" ] && [ "$COMMENT_HITS" -gt 0 ]; then
  echo "COVERED (issue comment) — a bot verdict comment names the current head."
  echo "  No review row at head. That is how Codex reports a clean pass, not a missing review."
elif [ "$REVIEW_HITS" = "ERR" ] || [ "$COMMENT_HITS" = "ERR" ]; then
  echo "UNKNOWN — a lookup failed (reviews=$REVIEW_HITS comments=$COMMENT_HITS). Not a negative; go look."
else
  echo "NOT COVERED — no bot review row and no bot verdict comment names $HEAD_OID."
  echo "Newest bot-reviewed commit still on the branch, and what sits above it:"
  git -C "$CLONE" log --oneline "$(
    gh api "repos/$REPO/pulls/$PR/reviews" --paginate \
      --jq "[.[] | $BOT_REVIEW_JQ | .commit_id] | last // empty"
  )..$HEAD_OID" 2>/dev/null | sed 's/^/  /' || echo "  (commits not in the local clone — fetch the branch, or pass --clone <path>)"
fi
