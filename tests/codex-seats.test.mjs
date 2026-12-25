import { test } from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'

const AsyncFunction = Object.getPrototypeOf(async () => {}).constructor
const fill = s =>
  !s ? 'text'
    : s.type === 'object' ? Object.fromEntries((s.required || []).map(k => [k, fill(s.properties[k])]))
      : s.type === 'array' ? []
        : s.type === 'boolean' ? false
          : s.type === 'integer' || s.type === 'number' ? 0
            : s.enum ? s.enum[0] : 'text'

async function run(script, args, replies) {
  const calls = []
  const agent = (prompt, opts = {}) => {
    calls.push({ label: opts.label || '', prompt })
    const key = Object.keys(replies).find(k => (opts.label || '').startsWith(k))
    const reply = key !== undefined ? replies[key] : opts.schema ? fill(opts.schema) : 'report text'
    return reply instanceof Error ? Promise.reject(reply) : Promise.resolve(typeof reply === 'function' ? reply(prompt) : reply)
  }
  const parallel = thunks => Promise.all(thunks.map(t => Promise.resolve().then(t).catch(() => null)))
  const pipeline = (items, ...stages) =>
    Promise.all(items.map(item => stages.reduce((p, stage) => p.then(v => stage(v, item)), Promise.resolve(item)).catch(() => null)))
  const body = readFileSync(new URL(`../workflows/${script}`, import.meta.url), 'utf8').replace('export const meta', 'const meta')
  const workflow = () => Promise.resolve({ findings: [] })
  const result = await new AsyncFunction('args', 'agent', 'parallel', 'pipeline', 'phase', 'log', 'workflow', 'budget', body)(args, agent, parallel, pipeline, () => {}, () => {}, workflow, { total: 0 })
  return { result, labels: calls.map(c => c.label), calls }
}

const LOGGED_IN = { available: true }
const MISSING = { available: false, reason: 'the Codex CLI is not installed' }
const relayed = result => ({ ok: true, result })

const qaArgs = { surfaces: [{ surface: 'api', items: ['saves a trip'], reason: 'local' }], specPath: 's.md', round: 1, final: false, evidenceDir: '/tmp/e', repo: '/repo' }
const failing = { items: [{ item: 'saves a trip', result: 'fail', evidence: 'log.txt', shows: 'nothing saved', repro: 'POST /trips' }] }
const qa = replies => run('ship-qa-round.js', qaArgs, { 'qa ': failing, ...replies })

test('QA round without Codex: the Claude skeptic decides and no Codex call is made', async () => {
  const { result, labels } = await qa({ 'codex-check': MISSING, 'skeptic api': { reproduced: true, notes: 'happens' } })
  assert.equal(result.confirmed_bugs.length, 1)
  assert.deepEqual(result.disputed_bugs, [])
  assert.deepEqual(result.codex, { available: false, reason: 'the Codex CLI is not installed', fell_back: [] })
  assert.ok(!labels.some(l => l.startsWith('skeptic-codex')))
})

test('QA round: a failed Codex check falls back to Claude', async () => {
  const { result } = await qa({ 'codex-check': new Error('boom'), 'skeptic api': { reproduced: false, notes: 'cannot' } })
  assert.equal(result.rejected_bugs.length, 1)
  assert.equal(result.codex.available, false)
})

test('QA round: skeptics that agree confirm the bug', async () => {
  const { result } = await qa({ 'codex-check': LOGGED_IN, 'skeptic api': { reproduced: true, notes: 'a' }, 'skeptic-codex': relayed({ reproduced: true, notes: 'b', blocked: '' }) })
  assert.equal(result.confirmed_bugs.length, 1)
  assert.deepEqual(result.disputed_bugs, [])
  assert.deepEqual(result.codex.fell_back, [])
})

test('QA round: skeptics that disagree dispute the bug', async () => {
  const { result } = await qa({ 'codex-check': LOGGED_IN, 'skeptic api': { reproduced: true, notes: 'a' }, 'skeptic-codex': relayed({ reproduced: false, notes: 'b', blocked: '' }) })
  assert.deepEqual(result.confirmed_bugs, [])
  assert.deepEqual(result.rejected_bugs, [])
  assert.equal(result.disputed_bugs.length, 1)
  assert.equal(result.disputed_bugs[0].codex_verdict.notes, 'b')
})

for (const [name, reply] of [
  ['fails', { ok: false, error: 'timeout' }],
  ['throws', new Error('boom')],
  ['is blocked by its sandbox', relayed({ reproduced: false, notes: '', blocked: 'no browser', started: ['server 8080'] })],
]) {
  test(`QA round: a Codex skeptic that ${name} leaves Claude's verdict`, async () => {
    const { result } = await qa({ 'codex-check': LOGGED_IN, 'skeptic api': { reproduced: true, notes: 'a' }, 'skeptic-codex': reply })
    assert.equal(result.confirmed_bugs.length, 1)
    assert.deepEqual(result.disputed_bugs, [])
    assert.deepEqual(result.codex.fell_back, ['skeptic-codex api 1'])
    if (name.startsWith('is blocked')) assert.deepEqual(result.started, ['api | server 8080'])
  })
}

const reviewArgs = { crossexamScript: 'x.js', mode: 'deep', spec: 'do it', ledger: '', round: 1, repo: '/repo' }
const oneFinding = { findings: [{ file: 'a.ts', line: 3, title: 'off by one', detail: 'd', sources: ['x'], ledger_match: 'none' }] }
const verdict = action => ({ action, real: true, priority: 'P1', reason: `${action} it`, question: '', options: [] })

test('review round without Codex: Claude verifies alone and Codex is not a missing reviewer', async () => {
  const { result, labels, calls } = await run('ship-local-review-round.js', reviewArgs, { 'codex-check': MISSING, 'verify a.ts': verdict('fix'), 'ponytail': 'p', '': oneFinding })
  assert.equal(result.fix.length, 1)
  assert.deepEqual(result.missing_reviewers, [])
  assert.equal(result.codex.available, false)
  assert.ok(!labels.some(l => l.includes('codex') && l !== 'codex-check'))
  assert.ok(!calls.some(c => c.prompt.includes('<codex_review>')))
})

test('review round: Codex review reaches triage and verifiers that disagree escalate', async () => {
  const { result, calls } = await run('ship-local-review-round.js', reviewArgs, {
    'codex-check': LOGGED_IN, 'codex-review': relayed('CODEX SAYS HI'), 'verify a.ts': verdict('fix'), 'verify-codex': relayed(verdict('dismiss')), 'ponytail': 'p', '': oneFinding,
  })
  assert.ok(calls.some(c => c.prompt.includes('<codex_review>\nCODEX SAYS HI')))
  assert.deepEqual(result.fix, [])
  assert.equal(result.escalate.length, 1)
  assert.match(result.escalate[0].question, /Claude says fix.*Codex says dismiss/)
  assert.equal(result.escalate[0].options.length, 2)
})

test('review round: verifiers that agree keep the action, and a failed Codex verifier leaves Claude\'s', async () => {
  const agree = await run('ship-local-review-round.js', reviewArgs, { 'codex-check': LOGGED_IN, 'codex-review': relayed('r'), 'verify a.ts': verdict('fix'), 'verify-codex': relayed(verdict('fix')), 'ponytail': 'p', '': oneFinding })
  assert.equal(agree.result.fix.length, 1)
  const failed = await run('ship-local-review-round.js', reviewArgs, { 'codex-check': LOGGED_IN, 'codex-review': { ok: false }, 'verify a.ts': verdict('fix'), 'verify-codex': { ok: true }, 'ponytail': 'p', '': oneFinding })
  assert.equal(failed.result.fix.length, 1)
  assert.deepEqual(failed.result.codex.fell_back, ['codex-review', 'verify-codex a.ts:3'])
})

const disc = { empty: false, working_tree_dirty: false, git_cmd: 'git diff origin/main...HEAD', target_label: 'branch', files: ['a.ts'], stat: '1 file', convention_paths: [], pr_context: '', at_head: true, pstack_dir: '/p', matt_dir: '/m' }
const finding = title => ({ findings: [{ title, body: 'b', priority: 1, confidence: 0.9, file: 'a.ts', line_start: 1, line_end: 2 }] })
const crossexam = (mode, replies, extra = {}) => run('crossexam.js', { target: 'main', mode, repo: '/repo', ...extra }, { 'discover-target': disc, ...replies })

test('crossexam deep without Codex: the Claude adversary runs alone and the report says so', async () => {
  const { result, labels } = await crossexam('deep', { 'codex-check': MISSING, 'review:adversarial': finding('claude bug') })
  assert.ok(labels.includes('review:adversarial:r1'))
  assert.ok(!labels.some(l => l.startsWith('review:adversarial-codex')))
  assert.equal(result.codex.available, false)
  assert.ok(result.lenses.some(n => n.startsWith('adversarial-codex skipped (the Codex CLI is not installed)')))
})

test('crossexam deep with Codex: both adversaries reach the merge', async () => {
  const { result, calls } = await crossexam('deep', { 'codex-check': LOGGED_IN, 'review:adversarial-codex': relayed(finding('codex bug')), 'review:adversarial': finding('claude bug') })
  const merge = calls.find(c => c.label === 'merge-dedup').prompt
  assert.match(merge, /\[adversarial\] claude bug/)
  assert.match(merge, /\[adversarial-codex\] codex bug/)
  assert.ok(result.lenses.includes('adversarial-codex'))
  assert.equal(result.codex.available, true)
})

test('crossexam deep: a failed Codex adversary is reported and Claude still reviews', async () => {
  const { result, calls } = await crossexam('deep', { 'codex-check': LOGGED_IN, 'review:adversarial-codex': { ok: false, error: 'bad json' }, 'review:adversarial': finding('claude bug') })
  assert.match(calls.find(c => c.label === 'merge-dedup').prompt, /\[adversarial\] claude bug/)
  assert.deepEqual(result.codex.fell_back, ['review:adversarial-codex:r1'])
  assert.ok(result.lenses.some(n => n.startsWith('adversarial-codex UNAVAILABLE')))
})

test('crossexam deep with rounds: each adversary is asked again with what it reported until two passes add nothing', async () => {
  const { calls } = await crossexam('deep', { 'codex-check': LOGGED_IN, 'review:adversarial-codex': relayed(finding('codex bug')), 'review:adversarial': finding('claude bug') }, { rounds: 4 })
  const claude = calls.filter(c => /^review:adversarial:r\d$/.test(c.label))
  const codex = calls.filter(c => /^review:adversarial-codex:r\d$/.test(c.label))
  assert.deepEqual(claude.map(c => c.label), ['review:adversarial:r1', 'review:adversarial:r2', 'review:adversarial:r3'])
  assert.equal(codex.length, 3)
  assert.doesNotMatch(claude[0].prompt, /already_reported/)
  assert.match(claude[1].prompt, /<already_reported>\n  - claude bug/)
})

test('crossexam shallow never checks for Codex', async () => {
  const { labels } = await crossexam('shallow', {})
  assert.ok(!labels.includes('codex-check'))
})
