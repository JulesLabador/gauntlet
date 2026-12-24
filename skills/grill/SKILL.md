---
name: grill
description: Grill a plan with Matt Pocock's grilling skill, then write the .specs/<feature>.md that /gauntlet:deliver requires.
---
**Codex:** follow **Running in Codex** in `${CLAUDE_PLUGIN_ROOT}/skills/deliver/references/delivery-rules.md` for the Claude-only tools and paths below.

Given a ticket, move it to In Progress per **Ticket status** in `${CLAUDE_PLUGIN_ROOT}/skills/deliver/references/delivery-rules.md` before step 1.


1. Call the Skill tool with `mattpocock-skills:grilling` (the full name, never bare "grilling") and follow it, with three overrides:
   - **Ask** each round through AskUserQuestion (`mcp__conductor__AskUserQuestion` in Conductor), the recommended option first, instead of a prose list.
   - **Mockup** every decision whose options change what a person sees or does (a screen, a flow, an empty, loading or error state, a layout), before asking it. Put the whole round in one self-contained HTML page, never one file per decision: a section per question, numbered as in the round (Q1, Q2, ...), each showing its options side by side, labelled as in the question, styled like the product, with the recommended one marked. A mechanics-only question in the same round gets a words-only section on that page too. Save it as `.context/grill/<feature>/round-<n>.html` (if `git check-ignore -q .context` fails, append `.context/` to `$(git rev-parse --git-common-dir)/info/exclude`), `open` it, and name the file in the question. A decision about mechanics alone (an API shape, a dependency, a data model) is asked in words.
   - **Name what is new.** When an option would bring in a technology, protocol, service, library or kind of infrastructure that the codebase does not already use for that job (a streamed response where the app makes plain requests, a queue, a cache, a new dependency), write its technical name in the option's label or first sentence, say that it is new here, and give its cost. Check the codebase first, so "new" is a fact. Describing only the effect in plain words ("the answer arrives in parts" for server-sent events) hides the choice the user most needs to judge, and a user who does not know the technology cannot catch it. This holds for every question in this skill, the cold-read round included; the question that confirms the shared understanding lists each new piece by name.

2. Once the user confirms, write `.specs/<feature>.md` with these exact headings. No synonyms: /deliver matches them literally.
   - `## Decisions`: one numbered line per settled decision, with its reason. When an operation has modes, one Decision names every mode and the one function that works the mode out, per **Decide once** in `${CLAUDE_PLUGIN_ROOT}/skills/deliver/references/delivery-rules.md`.
   - `## Acceptance`: user-visible checks QA must prove live, each starting with a surface tag: `[api]`, `[web]`, `[desktop]`, `[ios]`, `[cli]`.
   - `## Out of scope`: what was ruled out.
   - `## Bug` (bug fixes only): repro steps, expected vs actual; the repro is also an Acceptance item.

3. Run `grep '^## ' <spec>` and confirm the headings above are present and every Acceptance line starts with `[`. Fix the spec if not.

4. **Cold read.** /deliver runs unattended, so every gap the spec leaves stops it halfway. Give a fresh reader only the spec path and the repo, with this brief: "You will build this spec alone and cannot ask its author anything. List only the questions you would still need answered: places where you would have to guess and a wrong guess would matter, Decisions that contradict each other, behaviour no Acceptance item proves, and Acceptance items QA could not test live. No style notes, no praise." The reader is Codex when `command -v codex` succeeds and `codex login status` says it is logged in, so a second model family reads the spec: from the repo root run `codex exec -s read-only --ephemeral -o <scratch file> "<brief> The spec is <spec path>."` with a 10-minute timeout and read the file. If Codex is missing, logged out, fails or returns nothing, start a fresh agent with the Agent tool on the same brief instead. Say in your report which one read the spec. Sort each question it returns: answered by the spec or the code (drop it), minor (decide it yourself and add it as a Decision with its reason), or the user's (ask all of these in one AskUserQuestion round, recommended option first). Put every answer in the spec and rerun step 3.

5. Build the spec **explainer**, `.context/grill/<feature>/explainer.html`: a diagram or mockup for every Decision, with its reason, per `${CLAUDE_PLUGIN_ROOT}/skills/grill/references/explainer.md`. If the spec ships as more than one pull request, the page opens with its **Split into pull requests** panel, and your report lists each one with what it delivers. `open` it, and report the spec and the explainer together. When a later answer changes the spec, update the explainer to match.
