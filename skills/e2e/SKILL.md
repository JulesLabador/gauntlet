---
name: e2e
description: Prove a branch works live — test every Acceptance item of a spec on its real surface (API, CLI, web, desktop, iOS), have a skeptic re-run each reported bug, fix the confirmed ones with mutation-checked tests, and loop (up to 5 rounds) until every item passes with checked proof — screenshots or video for UI items, one walkthrough video per UI surface on the final round. Use when the user types /e2e, or says "QA this branch", "prove it works", "validate this against the spec", "e2e test this and fix what breaks", or similar. /deliver runs it for its QA steps.
argument-hint: "[--state <folder>] [--final] [--testers 2] [spec path]"
---

# e2e

Prove, live and with files a reader can open, that the branch does what its spec's Acceptance items say. Fixing a confirmed bug never needs the user's approval.

Shared rules: `${CLAUDE_PLUGIN_ROOT}/skills/deliver/references/delivery-rules.md` (Local checks, Commit discipline, Shortcuts, Mutation check, Watchdog on every Workflow run, Cleanup, Fix or escalate, Implementer agents, Stop rules, Asking the user, Codex seats).

Part of the gauntlet plugin: uses the workflow `${CLAUDE_PLUGIN_ROOT}/workflows/ship-qa-round.js` and its `gauntlet:skeptic` agent.

## Step 0: Set up

**Called by /deliver** (`--state <folder>` given): the branch, spec, state folder and evidence folder (`<repo root>/.context/ship/<slug>/evidence/`) already exist. Use them and go to Step 1.

**Otherwise:**
1. **Spec.** Use the argument if it is a file, else a `.specs/*.md` file the branch adds or changes (`git diff --name-only origin/main...HEAD -- .specs`). It must have `## Acceptance` with every item starting with a surface tag (`[api]`, `[web]`, `[desktop]`, `[ios]`, `[cli]`). If there is no such spec, **stop** and say so; do not invent Acceptance items.
2. **State folder** `$(git rev-parse --git-dir)/ship/<slug>/` (slug = branch name without the user/date prefix) with `state.md`, `decisions.md` and `questions.md`, plus the evidence folder `<repo root>/.context/ship/<slug>/evidence/`, in the formats and ignore rule /deliver uses. If it already exists, resume from `state.md`.

## Step 1: Surfaces

Surfaces = the tags on Acceptance items, plus every app or package the diff touches (judge from top-level folders and the repo's CLAUDE.md or README). Record why each surface is in.

## Step 2: QA loop

Before round 1, save the process baseline per **Cleanup**.

**Preflight** before every round, so no tester starts on a broken environment. For each surface, check:
- the stack it tests answers and runs this branch: the server's working folder is this worktree and the code it serves is at `git rev-parse HEAD`;
- the sign-in its items need works (the repo's dev sign-in, or a session that is still valid);
- the tools it needs exist: Playwright for web, the simulator's tap and type tools for iOS, the CLI on the path.

Fix what fails before launching. A precondition only a person can fix goes to `questions.md`, and that surface sits out the round.

Each round is one Workflow run, with a watchdog armed in the same turn. Record its `runId` in `state.md`; if a round is cut off, relaunch it with the same args plus `resumeFromRunId`.

```
Workflow({ scriptPath: "${CLAUDE_PLUGIN_ROOT}/workflows/ship-qa-round.js",
  args: { surfaces: [{surface, items, reason}], specPath, round, final, testersPerSurface,
          evidenceDir: "<abs repo root>/.context/ship/<slug>/evidence", repo: "<abs repo root>",
          recorder: "${CLAUDE_PLUGIN_ROOT}/skills/e2e/scripts/recorder.cjs" } })
```

`final` is true only with `--final`. `testersPerSurface` is 2 only with `--testers 2`; otherwise leave it out.

**Two testers** (`--testers 2`): each non-final round splits every surface's items between two testers working at once, each with its own records, browser and evidence subfolder (`<surface>/t1/`, `<surface>/t2/`); final rounds keep one tester so one walkthrough video covers every item. Every tester and skeptic in such a round shares one running app, so before each such round start the app and its stack yourself, add them to `processes.md`, and name their URLs in each surface's `reason`. They use that stack and leave it running; you stop it per **Cleanup**.

After each round:
1. **Check the proof.** Run `test -s` on every `evidence` path and every `videos` path the round returned. A missing or empty file turns that item into a fail (no proof). A missing video counts like an entry in `missing_videos`. A walkthrough video must be high quality with the pointer visible: check a web video with `ffprobe` (at least 2560 pixels wide) and look at a few frames (`ffmpeg -ss <t> -i <video> -frames:v 1 <png>`) to see the pointer and a click ring; a video that fails either counts as missing. Never accept a pass whose file you have not checked.
2. **Fix.** For each `confirmed_bugs` entry: write a failing test at the tier `gauntlet:write-tests` picks, fix at the root cause, run the **Mutation check**, commit per **Commit discipline**.
3. **Log.** `rejected_bugs` go in `decisions.md` with the skeptic's reason. `disputed_bugs` (the Claude and Codex skeptics disagree on whether the bug is real, see **Codex seats**) go in `questions.md`, one question each with both `claude_verdict` and `codex_verdict`; fix one only once the user says it is real. A `blocked` entry (for example a sign-in only a person can do) and anything **Fix or escalate** says to escalate go in `questions.md`.
4. **Clean up.** Copy the round's `started` list into `processes.md`, then stop and check per **Cleanup**: every simulator, app, server, tab and stack the testers, skeptics or your own fixes started is shut down before the next round or before returning. Put each `left_running` entry on the ledger and stop it.
5. **Next round** on the failed items, items without proof and missing videos, plus a fresh adversarial pass. **Stop rules** apply.

With `--final`: run one round. Fix what it confirms and re-run only what failed; if the same item fails again, queue it as "not converging".

## Step 3: Result

Write `qa.md` in the state folder, replacing any earlier one:
- One line per Acceptance item: `<surface> | <pass|fail|skipped> | <shows> | <absolute evidence path>`.
- Each walkthrough video: `<surface> | <absolute path> | <items it covers>`.
- Open escalations, by their line in `questions.md`.

QA is **done** when every Acceptance item passed in the last round with a `test -s`-confirmed file, every UI item (`[desktop]`, `[ios]`, `[web]`) passed on a screenshot or video, and with `--final`, every UI surface has a confirmed walkthrough video, and `processes.md` has no line still marked `running`.

Then build the evidence page, done or not: `python3 ${CLAUDE_PLUGIN_ROOT}/skills/e2e/scripts/evidence_page.py "<evidence folder>"`. It writes `index.html` there: the final result a user would see: for each surface, every image from the newest round that tested that surface (a final pass run as a web round then an api round shows both), with every image in one self-contained file, headed by its Acceptance item, result and surface, with numbered boxes over what matters and, under the image, what it proves and its context, from the testers' `images.json` entries. Images are grouped by their `feature`. The page has two columns: a sticky contents sidebar (briefing sections, then each feature and each image) and the content. An entry with a `before` shot of the same screen (a `before/` repro) shows it in a Before column beside the image. Before building, read every `images.json` and make the same feature carry the same name on every surface, so the web and iOS shots of one screen land in one group; give any entry without a `feature` one. A round that re-ran only some of a surface's items replaces that surface's proof, so first copy the surface's still-valid images and their `images.json` entries from the earlier round into it. An image under "Not described" has no entry: view it, add its `look_for` and marks to its folder's `images.json`, and rebuild until that section is gone. A `briefing.json` in the evidence folder (written by /deliver at the end) is rendered above the evidence; leave it in place when you rebuild. When the user asks for a change once the page exists, follow **Late feedback** in the shared rules. Then open the page and the folder, where the videos stay: `open "<evidence folder>/index.html" "<evidence folder>"` on macOS (`xdg-open` each on Linux).

**Called by /deliver:** return to it with done or not done; /deliver handles escalations and the report.
**Otherwise:** ask the queued questions per **Asking the user**, then report done or not done with the `qa.md` table.
