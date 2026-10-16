export const meta = {
  name: 'ship-qa-round',
  description: 'One /ship QA round: test each surface live against the spec Acceptance items, then have a skeptic re-run every reported bug',
  phases: [
    { title: 'Test', detail: 'one tester per surface' },
    { title: 'Skeptic', detail: 'reproduce each reported bug from scratch' },
  ],
}

// args: { surfaces: [{ surface, items, reason }], specPath, round, final, evidenceDir, repo }
const { surfaces, specPath, round, final, evidenceDir, repo } = args

const REPORT = {
  type: 'object',
  properties: {
    blocked: { type: 'string' },
    video: { type: 'string' },
    items: {
      type: 'array',
      items: {
        type: 'object',
        properties: {
          item: { type: 'string' },
          result: { type: 'string', enum: ['pass', 'fail', 'skipped'] },
          evidence: { type: 'string' },
          repro: { type: 'string' },
        },
        required: ['item', 'result', 'evidence'],
      },
    },
  },
  required: ['items'],
}

const SKEPTIC = {
  type: 'object',
  properties: {
    reproduced: { type: 'boolean' },
    root_cause: { type: 'string' },
    notes: { type: 'string' },
  },
  required: ['reproduced', 'notes'],
}

const results = await pipeline(
  surfaces,
  s =>
    agent(
      `Adversarially QA the ${s.surface} surface of the branch in ${repo}. Spec: ${specPath}.
Why this surface: ${s.reason}

Acceptance items to prove live:
${s.items.length ? s.items.map(i => `- ${i}`).join('\n') : '- (none tagged; test the user flows the diff touches)'}

How to test: use the repo's own run and test instructions (CLAUDE.md, AGENTS.md, README). If a listed skill drives this kind of surface, use it. Otherwise drive web UIs with the browser tools, iOS with the simulator tools, and CLIs and APIs directly.
Also try edge inputs, sign-out or session expiry mid-flow, offline and timeouts, and concurrency where the change has any.

For each item record pass, fail or skipped, with evidence: a screenshot or log path saved under ${evidenceDir}/round-${round}/${s.surface}/. For a fail, write exact repro steps.
${final ? `Final pass: if the surface has a UI, also record ONE walkthrough video covering every item in order, saved under that folder, and return its path as video.` : ''}
If a precondition needs a human (for example a sign-in only a person can do), stop and set blocked to what is needed. Never ask the user directly.`,
      { phase: 'Test', label: `qa ${s.surface}`, schema: REPORT },
    ),
  (report, s) => {
    if (!report) return { surface: s.surface, report: null, bugs: [] }
    const fails = report.items.filter(i => i.result === 'fail')
    return parallel(
      fails.map(f => () =>
        agent(
          `A tester reported this bug on the ${s.surface} surface of the branch in ${repo}. Try to disprove it: re-run the repro from a clean state and read the code. Default to reproduced=false if you cannot make it happen.

Item: ${f.item}
Repro: ${f.repro || '(none given)'}
Evidence: ${f.evidence}`,
          { phase: 'Skeptic', label: `skeptic ${s.surface}`, schema: SKEPTIC, agentType: 'gauntlet:skeptic' },
        ).then(v => ({ ...f, ...(v || { reproduced: false, notes: 'skeptic did not return' }) })),
      ),
    ).then(checked => ({ surface: s.surface, report, bugs: checked.filter(Boolean) }))
  },
)

const done = results.filter(Boolean)
return {
  round,
  final: !!final,
  blocked: done.filter(r => r.report && r.report.blocked).map(r => ({ surface: r.surface, need: r.report.blocked })),
  untested: surfaces.filter(s => !done.find(r => r.surface === s.surface && r.report)).map(s => s.surface),
  confirmed_bugs: done.flatMap(r => r.bugs.filter(b => b.reproduced).map(b => ({ surface: r.surface, ...b }))),
  rejected_bugs: done.flatMap(r => r.bugs.filter(b => !b.reproduced).map(b => ({ surface: r.surface, ...b }))),
  items: done.flatMap(r => (r.report ? r.report.items.map(i => ({ surface: r.surface, ...i })) : [])),
  videos: done.filter(r => r.report && r.report.video).map(r => ({ surface: r.surface, path: r.report.video })),
}
