export const meta = {
  name: 'ship-local-review-round',
  description: 'One /review local round: crossexam (deep on round 1 with every lens asked again until it finds nothing new, shallow after; it runs mattpocock code-review inside) + ponytail-review (+ audit-branch when the repo has it), deduped against the ledger, verified and sorted',
  phases: [
    { title: 'Review', detail: 'the reviewers on the branch vs origin/main, or only the commits since `since`' },
    { title: 'Triage', detail: 'dedupe and drop ledger matches' },
    { title: 'Verify', detail: 'check each finding against the code and sort it' },
  ],
}

// args: { crossexamScript, mode, spec, ledger, round, repo, auditBranch?, since? }
// spec: a spec file path, or text saying what the branch should do. auditBranch: abs path to the repo's audit-branch.md.
// since: the HEAD sha the previous round started from; when set, reviewers see only the commits after it.
// mode is passed to crossexam: "deep" or "shallow".
const { crossexamScript, mode, spec, ledger, round, repo, auditBranch, since } = args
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

// ---- Codex seats. This block is copied in crossexam.js, ship-qa-round.js and ship-local-review-round.js: change all three. ----
// Codex sits beside Claude in the review seats as a second model family. A script cannot run a command,
// so a Haiku agent relays each call. Every failure returns null and the seat keeps Claude's result alone.
const codex = { available: false, reason: 'no Codex seat in this run', fell_back: [] }
let codexReady = Promise.resolve()
const codexQuote = v => `'${String(v).replace(/'/g, "'\\''")}'`
// Codex rejects a schema that has optional properties or allows extra ones.
const codexStrict = s =>
  !s || typeof s !== 'object' ? s
    : s.type === 'object' && s.properties
      ? { ...s, additionalProperties: false, required: Object.keys(s.properties), properties: Object.fromEntries(Object.entries(s.properties).map(([k, v]) => [k, codexStrict(v)])) }
      : s.items ? { ...s, items: codexStrict(s.items) } : s
const codexCheck = () =>
  agent(
    `Run this one Bash command and report its output; do nothing else:
\`command -v codex >/dev/null 2>&1 && codex login status 2>&1 | head -1 || echo missing\`
available = the output starts with "Logged in". Otherwise set reason: "the Codex CLI is not installed" when the output is "missing", else "Codex is not logged in (run codex login)".`,
    { label: 'codex-check', model: 'haiku', schema: { type: 'object', properties: { available: { type: 'boolean' }, reason: { type: 'string' } }, required: ['available'] } },
  ).catch(() => null).then(r => {
    Object.assign(codex, r && r.available ? { available: true, reason: '' } : { available: false, reason: (r && r.reason) || 'the Codex check did not return' })
    log(codex.available ? 'Codex available: its seats run beside Claude' : `Codex seats skipped, Claude only: ${codex.reason}`)
  })
// dir: where Codex runs, read-only. scratch: run in a scratch folder Codex may write to, with network, for a live repro.
// run: a full command in place of `codex exec`; it writes its answer to "$D/out.json".
const codexCall = async ({ label, phase: seatPhase, prompt = '', schema, dir, scratch, run }) => {
  await codexReady
  if (!codex.available) return null
  const where = scratch ? '"$D"' : dir ? codexQuote(dir) : '.'
  const command = run || `codex exec ${scratch ? '-s workspace-write -c sandbox_workspace_write.network_access=true' : '-s read-only'} --skip-git-repo-check --ephemeral --output-schema "$D/schema.json" -o "$D/out.json" - < "$D/prompt.txt" > "$D/log.txt" 2>&1`
  const r = await agent(
    `Relay one Codex CLI call. Do not do the task yourself and do not change Codex's answer.
1. Run \`mktemp -d\` and use the folder it prints wherever $D appears below.${run ? '' : ' With the Write tool, save the text inside <codex_prompt> to $D/prompt.txt and the JSON inside <codex_schema> to $D/schema.json, both verbatim.'}
2. Run this in one Bash call with a 10-minute timeout: \`cd ${where} && ${command}; echo "exit $?"\`
3. When it prints "exit 0" and $D/out.json is not empty: ok = true and result = the contents of $D/out.json, unchanged. Anything else, a timeout included: ok = false and error = the last lines of $D/log.txt, or of $D/out.json when there is no log.${run ? '' : `

<codex_prompt>
${prompt}
</codex_prompt>

<codex_schema>
${JSON.stringify(codexStrict(schema))}
</codex_schema>`}`,
    { phase: seatPhase, label, model: 'haiku', schema: { type: 'object', properties: { ok: { type: 'boolean' }, error: { type: 'string' }, result: schema || { type: 'string' } }, required: ['ok'] } },
  ).catch(() => null)
  if (r && r.ok && r.result) return r.result
  codex.fell_back.push(label)
  log(`${label}: the Codex call failed, this seat uses Claude only${r && r.error ? ` (${String(r.error).slice(0, 200)})` : ''}`)
  return null
}
// ---- end of Codex seats ----
codexReady = codexCheck()

// agents/verifier.md for a reader that is not that agent.
const CODEX_VERIFIER_RULES = `You are given one code-review finding. Decide whether it is true of the code as it stands. Assume it is wrong until the code shows it is right, and never trust its description: read the code, its callers and the tests yourself. When it asks for code to be built out or completed, grep for callers first; if nothing uses that code, the action is "fix" by deleting it. Cite the file:line that proves or refutes the claim in reason. Never edit, commit, push or post. Leave question empty and options empty unless action is "escalate".

`
// Two verifiers sort each finding. The same action stands; different actions become a question for the user.
const reconcile = (claude, cdx) => {
  if (!claude || !cdx || claude.action === cdx.action) return claude || cdx
  const asked = [claude, cdx].find(v => v.action === 'escalate' && v.question && v.options && v.options.length)
  return {
    ...claude,
    action: 'escalate',
    real: claude.real || cdx.real,
    priority: claude.priority < cdx.priority ? claude.priority : cdx.priority,
    reason: `Claude and Codex disagree. Claude: ${claude.action} (${claude.reason}) Codex: ${cdx.action} (${cdx.reason})`,
    question: asked ? asked.question : `Two reviewers disagree on this finding. Claude says ${claude.action}: ${claude.reason} Codex says ${cdx.action}: ${cdx.reason} Which is right?`,
    options: asked ? asked.options : [`${claude.action} (Claude's verdict)`, `${cdx.action} (Codex's verdict)`],
  }
}

const reviewerPrompt = (skill, extra) =>
  `Invoke the Skill tool with skill "${skill}" ${extra}. In ${repo}, review ${scope} (run \`git fetch origin\` first). ` +
  `Never ask the user anything; if the skill would ask, use the values given here. Return the skill's full report text.`

phase('Review')
// Codex's own review is an optional extra reviewer: skipped without Codex, and never a missing reviewer.
const [codexReview, cx, ponytail, audit] = await parallel([
  () => codexCall({ phase: 'Review', label: 'codex-review', dir: repo, run: `git fetch -q origin; codex review --base ${codexQuote(since || 'origin/main')} -c 'sandbox_mode="read-only"' > "$D/out.json" 2>&1` }),
  () => workflow({ scriptPath: crossexamScript }, { target: range, mode, repo, spec, ...(round === 1 ? { rounds: 4 } : {}) }),
  () => agent(reviewerPrompt('ponytail:ponytail-review', `with args "${since ? `commits since ${since}` : 'the branch vs origin/main'}"`), { label: 'ponytail-review', model: 'sonnet' }),
  ...(auditBranch ? [() => agent(
    `Read ${auditBranch} and follow it to audit ${scope} in ${repo} (run \`git fetch origin\` first). ` +
    `Never ask the user anything: list each open question in the report as a finding instead. Do not edit, commit, push or post. Return the full report text.`,
    { label: 'audit-branch', model: 'sonnet' })] : []),
])
// A missing plugin or refused target is a setup error, not a flaky reviewer: stop the round so /review stops.
if (cx && cx.error) return { round, mode, error: cx.error, detail: cx.markdown }
// A crossexam result without findings did not review anything.
const missing = [['crossexam', cx && cx.findings && cx], ['ponytail-review', ponytail], ...(auditBranch ? [['audit-branch', audit]] : [])]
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
${cx && cx.findings ? JSON.stringify({ findings: cx.findings, judgement_calls: cx.judgement_calls || [] }, null, 1) : `(did not run${cx && cx.markdown ? `: ${cx.markdown}` : ''})`}
</crossexam>

<ponytail_review>
${ponytail || '(did not run)'}
</ponytail_review>

${auditBranch ? `\n<audit_branch>\n${audit || '(did not run)'}\n</audit_branch>` : ''}${codexReview ? `\n<codex_review>\n${codexReview}\n</codex_review>` : ''}`,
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

const verified = await pipeline(fresh, f => {
  const verifyPrompt =
    `Verify one code-review finding against the code in ${repo} (branch vs origin/main), then sort it. Read the code; do not trust the finding.

Finding: ${f.title} at ${f.file}:${f.line}
${f.detail}
Raised by: ${f.sources.join(', ')}

Spec: ${spec} (if this is a file path, read its Decisions and Out of scope sections; otherwise it is what the branch is meant to do).

real = the finding is true of the code as it stands. If it is not real, action = "dismiss" with the reason.
If it is real, choose action:
- "fix": a confirmed bug, or the spec or a written repo rule already decides what the code should be
- "dismiss": the spec explicitly rules it out (quote the line in reason). Never dismiss a real P0 or P1; escalate it instead.
- "escalate": anything else that is a judgement call, and always for a wire contract change, migration shape, a new dependency, two reviewers disagreeing, or a shortcut: code shaped by what was quick to reuse instead of by what the step does, such as a made-up object passed in only to satisfy a function. For a shortcut the direct version is the recommended option; that it works and is tested is no reason to keep it. Fill question and 2-4 options, recommended first.
priority: P0 loses data or bypasses auth, P1 wrong result or crash on a reachable path, P2 minor or rare.\nAlso escalate anything the repo's CLAUDE.md or AGENTS.md says an agent must not do on its own.`
  return parallel([
    () => agent(verifyPrompt, { phase: 'Verify', label: `verify ${f.file}:${f.line}`, schema: VERDICT, agentType: 'gauntlet:verifier' }),
    () => codexCall({ phase: 'Verify', label: `verify-codex ${f.file}:${f.line}`, prompt: CODEX_VERIFIER_RULES + verifyPrompt, schema: VERDICT, dir: repo }),
  ]).then(([claude, cdx]) => {
    const v = reconcile(claude, cdx)
    return v ? { ...f, ...v } : null
  })
})

return {
  round,
  mode,
  missing_reviewers: missing,
  fix: verified.filter(Boolean).filter(v => v.action === 'fix'),
  dismiss: verified.filter(Boolean).filter(v => v.action === 'dismiss'),
  escalate: verified.filter(Boolean).filter(v => v.action === 'escalate'),
  not_converging: refixed,
  ledger_dropped: dropped.length,
  codex,
}
