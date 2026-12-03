#!/usr/bin/env bash
# Installs gauntlet and the plugins it needs into Codex. Safe to re-run: it also updates.
# Usage: setup-codex.sh [--source <owner/repo | local path>] [--max-agents <n>, 0 leaves config alone]
set -euo pipefail

SOURCE="JulesLabador/gauntlet"
MAX_AGENTS=4
while [ $# -gt 0 ]; do
  case "$1" in
    --source)     SOURCE="$2"; shift 2 ;;
    --max-agents) MAX_AGENTS="$2"; shift 2 ;;
    -h|--help)    sed -n '2,3p' "$0"; exit 0 ;;
    *) echo "unknown arg: $1" >&2; exit 2 ;;
  esac
done
case "$MAX_AGENTS" in ''|*[!0-9]*) echo "--max-agents must be a number" >&2; exit 2 ;; esac

ok()   { printf '  ok    %s\n' "$1"; }
warn() { printf '  warn  %s\n' "$1"; }
fail() { printf '  FAIL  %s\n' "$1"; exit 1; }

echo "Checking requirements"
command -v codex >/dev/null || fail "codex CLI not found: https://developers.openai.com/codex"
ok "codex $(codex --version 2>/dev/null | awk '{print $NF}')"
for tool in git jq gh; do
  command -v "$tool" >/dev/null || fail "$tool not found; install it, then re-run"
  ok "$tool"
done
gh auth status >/dev/null 2>&1 && ok "gh signed in" || warn "gh is not signed in; run 'gh auth login' before using deliver, review or pr-review-wait"

echo "Installing plugins"
# Each add is idempotent: re-adding a marketplace or plugin succeeds and refreshes it.
add_marketplace() { codex plugin marketplace add "$1" >/dev/null || fail "could not add marketplace $1"; ok "marketplace $1"; }
add_plugin()      { codex plugin add "$1" >/dev/null || fail "could not install $1"; ok "plugin $1"; }
add_marketplace "$SOURCE"
add_marketplace DietrichGebert/ponytail
add_marketplace anthropics/claude-plugins-official
add_plugin gauntlet@gauntlet
add_plugin ponytail@ponytail
add_plugin mattpocock-skills@claude-plugins-official

echo "Configuring Codex"
if codex features list 2>/dev/null | grep -Eq '^multi_agent[[:space:]].*true$'; then
  ok "subagents (multi_agent) on"
else
  codex features enable multi_agent >/dev/null && ok "subagents (multi_agent) turned on" || fail "could not turn on multi_agent"
fi

CONFIG="${CODEX_HOME:-$HOME/.codex}/config.toml"
KEY="max_concurrent_threads_per_session"
if [ "$MAX_AGENTS" = 0 ]; then
  ok "subagent cap left as is (--max-agents 0)"
elif awk -v key="$KEY" '/^\[/{t=$0} t=="[agents]" && $1==key{f=1} END{exit !f}' "$CONFIG" 2>/dev/null; then
  ok "subagent cap already set in $CONFIG; left as is"
else
  mkdir -p "$(dirname "$CONFIG")"; touch "$CONFIG"
  cp "$CONFIG" "$CONFIG.bak"
  if grep -q '^\[agents\]' "$CONFIG"; then
    awk -v line="$KEY = $MAX_AGENTS" '{print} /^\[agents\]/{print line}' "$CONFIG.bak" > "$CONFIG"
  else
    printf '\n[agents]\n%s = %s\n' "$KEY" "$MAX_AGENTS" >> "$CONFIG"
  fi
  ok "subagent cap set to $MAX_AGENTS in $CONFIG (backup: $CONFIG.bak)"
fi

cat <<'EOF'

Done. Restart any open Codex session, then in a repo:
  $gauntlet:grill <your idea>          writes .specs/<feature>.md
  $gauntlet:deliver .specs/<feature>.md   takes it to a merge-ready PR
See the README for the other skills.
EOF
