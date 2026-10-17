export const meta = {
  name: 'ship-local-review-round',
  description: 'One /ship-review local round: crossexam (deep rounds only) + ponytail-review + mattpocock code-review (+ audit-branch when the repo has it), deduped against the ledger, verified and sorted',
  phases: [
    { title: 'Review', detail: 'the reviewers on the branch vs origin/main, or only the commits since `since`' },
    { title: 'Triage', detail: 'dedupe and drop ledger matches' },
    { title: 'Verify', detail: 'check each finding against the code and sort it' },
  ],
}

// args: { deepScript, mode, spec, ledger, round, repo, auditBranch?, since? }
// spec: a spec file path, or text saying what the branch should do. auditBranch: abs path to the repo's audit-branch.md.
// since: the HEAD sha the previous round started from; when set, reviewers see only the commits after it.
// mode "shallow" skips crossexam; the other reviewers still run.
const { deepScript, mode, spec, ledger, round, repo, auditBranch, since } = args
const range = since ? `${since}...HEAD` : 'origin/main...HEAD'
const scope = since
  ? `the commits since ${since} (\`git diff ${since}...HEAD\`); earlier commits were reviewed in previous rounds`
  : 'the branch against origin/main'

const FINDINGS = {
  type: 'object',
  properties: {
    findings: {
      type: 'array',
      items: {
        type: 'object',
        properties: {
          file: { type: 'string' },
          line: { type: 'integer' },
          title: { type: 'string' },
          detail: { type: 'string' },
          sources: { type: 'array', items: { type: 'string' } },
          ledger_match: { type: 'string', enum: ['none', 'dismissed', 'fixed'] },
        },
        required: ['file', 'line', 'title', 'detail', 'sources', 'ledger_match'],
      },
    },
  },
  required: ['findings'],
}

const VERDICT = {
  type: 'object',
  properties: {
    action: { type: 'string', enum: ['fix', 'dismiss', 'escalate'] },
    real: { type: 'boolean' },
    priority: { type: 'string', enum: ['P0', 'P1', 'P2'] },
    reason: { type: 'string' },
    question: { type: 'string' },
    options: { type: 'array', items: { type: 'string' } },
  },
  required: ['action', 'real', 'priority', 'reason'],
}

const reviewerPrompt = (skill, extra) =>
  `Invoke the Skill tool with skill "${skill}" ${extra}. In ${repo}, review ${scope} (run \`git fetch origin\` first). ` +
  `Never ask the user anything; if the skill would ask, use the values given here. Return the skill's full report text.`

phase('Review')
const [deep, ponytail, matt, audit] = await parallel([
  () => (mode === 'shallow' ? Promise.resolve(null) : workflow({ scriptPath: deepScript }, { target: range, mode, repo })),
  () => agent(reviewerPrompt('ponytail:ponytail-review', `with args "${since ? `commits since ${since}` : 'the branch vs origin/main'}"`), { label: 'ponytail-review', model: 'sonnet' }),
  () => agent(reviewerPrompt('mattpocock-skills:code-review', `with args "since ${since || 'origin/main'}; spec: ${spec}"`), { label: 'mattpocock code-review', model: 'sonnet' }),
  ...(auditBranch ? [() => agent(
    `Read ${auditBranch} and follow it to audit ${scope} in ${repo} (run \`git fetch origin\` first). ` +
    `Never ask the user anything: list each open question in the report as a finding instead. Do not edit, commit, push or post. Return the full report text.`,
    { label: 'audit-branch', model: 'sonnet' })] : []),
])
const missing = [...(mode === 'shallow' ? [] : [['crossexam', deep]]), ['ponytail-review', ponytail], ['mattpocock code-review', matt], ...(auditBranch ? [['audit-branch', audit]] : [])]
  .filter(([, r]) => !r).map(([n]) => n)
if (missing.length) log(`reviewers that returned nothing: ${missing.join(', ')}`)

phase('Triage')
const merged = await agent(
  `Merge these code-review reports into one deduplicated list of findings. Two findings are the same only when they share a file, overlapping lines or the same construct, and the same root cause.

For each finding set ledger_match by comparing it against the ledger below:
- "dismissed" when the ledger already dismissed the same claim
- "fixed" when the ledger records it as fixed in an earlier round
- "none" otherwise
Do not drop any finding yourself and do not invent any.

<ledger>
${ledger || '(empty)'}
</ledger>

<crossexam>
${deep ? JSON.stringify(deep.findings || [], null, 1) : mode === 'shallow' ? '(skipped in shallow rounds)' : '(did not run)'}
</crossexam>

<ponytail_review>
${ponytail || '(did not run)'}
</ponytail_review>

<mattpocock_code_review>
${matt || '(did not run)'}
</mattpocock_code_review>
${auditBranch ? `\n<audit_branch>\n${audit || '(did not run)'}\n</audit_branch>` : ''}`,
  { phase: 'Triage', schema: FINDINGS, effort: 'medium', model: 'sonnet' },
)
// Ledger lines are `<round> | <fixed|dismissed> | <file>:<line> | <claim> | <reason>`; claim is the finding title verbatim.
const ledgerKey = (file, title) => `${file.trim()}|${title.trim().toLowerCase()}`
const ledgerStatus = new Map(
  (ledger || '').split('\n').map(l => l.split('|').map(c => c.trim())).filter(c => c.length >= 4)
    .map(([, status, loc, claim]) => [ledgerKey(loc.replace(/:\d+$/, ''), claim), status]),
)
const all = ((merged && merged.findings) || []).map(f => {
  const exact = ledgerStatus.get(ledgerKey(f.file, f.title))
  return exact === 'fixed' || exact === 'dismissed' ? { ...f, ledger_match: exact } : f
})
const dropped = all.filter(f => f.ledger_match === 'dismissed')
const refixed = all.filter(f => f.ledger_match === 'fixed')
const fresh = all.filter(f => f.ledger_match === 'none')
log(`round ${round}: ${all.length} findings, ${dropped.length} already dismissed, ${refixed.length} came back after a fix, ${fresh.length} new`)

const verified = await pipeline(fresh, f =>
  agent(
    `Verify one code-review finding against the code in ${repo} (branch vs origin/main), then sort it. Read the code; do not trust the finding.

Finding: ${f.title} at ${f.file}:${f.line}
${f.detail}
Raised by: ${f.sources.join(', ')}

Spec: ${spec} (if this is a file path, read its Decisions and Out of scope sections; otherwise it is what the branch is meant to do).

real = the finding is true of the code as it stands. If it is not real, action = "dismiss" with the reason.
If it is real, choose action:
- "fix": a confirmed bug, or the spec or a written repo rule already decides what the code should be
- "dismiss": the spec explicitly rules it out (quote the line in reason). Never dismiss a real P0 or P1; escalate it instead.
- "escalate": anything else that is a judgement call, and always for a wire contract change, migration shape, a new dependency, or two reviewers disagreeing. Fill question and 2-4 options, recommended first.
priority: P0 loses data or bypasses auth, P1 wrong result or crash on a reachable path, P2 minor or rare.\nAlso escalate anything the repo's CLAUDE.md or AGENTS.md says an agent must not do on its own.`,
    { phase: 'Verify', label: `verify ${f.file}:${f.line}`, schema: VERDICT, agentType: 'gauntlet:verifier' },
  ).then(v => (v ? { ...f, ...v } : null)),
)

return {
  round,
  mode,
  missing_reviewers: missing,
  fix: verified.filter(Boolean).filter(v => v.action === 'fix'),
  dismiss: verified.filter(Boolean).filter(v => v.action === 'dismiss'),
  escalate: verified.filter(Boolean).filter(v => v.action === 'escalate'),
  not_converging: refixed,
  ledger_dropped: dropped.length,
}
