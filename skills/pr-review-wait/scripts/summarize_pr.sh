#!/usr/bin/env bash
# Failed, passing and still-running CI checks; never waits.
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

echo "===== NEXT STEP ====="
echo "Merge-readiness gate (CI green, every review thread answered):"
echo "  $SCRIPT_DIR/ready_block.sh $PR --repo $REPO"
