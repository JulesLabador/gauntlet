---
name: crossexam
description: Perform a local multi-lens code review on diffs — works on uncommitted changes, branch comparisons, or specific commits, no GitHub required. Combines parallel angle reviewers, an Opus adversarial reviewer, mattpocock's code-review (spec + standards axes) and, in max, pstack's blast-radius proof-by-running-code; deduplicates across lenses, scores by convergence, and sorts findings with interrogate's lead judgment. Use this whenever the user asks to review code, review changes, review a diff, review a commit, review a branch, or asks for a "crossexam". Also trigger when the user says "review my changes", "check my code", "what did I break", or similar.
argument-hint: "[target: branch, commit SHA, 'last N commits', or omit for uncommitted] [--rules | --shallow | --max] [--spec <path>]"
allowed-tools: Workflow, Bash(git *), Bash(test *)
---
**Codex:** follow **Running in Codex** in `${CLAUDE_PLUGIN_ROOT}/skills/deliver/references/delivery-rules.md` for the Claude-only tools and paths below.


# crossexam

This skill is a thin wrapper over the `crossexam` **workflow**, which holds all the review logic. The workflow ships in the gauntlet plugin at `${CLAUDE_PLUGIN_ROOT}/workflows/crossexam.js`. Do not re-implement the review here — just resolve the arguments and launch the workflow.

## Steps

1. **Parse `$ARGUMENTS`** into a target, tier and spec:
   - Tier (pass as `mode`): `--rules` (or "rules only"/"rules compliance"/"fix-up check") → `"rules"`; `--shallow` (or "quick"/"light"/"fast review") → `"shallow"`; `--max` (or "max"/"thorough"/"exhaustive") → `"max"`; otherwise the default `"deep"`.
   - Spec (pass as `spec`): the value after `--spec`, or a spec path or requirements text the user gives. Omit it otherwise; the workflow then uses a `.specs/*.md` the diff touches, else the PR description, else skips the spec axis.
   - Target (strip the tier and spec flags first):
     | Argument | target value |
     |----------|--------------|
     | (empty) | `""` (uncommitted: staged + unstaged + untracked) |
     | `main`, `develop`, etc. | the branch name |
     | 40-char or short hex SHA | the SHA |
     | `last N commits` | `"last N commits"` |
     | `<a>...<b>` | that range string (e.g. a PR's `base...head`) |
   - Repo: if the review is not against the current working directory, set `repo` to the absolute repo path. Otherwise omit it (the workflow defaults to the session cwd).

2. **Launch the workflow** via the Workflow tool — do not read diffs or spawn review agents yourself.

   ```
   Workflow({
     scriptPath: "${CLAUDE_PLUGIN_ROOT}/workflows/crossexam.js",
     args: { target: "<target>", mode: "<rules|shallow|deep|max>" /* , spec: "<path or text>", repo: "<abs path>" */ }
   })
   ```

   It runs in the background and notifies on completion. Its result includes a `markdown` field — a formatted report with a verdict, findings grouped into act on / consider / noted / dismissed (each with priority P0–P3, confidence, and which lenses agreed), judgement calls, the blast-radius safety proof (max), and an agreement map.

3. **Return the workflow's `markdown` report** to the user verbatim. If `verdict` is "Patch is correct", say so plainly — a clean review is a good outcome. If `error` is `missing_plugin`, say which plugin to install.

## Notes

- **deep** (default): six lenses in parallel — correctness and adversarial on Opus, robustness, rules-compliance, compat+intent, and mattpocock's `code-review` → cross-lens dedup → convergence-aware scoring → lead judgment. A finding flagged by ≥2 lenses auto-confirms. A single-lens P0/P1 finding gets a haiku validator and must clear confidence ≥ 0.6; any other single-lens P2/P3 finding is reported under **noted** without validation or lead review. Compat findings and proven blast-radius risks skip the validator but still go to the lead; spec findings are always validated. The rules lens reads every CLAUDE.md / .claude/rules file relevant to the changed files, and the user's own `~/.claude/rules/`, in full and only reports violations it can quote; the compat lens checks backwards-compatibility and deployment skew and, when the branch has an open PR, flags behavior changes the description doesn't claim; its findings bypass the proof-bar validator because deployment skew is not provable from code alone.
- **max**: everything in **deep** plus the security+conventions angle, the reuse+duplication lens (greps the repo for existing equivalents of each new definition) and pstack's `blast-radius`.
- **shallow**: robustness + rules-compliance + mattpocock's code-review, in parallel (cheap). Only spec findings are validated.
- **rules**: the rules-compliance lens only (cheapest, no mattpocock/pstack). Findings are returned directly, no validators or lead judgment.
- **Why this lineup**: across 15 past deep runs, adversarial, robustness and compat were the lenses that caught P0/P1 bugs no other lens did; correctness stays in deep because its overlap confirms findings without a validator. Security, reuse and blast-radius found only P2/P3 issues or have too little evidence yet, so they run in max.
- **mattpocock code-review** (shallow, deep, max) is invoked, not copied, so it updates with its plugin. Its Spec findings must quote the spec and are always validated against it; hard standards breaches go through the normal pipeline; its baseline code smells are reported apart as non-blocking judgement calls and never validated.
- **blast-radius** (max) is followed from the installed pstack plugin. It finds the one fact the change is safe because of and proves it by running real code from a `mktemp -d` scratch directory — it never edits the repo. Risks it proved by running code skip the read-only validator. It is skipped when the target does not end at HEAD.
- **Lead judgment** (shallow, deep, max) follows pstack interrogate's `lead-judgment.md`. Every finding keeps its priority; a P0 or a convergent finding is never dismissed. Dismissed findings leave `findings` and are listed under `dismissed`.
- **After applying fixes**: re-run with `mode: "rules"` on the fix-up delta (usually the uncommitted/unpushed changes) before pushing — the full review ran on the pre-fix diff.
- **Plugins**: every tier above rules needs `pstack` and `mattpocock-skills` (both declared gauntlet dependencies); without them the workflow stops with `error: "missing_plugin"`.
