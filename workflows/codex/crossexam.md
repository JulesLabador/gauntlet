# crossexam (Codex playbook)

Codex version of `workflows/crossexam.js`. The prompts, schemas and constants (`REPO_NOTE`, `CRITICAL`, `FINDING_FORMAT`, `ANGLES`, `THRESHOLD` = 0.6) live in that file; follow **Codex playbooks** in `skills/deliver/references/delivery-rules.md` to build them.

Args: `{ target, mode, repo?, spec? }`. Normalize `mode` with the script's `MODE` map (`quick` → `shallow`, `full` → `deep`, default `deep`).

Two changes from the Claude version:
- pstack is a Claude Code plugin, so there is no `blastLensThunk` and no `judge`. Ignore `pstack_dir`, `matt_dir` and the missing-plugin check; `setup-codex.sh` installs `mattpocock-skills`.
- One review round: ignore `rounds`.

1. **Refuse a bad target.** If `targetIsRefLike(target)` is false, return the script's `Invalid target` result without spawning anything.
2. **Discover.** Spawn the `disc` agent (schema `DISCOVER_SCHEMA`). If it returns nothing, `empty`, or no `files`, return the script's `No changes` result, including the dirty-tree hint. Then build `gitCmd`, `filesBlock`, `convBlock` and `SPEC` as the script does.
3. **Review**, by mode. Tag every finding with its lens (`source`):
   - `rules`: the `rulesLensThunk` prompt only. Each finding gets `sources: [source]`. Go to step 6.
   - `shallow`: `reviewerPrompt` for the robustness angle, the `rulesLensThunk` prompt and the `mattLensThunk` prompt (schema `MATT_SCHEMA`).
   - `deep`: `reviewerPrompt(angle, [])` for each of `ACTIVE_ANGLES` (correctness, robustness), plus the `adversarialThunk`, `rulesLensThunk`, `compatLensThunk` and `mattLensThunk` prompts. That makes 6 lenses; spawn them through the open-agent cap.
   - `max`: `deep`, plus the security angle and the `reuseLensThunk` prompt (8 lenses).

   Post-process the mattpocock result as `mattLensThunk`'s `.then` does: drop spec findings with an empty `spec_quote`, append the quote to the body, use `axis` as `source`, and keep `judgement_calls` aside. If it returned nothing or `ran` is false, note `mattpocock code-review UNAVAILABLE` and continue. In `deep` and `max`, if no lens found anything, go to step 6 with no findings.
4. **Merge** (`deep` and `max`). Spawn the `mergeFindings` agent (schema `MERGE_SCHEMA`) on all findings. If it returns nothing, use the raw findings, each with `sources: [source]`.
5. **Validate**, as the script does:
   - `shallow`: give each `spec` finding a `validateSingle` agent and keep it at a score of 0.6 or more; keep every other finding.
   - `deep` and `max`, as `validateMerged`: findings from 2 or more independent lenses (`lensCount`, where `spec` and `standards` count as one) are confirmed, with confidence raised to at least 0.9. Single-source `compat` findings are kept without validation. Every other single-source finding that is P0/P1 or a `spec` finding gets a `validateSingle` agent (schema `VERDICT_SCHEMA`); its `score` replaces `confidence` (0 if it returned nothing); keep it only when the score is 0.6 or more. The remaining single-source P2/P3 findings are kept unvalidated and marked `noted`.
6. **Report.** The `rules` branch uses the script's own markdown. Otherwise build the result as `buildOutput` does, without `judge`: no buckets except `noted`, `dismissed: []`, `safety_proof: null`. Sort by priority, then confidence, and list validated and convergent findings under `#### Findings`, unvalidated ones under `#### Noted`, then the judgement calls. The verdict is `Patch is correct` with no findings, `Patch has issues` when any finding is P0 or P1, and `Patch has minor issues` otherwise. Add `blast-radius and lead judgment: skipped (pstack is a Claude Code plugin)` to the `Lenses:` line.
