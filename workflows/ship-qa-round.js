export const meta = {
  name: 'ship-qa-round',
  description: 'One /deliver QA round: test each surface live against the spec Acceptance items, then have a skeptic re-run every reported bug',
  phases: [
    { title: 'Test', detail: 'one tester per surface, or two splitting its items' },
    { title: 'Skeptic', detail: 'reproduce each reported bug from scratch' },
  ],
}

// args: { surfaces: [{ surface, items, reason }], specPath, round, final, evidenceDir, repo, testersPerSurface (2 splits non-final rounds), recorder (abs path of skills/e2e/scripts/recorder.cjs) }
const { surfaces, specPath, round, final, evidenceDir, repo, recorder } = args
// A final round records one walkthrough video per surface, which needs every item in one tester's hands.
const split = !final && args.testersPerSurface === 2
const testers = surfaces.flatMap(s => {
  const of = split && s.items.length > 1 ? 2 : 1
  return Array.from({ length: of }, (_, k) => ({
    ...s,
    number: k + 1,
    of,
    items: s.items.filter((_, i) => i % of === k),
    othersItems: s.items.filter((_, i) => i % of !== k),
  }))
})
const RECORDING = surface =>
  surface === 'web'
    ? `Record the web walkthrough at full quality with the pointer visible, so a reader sees where each click lands. ${recorder ? `Use the recorder at ${recorder}: const rec = require(that path); launch Chromium with rec.browserOptions, open the context with rec.contextOptions, call const stop = await rec.startRecording(page, '<folder>/walkthrough.mp4') before the first goto, do every click with await rec.click(page, locator) (it glides the pointer to the element, clicks and pauses; a red ring marks the click), move the mouse with page.mouse.move(x, y, { steps: 20 }) before typing into a field, wait about a second on each result before the next step, and finish with await stop(). It writes a 2560x1600 H.264 .mp4 and refuses to finish if the frames are smaller.` : 'Record with Playwright at 2560x1600 (viewport 1280x800, deviceScaleFactor 2, Chromium launched with --force-device-scale-factor=2, captured through the Chrome DevTools screencast and encoded to H.264 .mp4 with ffmpeg), not with recordVideo, which records at half that size. Draw a visible pointer into the page with an init script (an arrow that follows mousemove and a ring on mousedown), glide the mouse to each target with page.mouse.move(x, y, { steps: 20 }) before clicking, and wait about a second on each result.'} Announce each segment with a title card held for about 4 seconds: the segment's number ("2 of 7"), a title that says what the viewer is about to see, and one plain sentence of context. Draw the card with page.setContent on a blank page, in large type on a plain background, then go to the app. Check the file with ffprobe: it must be at least 2560 pixels wide.`
    : surface === 'desktop'
      ? 'Record the desktop walkthrough at the display\'s native resolution with the pointer and clicks visible: on macOS, screencapture -v -C -k <file>.mov (-C draws the cursor, -k marks each click). Glide the pointer to each target and wait about a second on each result. Announce each segment by pausing two seconds on the screen it starts from.'
      : surface === 'ios'
        ? 'Record the iOS walkthrough at the device\'s native resolution with touches visible: turn on the simulator\'s touch indicators first (defaults write com.apple.iphonesimulator ShowSingleTouches 1, then restart Simulator), and record with xcrun simctl io booted recordVideo --codec h264 <file>.mp4. Wait about a second on each result.'
        : ''
const testerLabel = t => (t.of > 1 ? `${t.surface} t${t.number}` : t.surface)
const evidenceFolder = t => `${evidenceDir}/round-${round}/${t.surface}${t.of > 1 ? `/t${t.number}` : ''}`
const SHARED_STACK = `Other agents are testing on this machine right now against one shared app. The app, its stack and its database are already running: use them, leave every server, stack and database as you found it, and if the app is down, set blocked.`
const lane = (name, scratch) => `Put "${name}" in the name of every record you create, and read, change or delete only records carrying that name. A clean state means fresh records of your own. Keep scratch files under ${scratch}/. Launch your own browser instance and close only the ones you launched.`
const coordination = t =>
  !split
    ? ''
    : t.of === 1
      ? `\n\n${SHARED_STACK}\n${lane(`QA-${t.surface}`, `/tmp/qa-${t.surface}`)}`
      : `

${SHARED_STACK}
You are tester ${t.number} of ${t.of} on this surface. Test only your items above; the other tester owns these: ${t.othersItems.map(i => `"${i}"`).join('; ')}
${lane(`QA-${t.surface}-t${t.number}`, `/tmp/qa-${t.surface}-t${t.number}`)}
${t.number === 1 ? 'You also own the extra adversarial pass below.' : 'Tester 1 owns the extra adversarial pass below; spend your time on your items.'}`

const REPORT = {
  type: 'object',
  properties: {
    blocked: { type: 'string' },
    video: { type: 'string' },
    started: { type: 'array', items: { type: 'string' } },
    left_running: { type: 'array', items: { type: 'string' } },
    items: {
      type: 'array',
      items: {
        type: 'object',
        properties: {
          item: { type: 'string' },
          result: { type: 'string', enum: ['pass', 'fail', 'skipped'] },
          evidence: { type: 'string' },
          shows: { type: 'string' },
          repro: { type: 'string' },
        },
        required: ['item', 'result', 'evidence', 'shows'],
      },
    },
  },
  required: ['items'],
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

const SKEPTIC = {
  type: 'object',
  properties: {
    reproduced: { type: 'boolean' },
    started: { type: 'array', items: { type: 'string' } },
    left_running: { type: 'array', items: { type: 'string' } },
    root_cause: { type: 'string' },
    notes: { type: 'string' },
  },
  required: ['reproduced', 'notes'],
}

const CODEX_SKEPTIC = { ...SKEPTIC, properties: { ...SKEPTIC.properties, blocked: { type: 'string' } } }
// agents/skeptic.md for a reader that is not that agent, plus what its sandbox allows.
const CODEX_SKEPTIC_RULES = `You are given one bug report. Your job is to disprove it. Assume it is not real until you have made it happen yourself, never trust the report, and cite the evidence for your verdict: a file:line or a log path. Never edit the repo, commit, push or post.
You run in a sandbox: you can read the repo and reach a running app over the network, and you can write only in your current folder. If the sandbox stops you from re-running the repro (a browser or simulator will not launch, a command is refused), set blocked to what stopped you. Leave blocked empty when you did re-run it.

`
// Two skeptics judge each bug. A Codex skeptic that could not run the repro has no verdict, so Claude's stands.
const settle = (f, claude, cdx, label) => {
  const ran = [...((claude && claude.started) || []), ...((cdx && cdx.started) || [])]
  const left = [...((claude && claude.left_running) || []), ...((cdx && cdx.left_running) || [])]
  if (cdx && cdx.blocked) {
    codex.fell_back.push(label)
    log(`${label}: Codex could not run the repro (${cdx.blocked}), this seat uses Claude only`)
    cdx = null
  }
  const base = { ...f, ...(claude || cdx || { reproduced: false, notes: 'skeptic did not return' }), started: ran, left_running: left }
  if (!claude || !cdx || claude.reproduced === cdx.reproduced) return base
  return { ...base, disputed: true, claude_verdict: { reproduced: claude.reproduced, notes: claude.notes }, codex_verdict: { reproduced: cdx.reproduced, notes: cdx.notes } }
}

// The user's machine is short on RAM and disk; every agent shuts down what it launched before returning.
const CLEANUP = `Simulators: reuse an existing Shutdown simulator that fits; skip Booted ones (another session may own them). Create one only if none fits, and delete it (xcrun simctl delete) before you return. If simslim is installed (command -v simslim), boot slim: once per simulator "simslim on <udid> --except search,store,photos --preserve-boot-state" (add any category your items need, see "simslim profiles"), boot with "simslim boot <udid>", then "simslim verify <udid>" with the same --except. Before UI tests switch accessibility on ("xcrun simctl spawn <udid> defaults write com.apple.Accessibility AccessibilityEnabled -bool true", same for ApplicationAccessibilityEnabled), or the UI-test runner aborts on "Timed out waiting for AX loaded notification". Clean up before you return: terminate the app and shut down every simulator you booted (xcrun simctl terminate / shutdown), stop every server, watcher, recording and background task you started, close every browser tab you opened, and stop any local stack you started (supabase stop, docker compose down). Never stop anything that was running before you started; other sessions share this machine. Return each thing you started in started ("<kind> | <id>", e.g. "simulator | <UDID>", "created simulator | <UDID>", "server | pid 1234 port 5173"), and anything you could not stop in left_running.`

const UI_SURFACES = ['desktop', 'ios', 'web']
const VISUAL = /\.(png|jpe?g|gif|webp|mp4|mov|webm)$/i
// A UI item passes only on a screenshot or video; a log alone is downgraded here, not left to the tester.
const enforceVisual = (surface, items) =>
  UI_SURFACES.includes(surface)
    ? items.map(i => (i.result === 'pass' && !VISUAL.test(i.evidence.trim()) ? { ...i, result: 'skipped', shows: `no screenshot (evidence was ${i.evidence}); ${i.shows}` } : i))
    : items

const results = await pipeline(
  testers,
  s =>
    agent(
      `Adversarially QA the ${s.surface} surface of the branch in ${repo}. Spec: ${specPath}.
Why this surface: ${s.reason}

Acceptance items to prove live:
${s.items.length ? s.items.map(i => `- ${i}`).join('\n') : '- (none tagged; test the user flows the diff touches)'}${coordination(s)}

How to test: use the repo's own run and test instructions (CLAUDE.md, AGENTS.md, README). If a listed skill drives this kind of surface, use it. Otherwise drive web UIs with the browser tools, iOS with the simulator tools, and CLIs and APIs directly.
Also try edge inputs, sign-out or session expiry mid-flow, offline and timeouts, and concurrency where the change has any.

For each item record pass, fail or skipped, with evidence: one file path saved under ${evidenceFolder(s)}/, and in shows one sentence on what that file shows a reader. For a fail, write exact repro steps.
${UI_SURFACES.includes(s.surface) ? 'This surface has a UI: evidence must be a screenshot (.png/.jpg) or video. A pass backed only by a log is counted as skipped.' : 'Evidence is a log or command-output file.'}
${s.surface === 'web' ? 'Take every web screenshot with Playwright, never with a browser extension or a screen-capture tool (those return small, compressed images that look blurry on the evidence page): a script that opens the page in Chromium with a viewport of about 1280x800 and deviceScaleFactor 2, performs the steps, and saves page.screenshot() as a .png. Use the Playwright already in the repo (look in node_modules/.bin of the app under test); if it is not installed, install it (npm install --no-save playwright in that app, then npx playwright install chromium) and say so in your report. You may still drive the app in a browser tab to explore it; the saved evidence images come from Playwright.' : ''}
For every image you save, append an entry to images.json in the same folder (a JSON list; read it first, since earlier shots may be there): {"path": "<file name>", "feature": "<the user-facing feature or screen it shows, in two to four words, named after the spec (e.g. Home Friends card, People search); testers on other surfaces name the same feature the same way, since the page groups screenshots by it>", "item": "<the Acceptance item it proves, in a few words>", "result": "<pass|fail|skipped>", "look_for": "<one sentence: what a reviewer should check here, and whether it passes>", "marks": [{"x", "y", "w", "h", "note"}], "context": "<two or three plain sentences for someone who has not seen the feature: what the item means for the user, what changed from before, and anything not checked here>"}. Describe the finished feature as a user sees it; bugs found and fixes made belong in your report, not in images.json. Each mark boxes one thing that proves or breaks the item (the price, the overflowing edge, the error text), in the image's own pixels: the element's bounding rect, minus the screenshot's clip origin, times the device scale factor. Its note says in one plain sentence what the box shows. When the evidence folder's before/ holds a shot of the same screen before the change (a bug repro), add "before": {"path": "<path to it, relative to this images.json>", "look_for": "<one sentence: what was wrong there>", "marks": [...]}; the page shows it in a Before column beside your shot.
${final ? `Final pass: if the surface has a UI, also record ONE walkthrough video, saved under that folder, and return its path as video. Tell it as a story for the product owner: 5 to 8 segments in the order a user meets the feature, each announced before it plays, at an unhurried pace. Screenshots and logs prove the API-only checks and edge cases; the video shows the main path of every user-visible item.\n${RECORDING(s.surface)}` : ''}
Before you return, retake missing proof: every item that is skipped, has no evidence file, has an empty one (\`test -s\`), or on a UI surface has no screenshot or video gets up to two more attempts now. Return it skipped only after that, with the reason in shows.${final ? ' Check the walkthrough video the same way and record it once more if it is missing or empty.' : ''}
${CLEANUP}
If a precondition needs a human (for example a sign-in only a person can do), stop and set blocked to what is needed. Never ask the user directly.`,
      { phase: 'Test', label: `qa ${testerLabel(s)}`, schema: REPORT, model: 'sonnet' },
    ),
  (report, s) => {
    if (!report) return { surface: s.surface, tester: testerLabel(s), report: null, bugs: [] }
    report = { ...report, items: enforceVisual(s.surface, report.items) }
    const fails = report.items.filter(i => i.result === 'fail')
    return parallel(
      fails.map((f, n) => () => {
        const skepticPrompt = (who, scratch) =>
          `A tester reported this bug on the ${s.surface} surface of the branch in ${repo}. Try to disprove it: re-run the repro from a clean state and read the code. Default to reproduced=false if you cannot make it happen.

Item: ${f.item}
Repro: ${f.repro || '(none given)'}
Evidence: ${f.evidence}
${split ? `\n${SHARED_STACK}\nWhere it runs: ${s.reason}\n${lane(`QA-skeptic-${testerLabel(s).replace(' ', '-')}-${n + 1}${who}`, scratch || `/tmp/qa-${testerLabel(s).replace(' ', '-')}-skeptic-${n + 1}`)}\n` : ''}
${CLEANUP}`
        const codexLabel = `skeptic-codex ${testerLabel(s)} ${n + 1}`
        return parallel([
          () => agent(skepticPrompt(''), { phase: 'Skeptic', label: `skeptic ${testerLabel(s)}`, schema: SKEPTIC, agentType: 'gauntlet:skeptic' }),
          () => codexCall({ phase: 'Skeptic', label: codexLabel, prompt: CODEX_SKEPTIC_RULES + skepticPrompt('-codex', 'your current folder'), schema: CODEX_SKEPTIC, scratch: true }),
        ]).then(([claude, cdx]) => settle(f, claude, cdx, codexLabel))
      }),
    ).then(checked => ({ surface: s.surface, tester: testerLabel(s), report, bugs: checked.filter(Boolean) }))
  },
)

const done = results.filter(Boolean)
return {
  round,
  final: !!final,
  blocked: done.filter(r => r.report && r.report.blocked).map(r => ({ surface: r.surface, need: r.report.blocked })),
  started: done.flatMap(r => [...((r.report && r.report.started) || []), ...r.bugs.flatMap(b => b.started || [])].map(x => `${r.surface} | ${x}`)),
  left_running: done.flatMap(r => [...((r.report && r.report.left_running) || []), ...r.bugs.flatMap(b => b.left_running || [])].map(x => `${r.surface} | ${x}`)),
  untested: testers.filter(t => !done.find(r => r.tester === testerLabel(t) && r.report)).map(testerLabel),
  confirmed_bugs: done.flatMap(r => r.bugs.filter(b => b.reproduced && !b.disputed).map(b => ({ surface: r.surface, ...b }))),
  rejected_bugs: done.flatMap(r => r.bugs.filter(b => !b.reproduced && !b.disputed).map(b => ({ surface: r.surface, ...b }))),
  disputed_bugs: done.flatMap(r => r.bugs.filter(b => b.disputed).map(b => ({ surface: r.surface, ...b }))),
  codex,
  items: done.flatMap(r => (r.report ? r.report.items.map(i => ({ surface: r.surface, ...i })) : [])),
  videos: done.filter(r => r.report && r.report.video).map(r => ({ surface: r.surface, path: r.report.video })),
  missing_videos: final ? done.filter(r => r.report && UI_SURFACES.includes(r.surface) && !r.report.video).map(r => r.surface) : [],
}
