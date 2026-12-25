---
name: deliver-lite
description: Take a small change from a spec or a one-line description to an open PR in a single pass — implement with tests, one live check of each Acceptance item, one shallow review, PR, CI green. Only runs when the user types /deliver-lite; never invoke it on your own inference.
argument-hint: "<path to spec .md> | <description of the change or bug>"
disable-model-invocation: true
---
**Codex:** follow **Running in Codex** in `${CLAUDE_PLUGIN_ROOT}/skills/deliver/references/delivery-rules.md` for the Claude-only tools and paths below.

# deliver-lite

`/gauntlet:deliver` for small changes, and what /deliver runs for a spec in `quick` mode: every stage runs **once**. No loops, no state folder, no final pass. When a stage finds more than one pass can settle, say so in the report and suggest `/gauntlet:deliver` or `/gauntlet:review`.

Shared rules: `${CLAUDE_PLUGIN_ROOT}/skills/deliver/references/delivery-rules.md` (Local checks, Light agents, Branch, Commit discipline, Decide once, Shortcuts, Ticket status, Cleanup, Fix or escalate). Uses the workflow `${CLAUDE_PLUGIN_ROOT}/workflows/crossexam.js` and the skill `gauntlet:pr-review-wait`.

## Step 1: Spec and branch

First move the ticket to In Progress per **Ticket status** in the shared rules.

1. **Spec.** If the argument is a file with `## Decisions`, `## Acceptance` and `## Out of scope`, use it. If it is text, read the code it points at and write `.specs/<slug>.md` in the format of step 2 of `${CLAUDE_PLUGIN_ROOT}/skills/grill/SKILL.md` (with `## Bug` for a bug). Show it in one AskUserQuestion (approve / edit / use `/gauntlet:grill` first) and continue with the approved file.
2. **Branch** per **Branch** in the shared rules, from a fresh `origin/main`. In a worktree (the first paragraph of **Worktree tripwire** says how to tell), `git switch -c`. Otherwise enter a worktree with `EnterWorktree`, the branch name as `name`, so the checkout other sessions use stays untouched.
3. **Baseline.** Before any change, run the **Local checks** once. Note every failure already there for the report; only new failures count against the change.

## Step 2: Implement

Follow `mattpocock-skills:tdd`: a failing test first, then the code. Pick each test's tier and write it on fakes per `gauntlet:write-tests`. For a bug, reproduce it first and fix at the root cause. When an operation has modes, follow **Decide once**. Commit per **Commit discipline**. At a fork the spec does not settle, apply **Fix or escalate**: an escalation goes in a list for Step 5 while you build everything that does not depend on it.

Done when the **Local checks** and the test files next to the changed code pass. The full suite is CI's.

## Step 3: One live check

Check each Acceptance item yourself, once, on its surface (call the API, run the CLI, drive the web page or app), and save one proof file per item under `<repo root>/.context/ship/<slug>/evidence/` (append `.context/` to `$(git rev-parse --git-common-dir)/info/exclude` if `git check-ignore -q .context` fails). Confirm each with `test -s`.

Take every web screenshot with Playwright, never with a browser extension's or the OS's screenshot tool: those save small JPEGs that blur on the evidence page. Use a Chromium viewport of about 1280x800 with `deviceScaleFactor: 2` and save `page.screenshot()` as a `.png`, clipped to the part of the page that proves the item when the full page would hide it. Use the repo's own Playwright (`node_modules/.bin` of the app under test). If it is missing, run `npm install --no-save playwright && npx playwright install chromium` and say so in the report. You may still explore in a browser tab, but the saved proof comes from Playwright. Check each image is at 2x: `sips -g pixelWidth` (macOS) or `file` shows twice the CSS width it captured. A full-window shot is 2560 wide.

A failing item gets a failing test, a fix and a re-check of that item only. Stop everything you started per **Cleanup** before moving on.

## Step 4: One review

```
Workflow({ scriptPath: "${CLAUDE_PLUGIN_ROOT}/workflows/crossexam.js",
  args: { target: "origin/main", mode: "shallow", spec: "<spec path>" } })
```

Fix each **act on** finding you confirm in the code, with a test when it is a behaviour bug, and commit. Escalations per **Fix or escalate** join the Step 5 list. **Consider** and **noted** findings go in the report, unfixed.

## Step 5: PR and CI

Push (fix what pre-push hooks report; never `--no-verify`) and open the PR with `gh pr create` per the repo's PR rules: a short summary, the Acceptance items with their proof paths, and any escalations under "Open decisions", as a **draft** if there are any. Then run `gauntlet:pr-review-wait` once.

## Step 6: Report

In chat, in plain words: what changed, each Acceptance item with pass or fail and its proof path, review findings fixed and left, CI state, the PR link. Write the briefing per `${CLAUDE_PLUGIN_ROOT}/skills/deliver/references/briefing.md` into the evidence folder, with each decided-for-you fork in `decided_for_you`, build the page (`python3 ${CLAUDE_PLUGIN_ROOT}/skills/e2e/scripts/evidence_page.py "<evidence folder>"`) and open `<evidence folder>/index.html`. Ask the open decisions in one AskUserQuestion round; with none open, move the ticket to In Review per **Ticket status**.

When the user asks for a change after this point, follow **Late feedback** in the shared rules.
