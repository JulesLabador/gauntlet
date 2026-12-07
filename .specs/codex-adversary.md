# Codex as a second-model adversary

Every gauntlet reviewer, skeptic and verifier is a Claude agent today, so they share blind spots with the Claude author. When the Codex CLI is installed and logged in, gauntlet also runs Codex in five review seats. When it is not, every seat runs as it does today.

## Decisions

1. **Availability is checked once per workflow run.** Codex counts as available when `command -v codex` succeeds and `codex login status` reports a login. Reason: one check keeps a run consistent; a seat never flips mid-run.
2. **A Codex seat is a thin Claude agent (Haiku) that runs the CLI and returns its answer.** It runs `codex exec -s read-only --ephemeral --output-schema <schema file> -o <result file>` with the same prompt and schema the Claude seat gets. Reason: workflow scripts only start agents; they never run a shell command themselves. Read-only stops Codex editing the tree. The skeptic alone runs from a scratch folder with `-s workspace-write` and network access, because it must reach the running app; the repo stays read-only to it.
3. **Codex runs beside Claude in each reviewer seat; it does not replace it.** Reason: chosen by Jules ("Both, merged") to catch more, accepting about double the cost of those seats.
4. **Seat 1, crossexam adversarial lens.** `review:adversarial` (Opus) and a new `review:adversarial-codex` run in parallel with the same prompt. Both sets of findings go into the existing merge and validate steps, tagged `adversarial` and `adversarial-codex`. Reason: findings merge without any new rule.
5. **Seat 2, QA skeptic.** For each failed item, the Claude skeptic and a Codex skeptic both try to disprove it. Both say reproduced: confirmed bug. Both say not reproduced: rejected. They differ: the bug goes into a new `disputed_bugs` list in the round result, with both sets of notes. A Codex skeptic whose sandbox cannot run the repro (a browser or simulator) reports `blocked` and the Claude verdict stands, so a sandbox limit never raises a dispute. Reason: chosen by Jules ("Escalate to you").
6. **Seat 3, review verifier.** Each fresh finding is verified by the Claude verifier and a Codex verifier. Same action: that action stands. Different actions: the finding becomes `escalate`, with a question that shows both verdicts and reasons. Reason: same choice as 5; the verifier already escalates "two reviewers disagreeing".
7. **Disputes are asked through the existing question queue.** `/deliver`, `/review` and `/e2e` queue one question per disputed bug or finding and ask them in the usual AskUserQuestion round. Reason: no new channel.
8. **Seat 4, spec attack in grill, grill-lite and fix: Codex does the existing cold read.** grill step 4 already has a fresh reader list the gaps in the spec and asks the user about them in one round; grill-lite and fix run the same step. That reader is now Codex, and its brief also asks for Decisions that contradict each other, behaviour no Acceptance item proves, and Acceptance items QA cannot test. Reason: a second question round with the same purpose, one step earlier, would ask the user twice. Changed from the answer Jules gave ("Before writing, as questions"): the gaps still come as questions, but right after the file is written, not before. (Changed by Claude; confirm.)
9. **Seat 4 falls back to the Claude agent the cold read uses today** when Codex is not available or its call fails. Reason: Jules asked for a Claude fallback.
10. **Seat 5, extra reviewer in the local review round.** `codex review --base origin/main` runs in parallel with crossexam and ponytail-review, and its report text goes into Triage like theirs. When Codex is not available it is skipped and is not listed in `missing_reviewers`. Reason: it is an optional addition, not a required reviewer.
11. **Fallback for seats 1-3 and 5.** If Codex is not available, or a Codex call times out (10 minutes) or returns output that does not match the schema, that seat uses the Claude result alone, as today. Reason: a broken Codex must never block or fail a run.
12. **Each round result says who ran.** A `codex` field holds `available: true|false`, the reason when false, and the seats that fell back. The skills repeat it in one line of their final report. Reason: a silent fallback would look like a cross-model review that never happened.
13. **Codex uses the model and effort set in the user's own Codex config.** Gauntlet pins nothing. Reason: same rule the README already gives for running inside Codex. (Assumption by Claude; not asked.)
14. **No new question round.** The cold read's one round already comes on top of grill-lite's and fix's three. Reason: seat 4 reuses that step.

## Acceptance

- [cli] With Codex installed and logged in, a crossexam run on a branch with a planted bug shows both `review:adversarial` and `review:adversarial-codex` agents, and the result's `codex.available` is true.
- [cli] With `codex` removed from `PATH`, the same crossexam run finishes with the same phases as before this change, and the result has `codex.available: false` with the reason.
- [cli] With Codex logged out, the run behaves as in the previous item and the reason names the login.
- [cli] A Codex call that returns invalid JSON makes its seat fall back; the run finishes and the seat is listed as fallen back.
- [cli] In a QA round where the Claude skeptic reproduces a bug and the Codex skeptic does not, the bug is in `disputed_bugs`, in neither `confirmed_bugs` nor `rejected_bugs`, and `/e2e` asks the user about it.
- [cli] In a review round where the two verifiers choose different actions for a finding, it is returned under `escalate` with both verdicts in the question.
- [cli] In a review round with Codex available, Triage receives a Codex review report; with Codex unavailable, `missing_reviewers` does not list it.
- [cli] `/gauntlet:grill` on a spec with no Acceptance item for an empty input has Codex do the cold read, asks the user about that gap, and the spec reflects the answer.
- [cli] `/gauntlet:grill-lite` and `/gauntlet:fix` do the same; with Codex unavailable, the Claude agent does the cold read as before.
- [cli] After any Codex seat runs, `git status` in the reviewed repo shows no change made by Codex.

## Out of scope

- Flipping the adversary to Claude (`claude -p`) when gauntlet itself runs inside Codex. Inside Codex every seat stays a Codex subagent and `workflows/codex/*.md` are not changed. Agreed by Jules ("Leave as is").
