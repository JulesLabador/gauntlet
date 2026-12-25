---
name: fix
description: Take a bug report, find its root cause, show the diagnosis and proposed fix in one HTML page, settle the fix in up to three rounds of questions, then write the .specs/<bug>.md with a ## Bug section and the delivery mode that /gauntlet:deliver runs. Use when the user hands over a bug ("this is broken", "X happens instead of Y", an error, a stack trace, a failing test) and wants it diagnosed and specced before any code changes.
---
**Codex:** follow **Running in Codex** in `${CLAUDE_PLUGIN_ROOT}/skills/deliver/references/delivery-rules.md` for the Claude-only tools and paths below.

Given a ticket, move it to In Progress per **Ticket status** in `${CLAUDE_PLUGIN_ROOT}/skills/deliver/references/delivery-rules.md` before step 1.

Diagnose first, change nothing. This skill writes no fix: it ends with a spec that `/gauntlet:deliver` implements.

If the text asks for something new or changed on purpose rather than describing wrong existing behaviour, it is a feature: stop and say to run `/gauntlet:grill`.

1. **Reproduce.** Read the code the report points at, then reproduce the bug on its surface (`[api]`, `[web]`, `[desktop]`, `[ios]`, `[cli]`) or in a failing test, the cheapest way that shows it. Save the evidence (command and output, screenshot, failing test) under `.context/fix/<bug>/` (if `git check-ignore -q .context` fails, append `.context/` to `$(git rev-parse --git-common-dir)/info/exclude`). If it will not reproduce, ask once with what you tried; never diagnose a bug you could not see. When the cause is not obvious from the code, call the Skill tool with `mattpocock-skills:diagnosing-bugs` and follow it.

2. **Root cause.** Trace the symptom back to the first place the code goes wrong, and grep every caller of that code: the fix belongs there, not where the symptom shows. List the other places the same cause breaks, and any data the bug has already written wrong.

3. **Diagnosis page.** Copy `${CLAUDE_PLUGIN_ROOT}/skills/grill/references/explainer-template.html` to `.context/fix/<bug>/diagnosis.html` and keep its layout and drawing rules (`${CLAUDE_PLUGIN_ROOT}/skills/grill/references/explainer.md`, **Drawing**). Sections, in order:
   - **In simple terms**: the bug told for someone who does not code, through one everyday analogy (a picture frame and a sheet of paper, a mailbox, a queue). A step-by-step picture in the same analogy: how it should work, what goes wrong, what the user saw, and the fix. Under it, one numbered sentence per step. Say why it happens only sometimes when it does (a short window, a slow network, one kind of record).
   - **Bug**: repro steps, expected vs actual, and the evidence from step 1.
   - **Root cause**: a diagram of the flow with the failing step marked in red, the file and line, and a one-line caption saying why it fails. Under it, an **In plain words** table with one row for every technical term the diagram or caption names (an element, a CSS property, a component or code name, a protocol field): what it is in everyday words, and what it is in the **In simple terms** analogy. End with one or two sentences that retell the cause using only those plain words.
   - **UI architecture** (a bug on a UI surface): the whole page or screen as nested boxes in an SVG (never a text tree) with where each section gets its data, then the part the bug and fix touch as Now | After panels side by side, per **UI architecture** in `${CLAUDE_PLUGIN_ROOT}/skills/grill/references/explainer.md`.
   - **Blast radius**: every caller or path the same cause reaches, and any bad data already written.
   - **Proposed fix**: a Before | After of the code or the flow at the root cause, with the recommended fix marked. When two reasonable fixes exist, one panel per option, labelled as in the questions.
   - **Questions**: one words-only section per open fork, numbered Q1, Q2, ... as asked.

   `open` it.

4. **Ask** in rounds, at most **three**, per the **short interview** in step 1 of `${CLAUDE_PLUGIN_ROOT}/skills/grill/SKILL.md`: one AskUserQuestion call per round (`mcp__conductor__AskUserQuestion` in Conductor), at most 4 questions, recommended option first, each naming its section of the diagnosis page. Ask only real forks the code does not settle, typically: which fix when there are two; whether to repair data the bug already wrote; whether the other broken paths are fixed now or left out; a behaviour change a caller or user would notice. Update the **Questions** section before each round. A fork still open after round three becomes a Decision on the recommended option, marked "(default, not asked)". A bug with one obvious fix gets no questions.

5. **Spec.** Write `.specs/<bug>.md` in the format of step 2 of `${CLAUDE_PLUGIN_ROOT}/skills/grill/SKILL.md`:
   - `## Bug`: repro steps, expected vs actual, and the root cause (file, line, why);
   - `## Decisions`: the fix and each answer, one line each with its reason;
   - `## Acceptance`: the repro as the first item, tagged with its surface, plus one item per other broken path being fixed and per data repair;
   - `## Out of scope`: each option the user turned down and each broken path left out;
   - `## Delivery`: the mode per **Delivery mode** in `${CLAUDE_PLUGIN_ROOT}/skills/deliver/references/delivery-rules.md`, usually `quick` for a fix in one place and `full` when it reaches several callers, repairs data or changes a contract.

6. Run `grep '^## ' <spec>` and confirm `## Bug`, `## Decisions`, `## Acceptance`, `## Out of scope` and `## Delivery` are present and every Acceptance line starts with `[`. Then run the **cold read** in step 4 of `${CLAUDE_PLUGIN_ROOT}/skills/grill/SKILL.md`; its one round of questions comes on top of the three.

7. Turn the diagnosis page into the spec's explainer: replace **Questions** with one section per Decision (tagged `Decision N`, and `your pick` where the user overrode the recommendation) and add the **Out of scope** table. When the fix ships as more than one pull request, add the **Split into pull requests** panel and tags per `${CLAUDE_PLUGIN_ROOT}/skills/grill/references/explainer.md`. Reload it, then give the user the spec path, the page path, the mode, and the next command: `/gauntlet:deliver <spec>`.
