# crossexam (Codex playbook)

Codex version of `workflows/crossexam.js`. The prompts, schemas and constants (`REPO_NOTE`, `CRITICAL`, `FINDING_FORMAT`, `ANGLES`, `THRESHOLD` = 0.6) live in that file; follow **Codex playbooks** in `skills/ship/references/delivery-rules.md` to build them.

Args: `{ target, mode, repo?, spec? }`. Normalize `mode` with the script's `MODE` map (`quick` → `shallow`, `full` → `deep`, default `deep`).

Three changes from the Claude version:
- There is no external Codex lens, because every lens here already runs on Codex. Ignore the `codex_*` discovery fields and `codexLensThunk`. The adversarial slot always uses the `opusAdversarialThunk` prompt (lens tag `adversarial`), and `max` runs the same lenses as `deep`.
- pstack is a Claude Code plugin, so there is no `blastLensThunk` and no `judge`. Ignore `pstack_dir`, `matt_dir` and the missing-plugin check; `setup-codex.sh` installs `mattpocock-skills`.
- One review round, no straggler: wait for every lens, then merge and validate. Skip `raceAllButOne` and the fold-straggler step.

1. **Refuse a bad target.** If `targetIsRefLike(target)` is false, return the script's `Invalid target` result without spawning anything.
2. **Discover.** Spawn the `disc` agent (schema `DISCOVER_SCHEMA`). If it returns nothing, `empty`, or no `files`, return the script's `No changes` result, including the dirty-tree hint. Then build `gitCmd`, `filesBlock`, `convBlock` and `SPEC` as the script does.
3. **Review**, by mode. Tag every finding with its lens (`source`):
   - `rules`: the `rulesLensThunk` prompt only. Each finding gets `sources: [source]`. Go to step 6.
   - `shallow`: the `rulesLensThunk` prompt, `reviewerPrompt(ANGLES[0], [])` (correctness) and the `mattLensThunk` prompt (schema `MATT_SCHEMA`).
   - `deep` and `max`: `reviewerPrompt(angle, [])` for each of the 3 `ANGLES`, plus the `rulesLensThunk`, `reuseLensThunk`, `compatLensThunk`, `opusAdversarialThunk` and `mattLensThunk` prompts. That makes 8 lenses; spawn them through the open-agent cap.

   Post-process the mattpocock result as `mattLensThunk`'s `.then` does: drop spec findings with an empty `spec_quote`, append the quote to the body, use `axis` as `source`, and keep `judgement_calls` aside. If it returned nothing or `ran` is false, note `mattpocock code-review UNAVAILABLE` and continue. In `deep` and `max`, if no lens found anything, go to step 6 with no findings.
4. **Merge** (`deep` and `max`). Spawn the `mergeFindings` agent (schema `MERGE_SCHEMA`) on all findings. If it returns nothing, use the raw findings, each with `sources: [source]`.
5. **Validate**, as the script does:
   - `shallow`: give each `spec` finding a `validateSingle` agent and keep it at a score of 0.6 or more; keep every other finding.
   - `deep` and `max`, as `validateMerged`: findings from 2 or more independent lenses (`lensCount`, where `spec` and `standards` count as one) are confirmed, with confidence raised to at least 0.9. Single-source `compat` findings are kept without validation. Every other finding gets a `validateSingle` agent (schema `VERDICT_SCHEMA`); its `score` replaces `confidence` (0 if it returned nothing); keep it only when the score is 0.6 or more.
6. **Report.** The `rules` branch uses the script's own markdown. Otherwise build the result as `buildOutput` does, without `judge`: no buckets, `dismissed: []`, `safety_proof: null`. Sort by priority, then confidence, and list the findings under one `#### Findings` heading in place of the bucket sections, then the judgement calls. The verdict is `Patch is correct` with no findings, `Patch has issues` when any finding is P0 or P1, and `Patch has minor issues` otherwise. In the `Lenses:` line, write `adversarial: Codex subagent` where the script lists the Codex lenses, and add `blast-radius and lead judgment: skipped (pstack is a Claude Code plugin)`.
