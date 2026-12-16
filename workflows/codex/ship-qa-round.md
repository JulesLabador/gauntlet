# ship-qa-round (Codex playbook)

Codex version of `workflows/ship-qa-round.js`. The prompts and schemas live in that file; follow **Codex playbooks** in `skills/deliver/references/delivery-rules.md` to build them.

Args: `{ surfaces: [{ surface, items, reason }], specPath, round, final, evidenceDir, repo, testersPerSurface, recorder }`.

1. **Test.** For each entry of `testers`, spawn one tester with the first `agent(` prompt in the `pipeline(` (label `qa <testerLabel>`, schema `REPORT`). `testers` has one entry per surface; when `testersPerSurface` is 2 and the round is not final, a surface with two or more items gets two entries with disjoint items, and every tester's prompt carries the `coordination` block. `UI_SURFACES` and `CLEANUP` are constants at the top of the file.
2. **Check visual proof.** When a tester returns, apply `enforceVisual`: on a `desktop`, `ios` or `web` surface, a `pass` whose evidence is not a `.png/.jpg/.jpeg/.gif/.webp/.mp4/.mov/.webm` file becomes `skipped`, with `shows` set to `no screenshot (evidence was <evidence>); <shows>`.
3. **Skeptic.** As soon as a tester returns, spawn one skeptic per `fail` item, without waiting for the other surfaces: the second `agent(` prompt (in a split round it carries `SHARED_STACK` and its own `lane`), agent `gauntlet:skeptic`, schema `SKEPTIC`. A skeptic that returns nothing counts as `reproduced: false, notes: "skeptic did not return"`.
4. **Return** the object in the script's final `return`, built the same way: `blocked`, `started`, `left_running` (each prefixed `<surface> | `), `untested` (the `testerLabel` of each tester that returned nothing), `confirmed_bugs` and `rejected_bugs` (fail items merged with their skeptic verdict, split on `reproduced`), `items`, `videos`, and `missing_videos` (only when `final`: UI surfaces with no `video`).
