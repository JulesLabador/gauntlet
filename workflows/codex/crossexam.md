# crossexam (Codex playbook)

Codex version of `workflows/crossexam.js`. The prompts, schemas and constants (`REPO_NOTE`, `CRITICAL`, `FINDING_FORMAT`, `ANGLES`, `THRESHOLD` = 0.6) live in that file; follow **Codex playbooks** in `skills/ship/references/delivery-rules.md` to build them.

Args: `{ target, mode, repo? }`. Normalize `mode` with the script's `MODE` map (`quick` → `shallow`, `full` → `deep`, default `deep`).

Two changes from the Claude version, both because every lens here already runs on Codex:
- There is no external Codex lens. Ignore the `codex_*` discovery fields and `codexLensThunk`. The adversarial slot always uses the `opusAdversarialThunk` prompt (lens tag `adversarial`), and `max` runs the same lenses as `deep`.
- One review round, no straggler: wait for every lens, then merge and validate. Skip `raceAllButOne` and the fold-straggler step.

1. **Refuse a bad target.** If `targetIsRefLike(target)` is false, return the script's `Invalid target` result without spawning anything.
2. **Discover.** Spawn the `disc` agent (schema `DISCOVER_SCHEMA`). If it returns nothing, `empty`, or no `files`, return the script's `No changes` result, including the dirty-tree hint. Then build `gitCmd`, `filesBlock` and `convBlock` as the script does.
3. **Review**, by mode. Tag every finding with its lens (`source`):
   - `rules`: the `rulesLensThunk` prompt only. Each finding gets `sources: [source]`. Go to step 6.
   - `shallow`: the `rulesLensThunk` prompt and `reviewerPrompt(ANGLES[0], [])` (correctness). Go to step 6.
   - `deep` and `max`: `reviewerPrompt(angle, [])` for each of the 3 `ANGLES`, plus the `rulesLensThunk`, `reuseLensThunk`, `compatLensThunk` and `opusAdversarialThunk` prompts. That makes 7 lenses, all schema `FINDINGS_SCHEMA`; spawn them through the open-agent cap. If no lens found anything, return `Patch is correct`.
4. **Merge.** Spawn the `mergeFindings` agent (schema `MERGE_SCHEMA`) on all findings. If it returns nothing, use the raw findings, each with `sources: [source]`.
5. **Validate**, as `validateMerged` does:
   - Findings with 2 or more `sources` are confirmed, with confidence raised to at least 0.9.
   - Single-source `compat` findings are kept without validation.
   - Every other finding gets a `validateSingle` agent (schema `VERDICT_SCHEMA`). Its `score` replaces `confidence` (0 if it returned nothing); keep it only when the score is 0.6 or more.
6. **Report.** Build the result and `markdown` exactly as `buildOutput` does: the `rules` and `shallow` branches use the script's own markdown, and the others use `buildOutput`. Sort by priority, then confidence. The verdict is `Patch is correct` with no findings, `Patch has issues` when any finding is P0 or P1, and `Patch has minor issues` otherwise. In the `Lenses:` line, write `adversarial: Codex subagent` where the script lists the Codex lenses.
