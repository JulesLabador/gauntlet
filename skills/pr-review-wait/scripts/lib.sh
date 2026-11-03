# shellcheck shell=bash
# Shared PR/repo resolution.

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
