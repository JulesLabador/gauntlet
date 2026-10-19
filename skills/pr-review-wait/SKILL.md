---
name: pr-review-wait
description: The one skill for a PR's whole review round-trip - wait for CI, verify bot coverage against the current head, surface codex/claude/greptile/cursor findings, then triage and FIX them (edit, push, reply inline, resolve threads). Use whenever the user says "wait for CI", "check the PR", "is it green", "fix bot reviews", "address PR/review comments", "go through the bot findings", or after opening or pushing to any PR that review bots run on.
argument-hint: "<PR number or URL> [--repo owner/repo]"
---
**Codex:** follow **Running in Codex** in `${CLAUDE_PLUGIN_ROOT}/skills/ship/references/delivery-rules.md` for the Claude-only tools and paths below.


# pr-review-wait

Two halves, one loop: **surface** (wait for CI, check coverage at head, list findings — read-only) and **fix** (triage → edit → push → reply → resolve). Default is the full loop. Stop after surfacing only when the user just asked for status ("is it green?", "any comments?").

Scripts in `${CLAUDE_SKILL_DIR}/scripts/` own the mechanics — bot logins, API endpoints, UNKNOWN-vs-zero semantics all live there (`lib.sh` is the single roster; never hardcode a bot login). Resolve `<PR>` from `$ARGUMENTS` (number or URL); no argument means the current branch's PR (`gh pr view --json number,url`). If only a number and the cwd isn't the matching repo, ask for `--repo owner/repo`.

## Step 0 — Find or create the PR

Bots only run on an open PR. If `gh pr view` finds none for the branch:

1. **Don't open a PR off the default branch** — stop and tell the user they need a feature branch.
2. **Commit and push any uncommitted work** the user wants included; ask first if it's unclear whether dirty files belong in the PR.
3. **Open the PR** with `gh pr create`, following the repo's PR rules.

## Step 1 — Wait for CI (background)

```
${CLAUDE_SKILL_DIR}/scripts/wait_for_pr_ci.sh <PR> --repo <owner/repo>
```

Invoke with the Bash tool's `run_in_background: true` — you're notified on completion, and the tail of stdout is the summary. `NEVER RAN` (zero check-runs at head, usually a merge conflict → no merge ref → no Actions) is not a pass: fix the conflict or push an empty commit, never reopen the PR.

## Step 2 — Coverage: did a bot review THIS commit?

```
${CLAUDE_SKILL_DIR}/scripts/bot_coverage.sh <PR> --repo <owner/repo> [--clone <path>]
```

Comment counts span the PR's lifetime; only this check anchors to the head oid, so read its `VERDICT` line rather than inferring coverage from counts or a green review check.

**The bots are trigger-based, not per-push** — they run at PR open / ready-for-review, or on demand (`@codex review`, `@grep`, `@grep-gpt`). `NOT COVERED` after a push is therefore expected, not a failure: record it as one factual line and never poll. When new commits carry logic no bot has seen, `@codex review` is the default fresh pass. After a rebase, `NOT COVERED` at the new head is not new logic: run `${CLAUDE_SKILL_DIR}/scripts/rebase_interdiff.sh check` (`mark` before the rebase, `check` after) and trigger `@codex review` only when it prints CHANGED. **Both greptile arms are expensive (long CI agent runs) — never re-trigger them routinely.** Re-run `@grep-gpt` only when BOTH hold: its prior review scored low (Confidence 1–2/5, or 3/5 on a risky PR), AND the PR has been through enough fix rounds that a fresh deep review is likely warranted. The `@grep` arm posts findings only — no score, and its workflow fails a summary that carries one — so judge it by what it posted: re-run it only when its last run raised a P1, or did not finish cleanly. Otherwise the local deep review plus codex cover the delta; the auto-fire at PR open stands as its coverage.

## Step 3 — Surface the findings

```
${CLAUDE_SKILL_DIR}/scripts/list_bot_threads.sh <PR> --repo <owner/repo>      # unresolved threads: thread id, reply databaseId, path:line, body
${CLAUDE_SKILL_DIR}/scripts/fetch_pr_bot_comments.sh <PR> --repo <owner/repo> [--bot ...]   # full bodies incl. summaries/verdicts
```

**What to look for before calling a round clean:** any `UNKNOWN`, any unfamiliar name under `OTHER BOT AUTHORS`, and any `COMMENTED` review — each means findings may exist that the counts don't show. A `total=0` is only true for the moment it was sampled.

Reading the bodies: findings often sit inside an empty `COMMENTED` parent or a collapsed `<details>` block. Codex badges each one P0–P3; the badge orders the fixes within Block, and Step 4 decides Block or Advisory from the text.


**Greptile posts on two surfaces, and only one of them makes threads.** Each arm (`@grep` → `sentience-greptile-review[bot]`, `@grep-gpt` → `sentience-greptile-gpt[bot]`) posts one top-level summary plus one inline comment per finding. Only the GPT arm's summary carries a confidence score, a files table and the full text of every finding; the Claude arm is a findings-only lane — no score, no table, and its workflow fails the run if either appears. A finding whose line cannot take an inline comment lives **only** in that summary, so it has no thread: neither the thread list nor the ready-block reply gate will ever name it. Read the summary's Findings section against the thread list and disposition the leftovers by hand.

Two more things the counts hide. A re-review **edits the summary comment in place**, so `created_at` stays old and the count stays 1 — the `Reviewed commit:` footer is what says which commit it covers. And a failed run posts a notice ("the greptile-style review run did not finish cleanly …") — normally under the arm's own rostered login, but if both App-token mints fail it falls back to `github.token` and lands as `github-actions[bot]` with no marker, off every roster. Either way it means UNREVIEWED, not clean, so grep the issue comments for it before calling a round covered.

## Step 4 — Triage each finding

0. **Block or Advisory first, from the text, before reading any code.** Run `${CLAUDE_SKILL_DIR}/scripts/triage_findings.sh <PR> --repo <owner/repo>`: it sends every unresolved bot thread with the review bots' rules (`.github/greptile-review/references/code-review-rules.md`) to a Sonnet call and prints one line per finding — `BLOCK|ADVISORY  P<badge>  bot  path:line  title  what is missing`. Paste that table into the wait summary; the badge column is what separates a P1 Block (fix now) from a P2 Block (rides the batch or Follow-ups). A finding is Block only when its own text names the trigger and the wrong outcome that reaches a user (its inline anchor is the file and line); the badge the bot chose does not decide this. If the script prints `NOT TRIAGED`, label by hand against the same block and say so.
1. **Block: read the actual code at `path:line`** — bots quote stale lines, so acting on the quoted snippet alone produces wrong edits.
2. Categorize each Block: **valid** (real bug / regression / project-rule violation in this diff), **invalid** (bot misread the code), or **out of scope** (code this PR didn't change, or work beyond its goal).
3. Valid → edit, then run a cheap check (typecheck, the test next to the file). Invalid / out of scope → no edit; draft a one-or-two-sentence reply saying specifically why. A valid Block badged P2 by Codex rides the current fix batch or goes under Follow-ups in the PR body; it never holds the ready flip on its own.
4. **Advisory: one-line reply on the thread, no edit** — name what it is (a naming, doc, logging, or coverage note; a race with no named actor) and that it is noted. Fix an Advisory only when the user asks for it.

Fix valid Block findings without asking permission — severity makes a fix more urgent, not more necessary to escalate. Escalate BEFORE fixing only when the call is close and you disagree, the finding conflicts with a decision the user already made, or it's a genuine design/scope question.

Two bots flagging the same line independently is strong signal — fix it rather than re-litigating.

## Step 5 — Commit and push

Batch the pass's fixes into one **new** commit — never amend, so bots re-run against stable history. The body names the bots addressed and what changed.

## Step 6 — Reply and resolve every thread

Every finding gets an inline reply — fixed, or rejected with reasoning. A 👎 alone is insufficient (repo rule).

```bash
gh api -X POST repos/<owner>/<repo>/pulls/<PR>/comments -F in_reply_to=<comment_databaseId> -f body="<reply>"
```

- Fixed: commit SHA + one line on the change. `Fixed in abc1234: tightened the null guard before the cast.`
- Invalid: what the bot got wrong. `The referenced line is inside the early-return branch — it cannot be reached with null.`
- Out of scope: why deferred. `Not part of this PR's diff — tracked separately.`

**Every dismissal also gets a 👎 reaction** — never on a finding you fixed. The reply carries the reasoning for the next human; the reaction is the machine-readable signal the bots' operators grade on, so a dismissal without it reads as unjudged.

```bash
gh api -X POST repos/<owner>/<repo>/pulls/comments/<comment_databaseId>/reactions -f content='-1'
```

A summary-only greptile finding has no inline id: reply as a top-level comment quoting the finding, and react there instead — `repos/<owner>/<repo>/issues/comments/<comment_id>/reactions`.

**Never write a trigger token in a PR comment.** The arms fire on any human comment containing `@codex review`, `@grep` or `@grep-gpt` — including a reply that only quotes one to explain a fix, since `contains()` has no word boundaries. Naming an arm in a reply costs a full agent run. Write "the GPT arm" / "the Claude arm" instead.

Then resolve (idempotent even when a bot auto-resolves):

```bash
gh api graphql -f query='mutation($id:ID!){ resolveReviewThread(input:{threadId:$id}) { thread { id isResolved } } }' -F id=<thread_node_id>
```

## Step 7 — One verification pass, not a poll loop

After the push, run step 1 again in the background, then steps 2–3 once. New findings → step 4. No new findings and every thread replied + resolved → done.

If the same finding reappears after a push, stop — the fix didn't address what the bot flagged; work out why before pushing again. Also stop when the user says so, or names findings to leave open.

## Report back, and end any "ready to merge" with the ready-block

Report the triage table (Block / Advisory per finding), then findings by category (fixed / dismissed-invalid / dismissed-out-of-scope / advisory-replied), the commit SHA pushed, CI + coverage state at head, and anything left open and why.

Before telling anyone a PR is ready to merge, run this and paste its lines **verbatim** as the last thing in the report:

```
${CLAUDE_SKILL_DIR}/scripts/ready_block.sh <PR> --repo <owner/repo> [--expect-head <sha>]
```

Pass `--expect-head` with the SHA you believe you verified — a mismatch means everything you checked was against a stale commit. Exit 0 is the only "ready"; a readiness claim without the block, or with a `NOT READY` line in it, is wrong by definition.

**A reply is the bar.** The gate counts every thread with no reply, and resolving is neither required nor sufficient — a thread closed without an answer still fails it, because the next reviewer has nothing to read. If the gate reports unanswered threads, post the missing replies; never resolve threads to clear it.
