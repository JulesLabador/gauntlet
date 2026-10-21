---
name: crossexam
description: Perform a local multi-lens code review on diffs — works on uncommitted changes, branch comparisons, or specific commits, no GitHub required. Combines parallel Sonnet angle reviewers, the Codex plugin's review + adversarial lenses, mattpocock's code-review (spec + standards axes), and pstack's blast-radius proof-by-running-code, deduplicates across tools, scores by convergence, and sorts findings with interrogate's lead judgment. Use this whenever the user asks to review code, review changes, review a diff, review a commit, review a branch, or asks for a "codex review" or "crossexam". Also trigger when the user says "review my changes", "check my code", "what did I break", or similar.
argument-hint: "[target: branch, commit SHA, 'last N commits', or omit for uncommitted] [--rules | --shallow | --max] [--spec <path>]"
allowed-tools: Workflow, Bash(git *), Bash(test *)
---
**Codex:** follow **Running in Codex** in `${CLAUDE_PLUGIN_ROOT}/skills/ship/references/delivery-rules.md` for the Claude-only tools and paths below.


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

   It runs in the background and notifies on completion. Its result includes a `markdown` field — a formatted report with a verdict, findings grouped into act on / consider / noted / dismissed (each with priority P0–P3, confidence, and which lenses agreed), judgement calls, the blast-radius safety proof, and an agreement map.

3. **Return the workflow's `markdown` report** to the user verbatim. If `verdict` is "Patch is correct", say so plainly — a clean review is a good outcome. If `error` is `missing_plugin`, say which plugin to install.

## Notes

- **deep** (default): 6 lenses (correctness — on Opus — / robustness / security+conventions / rules-compliance / reuse+duplication / compat+intent), mattpocock's `code-review`, pstack's `blast-radius` and the Codex plugin's `adversarial-review`, in parallel → cross-tool dedup → convergence-aware scoring (a finding flagged by ≥2 lenses auto-confirms; single-source findings get an adversarial validator and must clear confidence ≥ 0.6) → lead judgment. The rules lens reads every CLAUDE.md / .claude/rules file relevant to the changed files in full and only reports violations it can quote; the reuse lens greps the rest of the repo for existing equivalents of each new definition; the compat lens checks backwards-compatibility and deployment skew and, when the branch has an open PR, flags behavior changes the description doesn't claim; its findings bypass the proof-bar validator because deployment skew is not provable from code alone. Merge/Validate run on every lens except the slowest Sonnet angle, which is folded in once it finishes.
- **mattpocock code-review** (shallow, deep, max) is invoked, not copied, so it updates with its plugin. Its Spec findings must quote the spec and are validated against it; hard standards breaches go through the normal pipeline; its baseline code smells are reported apart as non-blocking judgement calls and never validated.
- **blast-radius** (deep, max) is followed from the installed pstack plugin. It finds the one fact the change is safe because of and proves it by running real code from a `mktemp -d` scratch directory — it never edits the repo. Risks it proved by running code skip the read-only validator.
- **Lead judgment** (shallow, deep, max) follows pstack interrogate's `lead-judgment.md`. Every finding keeps its priority; a P0 or a convergent finding is never dismissed. Dismissed findings leave `findings` and are listed under `dismissed`.
- **max**: everything in **deep** plus the Codex plugin's native `review` lens.
- **shallow**: the Codex `review` lens + the rules-compliance lens + mattpocock's code-review, in parallel (cheap). It skips the Sonnet angles, reuse, compat and blast-radius.
- **rules**: the rules-compliance lens only (cheapest, no Codex/Sonnet/mattpocock/pstack). Findings are returned directly, no validators or lead judgment.
- **After applying fixes**: re-run with `mode: "rules"` on the fix-up delta (usually the uncommitted/unpushed changes) before pushing — the full review ran on the pre-fix diff.
- **Plugins**: every tier above rules needs `pstack` and `mattpocock-skills` (both declared gauntlet dependencies); without them the workflow stops with `error: "missing_plugin"`. The Codex lenses need the `openai-codex` plugin + an authenticated `codex` CLI. If Codex is unavailable or cannot scope the target, deep/max substitute an Opus adversarial reviewer for the Codex adversarial lens and the report notes it; the native `review` lens (shallow, max) is simply dropped.
