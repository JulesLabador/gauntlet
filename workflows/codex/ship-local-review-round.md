# ship-local-review-round (Codex playbook)

Codex version of `workflows/ship-local-review-round.js`. The prompts and schemas live in that file; follow **Codex playbooks** in `skills/ship/references/delivery-rules.md` to build them.

Args: `{ mode, spec, ledger, round, repo, auditBranch?, since? }` (`deepScript` is not needed). Compute `range` and `scope` as the script does.

1. **Review.** Run these together, within the open-agent cap:
   - Unless `mode` is `shallow`: the `workflows/codex/crossexam.md` playbook with `{ target: range, mode, repo }`. Its subagents share the cap.
   - ponytail: `reviewerPrompt('ponytail:ponytail-review', ...)` with the args the script passes. No schema.
   - mattpocock: `reviewerPrompt('mattpocock-skills:code-review', ...)` with the args the script passes. No schema.
   - Only when `auditBranch` is set: the audit-branch prompt. No schema.

   `missing_reviewers` = every reviewer above that returned nothing.
2. **Triage.** Spawn the merge agent (the `phase('Triage')` prompt, schema `FINDINGS`), filling in each reviewer's report or `(did not run)` / `(skipped in shallow rounds)` exactly as the script does. Then run the ledger match yourself, as the code after it does: an exact `file` + lowercased `title` match on a `fixed` or `dismissed` ledger line overrides `ledger_match`. Split the findings into `dropped` (dismissed), `refixed` (fixed) and `fresh` (none).
3. **Verify.** For each `fresh` finding, spawn one verifier: the `phase: 'Verify'` prompt, agent `gauntlet:verifier`, schema `VERDICT`. Drop a finding whose verifier returned nothing.
4. **Return** `{ round, mode, missing_reviewers, fix, dismiss, escalate, not_converging: refixed, ledger_dropped: dropped.length }`, splitting the verified findings by `action`.
