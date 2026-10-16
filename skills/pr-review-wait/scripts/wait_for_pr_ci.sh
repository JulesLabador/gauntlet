#!/usr/bin/env bash
# Block until PR CI completes, then print the summary. Run with run_in_background=true.
# Usage: wait_for_pr_ci.sh <PR number or URL> [--repo owner/repo] [--interval seconds]

set -uo pipefail
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
source "$SCRIPT_DIR/lib.sh"

if [ $# -lt 1 ]; then
  echo "usage: $0 <PR number or URL> [--repo owner/repo] [--interval seconds]" >&2
  exit 2
fi

PR_ARG="$1"; shift
REPO_ARG=""
INTERVAL=15
while [ $# -gt 0 ]; do
  case "$1" in
    --repo)     REPO_ARG="$2"; shift 2 ;;
    --interval) INTERVAL="$2"; shift 2 ;;
    *) echo "unknown arg: $1" >&2; exit 2 ;;
  esac
done
resolve_pr_repo "$PR_ARG" "$REPO_ARG" || exit 2

# `gh pr checks --watch` exits instantly when zero checks exist, which used to print
# "CI finished" for CI that NEVER STARTED. Wait for the first check-run to register.
HEAD_OID=$(gh api "repos/$REPO/pulls/$PR" --jq '.head.sha' 2>/dev/null || true)
if [ -n "$HEAD_OID" ]; then
  DEADLINE=$((SECONDS + 180))
  while :; do
    CI_COUNT=$(gh api "repos/$REPO/commits/$HEAD_OID/check-runs" --jq '.total_count' 2>/dev/null || echo "")
    [ -n "$CI_COUNT" ] && [ "$CI_COUNT" != "0" ] && break
    if [ $SECONDS -ge $DEADLINE ]; then
      echo "[pr-review-wait] NEVER RAN — 0 check runs at head $HEAD_OID after 180s."
      echo "[pr-review-wait] Common cause: a merge conflict (no merge ref => no Actions). This is NOT a pass."
      break
    fi
    sleep "$INTERVAL"
  done
fi

echo "[pr-review-wait] PR #$PR in $REPO — waiting for CI to finish (polling every ${INTERVAL}s)..."
# A watch can end while a check still runs: a duplicate run shadows it in gh's
# latest-per-name view, or a transient API error aborts it — so re-check and re-watch.
REWATCH=0
LOOKUP_FAILS=0
while :; do
  gh pr checks "$PR" --repo "$REPO" --watch --interval "$INTERVAL" >/dev/null 2>&1
  WATCH_RC=$?
  echo "[pr-review-wait] gh pr checks --watch exited $WATCH_RC."

  # A lookup that fails is UNKNOWN, never "nothing pending" — retry it rather than
  # falling through to a summary that would read as a finished run.
  if ! HEAD_OID=$(gh api "repos/$REPO/pulls/$PR" --jq '.head.sha' 2>/dev/null) \
     || [ -z "$HEAD_OID" ] \
     || ! RUNS=$(gh api "repos/$REPO/commits/$HEAD_OID/check-runs?filter=all" --paginate \
                   --jq '.check_runs[] | select(.status != "completed") | .name' 2>/dev/null); then
    LOOKUP_FAILS=$((LOOKUP_FAILS + 1))
    if [ "$LOOKUP_FAILS" -gt 5 ]; then
      echo "[pr-review-wait] the check lookup failed $LOOKUP_FAILS times — CI state is UNKNOWN, not finished; the summary below is not evidence that the run ended."
      break
    fi
    echo "[pr-review-wait] check lookup failed ($LOOKUP_FAILS/5) — UNKNOWN, not zero; retrying in ${INTERVAL}s."
    sleep "$INTERVAL"
    continue
  fi
  LOOKUP_FAILS=0

  PENDING=$(printf '%s\n' "$RUNS" | sort -u | tr '\n' ' ')
  [ -n "${PENDING// /}" ] || break
  REWATCH=$((REWATCH + 1))
  if [ "$REWATCH" -gt 40 ]; then
    echo "[pr-review-wait] still non-terminal after 40 re-watches ($PENDING) — giving up on waiting; summary below reflects a LIVE run."
    break
  fi
  echo "[pr-review-wait] watch exited but still non-terminal: ${PENDING}— re-entering watch ($REWATCH)."
  sleep "$INTERVAL"
done
echo

exec "$SCRIPT_DIR/summarize_pr.sh" "$PR" --repo "$REPO"
