#!/usr/bin/env bash
# Dump full bodies of review-bot comments across all three surfaces: issue, reviews, inline.
# Usage: fetch_pr_bot_comments.sh <PR number or URL> [--repo owner/repo] [--bot codex|claude|greptile|cursor|all|<login>]

set -uo pipefail
source "$(cd "$(dirname "$0")" && pwd)/lib.sh"

if [ $# -lt 1 ]; then
  echo "usage: $0 <PR number or URL> [--repo owner/repo] [--bot codex|claude|greptile|cursor|all|<login>]" >&2
  exit 2
fi

PR_ARG="$1"; shift
REPO_ARG=""
BOT="all"
while [ $# -gt 0 ]; do
  case "$1" in
    --repo) REPO_ARG="$2"; shift 2 ;;
    --bot)  BOT="$2";  shift 2 ;;
    *) echo "unknown arg: $1" >&2; exit 2 ;;
  esac
done
resolve_pr_repo "$PR_ARG" "$REPO_ARG" || exit 2

case "$BOT" in
  all)      LOGINS=("${BOT_LOGINS[@]}") ;;
  *"[bot]") LOGINS=("$BOT") ;;   # any literal login, for bots the roster doesn't know yet
  *)
    # Aliases resolve through lib.sh's bot_label rather than a second copy of the
    # roster, so a reviewer running two App identities returns both.
    [ "$BOT" = "chatgpt" ] && BOT="codex"
    LOGINS=()
    for login in "${BOT_LOGINS[@]}"; do
      [ "$(bot_label "$login")" = "$BOT" ] && LOGINS+=("$login")
    done
    if [ ${#LOGINS[@]} -eq 0 ]; then
      known=$(for l in "${BOT_LOGINS[@]}"; do bot_label "$l"; done | sort -u | paste -sd'|' -)
      echo "unknown --bot $BOT (use $known|all, or a literal *[bot] login)" >&2
      exit 2
    fi
    ;;
esac

for login in "${LOGINS[@]}"; do
  echo "############################################################"
  echo "# $login"
  echo "############################################################"
  echo
  echo "----- ISSUE (top-level) COMMENTS -----"
  gh api "repos/$REPO/issues/$PR/comments" --paginate \
    --jq ".[] | select(.user.login==\"$login\") | \"\n--- \(.html_url) (\(.created_at)) ---\n\(.body)\n\"" 2>/dev/null \
    || echo "!! lookup failed — UNKNOWN, not empty"
  echo
  echo "----- REVIEWS -----"
  gh api "repos/$REPO/pulls/$PR/reviews" --paginate \
    --jq ".[] | select(.user.login==\"$login\") | \"\n--- \(.html_url) (\(.submitted_at)) state=\(.state) commit=\(.commit_id) ---\n\(.body)\n\"" 2>/dev/null \
    || echo "!! lookup failed — UNKNOWN, not empty"
  echo
  echo "----- INLINE REVIEW COMMENTS -----"
  gh api "repos/$REPO/pulls/$PR/comments" --paginate \
    --jq ".[] | select(.user.login==\"$login\") | \"\n--- \(.html_url) \(.path):\(.line // .original_line // \"?\") id=\(.id) ---\n\(.body)\n\"" 2>/dev/null \
    || echo "!! lookup failed — UNKNOWN, not empty"
  echo
done
