#!/usr/bin/env bash
# ready_block.sh <PR|URL> [--repo owner/repo] [--expect-head <sha>] — print the
# fixed merge-readiness block pinned to the fresh head SHA. Exit: 0 ready · 1 not · 2 error.

set -uo pipefail
source "$(cd "$(dirname "$0")" && pwd)/lib.sh"

if [ $# -lt 1 ]; then
  echo "usage: $0 <PR number or URL> [--repo owner/repo] [--expect-head <sha>]" >&2
  exit 2
fi

PR_ARG="$1"; shift
REPO_ARG=""
EXPECT_HEAD=""
while [ $# -gt 0 ]; do
  case "$1" in
    --repo)        REPO_ARG="$2"; shift 2 ;;
    --expect-head) EXPECT_HEAD="$2"; shift 2 ;;
    *) echo "unknown arg: $1" >&2; exit 2 ;;
  esac
done
resolve_pr_repo "$PR_ARG" "$REPO_ARG" || exit 2

NOT_READY=0

# ---- line 1: head SHA, fetched fresh -----------------------------------------
PR_META=$(gh pr view "$PR" --repo "$REPO" --json headRefOid,headRefName,state 2>/dev/null)
HEAD_OID=$(jq -r '.headRefOid // empty' <<<"$PR_META")
HEAD_REF=$(jq -r '.headRefName // empty' <<<"$PR_META")
PR_STATE=$(jq -r '.state // empty' <<<"$PR_META")
if [ -z "$HEAD_OID" ]; then
  echo "ready-block PR #$PR in $REPO: NOT READY — could not fetch the PR head from GitHub; nothing below can be trusted"
  exit 2
fi

HEAD_LINE="ready-block PR #$PR @ ${HEAD_OID:0:9} (verified current head)"
if [ "$PR_STATE" != "OPEN" ]; then
  HEAD_LINE="ready-block PR #$PR @ ${HEAD_OID:0:9} NOT READY: PR state is $PR_STATE, not OPEN — it cannot be merged, and the checks below are history"
  NOT_READY=1
elif [ -n "$EXPECT_HEAD" ] && [[ "$HEAD_OID" != "$EXPECT_HEAD"* ]]; then
  HEAD_LINE="ready-block PR #$PR @ ${HEAD_OID:0:9} NOT READY: claimed head ${EXPECT_HEAD:0:9} is not the PR's current head — re-verify everything against ${HEAD_OID:0:9}"
  NOT_READY=1
elif [ -z "$EXPECT_HEAD" ] && git rev-parse --git-dir >/dev/null 2>&1 \
    && [ "$(git branch --show-current 2>/dev/null)" = "$HEAD_REF" ] \
    && [ "$(git rev-parse HEAD 2>/dev/null)" != "$HEAD_OID" ]; then
  HEAD_LINE="ready-block PR #$PR @ ${HEAD_OID:0:9} NOT READY: local $HEAD_REF is $(git rev-parse --short HEAD), not the PR's current head — unpushed or stale checkout"
  NOT_READY=1
fi
echo "$HEAD_LINE"

# ---- line 2: CI, pending is not green ----------------------------------------
# Only these two sets are named, so an unrecognized state can never read as clean.
JQ_BUCKETS='
  def passing: ["SUCCESS","SKIPPED","NEUTRAL"];
  def running: ["PENDING","QUEUED","IN_PROGRESS","WAITING","REQUESTED","EXPECTED"];
'
CHECKS=$(gh pr checks "$PR" --repo "$REPO" --json name,state 2>/dev/null)
if ! jq -e 'type == "array"' >/dev/null 2>&1 <<<"$CHECKS"; then
  echo "CI: NOT READY — could not read checks (auth, network, or rate limit); unknown is not green"
  NOT_READY=1
else
  TOTAL=$(jq 'length' <<<"$CHECKS")
  PENDING=$(jq "$JQ_BUCKETS"'[.[] | select(.state | IN(running[]))] | length' <<<"$CHECKS")
  FAILED=$(jq "$JQ_BUCKETS"'[.[] | select((.state | IN(passing[]) or IN(running[])) | not)] | length' <<<"$CHECKS")
  if [ "$PENDING" -gt 0 ]; then
    echo "CI: NOT READY: $PENDING of $TOTAL checks pending — pending is not green"
    NOT_READY=1
  elif [ "$FAILED" -gt 0 ]; then
    NAMES=$(jq -r "$JQ_BUCKETS"'[.[] | select((.state | IN(passing[]) or IN(running[])) | not) | "\(.name) [\(.state)]"] | join(", ")' <<<"$CHECKS")
    echo "CI: NOT READY: $FAILED of $TOTAL checks failed — $NAMES"
    NOT_READY=1
  elif [ "$TOTAL" -eq 0 ]; then
    echo "CI: NOT READY: 0 checks reported — nothing ran (a conflicting PR gets no merge ref and runs no Actions), which is not evidence of green"
    NOT_READY=1
  else
    echo "CI: all $TOTAL checks concluded green"
  fi
fi

# ---- line 3: comment census, all three surfaces ------------------------------
count_api() {
  local path="$1" pages
  pages=$(gh api "$path" --paginate --jq 'length' 2>/dev/null) || return 1
  [[ "$pages" =~ ^[[:space:]]*[0-9]+[0-9[:space:]]*$ ]] || return 1
  awk '{s+=$1} END {print s+0}' <<<"$pages"
}

OWNER="${REPO%%/*}"
NAME="${REPO##*/}"
THREADS=$(gh api graphql \
  -f query='query($owner:String!,$name:String!,$pr:Int!){repository(owner:$owner,name:$name){pullRequest(number:$pr){reviewThreads(first:100){pageInfo{hasNextPage}nodes{isResolved comments(first:100){totalCount nodes{author{login}}}}}}}}' \
  -f owner="$OWNER" -f name="$NAME" -F pr="$PR" 2>/dev/null)

INLINE=$(count_api "repos/$REPO/pulls/$PR/comments") || INLINE=""
ISSUE=$(count_api "repos/$REPO/issues/$PR/comments") || ISSUE=""
# --slurp, then flatten: --paginate alone emits one array PER PAGE, so a PR with more
# than one page of reviews makes every count below multi-line and wrecks the block.
REVIEWS_JSON=$(gh api "repos/$REPO/pulls/$PR/reviews" --paginate --slurp 2>/dev/null | jq 'add // []' 2>/dev/null)

if [ -z "$INLINE" ] || [ -z "$ISSUE" ] || ! jq -e 'type == "array"' >/dev/null 2>&1 <<<"$REVIEWS_JSON"; then
  echo "comments: NOT READY — a census call failed; an unknown count is not a zero"
  NOT_READY=1
else
  # A reply is the only disposition — resolving is neither required nor sufficient, so a
  # thread closed without an answer still fails the gate. An author replying to themself is not one.
  UNRESOLVED=$(jq -r '.data.repository.pullRequest.reviewThreads.nodes | map(select([.comments.nodes[]? | .author.login // ""] | unique | length <= 1)) | length' <<<"$THREADS" 2>/dev/null)
  TRUNCATED=$(jq -r '.data.repository.pullRequest.reviewThreads.pageInfo.hasNextPage' <<<"$THREADS" 2>/dev/null)
  [[ "$UNRESOLVED" =~ ^[0-9]+$ ]] || UNRESOLVED=""
  # Reviews with a body or a non-approve verdict carry content someone must
  # disposition — including plain COMMENTED reviews, the surface missed before.
  REVIEW_TOTAL=$(jq 'length' <<<"$REVIEWS_JSON")
  REVIEW_STATES=$(jq -r 'group_by(.state) | map("\(length) \(.[0].state)") | join(", ")' <<<"$REVIEWS_JSON")
  COMMENTED=$(jq '[.[] | select(.state == "COMMENTED" or ((.body // "") != ""))] | length' <<<"$REVIEWS_JSON")

  LINE="comments: inline $INLINE"
  if [ -n "$UNRESOLVED" ]; then
    LINE="$LINE ($UNRESOLVED threads with no reply)"
    [ "$TRUNCATED" = "true" ] && LINE="$LINE (first 100 threads only — census truncated)"
  else
    LINE="$LINE (thread replies UNKNOWN — not zero)"
  fi
  LINE="$LINE · issue $ISSUE · reviews $REVIEW_TOTAL"
  [ "$REVIEW_TOTAL" -gt 0 ] && LINE="$LINE ($REVIEW_STATES; $COMMENTED with findings/body)"
  if [ -n "$UNRESOLVED" ] && [ "$UNRESOLVED" -gt 0 ]; then
    LINE="$LINE — NOT READY: $UNRESOLVED inline threads have no reply"
    NOT_READY=1
  elif [ -z "$UNRESOLVED" ]; then
    LINE="$LINE — NOT READY: the thread census failed, and an unknown count is not a zero"
    NOT_READY=1
  elif [ "$TRUNCATED" = "true" ]; then
    LINE="$LINE — NOT READY: more than 100 threads, so the census is incomplete"
    NOT_READY=1
  fi
  echo "$LINE"
fi

exit "$NOT_READY"
