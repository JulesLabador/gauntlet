#!/usr/bin/env bash
# `mark` before a rebase, `check` after: prints VERDICT MECHANICAL (contribution
# unchanged) or VERDICT CHANGED plus the hunks that differ.
set -euo pipefail
branch=$(git rev-parse --abbrev-ref HEAD)
state=".git/rebase-interdiff-${branch//\//_}"
case "${1:-}" in
  mark)
    git fetch -q origin main
    printf '%s %s\n' "$(git rev-parse HEAD)" "$(git merge-base HEAD origin/main)" > "$state"
    echo "marked $(cut -c1-10 "$state")";;
  check)
    read -r old_head old_base < "$state"
    new_head=$(git rev-parse HEAD); new_base=$(git merge-base HEAD origin/main)
    before=$(git diff "$old_base" "$old_head" | grep -v '^index ')
    after=$(git diff "$new_base" "$new_head" | grep -v '^index ')
    if [ "$before" = "$after" ]; then
      echo "VERDICT MECHANICAL  contribution byte-identical: $old_head -> $new_head"
      exit 0
    fi
    echo "VERDICT CHANGED  review only these hunks (rules tier unless they touch the risky list):"
    diff <(echo "$before") <(echo "$after") | grep -E '^[<>] [-+]' || true
    exit 2;;
  *) echo "usage: $0 mark|check" >&2; exit 64;;
esac
