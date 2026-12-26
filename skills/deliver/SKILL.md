---
name: deliver
description: Take an approved spec (a markdown file, usually .specs/<feature>.md) to merge-ready PRs unattended, in the mode its ## Delivery section names (quick, full or stacked) — implement, QA loop, local review loop, PR, CI, final pass — and stop only for decisions the spec does not settle. Also takes a plain bug description instead of a spec. Use when the user types /deliver, or when the session's brief or its coordinator names /gauntlet:deliver and a spec; for any other request to build something, suggest it and wait.
argument-hint: "<path to spec .md> | <bug description> [--testers 2]"
---

# deliver

Carry one spec from approved to merge-ready without the user watching. The user is pinged for two things only: a decision the spec does not settle, and "ready to merge". Merging is theirs.

Delivery rules: `references/delivery-rules.md` in this skill's folder (Delivery mode, Local checks, Light agents, Branch, Commit discipline, Decide once, Shortcuts, Mutation check, Report rules, Ticket status, Watchdog on every Workflow run, Cleanup, Fix or escalate, Implementer agents, Stop rules, Asking the user; Worktree tripwire only if you are not already in a worktree, which its first paragraph says how to tell).

Part of the gauntlet plugin: its workflows are in `${CLAUDE_PLUGIN_ROOT}/workflows/`, and its sibling skills are `gauntlet:e2e`, `gauntlet:review`, `gauntlet:crossexam` and `gauntlet:pr-review-wait`. Also depends on the plugins `ponytail`, `mattpocock-skills` and `pstack`, which the plugin declares; if one is missing, stop and say which.

## Step 0: Gate and state

Move the ticket to In Progress per **Ticket status** in the shared rules. Take any `--testers 2` flag off the argument before reading it; Step 2 passes it on. The rest of the argument is the spec path or bug description.

1. **Text instead of a spec path:** if the argument is not an existing file, decide from its wording what it is. It is a bug when it describes existing behaviour that is wrong: an error, a crash, a wrong result, or "X happens instead of Y". If it asks for something new or changed on purpose, it is a feature: **stop** and say to run `/gauntlet:grill` first to settle its design. If it is unclear, ask once. For a bug, read the code it points at, then write `.specs/<slug>.md` yourself with `## Bug` (repro steps, expected vs actual), `## Decisions` (only what the report states), `## Acceptance` (the repro, tagged with its surface, plus any check the report implies) and `## Out of scope`. Show it in one AskUserQuestion (approve / edit / "not a bug") while the user is still at the keyboard, then continue with that file as the spec.
2. Read the spec. It must have `## Decisions`, `## Acceptance` and `## Out of scope`, and every Acceptance item must start with a surface tag in brackets naming where to test it, e.g. `[api]`, `[web]`, `[desktop]`, `[ios]`, `[cli]`. If a spec file you were given is missing any of these, **stop** and name what is missing; do not fill gaps in a spec the user wrote.
   Then read its mode from `## Delivery` per **Delivery mode**, and say it in one line. `quick`: follow `${CLAUDE_PLUGIN_ROOT}/skills/deliver-lite/SKILL.md` from its Step 1 item 2 instead of the rest of this skill. `stacked`: finish this step, then follow `references/stacked.md`. `full`: carry on here.
3. Branch per **Branch** in the shared rules, from a fresh `origin/main`. Outside a Conductor workspace or other worktree, never create or switch a branch in the checkout you started in: other sessions may be working there. First run the sweep, then enter a worktree, both per **Worktree tripwire** (steps 1–5).
4. Create the state folder `$(git rev-parse --git-dir)/ship/<slug>/`. It lives inside git's own folder, so it is never committed and needs no gitignore entry:
   - `state.md`: current step and round, plus the `runId` of the workflow round in flight. Update it at every step change so the run survives a context compaction. If a round was cut off, relaunch it with the same `scriptPath` and args plus `resumeFromRunId`; finished agents return from cache.
   - `ledger.md`: one line per finding handled: `<round> | <fixed|dismissed> | <file>:<line> | <claim> | <reason or commit>`. `<claim>` is the finding's `title` copied verbatim; the review workflow matches repeats on file + title in code.
   - `decisions.md`: the decisions log for the report.
   - `questions.md`: the escalation queue (see **Asking the user**).
5. Create the evidence folder `<repo root>/.context/ship/<slug>/evidence/` for screenshots, logs and videos. It sits in the working tree so the user can open it in Finder, not inside hidden `.git`. If `git check-ignore -q .context` fails, append `.context/` to `$(git rev-parse --git-common-dir)/info/exclude` so it is never committed. Give the user absolute paths to anything in it.
6. **Baseline.** Before any change, run the **Local checks** once on the fresh branch, and read the latest CI run on main (`gh run list --branch main --limit 1`, its failed jobs with `gh run view <id> --log-failed`). Log every failure already there in `decisions.md` as `baseline: <check> fails before any change`, and give the list to every implementer. Those are not this run's to fix; only new failures count against the change.

## Step 1: Implement

Implementation subagents write the code; this session is the checker. The checker's context stays clear for QA and review, and it judges the work cold, the way a reviewer would.

### Plan the split

Use one implementer by default. Use two or three when the spec splits into **slices**: parts that own disjoint files and can each pass build and tests without another slice's unwritten code (for example a backend slice and a frontend slice that meet at a contract the spec already fixes). Shared groundwork that every slice depends on (a migration, schema, shared types) is a **foundation**: one implementer builds and commits it first, then the slices fan out from that commit. Never more than three implementers at once; the machine is short on RAM and disk.

**Front-load the questions.** Before launching, read the spec against the code it touches and queue in `questions.md` every fork it leaves open that **Fix or escalate** sends to the user. Launch the implementers on everything that does not depend on those forks, then ask them per **Asking the user** while the implementers work.

For each slice, write down before launching: the files and folders it owns, the interfaces it consumes from other slices, and its Acceptance items. Log the split and why in `decisions.md`. Bug mode always uses one implementer.

Each extra slice gets its own worktree, so commits, indexes and test runs never collide: `git worktree add "$WORKTREE_ROOT/../<worktree name>-<slice>" -b <branch>-<slice> <branch>` (after the foundation commit, if any), plus its own dependency install. Log each in `processes.md` as `slice worktree`.

**Bug mode.** If the spec has a `## Bug` section (written by you from a bug description, or by `/gauntlet:grill`) (repro steps, expected vs actual), do this yourself first:
1. Reproduce the bug live on its surface and save the evidence under `<evidence folder>/before/`. If it will not reproduce, stop and ask with what you tried; never fix a bug you could not see.
2. Find the root cause and log it in `decisions.md`. If the right fix is a design choice (two reasonable behaviours, or a change to a contract), escalate it.
The subagent then writes a test that fails because of the bug and commits it with the fix, at the root cause rather than where the symptom shows. The Acceptance items must include the repro, so the QA loop proves it no longer happens.

### Brief the subagents

Start each implementer as a fresh agent with the Agent tool, pinned per **Implementer agents** in the shared rules, all slices in the same turn. It sees none of this session, so the brief carries everything:
- Its worktree root and branch as absolute paths, and that it works only there.
- When split: its slice, the files it owns, the files other slices own (read-only for it), and the interfaces it consumes. Needing to edit a file outside its slice is a fork it reports instead of making the edit.
- The spec path, this skill's `references/delivery-rules.md` (it follows **Commit discipline**, **Decide once** and **Fix or escalate**), and the repo's `CLAUDE.md`, `AGENTS.md` and `.claude/rules/` files it must read.
- Every fact you already gathered (file:line) and every decision already settled, including bug mode's root cause.
- The **Local checks** and how to run the test files next to the code it changes, with build output inside the worktree per **Worktree tripwire** step 5. The full suite is CI's.
- Forks: where the spec's Decisions answer, follow them. Where an unanswered fork falls under **Fix or escalate**'s escalate list, it builds everything that does not depend on it and reports the question; it never asks the user itself.
- Shortcuts: it follows **Shortcuts** in the delivery rules, and reports each one it took so this session can ask the user.
- It starts no agents of its own: no reviewer, no helper. This session reviews its work.
- Its report, written in full to `<state folder>/implementer-<slice>.md` (`implementer.md` when not split). The first line is `Status: DONE`, `DONE_WITH_CONCERNS`, `BLOCKED` or `NEEDS_CONTEXT`. Then: commits (sha and subject), every judgement call with the four facts of **Report rules**, `Shortcuts` (each one, or "none"), the exact test and build commands with pass counts, anything not done or not verified, and every process it started and whether it stopped it. Its reply to you is only the status line, the commits, its shortcuts and anything not done, under 15 lines.

Wait for every completion notification; never predict a result. Read each report file and act on its status:
- `DONE`: verify below.
- `DONE_WITH_CONCERNS`: read the concerns first, then verify.
- `NEEDS_CONTEXT`: answer from the spec or the code and SendMessage it back. If only the user can answer, queue it per **Asking the user**.
- `BLOCKED`: change something before it tries again: more context, a smaller slice, or the rescue below. Never send a stuck agent the same brief again.

### Verify their work

When split, first integrate: merge each slice branch into the run branch in turn (`mattpocock-skills:resolving-merge-conflicts` on any conflict), then remove each slice worktree and branch and mark it `stopped` in `processes.md`. Then treat every report as claims to check against the combined branch. The step is done when all of these hold on your own checks:
1. **Spec.** Read the whole diff since the branch's base. Every Decision is honoured, nothing from Out of scope was built, and every Acceptance item has code that serves it.
2. **Rules.** The diff follows the repo's rule files, including any review gate they require.
3. **Green.** The **Local checks** and the test files next to the changed code pass on your own run. Then push and open the draft PR per `gauntlet:review` Step 2, so CI runs the full suite while QA runs.
4. **Commits.** One logical unit per commit, code commits before test commits, and nothing staged outside this task's files.
5. **Mutation.** Every test that backs a bug fix passes **Mutation check** in the shared rules.
6. **Shortcuts.** Look for ones the report left out. Replace each with the direct version, or put it to the user per **Shortcuts**.
7. **Logs.** Its judgement calls are in `decisions.md`, its escalations in `questions.md`, its processes in `processes.md`, and anything it left running is stopped per **Cleanup**.

When a check fails, send the gaps, each with file:line and what the spec expects, to the subagent whose slice owns those files with SendMessage so it keeps its context, then verify again. Three rounds that still fail a check get one **rescue**: stop that implementer and start a fresh one, pinned per **Implementer agents** (high effort), briefed as before plus its report file, the failing checks and what the three rounds tried. If the rescue still fails a check, escalate as "not converging".

## Step 2: QA loop

Run the `gauntlet:e2e` skill with args `--state <abs state folder> <spec path>`, plus `--testers 2` when /deliver got it. It tests every Acceptance item live, fixes confirmed bugs with mutation-checked tests, checks the proof files, and writes `qa.md` in the state folder. Escalations it queues go in this run's `questions.md`. When it returns, continue here.

## Step 3: Review, PR and CI

Run the `gauntlet:review` skill with args `--state <abs state folder> <spec path>`. It runs the local review loop, pushes and opens the PR, then gets CI green, using this run's `ledger.md`, `decisions.md` and `questions.md`. When it returns, continue here.

## Step 4: Final pass

Run `gauntlet:e2e` with args `--state <abs state folder> --final <spec path>` (walkthrough video per surface with a UI) and one `ship-local-review-round` with `mode: "deep"` and no `since`, so it reviews the whole branch (args as in `review`; arm a watchdog). If either finds something, fix it, push, and run **one** more `gauntlet:pr-review-wait` round, then stop. If the final pass finds something a second time, escalate it as "not converging" instead of restarting.

## Step 5: Done

Ping "ready to merge" only when all of these hold; otherwise escalate what is missing:
- `${CLAUDE_PLUGIN_ROOT}/skills/pr-review-wait/scripts/ready_block.sh` exits 0 (CI green, every review thread answered).
- Every fixed bug has a mutation-checked test.
- `processes.md` has no line still marked `running`, and the **Cleanup** check finds nothing this run left behind.
- The final `gauntlet:e2e` run returned done: every Acceptance item passed live with checked proof, and each UI surface has a walkthrough video (`qa.md`).

Then: write the full report per **Report rules** at the top of the PR body, add an **Evidence** section built from `qa.md`: one line per Acceptance item with its result, what its file shows, and the local path, plus each walkthrough video with the items it covers. Say once at the top that the files are on the author's machine, not attached, mark the PR ready if it was a draft, move the ticket to In Review per **Ticket status**, and send a PushNotification: "<feature>: PR #<n> ready to merge".

**Late feedback.** When the user asks for a change after this point, follow **Late feedback** in the shared rules.

**Briefing.** Every run ends with one, ready or not (an escalation stop too): have a Sonnet agent write `<evidence folder>/briefing.json` per **Light agents** and `${CLAUDE_SKILL_DIR}/references/briefing.md`; check it, rebuild the evidence page (`python3 ${CLAUDE_PLUGIN_ROOT}/skills/e2e/scripts/evidence_page.py "<evidence folder>"`) so the briefing sits above the evidence, and open it: `open "<evidence folder>/index.html"`. Never only say that the evidence is ready. If the session runs in a worktree you entered, delete its `.build-output/` folder, then exit it with `action: "keep"`. If the user merges in this session, finish **Cleanup** step 6 then: remove the worktree and branch, and delete every simulator this run created.
