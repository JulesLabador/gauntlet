---
name: pr-review-wait
description: Get an open PR to green — wait for CI, fix what fails, answer any review comment a person left, then run the merge-readiness gate. Use whenever the user says "wait for CI", "check the PR", "is it green", "address PR/review comments", or after opening or pushing to a PR.
argument-hint: "<PR number or URL> [--repo owner/repo]"
---
**Codex:** follow **Running in Codex** in `${CLAUDE_PLUGIN_ROOT}/skills/deliver/references/delivery-rules.md` for the Claude-only tools and paths below.


# pr-review-wait

A PR is ready when CI is green on its current head and every review thread a person opened has a reply. Stop after Step 1 when the user only asked for status ("is it green?").

Scripts in `${CLAUDE_SKILL_DIR}/scripts/` own the mechanics, including the rule that an unknown count is never a zero. Resolve `<PR>` from `$ARGUMENTS` (number or URL); no argument means the current branch's PR (`gh pr view --json number,url`). If only a number and the cwd isn't the matching repo, ask for `--repo owner/repo`.

## Step 0 — Find or create the PR

If `gh pr view` finds none for the branch:

1. **Don't open a PR off the default branch** — stop and tell the user they need a feature branch.
2. **Commit and push any uncommitted work** the user wants included; ask first if it's unclear whether dirty files belong in the PR.
3. **Open the PR** with `gh pr create`, following the repo's PR rules.

## Step 1 — Wait for CI (background)

```
${CLAUDE_SKILL_DIR}/scripts/wait_for_pr_ci.sh <PR> --repo <owner/repo>
```

Invoke with the Bash tool's `run_in_background: true` — you're notified on completion, and the tail of stdout is the summary. `NEVER RAN` (zero check-runs at head, usually a merge conflict → no merge ref → no Actions) is not a pass: fix the conflict or push an empty commit, never reopen the PR.

## Step 2 — Fix what failed

For each failed check, have a Haiku agent classify its log per **Light agents** in `${CLAUDE_PLUGIN_ROOT}/skills/deliver/references/delivery-rules.md`, then read the failing code it names, find the root cause and fix it. Rerun locally only the **Local checks** and the test file that failed; CI reruns the rest. Batch the fixes into one **new** commit — never amend — and push, then go back to Step 1 once. If the same check fails again for the same reason, stop and report it.

## Step 3 — Answer review comments people left

Read the PR's review threads and comments (`gh pr view <PR> --comments`, and `gh api repos/<owner>/<repo>/pulls/<PR>/comments` for inline ones). For each one: read the code at its `path:line`. When it asks to build out or complete code, grep for callers first; if nothing uses it, answer with the grep and offer to delete it instead. Otherwise fix it (reply with the commit SHA and one line on the change) or answer it (one or two sentences on why not). Reply inline:

```bash
gh api -X POST repos/<owner>/<repo>/pulls/<PR>/comments -F in_reply_to=<comment_databaseId> -f body="<reply>"
```

A reply is the bar: resolving a thread without one leaves the next reader nothing to go on. A comment that asks for a design or scope change is the user's call; escalate it.

## Report back, and end any "ready to merge" with the ready-block

Report CI state at head, what you fixed with the commit SHA, the comments answered, and anything left open and why. Before telling anyone a PR is ready to merge, run this and paste its lines **verbatim** as the last thing in the report:

```
${CLAUDE_SKILL_DIR}/scripts/ready_block.sh <PR> --repo <owner/repo> [--expect-head <sha>]
```

Pass `--expect-head` with the SHA you believe you verified — a mismatch means everything you checked was against a stale commit. Exit 0 is the only "ready"; a readiness claim without the block, or with a `NOT READY` line in it, is wrong by definition.
