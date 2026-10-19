---
name: crossexam
description: Perform a local multi-lens code review on diffs — works on uncommitted changes, branch comparisons, or specific commits, no GitHub required. Combines parallel Sonnet angle reviewers with the Codex plugin's native review + adversarial lenses, deduplicates across tools, and scores by convergence. Use this whenever the user asks to review code, review changes, review a diff, review a commit, review a branch, or asks for a "codex review". Also trigger when the user says "review my changes", "check my code", "what did I break", or similar.
argument-hint: "[target: branch, commit SHA, 'last N commits', or omit for uncommitted] [--rules | --shallow | --max]"
allowed-tools: Workflow, Bash(git *), Bash(test *)
---
**Codex:** follow **Running in Codex** in `${CLAUDE_PLUGIN_ROOT}/skills/ship/references/delivery-rules.md` for the Claude-only tools and paths below.


# Codex-Style Local Code Review

**Cursor:** there is no `Workflow` tool. Use `/crossexam-cursor` (`.cursor/skills/crossexam-cursor/SKILL.md`) instead — it drives the same lenses via `Task` subagents with Grok 4.5 for opus / high-judgment slots and Composer for routine sonnet/haiku slots. Do not try to launch `Workflow` from Cursor.

**Claude Code:** this skill is a thin wrapper over the `crossexam` **workflow**, which holds all the review logic. The workflow ships in the gauntlet plugin at `${CLAUDE_PLUGIN_ROOT}/workflows/crossexam.js`. Do not re-implement the review here — just resolve the arguments and launch the workflow.

## Steps

1. **Parse `$ARGUMENTS`** into a target and tier:
   - Tier (pass as `mode`): `--rules` (or "rules only"/"rules compliance"/"fix-up check") → `"rules"`; `--shallow` (or "quick"/"light"/"fast review") → `"shallow"`; `--max` (or "max"/"thorough"/"exhaustive") → `"max"`; otherwise the default `"deep"`.
   - Target (strip the tier flag first):
     | Argument | target value |
     |----------|--------------|
     | (empty) | `""` (uncommitted: staged + unstaged + untracked) |
     | `main`, `develop`, etc. | the branch name |
     | 40-char or short hex SHA | the SHA |
     | `last N commits` | `"last N commits"` |
     | `<a>...<b>` | that range string (e.g. a PR's `base...head`) |
   - Repo: if the review is not against the current working directory, set `repo` to the absolute repo path. Otherwise omit it (the workflow defaults to the session cwd).

2. **Launch the workflow** via the Workflow tool — do not read diffs or spawn review agents yourself. Use `scriptPath: "${CLAUDE_PLUGIN_ROOT}/workflows/crossexam.js"`.

   ```
   Workflow({
     scriptPath: "${CLAUDE_PLUGIN_ROOT}/workflows/crossexam.js",
     args: { target: "<target>", mode: "<shallow|deep|max>" /* , repo: "<abs path>" */ }
   })
   ```

   It runs in the background and notifies on completion. Its result includes a `markdown` field — a formatted report with a verdict, findings (priority P0–P3, confidence, and which lenses agreed), and exact `file:line` locations.

3. **Return the workflow's `markdown` report** to the user verbatim. If `verdict` is "Patch is correct", say so plainly — a clean review is a good outcome.

## Notes

- **deep** (default): 6 Sonnet lenses (correctness — on Opus — / robustness / security+conventions / rules-compliance / reuse+duplication / compat+intent) + the Codex plugin's `adversarial-review` lens, in parallel → cross-tool dedup → convergence-aware scoring (a finding flagged by ≥2 lenses auto-confirms; single-source findings get an adversarial validator and must clear confidence ≥ 0.6). The rules lens reads every CLAUDE.md / .claude/rules file relevant to the changed files in full and only reports violations it can quote; the reuse lens greps the rest of the repo for existing equivalents of each new definition — coverage the diff-only lenses structurally lack. The compat lens checks backwards-compatibility and deployment skew (wire-contract changes, migration coupling, old serialized rows, old mobile/desktop binaries in the field) and, when the branch has an open PR, pulls its title/body via `gh pr view` and also flags behavior changes the description doesn't claim as intended; its findings bypass the proof-bar validator because deployment skew is not provable from code alone. Merge/Validate run on every lens except the slowest Sonnet angle, which is folded in once it finishes, so one slow reviewer never blocks the whole review.
- **max**: everything in **deep** plus the Codex plugin's native `review` lens. That lens's unique catches are moderate-severity (P2), so it is off by default and opt-in here when you want the extra coverage and don't mind the added tokens.
- **shallow**: the Codex `review` lens + the rules-compliance lens, in parallel (~1–3 min, cheap). Use it for small/low-risk changes when a full audit is overkill — the executor's call. It skips the Sonnet angles and the reuse lens, but the rules lens still reads every relevant CLAUDE.md / .claude/rules file in full, so a shallow pass cannot silently green-light a change that violates a written project rule.
- **rules**: the rules-compliance lens only (cheapest, no Codex/Sonnet angles). It reads every relevant CLAUDE.md / .claude/rules file in full and reports only violations it can quote; findings are returned directly, no adversarial validators.
- **After applying fixes**: after applying review-finding or bot-comment fix-ups, re-run this skill with `mode: "rules"` on the fix-up delta (usually the uncommitted/unpushed changes) before pushing — the full review ran on the pre-fix diff, so the fix-ups are otherwise unreviewed.
- The Codex lenses require the `openai-codex` plugin + an authenticated `codex` CLI. If they're unavailable (plugin/CLI missing, the run fails, a target that does not end at HEAD, which Codex can't scope, or the lens agent ran the companion in a different checkout than the one under review — the companion reports the repo root it resolved and a mismatch discards its result), **deep/max substitute an Opus adversarial reviewer for the Codex adversarial lens** — an independent skeptic pass on the strongest model that keeps adversarial coverage — and the report notes the substitution (`Opus adversarial fallback …`); the Codex native `review` lens (max only) has no fallback and is simply dropped. Shallow still runs the rules-compliance lens and notes that the Codex half did not run.
- The workflow runs in the background and notifies on completion, so a review never blocks the conversation.
