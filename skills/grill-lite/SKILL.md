---
name: grill-lite
description: One round of questions on a small change, then a short .specs/<feature>.md that /gauntlet:ship-lite and /gauntlet:ship accept.
disable-model-invocation: true
---
**Codex:** follow **Running in Codex** in `${CLAUDE_PLUGIN_ROOT}/skills/ship/references/delivery-rules.md` for the Claude-only tools and paths below.

For small changes where the full `/gauntlet:grill` interview costs more than the change.

1. Read the code the change touches, so every question names a real fork in this codebase.

2. Ask **one** AskUserQuestion call (`mcp__conductor__AskUserQuestion` in Conductor): at most 4 questions, recommended option first, only on forks where the code, the repo's rules and its existing conventions leave two reasonable answers. Everything they already decide becomes a Decision with that reason, not a question. A clear request with no forks gets no questions.

3. Write `.specs/<feature>.md` in the format of step 2 of `${CLAUDE_PLUGIN_ROOT}/skills/grill/SKILL.md`. Keep it short: one line per Decision, only the Acceptance items that prove the change.

4. Run `grep '^## ' <spec>` and confirm `## Decisions`, `## Acceptance` and `## Out of scope` are present and every Acceptance line starts with `[`. Then give the user the path and the command `/gauntlet:ship-lite <path>`.
