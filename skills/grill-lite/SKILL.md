---
name: grill-lite
description: Up to three rounds of questions on a small change, then a tight .specs/<feature>.md that /gauntlet:deliver-lite and /gauntlet:deliver accept.
---
**Codex:** follow **Running in Codex** in `${CLAUDE_PLUGIN_ROOT}/skills/deliver/references/delivery-rules.md` for the Claude-only tools and paths below.

Given a ticket, move it to In Progress per **Ticket status** in `${CLAUDE_PLUGIN_ROOT}/skills/deliver/references/delivery-rules.md` before step 1.

For small changes where the full `/gauntlet:grill` interview costs more than the change, but one round leaves the spec loose.

1. Read the code the change touches, so every question names a real fork in this codebase. List the open forks: places where the code, the repo's rules and its existing conventions leave two reasonable answers. Everything they already decide becomes a Decision with that reason, not a question.

2. Ask in rounds, at most **three**. Each round is one AskUserQuestion call (`mcp__conductor__AskUserQuestion` in Conductor): at most 4 questions, recommended option first, each option following **Name what is new** in step 1 of `${CLAUDE_PLUGIN_ROOT}/skills/grill/SKILL.md`. After each round, add the forks the answers opened (an edge case, an error path, what happens to existing data) and drop the ones they settled. Stop when the fork list is empty or after round three; a fork still open then becomes a Decision on the recommended option, marked "(default, not asked)". A clear request with no forks gets no questions.

3. Write `.specs/<feature>.md` in the format of step 2 of `${CLAUDE_PLUGIN_ROOT}/skills/grill/SKILL.md`. Keep it short but complete:
   - one line per Decision, each with its reason;
   - every Decision that changes behaviour is proven by at least one Acceptance item, with a concrete input and the expected result;
   - `## Out of scope` names each option the user turned down.

4. Run `grep '^## ' <spec>` and confirm `## Decisions`, `## Acceptance` and `## Out of scope` are present and every Acceptance line starts with `[`.

5. Run the **cold read** in step 4 of `${CLAUDE_PLUGIN_ROOT}/skills/grill/SKILL.md`. Its one round of questions comes on top of the three.

6. Build the spec **explainer**, `.context/grill/<feature>/explainer.html`, per `${CLAUDE_PLUGIN_ROOT}/skills/grill/references/explainer.md`, sized to the change: a section only for each Decision that changes behaviour or a screen, plus its **UI architecture** section (the whole page, then the part being changed) whenever the change touches UI and its **Split into pull requests** panel whenever there is more than one. A "(default, not asked)" Decision shares one section. `open` it, then give the user the spec path, the explainer path and the command `/gauntlet:deliver-lite <path>`.
