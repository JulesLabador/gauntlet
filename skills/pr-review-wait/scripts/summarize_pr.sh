#!/usr/bin/env bash
# Failed CI checks + per-bot comment counts + unresolved-thread counts; never waits.
# Usage: summarize_pr.sh <PR number or URL> [--repo owner/repo]

set -uo pipefail
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
source "$SCRIPT_DIR/lib.sh"

if [ $# -lt 1 ]; then
  echo "usage: $0 <PR number or URL> [--repo owner/repo]" >&2
  exit 2
fi

PR_ARG="$1"; shift
REPO_ARG=""
while [ $# -gt 0 ]; do
  case "$1" in
    --repo)
      if [ $# -lt 2 ]; then echo "--repo needs a value (owner/repo)" >&2; exit 2; fi
      REPO_ARG="$2"; shift 2 ;;
    *) echo "unknown arg: $1" >&2; exit 2 ;;
  esac
done
resolve_pr_repo "$PR_ARG" "$REPO_ARG" || exit 2

echo "===== PR #$PR in $REPO ====="
if ! gh pr view "$PR" --repo "$REPO" --json title,state,url --jq '"\(.state)  \(.title)\n\(.url)"' 2>/dev/null; then
  echo "!! COULD NOT READ PR #$PR in $REPO — wrong number, no access, or auth/network failure."
  echo "   Everything below is about a PR that may not exist; do not read it as status."
fi
echo

echo "===== CI CHECKS ====="
CHECKS=$(gh pr checks "$PR" --repo "$REPO" --json name,state,link 2>/dev/null)
# gh exits 1 both for "a check failed" and for auth/network failure, so the exit
# code cannot separate them; only the payload can, and it must be a JSON array.
CHECKS_READABLE=0
if jq -e 'type == "array"' >/dev/null 2>&1 <<<"$CHECKS"; then
  CHECKS_READABLE=1
fi

if [ "$CHECKS_READABLE" -eq 1 ]; then
  # Rendered from the same payload as the sections below; a second gh call could disagree with them.
  jq -e 'length > 0' >/dev/null 2>&1 <<<"$CHECKS" \
    && jq -r '.[] | "  [\(.state)] \(.name)"' <<<"$CHECKS" \
    || echo "(no checks reported — none configured, or CI NEVER RAN: a conflicting PR gets no merge ref and runs no Actions)"
else
  echo "!! COULD NOT READ CHECKS (auth, network, or rate limit). Status is UNKNOWN — not clean."
fi
echo

# Only these two sets are named; anything else — including a state gh adds later —
# counts as non-passing, so an unrecognized state can never read as clean.
JQ_BUCKETS='
  def passing: ["SUCCESS","SKIPPED","NEUTRAL"];
  def running: ["PENDING","QUEUED","IN_PROGRESS","WAITING","REQUESTED","EXPECTED"];
'

echo "===== FAILED / NON-PASSING CHECKS ====="
if [ "$CHECKS_READABLE" -eq 1 ]; then
  jq -r "$JQ_BUCKETS"'
    [.[] | select((.state | IN(passing[]) or IN(running[])) | not)]
    | if length == 0 then "(none)"
      else map("[\(.state)] \(.name) -- \(.link)") | join("\n")
      end
  ' <<<"$CHECKS"
else
  echo "UNKNOWN — the check lookup failed above, so this is not a clean result."
fi
echo

echo "===== STILL RUNNING ====="
if [ "$CHECKS_READABLE" -eq 1 ]; then
  jq -r "$JQ_BUCKETS"'
    [.[] | select(.state | IN(running[]))]
    | if length == 0 then "(none — every check has reported)"
      else "\(length) check(s) have not reported yet; a clean list above does NOT mean green:\n"
           + (map("  [\(.state)] \(.name)") | join("\n"))
      end
  ' <<<"$CHECKS"
else
  echo "UNKNOWN — could not read checks."
fi
echo

# Fails non-zero rather than echoing an unconfirmed 0; --paginate emits one length per page, so sum them.
api_count() {
  local path="$1" login="$2" pages
  pages=$(gh api "$path" --paginate --jq "[.[] | select(.user.login==\"$login\")] | length" 2>/dev/null) || return 1
  # Must hold at least one digit: gh can exit 0 with no output, and an empty
  # string would otherwise sum to a 0 indistinguishable from a real zero.
  [[ "$pages" =~ ^[[:space:]]*[0-9]+[0-9[:space:]]*$ ]] || return 1
  awk '{s+=$1} END {print s+0}' <<<"$pages"
}

bot_count() {
  local login="$1" label
  label=$(bot_label "$login")
  local issue review inline total
  issue=$(api_count "repos/$REPO/issues/$PR/comments" "$login") || issue=""
  review=$(api_count "repos/$REPO/pulls/$PR/reviews" "$login") || review=""
  inline=$(api_count "repos/$REPO/pulls/$PR/comments" "$login") || inline=""
  if [ -z "$issue" ] || [ -z "$review" ] || [ -z "$inline" ]; then
    printf "  %-9s (%-30s) UNKNOWN — an API call failed; this is not a zero\n" "$label" "$login"
    return
  fi
  total=$((issue + review + inline))
  printf "  %-9s (%-30s) total=%d  issue=%d  reviews=%d  inline=%d\n" "$label" "$login" "$total" "$issue" "$review" "$inline"
}

# A login-keyed count reads zero straight through a review posted under a fallback
# identity, so the greptile-style review is also counted by its body marker.
marker_count() {
  local label="$1" marker="$2" pages
  pages=$(gh api "repos/$REPO/issues/$PR/comments" --paginate \
    --jq "[.[] | select((.body // \"\") | contains(\"$marker\"))] | length" 2>/dev/null) || {
    printf "  %-9s (%-30s) UNKNOWN — an API call failed; this is not a zero\n" "$label" "body marker"
    return
  }
  [[ "$pages" =~ ^[[:space:]]*[0-9]+[0-9[:space:]]*$ ]] || {
    printf "  %-9s (%-30s) UNKNOWN — an API call failed; this is not a zero\n" "$label" "body marker"
    return
  }
  printf "  %-9s (%-30s) issue=%d\n" "$label" "$marker" "$(awk '{s+=$1} END {print s+0}' <<<"$pages")"
}

echo "===== REVIEW-BOT COMMENT COUNTS (whole PR lifetime, not just at head) ====="
for login in "${BOT_LOGINS[@]}"; do
  bot_count "$login"
done
marker_count "greptile-style" "$GREPTILE_STYLE_MARKER"
marker_count "grep-gpt" "$GREPTILE_GPT_MARKER"
echo

# Catch-all so "the named bots are clean" can never mean "nobody reviewed": a bot this
# roster doesn't know by name still shows up here.
echo "===== OTHER BOT AUTHORS (not counted above — check before calling a round clean) ====="
ROSTERED=()
for login in "${BOT_LOGINS[@]}"; do ROSTERED+=(-e "$login"); done
AUTHORS=""
CENSUS_OK=1
for path in "issues/$PR/comments" "pulls/$PR/reviews" "pulls/$PR/comments"; do
  # A dropped call must not silently shrink the list — that is the exact hidden-review
  # failure this section exists to catch.
  page=$(gh api "repos/$REPO/$path" --paginate --jq '.[] | .user.login' 2>/dev/null) || { CENSUS_OK=0; continue; }
  AUTHORS+="$page"$'\n'
done
if [ "$CENSUS_OK" -eq 0 ]; then
  echo "  UNKNOWN — a surface lookup failed; this is not \"no other bots\". Go look yourself."
fi
grep -F '[bot]' <<<"$AUTHORS" \
  | grep -vxF "${ROSTERED[@]}" \
  | sort | uniq -c | sort -rn \
  | awk 'NR==1{seen=1} {printf "  %s  x%s\n", $2, $1} END {if (!seen) print "  (none seen on the surfaces that answered)"}'
echo

echo "===== UNRESOLVED BOT THREADS ====="
if ! "$SCRIPT_DIR/list_bot_threads.sh" "$PR" --repo "$REPO" --counts; then
  echo "  UNKNOWN — the thread lookup failed; this is not \"zero threads\"."
fi
echo

echo "===== NEXT STEPS ====="
echo "Coverage vs the current head (did any bot review THIS commit?):"
echo "  $SCRIPT_DIR/bot_coverage.sh $PR --repo $REPO"
echo "Unresolved thread bodies (for the fix loop):"
echo "  $SCRIPT_DIR/list_bot_threads.sh $PR --repo $REPO"
echo "All comment bodies from one or all bots:"
echo "  $SCRIPT_DIR/fetch_pr_bot_comments.sh $PR --repo $REPO [--bot codex|claude|greptile|cursor|all]"
