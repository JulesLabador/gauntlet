#!/usr/bin/env bash
# Unresolved bot review threads via paginated GraphQL (resolved state lives on the thread).
# Usage: list_bot_threads.sh <PR number or URL> [--repo owner/repo] [--counts]

set -uo pipefail
source "$(cd "$(dirname "$0")" && pwd)/lib.sh"

if [ $# -lt 1 ]; then
  echo "usage: $0 <PR number or URL> [--repo owner/repo] [--counts]" >&2
  exit 2
fi

PR_ARG="$1"; shift
REPO_ARG=""
COUNTS=0
while [ $# -gt 0 ]; do
  case "$1" in
    --repo)   REPO_ARG="$2"; shift 2 ;;
    --counts) COUNTS=1; shift ;;
    *) echo "unknown arg: $1" >&2; exit 2 ;;
  esac
done
resolve_pr_repo "$PR_ARG" "$REPO_ARG" || exit 2

OWNER="${REPO%%/*}"
NAME="${REPO##*/}"

# --paginate follows pageInfo; without it >100 threads silently truncate.
RAW=$(gh api graphql --paginate -f query='
query($owner:String!, $name:String!, $pr:Int!, $endCursor:String) {
  repository(owner:$owner, name:$name) {
    pullRequest(number:$pr) {
      reviewThreads(first:50, after:$endCursor) {
        pageInfo { hasNextPage endCursor }
        nodes {
          id
          isResolved
          isOutdated
          comments(first:50) {
            nodes { databaseId author { login __typename } path line originalLine body }
          }
        }
      }
    }
  }
}' -F owner="$OWNER" -F name="$NAME" -F pr="$PR" 2>/dev/null)

if [ -z "$RAW" ]; then
  echo "UNKNOWN — the GraphQL thread lookup failed; this is not \"zero threads\"." >&2
  exit 1
fi

# A thread is a bot thread when its FIRST comment is bot-authored; later human
# replies must not exclude it.
THREADS=$(jq -s --arg re "$BOT_REGEX_GRAPHQL" '
  [.[].data.repository.pullRequest.reviewThreads.nodes[]]
  | map(select(
      (.isResolved | not)
      and ((.comments.nodes[0].author.__typename // "") == "Bot")
      and ((.comments.nodes[0].author.login // "") | test($re))
    ))
' <<<"$RAW")

# Bot-authored threads whose login is off the roster. A roster goes stale whenever a
# reviewer changes App identity, and filtering it to zero reads as "nothing to answer".
UNKNOWN=$(jq -s --arg re "$BOT_REGEX_GRAPHQL" '
  [.[].data.repository.pullRequest.reviewThreads.nodes[]]
  | map(select(
      (.isResolved | not)
      and ((.comments.nodes[0].author.__typename // "") == "Bot")
      and (((.comments.nodes[0].author.login // "") | test($re)) | not)
    ))
' <<<"$RAW")

print_unknown() {
  jq -r '
    if length == 0 then empty else
      (group_by(.comments.nodes[0].author.login)
       | map("  \(.[0].comments.nodes[0].author.login)  unresolved=\(length)   <-- OFF-ROSTER, add to lib.sh")
       | join("\n"))
    end
  ' <<<"$UNKNOWN"
}

if [ "$COUNTS" -eq 1 ]; then
  jq -r '
    group_by(.comments.nodes[0].author.login)
    | map("  \(.[0].comments.nodes[0].author.login)  unresolved=\(length)")
    | if length == 0 then "  (no unresolved threads from rostered bots)" else join("\n") end
  ' <<<"$THREADS"
  print_unknown
  exit 0
fi

jq -r '
  if length == 0 then "(no unresolved threads from rostered bots)" else
    .[] | "=== THREAD \(.id)  outdated=\(.isOutdated)\nauthor=\(.comments.nodes[0].author.login)  path=\(.comments.nodes[0].path // "?"):\(.comments.nodes[0].line // .comments.nodes[0].originalLine // "?")  reply_to_databaseId=\(.comments.nodes[0].databaseId)\n\(.comments.nodes[0].body)\n"
  end
' <<<"$THREADS"

if [ -n "$(print_unknown)" ]; then
  echo "===== OFF-ROSTER BOT THREADS (unanswered, and invisible to --counts until lib.sh lists them) ====="
  jq -r '
    .[] | "=== THREAD \(.id)  outdated=\(.isOutdated)\nauthor=\(.comments.nodes[0].author.login)  path=\(.comments.nodes[0].path // "?"):\(.comments.nodes[0].line // .comments.nodes[0].originalLine // "?")  reply_to_databaseId=\(.comments.nodes[0].databaseId)\n\(.comments.nodes[0].body)\n"
  ' <<<"$UNKNOWN"
fi
