---
name: ship
description: Take an approved spec (a markdown file, usually .specs/<feature>.md) to a merge-ready PR unattended — implement, QA loop, local review loop, PR, CI and bot loop, final pass — and stop only for decisions the spec does not settle. Also takes a plain bug description instead of a spec. Only runs when the user types /ship; never invoke it on your own inference.
argument-hint: "<path to spec .md> | <bug description>"
disable-model-invocation: true
---

# ship

Carry one spec from approved to merge-ready without the user watching. The user is pinged for two things only: a decision the spec does not settle, and "ready to merge". Merging is theirs.

Delivery rules: `references/delivery-rules.md` in this skill's folder (Branch, Commit discipline, Report rules, Fix or escalate, Stop rules, Asking the user; Worktree tripwire only if you are not already in a Conductor workspace or other worktree).

Part of the gauntlet plugin: its workflows are in `${CLAUDE_PLUGIN_ROOT}/workflows/`, and its sibling skills are `gauntlet:ship-review`, `gauntlet:crossexam` and `gauntlet:pr-review-wait`. Also depends on the plugins `ponytail` and `mattpocock-skills`, which the plugin declares; if one is missing, stop and say which.

## Step 0: Gate and state

1. **Text instead of a spec path:** if the argument is not an existing file, decide from its wording what it is. It is a bug when it describes existing behaviour that is wrong: an error, a crash, a wrong result, or "X happens instead of Y". If it asks for something new or changed on purpose, it is a feature: **stop** and say to run `/gauntlet:ship-grill` first to settle its design. If it is unclear, ask once. For a bug, read the code it points at, then write `.specs/<slug>.md` yourself with `## Bug` (repro steps, expected vs actual), `## Decisions` (only what the report states), `## Acceptance` (the repro, tagged with its surface, plus any check the report implies) and `## Out of scope`. Show it in one AskUserQuestion (approve / edit / "not a bug") while the user is still at the keyboard, then continue with that file as the spec.
2. Read the spec. It must have `## Decisions`, `## Acceptance` and `## Out of scope`, and every Acceptance item must start with a surface tag in brackets naming where to test it, e.g. `[api]`, `[web]`, `[desktop]`, `[ios]`, `[cli]`. If a spec file you were given is missing any of these, **stop** and name what is missing; do not fill gaps in a spec the user wrote.
3. Branch per **Branch** in the shared rules, from a fresh `origin/main`.
4. Create the state folder `$(git rev-parse --git-dir)/ship/<slug>/`. It lives inside git's own folder, so it is never committed and needs no gitignore entry:
   - `state.md`: current step and round, plus the `runId` of the workflow round in flight. Update it at every step change so the run survives a context compaction. If a round was cut off, relaunch it with the same `scriptPath` and args plus `resumeFromRunId`; finished agents return from cache.
   - `ledger.md`: one line per finding handled: `<round> | <fixed|dismissed> | <file>:<line> | <claim> | <reason or commit>`. `<claim>` is the finding's `title` copied verbatim; the review workflow matches repeats on file + title in code.
   - `decisions.md`: the decisions log for the report.
   - `questions.md`: the escalation queue (see **Asking the user**).
   - `evidence/`: screenshots, logs, videos.

## Step 1: Implement

**Bug mode.** If the spec has a `## Bug` section (written by you from a bug description, or by `/gauntlet:ship-grill`) (repro steps, expected vs actual), do this first:
1. Reproduce the bug live on its surface and save the evidence under `evidence/before/`. If it will not reproduce, stop and ask with what you tried; never fix a bug you could not see.
2. Find the root cause and log it in `decisions.md`. If the right fix is a design choice (two reasonable behaviours, or a change to a contract), escalate it.
3. Write a test that fails because of the bug, and commit it with the fix. The fix goes at the root cause, not where the symptom shows.
The Acceptance items must include the repro, so the QA loop proves it no longer happens.


Follow **Commit discipline** in the shared rules. Write tests in their own commits. Every test that backs a bug fix is mutation-checked: revert the fix with a targeted edit (never `git stash`, never a broad `sed`), confirm the test fails, restore the fix.

At a fork the spec's Decisions answer, follow the spec. At a fork they do not answer, apply the **Fix or escalate** rule: if it escalates, queue the question and keep building everything that does not depend on it.

## Step 2: QA loop

Surfaces = the tags on Acceptance items, plus every app or package the diff touches (judge from top-level folders and the repo's CLAUDE.md or README). Record why each surface is in.

Each round is one Workflow run:

```
Workflow({ scriptPath: "${CLAUDE_PLUGIN_ROOT}/workflows/ship-qa-round.js",
  args: { surfaces: [{surface, items, reason}], specPath, round, final: false,
          evidenceDir: "<abs state folder>/evidence", repo: "<abs repo root>" } })
```

Check the proof first: run `test -s` on every `evidence` path and every `videos` path the round returned. A missing or empty file turns that item into a fail (no proof), and a missing video counts like an entry in `missing_videos`; both go into the next round. Never accept a pass whose file you have not checked.

For each `confirmed_bugs` entry: write a failing test, fix, mutation-check, commit. Log `rejected_bugs` in `decisions.md` with the skeptic's reason. A `blocked` entry (for example a sign-in only a person can do) is an escalation. Run the next round on the failed items plus a fresh adversarial pass. **Stop rules** apply.

## Step 3: Review, PR, CI and bots

Run the `gauntlet:ship-review` skill with args `--state <abs state folder> <spec path>`. It runs the local review loop, pushes and opens the PR, then runs the CI and bot loop, using this run's `ledger.md`, `decisions.md` and `questions.md`. When it returns, continue here.

## Step 4: Final pass

Run one QA round with `final: true` (walkthrough video per surface with a UI) and one `ship-local-review-round` with `mode: "deep"` (args as in `ship-review`). If either finds something, fix it, push, and run **one** more `gauntlet:pr-review-wait` round, then stop. If the final pass finds something a second time, escalate it as "not converging" instead of restarting.

## Step 5: Done

Ping "ready to merge" only when all of these hold; otherwise escalate what is missing:
- `${CLAUDE_PLUGIN_ROOT}/skills/pr-review-wait/scripts/ready_block.sh` exits 0 (CI green, every bot thread answered).
- Every fixed bug has a mutation-checked test.
- Every Acceptance item passed live in the last QA round, with an evidence file that `test -s` confirms. Items on a UI surface (`[desktop]`, `[ios]`, `[web]`) passed on a screenshot or video, never a log alone.
- Each tested surface with a UI has one walkthrough video that `test -s` confirms, and `missing_videos` was empty in the final round.

Then: write the full report per **Report rules** at the top of the PR body, add an **Evidence** section: one line per Acceptance item with its result, what its file shows (the `shows` text), and the local path, plus each walkthrough video with the items it covers. Say once at the top that the files are on the author's machine, not attached, mark the PR ready if it was a draft, and send a PushNotification: "<feature>: PR #<n> ready to merge". If the session runs in a worktree you entered, exit it with `action: "keep"`.
