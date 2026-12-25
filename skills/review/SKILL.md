---
name: review
description: Take a branch whose code is already written to a reviewed PR — commit what is uncommitted, run a local multi-reviewer review loop that fixes verified bugs (up to 5 rounds), open or reuse the PR, then get CI green — asking the user only about design decisions, batched through the question tool. Use when the user types /review, or says "review and ship this", "open a PR and get it through review", "review this branch and fix what you find", "loop the reviews until clean", or similar. /deliver runs it for its review steps.
argument-hint: "[--state <folder>] [spec path | what the branch should do]"
---

# review

Carry a written branch through review to an open PR with CI green. The user is asked only about design decisions. Fixing a verified bug never needs their approval.

Shared rules: `${CLAUDE_PLUGIN_ROOT}/skills/deliver/references/delivery-rules.md` (Local checks, Light agents, Branch, Commit discipline, Shortcuts, Mutation check, Report rules, Ticket status, Watchdog on every Workflow run, Cleanup, Fix or escalate, Implementer agents, Stop rules, Asking the user; Worktree tripwire only if you are not already in a worktree, which its first paragraph says how to tell).

Part of the gauntlet plugin: uses the workflow `${CLAUDE_PLUGIN_ROOT}/workflows/ship-local-review-round.js`, the workflow `${CLAUDE_PLUGIN_ROOT}/workflows/crossexam.js`, the skill `gauntlet:pr-review-wait`, and the plugins `ponytail`, `mattpocock-skills` and `pstack`. If one is missing, stop and say which.

## Step 0: Set up

**Called by /deliver** (`--state <folder>` given): the branch, commits, spec and state folder already exist. Use them and go to Step 1.

**Otherwise:** first move the ticket to In Progress per **Ticket status** in the shared rules.
1. **Branch.** On the default branch, create one per **Branch** in the shared rules. In a Conductor workspace or other worktree, `git switch -c` (it carries uncommitted work along). Otherwise never switch the checkout you started in, since other sessions may be working there: if it has uncommitted changes, ask in one AskUserQuestion which files belong to this delivery; then run the sweep and enter a worktree per **Worktree tripwire**, and copy those files in from the main checkout. The main checkout's copies stay as they are.
2. **Commit.** Commit every uncommitted change in `git status --porcelain`, staged by explicit path (never `git add -A` / `commit -a`), split per **Commit discipline**.
3. **Spec.** Use, in order: the argument if it is a file; a `.specs/*.md` file the branch adds or changes (`git diff --name-only origin/main...HEAD -- .specs`); otherwise the argument text plus the branch's commit messages (`git log origin/main..HEAD --format='%s%n%b'`). Pass the path or that text as `spec`.
4. **State folder** `$(git rev-parse --git-dir)/ship/<slug>/` (slug = branch name without the user/date prefix), with `state.md` (step, round, `runId` of the workflow round in flight), `ledger.md`, `decisions.md`, `questions.md`. Same formats as /deliver. If it already exists, resume from `state.md`.

## Step 1: Local review loop

Each round is one Workflow run:

```
Workflow({ scriptPath: "${CLAUDE_PLUGIN_ROOT}/workflows/ship-local-review-round.js",
  args: { crossexamScript: "${CLAUDE_PLUGIN_ROOT}/workflows/crossexam.js",
          mode: "deep" | "shallow", spec, ledger: "<contents of ledger.md>", round,
          repo: "<abs repo root>", auditBranch: "<abs path of .claude/commands/audit-branch.md, only if the repo has it>",
          since: "<HEAD sha the previous round started from; omit on round 1>" } })
```

**Round 1 is two deep reviews at once**: launch the Workflow twice in the same turn with the same args, each with its own watchdog. A deep review finds a different sample of problems each time it runs, so two up front catch what a later deep pass would otherwise find after QA. The round's result is the union of both: a finding both return (same file and title, or the same file:line and claim) counts once, and either run's `error` stops the round as below.

`mode` is `deep` on round 1 and `shallow` after; it is crossexam's tier, and in a shallow round every reviewer sees only the commits since `since`. Record each round's starting `git rev-parse HEAD` in `state.md` before launching it, so the next round can pass it as `since`. Arm a watchdog on every round. If a round was cut off, relaunch it with the same args plus `resumeFromRunId`. If it returns `error`, **stop** and report its `detail` (e.g. which plugin to install). Then:
- `fix`: fix it (yourself or through an implementer pinned per **Implementer agents**), with a test that passes the **Mutation check** when it is a behaviour bug (tier and fakes per `gauntlet:write-tests`); commit; add a `fixed` ledger line. `<claim>` is the finding's `title` verbatim.
- `dismiss`: add a `dismissed` ledger line with the reason.
- `escalate`: queue it per **Asking the user**. This includes a finding the Claude and Codex verifiers sorted differently (**Codex seats**); its question carries both verdicts.
- `not_converging`: queue it as "not converging" with both attempts; do not fix it a third time.
- `missing_reviewers`: rerun that reviewer once; if it fails again, note it in the report.

Run the **Local checks** and the test files next to the fixed code after each round's fixes. **Stop rules** apply. Round 1 reviewed the whole branch, so later rounds only need to review the fixes made since.

## Step 2: PR

Push (fix what pre-push hooks report; never `--no-verify`). If the branch has an open PR, reuse it. Otherwise open one with `gh pr create` per the repo's PR rules, as a **draft** when `questions.md` has open questions, listed under "Open decisions". The body opens with a short summary.

## Step 3: CI

Run the `gauntlet:pr-review-wait` skill: wait for CI, fix what fails, and answer any review comment a person left. Fixes go in `ledger.md` too.

## Step 4: Finish

First run the **Cleanup** stop and check for anything this skill started (test runs, simulators, servers).

**Called by /deliver:** return to it; /deliver writes the report.

**Otherwise:** report in chat per **Report rules**, in plain words: what was fixed, what was dismissed and why, open questions, CI state, and any loop that hit the 5-round cap. Move the ticket to In Review per **Ticket status**. Then send a PushNotification: "<branch>: PR #<n> reviewed — <N> fixed, <M> questions".
