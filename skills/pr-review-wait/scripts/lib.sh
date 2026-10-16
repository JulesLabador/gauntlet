# shellcheck shell=bash
# Shared PR/repo resolution + the ONLY bot roster (a stale login silently filters a bot to zero).

BOT_LOGINS=("chatgpt-codex-connector[bot]" "claude[bot]" "greptile-apps[bot]" "sentience-greptile-review[bot]" "sentience-greptile-gpt[bot]" "cursor[bot]")
# Same roster for jq's test(); pass with --arg re "$BOT_REGEX". Anchored so a
# human login that merely contains a bot name can never match.
BOT_REGEX='^(chatgpt-codex-connector|claude|greptile-apps|sentience-greptile-review|sentience-greptile-gpt|cursor)\[bot\]$'
# Backslashes doubled for embedding inside a double-quoted `gh --jq` string.
BOT_REGEX_JQ="${BOT_REGEX//\\/\\\\}"
# GraphQL returns App logins WITHOUT the "[bot]" suffix; pair with __typename=="Bot".
BOT_REGEX_GRAPHQL='^(chatgpt-codex-connector|claude|greptile-apps|sentience-greptile-review|sentience-greptile-gpt|cursor)$'

# The greptile workflow falls back to github.token when App-token minting fails, so the
# review can post as github-actions[bot]; only this body marker finds it then.
GREPTILE_STYLE_MARKER='<!-- greptile-style-review -->'
# The GPT bake-off arm's own marker. Distinct string, so counting one never counts the other.
GREPTILE_GPT_MARKER='<!-- greptile-style-review-gpt -->'

# Short display label for a login.
bot_label() {
  case "$1" in
    "chatgpt-codex-connector[bot]") echo "codex" ;;
    "claude[bot]")                  echo "claude" ;;
    "greptile-apps[bot]")           echo "greptile" ;;
    "sentience-greptile-review[bot]") echo "greptile" ;;
    "sentience-greptile-gpt[bot]")  echo "grep-gpt" ;;
    "cursor[bot]")                  echo "cursor" ;;
    *)                              echo "$1" ;;
  esac
}

# resolve_pr_repo <pr-number-or-url> <repo-or-empty>
# Sets PR and REPO. A URL plus a conflicting --repo is an error, never a silent pick.
resolve_pr_repo() {
  local pr_arg="$1" repo_arg="${2:-}"
  if [[ "$pr_arg" =~ ^https://github.com/([^/]+/[^/]+)/pull/([0-9]+) ]]; then
    if [ -n "$repo_arg" ] && [ "$repo_arg" != "${BASH_REMATCH[1]}" ]; then
      echo "--repo $repo_arg conflicts with the URL's ${BASH_REMATCH[1]}; pass one or the other" >&2
      return 2
    fi
    REPO="${BASH_REMATCH[1]}"
    PR="${BASH_REMATCH[2]}"
  else
    PR="$pr_arg"
    REPO="$repo_arg"
    if [ -z "$REPO" ]; then
      REPO=$(gh repo view --json nameWithOwner --jq .nameWithOwner 2>/dev/null || true)
    fi
  fi
  if [ -z "$REPO" ]; then
    echo "could not determine --repo" >&2
    return 2
  fi
}
