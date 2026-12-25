# Delivery rules

Used by the `deliver`, `deliver-lite`, `e2e`, `review`, `grill` and `fix` skills.

## Worktree tripwire

**Already in a worktree?** You are when `git rev-parse --path-format=absolute --git-dir` and `git rev-parse --path-format=absolute --git-common-dir` print different paths, unless `git rev-parse --show-superproject-working-tree` prints a path (then it is a submodule). A Conductor workspace is a worktree. Run the tripwire below only when you are not in one.

Worktree mode exists so the user can run several deliveries at once, one per window, without the windows colliding on files or branches. The risk it introduces: a change accidentally lands in the **main checkout** instead of the worktree. Three layers stop that. The first two make it unlikely; the third makes a slip impossible to miss.

1. **Record the tripwire baseline first, while still in the main checkout.** Capture the main checkout root and its exact current dirty state:
   ```bash
   MAIN_ROOT="$(git rev-parse --show-toplevel)"
   git -C "$MAIN_ROOT" status --porcelain > "$SCRATCHPAD/main_baseline.txt"
   ```
   `$SCRATCHPAD` here means your session scratchpad directory (given in your environment). Keep the baseline file there so it lives outside both checkouts. Saving the baseline (instead of demanding a clean main checkout) means any uncommitted work the user already had is tolerated; only **new** changes are caught.

2. **Enter the worktree with `EnterWorktree`, not `git worktree add`.** `EnterWorktree` switches the whole session's working directory into the worktree, so the harness itself treats the worktree as the project root. Relative paths and the default shell directory all re-point. Pass the branch name as the worktree `name` so the branch follows the repo convention.

3. **Pin the worktree root and only ever build paths from it:**
   ```bash
   WORKTREE_ROOT="$(git rev-parse --show-toplevel)"
   ```
   From here on, every file path must be relative, or built from `$WORKTREE_ROOT`. Never reuse an absolute path captured before entering the worktree, and never type a path under `$MAIN_ROOT`.

4. **The tripwire (run it before and after every commit).** Compare the main checkout's current state to the baseline:
   ```bash
   git -C "$MAIN_ROOT" status --porcelain | diff - "$SCRATCHPAD/main_baseline.txt"
   ```
   If the diff is non-empty, a change leaked into the main area. **Stop the whole run immediately.** Do not commit, do not continue. Report which files leaked and that the run was halted. Recovering silently is not allowed; the halt is the safety guarantee.

5. **Keep the worktree cheap on disk.** The checkout itself is small; build output is what fills a disk, because tools like Xcode give every folder path its own build cache (about 1 GB each).
   - Before creating the worktree, make sure `.claude/worktrees/` is ignored: if `git check-ignore -q .claude/worktrees` fails, append `.claude/worktrees/` to `$(git rev-parse --git-common-dir)/info/exclude`.
   - Point every build's output inside the worktree, at `$WORKTREE_ROOT/.build-output/`: `xcodebuild -derivedDataPath "$WORKTREE_ROOT/.build-output/DerivedData"`, and the same folder as the XcodeBuildMCP `derivedDataPath` session default. Never build into the shared default cache.
   - When the run ends (ready to merge, or stopped), delete `$WORKTREE_ROOT/.build-output/`. Keep the checkout: a later CI fix may still need it.
   - **Sweep at the start of every run**, from the main checkout: for each worktree under `.claude/worktrees/` whose branch's PR is merged (`gh pr view <branch> --json state --jq .state` is `MERGED`) and whose `git status --porcelain` is empty, run `git worktree remove <path>` and `git branch -D <branch>`. Never remove a worktree with uncommitted changes or an open PR; list those in the report instead.

## Cleanup

The user's machine is short on RAM and disk. Whatever a step starts, that step stops before it reports done. Other sessions run on the same machine, so stop only what this run started.

1. **Simulators: reuse, and delete what you create.** Each simulator grows to 2–5 GB once an app is installed, so never make one per run. Use an existing one that is **Shutdown** and fits the device and OS you need (`xcrun simctl list devices available`); a **Booted** one may be another session's, so skip it. Pin it by UDID. Create one only when no existing simulator fits, and record it in the ledger as `created simulator`.
   **Boot it slim** when `simslim` is installed (`command -v simslim`): once per simulator, `simslim on <udid> --except search,store,photos --preserve-boot-state`, adding any category an Acceptance item needs (`simslim profiles`); boot with `simslim boot <udid>` and confirm with `simslim verify <udid>` using the same `--except`. Before UI tests, switch accessibility on: `xcrun simctl spawn <udid> defaults write com.apple.Accessibility AccessibilityEnabled -bool true`, and the same for `ApplicationAccessibilityEnabled`; with it off the UI-test runner aborts on "Timed out waiting for AX loaded notification". A slim simulator uses a fraction of the RAM. The repo's own simulator rules win where they say more.
2. **Baseline, before the first launch.** Save what is already running into the state folder (or the scratchpad when there is none):
   ```bash
   { xcrun simctl list devices booted; lsof -nP -iTCP -sTCP:LISTEN; } > "<state folder>/process_baseline.txt" 2>/dev/null
   ```
3. **Ledger, at the moment you start something.** Append one line to `<state folder>/processes.md`: `<kind> | <id> | <started by> | running`. Kinds and ids: booted simulator (UDID), created simulator (UDID), app on a simulator (UDID + bundle id), dev server or watcher (PID + port), background Bash or Monitor (task id), browser tab (tab id), local stack such as `supabase start` or `docker compose up` (its folder), screen recording (task id). Workflow agents cannot share this file: they return what they started, and you copy it into the ledger when the round returns.
4. **Stop it when the phase that needed it ends**: at the end of every QA round, after a skeptic finishes, and at the end of the run. Mark each ledger line `stopped`.
   - App: `xcrun simctl terminate <udid> <bundle id>`. Simulator: `xcrun simctl shutdown <udid>`; one you created is then deleted with `xcrun simctl delete <udid>`, never kept for later. Then, only if `xcrun simctl list devices booted` is empty, `osascript -e 'quit app "Simulator"'`.
   - Background Bash, Monitor or recording: TaskStop. A bare PID: `kill <pid>`, then `kill -9 <pid>` if it is still alive after 5 seconds.
   - Browser tabs you opened: close them.
   - Local stacks: `supabase stop`, `docker compose down`.
5. **Check.** Run the baseline commands again and compare. A ledger item still running gets stopped now. Something new that is not in the ledger may belong to another session: list it in the report and never kill it.
6. **Disk.** Delete build output per the worktree rules and scratch recordings or screenshots that are not evidence. Never delete a file `qa.md` or the report points to. Once the PR is merged and the user has seen the evidence, remove this run's worktree and branch in the same session (`git worktree remove`, `git branch -D`, only when its `git status --porcelain` is empty) rather than leaving them for the next sweep, and say how much disk was freed.

A round, a skill and a run are not done while `processes.md` has a line still marked `running`.

## Branch

Derive the username from GitHub so the skill works for whoever runs it (do not hardcode a name): `gh api user --jq .login`. Follow the repo's branch convention if it documents one; otherwise use `<user>/<MMM-DD>-<slug>` (lowercase month-day from `date +%b-%d`).

## Commit discipline

- **One logical unit per commit.** Never bundle ten unrelated changes into one commit. The user reads the diff commit by commit to understand the change; a giant commit defeats that.
- **Code commits come first, then test commits, then doc commits.** Group all the code commits together so the user can read the code evolution top to bottom without test or doc noise. Tests and docs are never mixed into a code commit.
- **Commit messages:** imperative subject; the body explains *why*, and any wire-contract or migration implication.
- **Stage by explicit path.** Another session may share the checkout; never `git commit -a` or `git add -A`.
- In worktree mode, run the **tripwire** before and after each commit.
- **Never force-push.** A rejected push means the remote moved: a reviewer, a bot or another session pushed. Fetch, read what landed, and rebase or merge onto it. Force-push only when the user asks, or to a stacked delivery's own branches after a restack (`--force-with-lease`, per `stacked.md`).

While implementing, follow the repo's own `CLAUDE.md`, `AGENTS.md`, `.claude/rules/` and docs: read the relevant doc before editing that area, and update it after.

**Keep a running decisions log as you go.** Every time you make a judgement call (which approach, which name, how to read an ambiguous ticket, a trade-off with real pros and cons), append it to the skill's decisions log right then, with the four facts the report needs (see the report rules). Writing it live, not reconstructing it at the end, is the only way the report ends up complete.

## Delivery mode

The spec's `## Delivery` section names one mode and its reason; /grill and /fix pick it, /deliver runs it. The user can override it by naming another mode.

| Mode | Pick it when | /deliver runs |
|---|---|---|
| `quick` | The estimate is under ~300 code lines, on one surface, with no new screen or flow, no migration, and nothing touching money, security or personal data | `deliver-lite` Steps 1–6 |
| `full` | Anything else that fits under the size cap | /deliver Steps 1–5 |
| `stacked` | The estimate is over the size cap | `${CLAUDE_PLUGIN_ROOT}/skills/deliver/references/stacked.md` |

**Size cap: ~1,000 code lines per pull request.** Count code only: tests, fixtures, specs, docs, lockfiles and generated files are free. Estimate from the files the spec touches and the size of similar past changes (`git log --stat`).

A `stacked` spec lists its pull requests in merge order, each under its own heading in `## Delivery`:

```
## Delivery
Mode: stacked. About 2,400 code lines: a migration, the API, then the screen.

### PR 1: Store proposal links
Decisions 1–3. Acceptance 1–2. About 500 code lines.
```

Each pull request is safe to merge and deploy on its own: CI passes on it alone, and main never shows users a half-built feature. Groundwork first (migrations, unused endpoints), the screen that exposes it last. A spec with no `## Delivery` section runs as `full`.

## Local checks

CI runs the full test suites. Before every push, this machine runs the **local checks**:
- the repo's lint and format check and the typecheck of each app the change touches (for example `npm run check` and `npm run typecheck` in each touched app);
- the test suites of the features the change touches: every test file that imports a changed module, in each runner the repo has for it (for example the backend's Postgres tests `*.pg.test.ts` beside its unit tests, and the frontend tests of each touched feature folder).

**Push once per stage**: when Implement is verified, when the QA loop ends, when the review loop ends, and with each CI fix. A push restarts CI and cancels the run in flight, so commits in between wait for the stage's push. Push a draft PR at the first of these, so CI runs while QA and review do. A CI failure is fixed per `gauntlet:pr-review-wait`.

## Decide once

A **mode** is the way one operation runs when a mix of inputs decides it: a search runs by price limit, by price sort or best first.

- Work the mode out once, in a function that returns its name from a closed set: `"price_limit" | "price_sort" | "best_first"`.
- Hand on the name in place of the flags it came from.
- Branch on the name with an exhaustive switch or a typed lookup table, so a new mode fails the typecheck or a test until it is handled.

A plain `if` is right for everything else: a stored field (`status`, `kind`) read in several places, each for its own reason; a display prop; a choice made and used inside one function. Moved code keeps its shape unless the spec changes it. The repo's own rule wins where it differs.

## Shortcuts

A **shortcut** is code shaped by what was quick to reuse instead of by what the step does: a made-up object passed in only to satisfy a function, a value read by its position in someone else's structure, a cast that hides a mismatch, a copied block, a hard-coded value, a case left unhandled.

1. **Write the direct version first.** Say in one sentence what the step does ("Sabre's answer in, hotel details out"). The code should read like that sentence. When an existing function does that job plus another, split it and call the part you need.
2. **Surface every shortcut you still want.** The user decides. Queue it in `questions.md` under the heading **Shortcut** the moment you take it, and ask per **Asking the user**: what the step should do, what the shortcut does instead (as a drawing), why you want it, and what the direct version costs. The direct version is the recommended option unless it breaks something, and then name what it breaks.
3. **Report it.** An implementer lists its shortcuts in its report under `Shortcuts`, or writes `Shortcuts: none`. The final report has a **Shortcuts** group with each one and the user's answer.

"It works and is tested" is no reason to keep one. A reviewer who points at a shortcut is right until the user says otherwise.

Example: picking a hotel needed Sabre's answer translated for a form. The existing function translated it and also wrote it into an itinerary item, so the code built a blank item, filled it, copied the details out and threw it away. Direct version: a translate function that both callers use.

## Ticket status

The **ticket** is the tracker issue this work delivers: the one the user named or linked, else the id in the branch name, the spec or the PR title (`[ANA-1234]`). Work with no ticket skips this section. Move the ticket with the tracker's own tools (Linear: `UpdateIssue`) to the team's state of that name, or its nearest one.

- **In Progress**: the session's first action, when the ticket sits in a backlog or to-do state.
- **In Review**: the last action before telling the user the PR is ready, once the PR is out of draft, CI is green and no question waits on the user. Until all three hold it stays In Progress.

A move that fails (no tracker tool, no such state) goes in the report as one line.

## Late feedback

**Late feedback** is a change the user asks for once the evidence page exists, up to the merge. The page is their source of truth for what happened, so the change is delivered when the page shows it. Proof is **stale** when the final commit would no longer produce it: a moved button makes every image of that screen stale, whatever the image was taken to prove.

1. **Sort the proof.** Mark every image, API check and video on the page current or stale. Done when each one is marked.
2. **Retake the stale proof** on the final commit into a new round folder, with the app still running, and copy the current proof in beside it. Done when nothing on the page is stale.
3. **Update `briefing.json`.** Add one `feedback` entry per request and correct every section the change touches. Done when each request has its entry and every line is true of the final commit.
4. **Publish.** Rebuild and open the page, bring the PR body and the spec in line with it, then stop the app per **Cleanup**.

Until step 4 is done, every report to the user names the proof that is still stale.

## Mutation check

A test that backs a fix proves itself this way: revert the fix with a targeted edit (never `git stash`, never a broad `sed`), run the test, then restore the fix. It passes only when the test fails **on its assertion**. A build, import or syntax error proves nothing: correct the revert and run it again. A test that still passes misses the bug: rewrite it.

## Report rules

This is the part that usually goes wrong. The reader did not see the session: they do not know the ticket, the codebase area, the alternatives that were on the table, or why one was picked. A common failure is writing the report as if they were here: bare references ("went with the earlier approach"), undefined names, no statement of what the alternatives even were.

Write for a non-native English reader who walked in cold. Plain, common words. Short sentences, one idea each. No invented terms, no chat shorthand like "for v1" or "the earlier approach". Active voice.

The report is a list of every judgement call made, from the first choice of how to approach the problem, through each decision during implementation, through each response to a review finding. For **each** call, state all four of these explicitly, because the reader knows none of them:

1. **What the decision was**: name the thing in plain words. Not "went with option B"; say what option B is.
2. **What the alternatives were**: what else was on the table, stated concretely. If the reader does not know the choices, "why this one" is meaningless.
3. **Why this one**: the actual reason, in one or two plain sentences.
4. **What it affects going forward**: if this constrains or shapes future work (a new data model, a public API, a migration, a pattern others will copy), say so. If it affects nothing later, say "no downstream impact" so the reader knows it was considered.

Group the report into: **Approach** (the top-level how), **Shortcuts** (or "none"), **Decisions during implementation**, **Responses to reviews**. End with a short **Open questions / follow-ups** list if any remain. If a decision had real pros and cons on both sides, name the cons you accepted, not just the upside.

## Watchdog on every Workflow run

A background agent that waits on a permission prompt or a hung page never returns, and nothing else notices. So every Workflow run gets a watchdog, armed in the same turn as the launch: a background Bash that exits once the run's transcript folder (printed by the launch) has gone 20 minutes with no file change.

```
d="<transcript dir>"; while [ -n "$(find "$d" -type f -mmin -20 | head -1)" ]; do sleep 60; done; echo "stalled: no activity in 20 min"
```

- The run finishes first: stop the watchdog.
- The watchdog fires first: stop the run (TaskStop), restore any shared data its agents changed (check it with a read), then relaunch with the same `scriptPath` and args plus `resumeFromRunId`, so finished agents return from cache, and arm a fresh watchdog. A second stall in the same round escalates as "blocked" with what the stalled agent was doing.

Every implementer agent gets the same watchdog, on the output file its launch prints. When it fires, SendMessage the agent for its status. If it is still silent 10 minutes later, stop it and start a fresh implementer, briefed as before plus its report file and the commits it made.

## Fix or escalate

Fix without asking when the finding is a confirmed bug, or the spec (Decisions, Out of scope) or a written repo rule already decides it. Escalate everything else. These always escalate, whatever the spec says:
- a wire contract change (request or response shape, a stream event, a stored payload)
- migration shape
- a new dependency
- a shortcut (see **Shortcuts**)
- anything the repo's CLAUDE.md or AGENTS.md says an agent must not do on its own
- dismissing a real P0 or P1
- two reviewers disagreeing on what the code should do

## Implementer agents

Every subagent that writes code is pinned:
- an implementer in /deliver Step 1 or `stacked.md`: `model: "opus"`, `effort: "medium"`;
- a fix implementer (a confirmed QA bug, a review finding, a CI failure): `model: "sonnet"`, `effort: "medium"`; a fix that fails its check twice goes to a fresh `opus` one;
- the **rescue** implementer in /deliver Step 1: `model: "opus"`, `effort: "high"`.

The checker session keeps its own model. A running agent cannot be re-pinned: let it finish its in-flight commit, then start the next one pinned.

Implementers start no agents of their own (no reviewer, no helper): the checker reviews their work.

## Light agents

Mechanical jobs go to a fresh agent on a lighter model, briefed with the files it needs, so the checker spends its context on judgement:
- **Haiku**: classify a failed CI job from its log (`gh run view <id> --log-failed`): return the job, the failing file:line, the cause in one line, and whether it looks flaky.
- **Sonnet**: write `briefing.json` from the state folder and the PR (per `briefing.md`), then rebuild the evidence page; build the grill explainer from the finished spec (per `explainer.md`); a spec cold read when Codex is missing.

Check what each returns before you act on it, as you would an implementer's report.

## Stop rules

A loop stops after a round with no new valid findings or confirmed bugs, or after **5 rounds**. Hitting the cap escalates as "not converging" with the open items. A finding the ledger says was fixed coming back escalates at once.

## Asking the user

AskUserQuestion blocks this session until the user answers, which can be overnight; only the background work already launched keeps going. So the question waits and the run works first. Append each escalation to `questions.md` (question, 2–4 options with the recommended one first, what it blocks), then keep working on everything it does not block: other fixes, other surfaces' QA, review rounds, CI fixes, the final pass. Ask only when **nothing independent is left**: every remaining step waits on an answer, and every background Workflow, implementer or CI wait that can start has been launched.

1. If the code is pushable, push and open (or keep) the PR as a draft with the open decisions in its body, so CI runs while you wait.
2. Send a PushNotification: "<feature>: N decisions need you".
3. Ask every queued question per **Question rounds**.
4. Log each answer in `decisions.md`, apply it, and resume from `state.md`.

## Question rounds

Every skill asks the same way, so a round takes the user about a minute. Ask as many questions as the work needs; these rules make each one cheaper, never fewer.

- **Full rounds.** Put 4 questions in each AskUserQuestion call (`mcp__conductor__AskUserQuestion` in Conductor), and several calls in a row when more are queued. Send a round of one only when nothing else is queued and the work waits on it: per question, a round of four is answered in half the time of a round of one.
- **Short questions.** Each question fits in about 400 characters: what changes or goes wrong for a person, one concrete example, then the options. Each option's description is one sentence. Questions over 800 characters took the user over twice as long each. Whatever does not fit (code, two reviewers' arguments, a drawing, the trade-off in full) goes on the round page.
- **Round page.** When any question in a round needs more than its text, put the round on one HTML page, a section per question numbered as asked (Q1, Q2, ...), `open` it, and name its section in the question. A question whose options change what a person sees or does always gets a mockup there.
- **Plain words.** Name what a user meets, not files or functions, unless the user asks. The recommended option comes first, its label ending in "(Recommended)".
- **Stand-alone.** The user answers from another session, so each question names the feature it belongs to and never relies on an earlier message.

## Codex seats

When the `codex` CLI is installed and logged in, Claude Code runs Codex beside Claude as a second model family in these seats: crossexam's adversarial lens, the QA skeptic, the review verifier, an extra `codex review` in the review round, and grill's cold read. Without it, or when a call fails, each seat runs on Claude alone, as before; nothing stops.

- Every round result carries `codex: { available, reason, fell_back }`. Put one line in the report: Codex ran, or why it did not, and which seats fell back.
- A disagreement between the two is the user's call, never yours. Queue each `disputed_bugs` entry of a QA round and each `escalate` entry of a review round per **Asking the user**, with both verdicts.

## Running in Codex

These skills are written for Claude Code. Codex has no Workflow, AskUserQuestion, EnterWorktree, Monitor, PushNotification or plugin agents, so in Codex translate as follows:

- **Paths.** `${CLAUDE_PLUGIN_ROOT}` is the gauntlet plugin folder: the folder holding `skills/`, `workflows/` and `agents/`, two levels above any gauntlet `SKILL.md`. `${CLAUDE_SKILL_DIR}` is the folder of the `SKILL.md` you are following. `$ARGUMENTS` is what the user wrote with the skill name.
- **Workflow.** `Workflow({ scriptPath: ".../workflows/<name>.js", args })` becomes: follow `workflows/codex/<name>.md` with the same args, as described in **Codex playbooks** below. `resumeFromRunId` becomes re-running only the agents with no saved result.
- **Watchdog.** A subagent that has not finished after 20 minutes of waiting has stalled: close it and treat its result as nothing. Skip the background watchdog Bash.
- **AskUserQuestion.** Ask the queued questions in one plain message, numbered, each with its options and the recommended one first, then end your turn. Resume from `state.md` when the user answers.
- **EnterWorktree.** `git worktree add .claude/worktrees/<name> -b <branch> origin/main`, then run every command with that folder as its working directory. "Exit with keep" means stop using it and leave it on disk.
- **Background Bash, Monitor, TaskStop.** Run long waits such as `wait_for_pr_ci.sh` as one long-running foreground command. Stop a process you started with `kill <pid>`.
- **Agent and SendMessage.** Starting a subagent with the Agent tool becomes `spawn_agent` with the same brief, then `wait_agent`; SendMessage to it becomes `send_input`. Close it with `close_agent` once its work is verified.
- **PushNotification.** Skip it; put the same line in your final message.
- **Skill tool and `gauntlet:<name>`.** Use the installed Codex skill of that name.
- **Codex seats.** You are already Codex, so a step that calls the `codex` CLI for a second opinion (grill's cold read) uses a subagent instead.
- **Repo rules.** Where a step names `CLAUDE.md` or `.claude/rules/`, read `AGENTS.md` too.

### Codex playbooks

Each `workflows/codex/<name>.md` gives the steps of one round. Its prompts and schemas stay in the matching `workflows/<name>.js`, so a prompt is only ever edited in one place. Run a playbook yourself, in the main thread, with Codex subagents (`spawn_agent`, `wait_agent`, `close_agent`):

- **Prompts.** Where a step names an `agent(` call, read that call in the `.js` file and fill in every `${...}` from the args and the values the playbook gives you, the way the script would. Send the result verbatim as the subagent's task. Never shorten or paraphrase it.
- **Schemas.** Subagents have no structured output. When the call passes `schema: X`, end the task with "Your final message must be one JSON object matching this JSON Schema, and nothing else:" followed by `X` from the script. Parse the reply. If it does not parse, ask the same subagent once for the JSON only (`send_input`); if it still does not parse, treat the result as nothing. Ignore lines in a prompt that say "via structured output" or that name Claude models; the JSON instruction replaces them.
- **Agent types.** `agentType: 'gauntlet:<name>'` means: start the task with the body of `agents/<name>.md`, without its frontmatter.
- **Open-agent cap.** Keep at most 4 subagents open at once; this machine is short on RAM. Spawn the next one only after you close one. Close each subagent as soon as you have its result.
- **Plain code.** Filters, dedup, ledger matching and the final return object are code in the script. Do them yourself, exactly as the code does.
- **Resume.** Save each parsed result to `<state folder>/rounds/<round>/<label>.json` as it arrives (the scratchpad when there is no state folder). If a round is cut off, re-run only the agents with no saved file.
- **Codex seats.** Skip every `codexCheck` and `codexCall` in a script: its reviewers already are Codex. Return `disputed_bugs: []` and leave `codex` out of the result.
- **Sandbox.** Subagents inherit this session's sandbox and approvals, so the e2e testers can do what this session can.
