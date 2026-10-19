#!/usr/bin/env bash
# Labels every unresolved bot finding Block or Advisory by the review rules in
# .github/greptile-review/references/code-review-rules.md (a Sonnet call). Usage: triage_findings.sh <PR number or URL> [--repo owner/repo] [--model sonnet]

set -uo pipefail
source "$(cd "$(dirname "$0")" && pwd)/lib.sh"

if [ $# -lt 1 ]; then
  echo "usage: $0 <PR number or URL> [--repo owner/repo] [--model sonnet]" >&2
  exit 2
fi

PR_ARG="$1"; shift
REPO_ARG=""
MODEL="sonnet"
while [ $# -gt 0 ]; do
  case "$1" in
    --repo)  REPO_ARG="$2"; shift 2 ;;
    --model) MODEL="$2"; shift 2 ;;
    *) echo "unknown arg: $1" >&2; exit 2 ;;
  esac
done
resolve_pr_repo "$PR_ARG" "$REPO_ARG" || exit 2
OWNER="${REPO%%/*}"
NAME="${REPO##*/}"

ROOT=$(git rev-parse --show-toplevel 2>/dev/null || pwd)
RULES_FILE="$ROOT/.github/greptile-review/references/code-review-rules.md"
[ -s "$RULES_FILE" ] || RULES_FILE="$(cd "$(dirname "$0")/.." && pwd)/references/code-review-rules.md"
RULES=$(cat "$RULES_FILE" 2>/dev/null)
if [ -z "$RULES" ]; then
  echo "triage: $RULES_FILE is missing or empty; cannot triage" >&2
  exit 1
fi

RAW=$(gh api graphql --paginate -f query='
query($owner:String!, $name:String!, $pr:Int!, $endCursor:String) {
  repository(owner:$owner, name:$name) {
    pullRequest(number:$pr) {
      reviewThreads(first:50, after:$endCursor) {
        pageInfo { hasNextPage endCursor }
        nodes { isResolved comments(first:1) { nodes { databaseId author { login __typename } path line originalLine body } } }
      }
    }
  }
}' -F owner="$OWNER" -F name="$NAME" -F pr="$PR" 2>/dev/null)

if [ -z "$RAW" ]; then
  echo "triage: NOT TRIAGED — the GraphQL thread lookup failed; this is not \"zero findings\"." >&2
  exit 1
fi

FINDINGS=$(jq -s -c --arg re "$BOT_REGEX_GRAPHQL" '[.[].data.repository.pullRequest.reviewThreads.nodes[]
      | select(.isResolved | not) | .comments.nodes[0]
      | select(((.author.__typename // "") == "Bot") and (.author.login | test($re)))
      | {bot: .author.login, loc: "\(.path):\(.line // .originalLine)",
         badge: (([.body | capture("P(?<p>[0-3]) Badge|\\*\\*\\[P(?<q>[0-3])\\]") | (.p // .q)] | first) // "-"),
         body: .body[0:2500]}] | to_entries | map(.value + {n: .key + 1})' <<<"$RAW" 2>/dev/null)
if [ -z "$FINDINGS" ]; then
  echo "triage: NOT TRIAGED — the GraphQL thread lookup returned an error, not a thread list; this is not \"zero findings\"." >&2
  exit 1
fi

if [ "$FINDINGS" = "[]" ]; then
  echo "triage: no unresolved bot findings on #$PR"
  exit 0
fi

SCHEMA='{"type":"object","properties":{"items":{"type":"array","items":{"type":"object","properties":{"n":{"type":"integer"},"label":{"type":"string","enum":["BLOCK","ADVISORY"]},"title":{"type":"string"},"missing":{"type":"string","description":"for ADVISORY: which of the three parts the finding does not state (file+line, trigger, user-reaching outcome), or why it is advisory by class; empty for BLOCK"}},"required":["n","label","title","missing"],"additionalProperties":false}}},"required":["items"],"additionalProperties":false}'

PROMPT="Apply these Code Review Rules to each review finding below. Label BLOCK only when the finding states all three: the file and line (the loc field is the line the finding is anchored to, and counts as stated); the input or condition that triggers it; a wrong outcome that reaches a user (wrong answer, wrong write, user-visible crash, lost data, security bypass). A race is BLOCK only if it names the concurrent request or job. Everything else is ADVISORY, with the missing part named. Do not read code; judge the text. Give each a title of at most eight words.

$RULES

Findings (JSON):
$FINDINGS"

if command -v claude >/dev/null; then
  RESULT=$(claude -p --model "$MODEL" --output-format json --json-schema "$SCHEMA" "$PROMPT" 2>/dev/null \
    | jq -c '.structured_output.items // empty')
else
  # Codex-only machine: same schema through codex exec (--model is a Claude tier, so Codex keeps its own model).
  MODEL="codex"
  TMP=$(mktemp -d)
  printf '%s' "$SCHEMA" > "$TMP/schema.json"
  printf '%s' "$PROMPT" | codex exec --skip-git-repo-check --sandbox read-only -c model_reasoning_effort='"medium"' \
    --output-schema "$TMP/schema.json" -o "$TMP/out.json" - >/dev/null 2>&1
  RESULT=$(jq -c '.items // empty' "$TMP/out.json" 2>/dev/null)
  rm -rf "$TMP"
fi
if [ -z "$RESULT" ]; then
  echo "triage: NOT TRIAGED — the model call returned nothing; label by hand against .github/greptile-review/references/code-review-rules.md" >&2
  exit 1
fi

printf 'triage of #%s (%s): %s block, %s advisory\n' "$PR" "$MODEL" \
  "$(jq '[.[] | select(.label=="BLOCK")] | length' <<<"$RESULT")" \
  "$(jq '[.[] | select(.label=="ADVISORY")] | length' <<<"$RESULT")"
jq -r --argjson f "$FINDINGS" '
  ($f | map({(.n|tostring): .}) | add) as $by
  | .[] | "\(.label)\tP\($by[.n|tostring].badge)\t\($by[.n|tostring].bot)\t\($by[.n|tostring].loc)\t\(.title)\t\(.missing)"' <<<"$RESULT" \
  | sort | column -t -s $'\t'
