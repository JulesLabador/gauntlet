# gauntlet

Takes a feature from an agreed spec to a merge-ready pull request, with as little of your time as possible. It writes the code, proves it works live with screenshots and videos, runs several independent code reviewers, opens the PR, and gets CI green. It stops only for decisions the spec does not settle. Merging stays with you.

Works in **Claude Code** and **Codex**.

![How gauntlet works: grill or fix writes a spec; deliver runs each step in your session and starts implementer, tester, skeptic, reviewer and verifier subagents; you get a merge-ready PR plus proof](docs/overview.svg)

*Each `deliver` step (green) and the subagents it starts; dashed boxes run on Codex. Source: `docs/overview.svg`.*

## Install

### Requirements

- `git`, `jq`, and the GitHub CLI `gh`, signed in (`gh auth login`).
- A GitHub repo with an `origin` remote and a `main` branch.
- Optional: the [Codex CLI](https://developers.openai.com/codex), signed in (`codex login`). Claude Code then runs Codex beside Claude as a second reviewer; see **Codex as a second reviewer**.
- Companion plugins that the review steps use: `ponytail` and `mattpocock-skills`, plus `pstack` in Claude Code.

### Claude Code

```
/plugin marketplace add JulesLabador/gauntlet
/plugin install gauntlet@gauntlet
```

Claude Code installs `ponytail`, `mattpocock-skills` and `pstack` along with it.

### Codex

Run the setup script:

```
curl -fsSL https://raw.githubusercontent.com/JulesLabador/gauntlet/main/setup-codex.sh | bash
```

Or, from a clone of this repo: `./setup-codex.sh`. It checks the requirements, installs gauntlet with `ponytail` and `mattpocock-skills`, turns on Codex subagents, and caps open subagents at 4 in `~/.codex/config.toml` (backing up the file first). Re-run it to update. Options: `--max-agents <n>` sets a different cap (`0` leaves your config alone); `--source <path>` installs from a local clone.

To do the same by hand:

```
codex plugin marketplace add JulesLabador/gauntlet
codex plugin add gauntlet@gauntlet
codex plugin marketplace add DietrichGebert/ponytail
codex plugin add ponytail@ponytail
codex plugin add mattpocock-skills@claude-plugins-official
```

Codex does not install dependencies for you, so the last three lines are needed. Codex's subagents feature (`multi_agent`) must be on; it is by default (check with `codex features list`). Gauntlet keeps at most 4 subagents open at once. To enforce that limit in every session, add this to `~/.codex/config.toml`:

```toml
[agents]
max_concurrent_threads_per_session = 4
```

To update later: `/plugin marketplace update gauntlet` in Claude Code, or `codex plugin marketplace upgrade gauntlet` then `codex plugin add gauntlet@gauntlet` in Codex.

## Skills

In Claude Code, type the slash command. In Codex, mention the skill with `$` (for example `$gauntlet:deliver`) or ask for it by name ("run gauntlet deliver on .specs/csv-export.md").

| Skill | What it does | Arguments |
|---|---|---|
| `grill` | Questions you about a plan until every decision is settled (none for a clear request, up to three rounds for a small one, the full interview for a big one), then writes the spec with its delivery mode (`quick`, `full` or `stacked`) and an HTML explainer of its decisions. | your idea, in words |
| `fix` | Reproduces a bug, finds its root cause, shows the diagnosis and proposed fix in an HTML page, asks up to three rounds of questions, then writes a bug spec for `deliver`. Changes no code. | the bug report: steps, error or stack trace |
| `deliver` | The whole run, in the spec's mode: spec → code → live QA → review → PR → CI → ready to merge. `stacked` ships several PRs (about 1,000 code lines each) with one combined QA and one evidence page. Decides open forks itself and lists them on the evidence page, stopping only for data, money, security or contract changes. Tests run on CI; locally only lint, format and typecheck. | `<spec path \| bug description> [--testers 2]` |
| `deliver-lite` | The same stages, each run once: code → one live check per Acceptance item → one shallow review → PR → CI. What `deliver` runs for a `quick` spec. | a spec path, or a description of the change |
| `e2e` | Proves each Acceptance item live on its real surface, with screenshots or video, and fixes what fails. | `[spec path] [--testers 2]` |
| `review` | Commits the branch, runs a review loop that fixes real bugs, opens the PR, and gets CI green. | `[spec path or what the branch should do]` |
| `crossexam` | One review of a diff by several independent reviewers — including a spec check, and with `--max` in Claude Code a proof of the change's safety by running real code — deduplicated, checked and sorted by a lead reviewer. Changes nothing. | `[branch, SHA, "last N commits", or empty for uncommitted] [--rules \| --shallow \| --max] [--spec <path>]` |
| `pr-review-wait` | Waits for CI, fixes what fails, and answers any review comment a person left. | `<PR number or URL>` |
| `write-tests` | Picks the cheapest test that proves a behaviour (unit first, UI tests only for what a running UI alone shows) and writes it on fakes: no real accounts, backend or live data. The other skills follow it whenever they write a test. | what you're testing, or a slow suite |

In Claude Code, `deliver` and `deliver-lite` run only when you call them. The other skills, and in Codex all nine, can also start on their own when your request matches them.

## The spec

`deliver` and `e2e` work from a spec file in `.specs/`. `grill` writes it for you, but you can write it by hand. It needs these exact headings:

```markdown
# CSV export

## Decisions
1. Export uses the filters already on screen, so users get what they see.
2. Dates are ISO 8601 in UTC, so spreadsheets sort them correctly.

## Acceptance
- [web] The Export button on /reports downloads a CSV with one row per visible report.
- [api] GET /reports/export?status=open returns only open reports, with header row first.
- [web] With no reports on screen, the button is disabled.

## Out of scope
- Excel (.xlsx) export.

## Delivery
Mode: quick. About 150 code lines on one screen and one endpoint.
```

Every Acceptance item starts with the surface where it is tested: `[api]`, `[web]`, `[desktop]`, `[ios]` or `[cli]`. QA tests each item there and saves proof. `## Delivery` names the mode `deliver` runs: `quick`, `full`, or `stacked` with one `### PR k` heading per pull request; without it, `deliver` runs `full`. For a bug fix, add a `## Bug` section with repro steps and expected vs actual results; `deliver` can write that spec for you from a plain bug description.

## Example: a feature from idea to merge-ready PR

**1. Settle the design.** In your repo, on `main`:

```
/gauntlet:grill Let users export the reports table as CSV
```

(In Codex: `$gauntlet:grill Let users export the reports table as CSV`.) Answer the questions it asks. When you agree, it writes `.specs/csv-export.md`. Read it; this is the contract for everything that follows.

**2. Ship it.**

```
/gauntlet:deliver .specs/csv-export.md
```

(In Codex: `$gauntlet:deliver .specs/csv-export.md`.) You can walk away now. `deliver`:

1. Makes a branch `<your-github-user>/<mmm-dd>-csv-export` in its own git worktree, so your main checkout and other sessions are untouched.
2. Writes the code and tests, in small commits: code first, then tests, then docs.
3. Runs `e2e`: a tester agent per surface checks every Acceptance item live (with `--testers 2`, two testers per surface split its items: rounds finish sooner and cost more tokens); a skeptic agent re-runs each reported bug to rule out false alarms; confirmed bugs get a fix and a test, and the round repeats (up to 5 rounds).
4. Runs `review`: crossexam (which includes mattpocock code-review) and ponytail-review in parallel; each finding is checked against the code, then fixed, dismissed with a reason, or saved as a question for you (up to 5 rounds). Then it pushes and opens the PR.
5. Waits for CI and fixes what fails.
6. Does a final pass: one more QA round with a walkthrough video per UI surface, and one more full review.

**3. Answer questions, if any.** When a choice is not settled by the spec (a changed API shape, a database migration, a new dependency), it keeps working on everything else, opens the PR as a draft with the question in it, and asks you once with all questions together. Your answers go into the decisions log and the run continues.

**4. Merge.** When everything holds, it posts the full report at the top of the PR body. The report covers every decision with its alternatives and reasons, each Acceptance item with its proof, and the CI state. It then marks the PR ready and tells you "ready to merge". Read it, check the evidence, merge.

Where things are while it runs:

- **Evidence** (screenshots, videos, logs): `<repo>/.context/ship/<slug>/evidence/`. It is kept out of git. When QA ends, `index.html` there opens for you: every screenshot on one page, each with what to look for and numbered boxes on the parts that matter. Videos stay in the folder, which opens too.
- **Briefing**: at the end of every run, ready or not, the same `index.html` opens with a briefing on top: what changed, how it works end to end, what only you can do, the decisions made, what is verified and what isn't, follow-ups and links (PR, ticket, walkthrough videos). The evidence follows below it. When you ask for a change later, even after "ready to merge", the page is updated in the same turn: new proof, and an entry under "Changed after your feedback" at the top.
- **Run state** (step, round, findings ledger, decisions, open questions): `.git/ship/<slug>/`. If a session dies, run the same command again and it resumes from there.

### Smaller jobs

You don't need the full run:

```
/gauntlet:crossexam                           # review uncommitted changes
/gauntlet:crossexam main --shallow            # quick review of the branch vs main
/gauntlet:e2e .specs/csv-export.md            # prove an already-written branch works
/gauntlet:e2e --testers 2 .specs/csv-export.md   # same, two testers per surface
/gauntlet:review                              # take a finished branch to a reviewed PR
/gauntlet:pr-review-wait 123                  # get PR #123 through CI
/gauntlet:deliver "Saving a report with an emoji title crashes the page"   # bug fix
/gauntlet:deliver-lite "Delete failed uploads after 30 days"                # small change, one pass per stage
```

In Codex, write the same with `$` instead of `/`.

## How deliver works

Your session is the **checker**. It never writes the feature code itself. It starts subagents to do the work, checks what they report, and decides what happens next. The diagrams below show each stage. GitHub renders them; elsewhere, paste them into [mermaid.live](https://mermaid.live).

### The whole run

```mermaid
flowchart TD
  A["/gauntlet:deliver spec-or-bug-text"] --> G{"Step 0: gate"}
  G -- "text asks for a feature" --> X1["Stop: run /gauntlet:grill first"]
  G -- "spec missing a heading or surface tag" --> X2["Stop: name what is missing"]
  G -- "text describes a bug" --> B["Write a bug spec in .specs/<br/>you approve it"]
  G -- "spec OK" --> W["Branch + worktree<br/>state folder in .git/ship/"]
  B --> W
  W --> I["Step 1: Implement<br/>1–3 implementer agents, one per slice"]
  I --> C{"Checker verifies: spec, rules,<br/>build + tests, commits, mutation"}
  C -- "gaps (max 3 rounds)" --> I
  C -- "all hold" --> Q["Step 2: QA loop (gauntlet:e2e)<br/>up to 5 rounds"]
  Q --> R["Step 3: Review loop (gauntlet:review)<br/>up to 5 rounds → push → PR → CI green"]
  R --> F["Step 4: Final pass<br/>e2e --final (walkthrough videos) + deep review of the whole branch"]
  CQ["Codex skeptic"]:::codex -.-> Q
  CQ -.-> F
  CV["Codex adversary, verifier<br/>and codex review"]:::codex -.-> R
  CV -.-> F
  F -- "finds something" --> FX["Fix, push, one more CI round<br/>(a second find escalates)"]
  F -- "clean" --> D{"Step 5: ready gate"}
  FX --> D
  D -- "all hold" --> M["Report in PR body, mark ready,<br/>ping 'ready to merge'"]
  D -- "something missing" --> E["Escalate"]
  M --> BR["Briefing + evidence page opens"]
  E --> BR
  classDef codex fill:#d1fae5,stroke:#059669,color:#064e3b
```
*Ship walks one spec through five steps; the loops inside steps 1–4 are capped, so a stuck run escalates instead of spinning. Green boxes run on Codex, and only when it is installed and signed in.*

Questions the spec does not settle do not stop the run. They go to `questions.md`, the run keeps going on everything they do not block, and you get them all in one batch.

### Step 1: implementers and the checker

```mermaid
flowchart LR
  P["Plan the split<br/>(foundation first, if any)"] --> S1["Implementer A<br/>own worktree"]
  P --> S2["Implementer B<br/>own worktree"]
  S1 --> MG["Merge slices into the run branch"]
  S2 --> MG
  MG --> CK{"Checker re-runs build + tests,<br/>reads the whole diff"}
  CK -- "gap at file:line" --> S1
  CK -- "ok" --> NX["Step 2"]
```
*Slices own separate files, so implementers never edit the same thing; the checker judges their work cold, like a reviewer.*

### Step 2: one QA round

```mermaid
flowchart LR
  subgraph WF["workflows/ship-qa-round.js"]
    T1["Tester: web"] -- "each fail" --> K1["Skeptic<br/>(Claude)"]
    T1 -- "each fail" --> C1["Skeptic<br/>(Codex)"]:::codex
    T2["Tester: api"] -- "each fail" --> K2["Skeptic<br/>(Claude)"]
    T2 -- "each fail" --> C2["Skeptic<br/>(Codex)"]:::codex
    K1 & C1 & K2 & C2 --> AG{"Both skeptics<br/>agree?"}
  end
  AG -- "no" --> DQ["Disputed bug:<br/>questions.md, you decide"]
  AG -- "yes" --> PF["Checker: test -s on every proof file"]
  PF --> FX["Each confirmed bug: failing test → fix → mutation check → commit"]
  FX --> CL["Stop every app, server, simulator the round started"]
  CL --> N{"Every item passed<br/>with proof?"}
  N -- "no, under 5 rounds" --> WF
  N -- "yes" --> DN["qa.md + evidence page"]
  N -- "5 rounds" --> ES["Escalate: not converging"]
  classDef codex fill:#d1fae5,stroke:#059669,color:#064e3b
```
*One tester per surface (two with `--testers 2`); a skeptic tries to disprove each reported bug before anyone fixes it. A Codex skeptic checks each bug too, and a bug the two disagree on goes to you instead of being fixed or dropped. Green boxes run on Codex, and only when it is installed and signed in.*

### Step 3: one review round

```mermaid
flowchart LR
  subgraph WF["workflows/ship-local-review-round.js"]
    CX["crossexam<br/>deep on round 1, shallow after"] --> TR["Triage: merge + dedup"]
    PT["ponytail-review"] --> TR
    AB["audit-branch<br/>(if the repo has one)"] --> TR
    CR["codex review"]:::codex --> TR
    TR --> LG{"In ledger.md?"}
    LG -- "dismissed before" --> DR["Dropped"]
    LG -- "fixed before" --> NC["Not converging"]
    LG -- "new" --> VF["Verifier<br/>(Claude)"]
    LG -- "new" --> VC["Verifier<br/>(Codex)"]:::codex
    VF & VC --> SM{"Verdict"}
  end
  SM -- "both: fix" --> FI["Checker or implementer fixes,<br/>test + ledger line"]
  SM -- "both: dismiss" --> DI["Ledger line with reason"]
  SM -- "escalate, or they differ" --> QU["questions.md"]
  classDef codex fill:#d1fae5,stroke:#059669,color:#064e3b
```
*Every finding is checked against the code by two verifiers, one on Claude and one on Codex, before anyone acts on it; a finding they sort differently is escalated. The ledger stops the same finding coming back round after round. Green boxes run on Codex, and only when it is installed and signed in.*

### Inside crossexam (deep tier)

```mermaid
flowchart LR
  DS["Discover<br/>diff, files, rules, spec"] --> L1["correctness"]
  DS --> L2["robustness"]
  DS --> L3["adversarial"]
  DS --> L4["rules"]
  DS --> L5["compat"]
  DS --> L6["mattpocock<br/>spec + standards"]
  DS --> L7["adversarial<br/>(Codex)"]:::codex
  L1 & L2 & L3 & L4 & L5 & L6 & L7 --> MD["Merge + dedup"]
  MD --> VA{"Found by 2+ lenses?"}
  VA -- "yes" --> OK["Confirmed"]
  VA -- "no, P0/P1" --> VL["Validator<br/>must score ≥ 0.6"]
  VA -- "no, P2/P3" --> NT["Kept as noted"]
  VL --> OK
  OK --> JD["Lead judgment<br/>act on / consider / noted / dismissed"]
  classDef codex fill:#d1fae5,stroke:#059669,color:#064e3b
```
*All lenses run at once and merge waits for every one. The Codex adversary gets the same prompt as the Claude one. Green boxes run on Codex, and only when it is installed and signed in. `shallow` runs only robustness, rules and mattpocock; `max` adds security, reuse and a blast-radius proof.*

## Subagent models and effort

Each subagent is pinned to a model, and some to a reasoning effort. "Inherited" means no effort is pinned, so the agent uses the default for its model.

| Agent | Where it runs | Model | Effort | Set in |
|---|---|---|---|---|
| Checker | your session, all steps | your session's | your session's | not pinned |
| Implementer | Step 1, and any fix handed off in a QA or review round | Opus | medium | `skills/deliver/references/delivery-rules.md` (Implementer agents) |
| QA tester | Step 2 and final pass | Sonnet | inherited | `workflows/ship-qa-round.js` |
| Skeptic | Step 2 and final pass, one per reported bug | Sonnet | high | `agents/skeptic.md` |
| ponytail-review | Step 3 and final pass | Sonnet | inherited | `workflows/ship-local-review-round.js` |
| audit-branch | Step 3 and final pass, if the repo has it | Sonnet | inherited | `workflows/ship-local-review-round.js` |
| Triage (merge) | Step 3 and final pass | Sonnet | medium | `workflows/ship-local-review-round.js` |
| Verifier | Step 3 and final pass, one per new finding | Sonnet | high | `agents/verifier.md` |

Crossexam's own agents, all in `workflows/crossexam.js`, by tier:

| Agent | rules | shallow | deep | max | Model | Effort |
|---|:-:|:-:|:-:|:-:|---|---|
| discover-target | ✓ | ✓ | ✓ | ✓ | Sonnet | inherited |
| rules lens | ✓ | ✓ | ✓ | ✓ | Sonnet | inherited |
| robustness lens | | ✓ | ✓ | ✓ | Sonnet | inherited |
| mattpocock lens (spec + standards) | | ✓ | ✓ | ✓ | Sonnet | inherited |
| correctness lens | | | ✓ | ✓ | **Opus** | inherited |
| adversarial lens | | | ✓ | ✓ | **Opus** | inherited |
| compat lens | | | ✓ | ✓ | Sonnet | inherited |
| security lens | | | | ✓ | Sonnet | inherited |
| reuse lens | | | | ✓ | Sonnet | inherited |
| blast-radius proof | | | | ✓ | **Opus** | inherited |
| merge-dedup | | | ✓ | ✓ | Sonnet | inherited |
| validator (single-lens P0/P1, and spec findings in shallow) | | ✓ | ✓ | ✓ | Haiku | inherited |
| lead-judgment | | ✓ | ✓ | ✓ | **Opus** | inherited |

Ship uses `deep` for the first review round and the final pass, and `shallow` for later review rounds.

In Codex these pins do not apply: its subagents follow your Codex model settings, and **Running in Codex** in `skills/deliver/references/delivery-rules.md` tells it to ignore prompt lines that name Claude models.

## Codex as a second reviewer

Every reviewer above is a Claude model, so they share blind spots with the Claude that wrote the code. When the Codex CLI is installed and signed in, Claude Code also runs Codex in these seats, beside the Claude agent, never in place of it:

| Seat | What Codex does | When the two disagree |
|---|---|---|
| crossexam adversarial lens (`deep`, `max`) | attacks the diff with the same prompt as the Opus adversary | findings merge; one both models raise counts as two lenses and is confirmed |
| QA skeptic | tries to disprove each reported bug, from a scratch folder with network access and a read-only repo | the bug is returned in `disputed_bugs` and you are asked |
| review verifier | sorts each finding into fix, dismiss or escalate | the finding is escalated with both verdicts |
| review round | adds its own `codex review` report to triage | findings merge |
| grill cold read | reads the finished spec for gaps, contradictions and untestable Acceptance items | each gap that is yours to settle is asked in the cold read's one round |

```mermaid
flowchart LR
  S["A round starts"] --> A{"codex installed<br/>and signed in?"}
  A -- "no" --> CL["Every seat runs<br/>on Claude alone"]
  A -- "yes" --> B["Each seat runs Claude<br/>and Codex side by side"]:::codex
  B --> C{"Codex answered within<br/>10 minutes, in the right shape?"}
  C -- "no" --> FB["That seat keeps<br/>Claude's result alone"]
  C -- "yes" --> M["Results combined"]
  M -- "they disagree on a verdict" --> U["You decide"]
  classDef codex fill:#d1fae5,stroke:#059669,color:#064e3b
```
*Codex is checked once per round; a missing or failing Codex never stops a run.*

Codex missing, signed out, timing out after 10 minutes or returning a bad answer never stops a run: that seat uses Claude alone, as it did before. A Codex skeptic whose sandbox cannot run the repro (a browser or simulator) says so and Claude's verdict stands. Each round result has a `codex` field saying whether Codex ran and which seats fell back, and the final report repeats it. Codex uses the model set in your own Codex config, and each call sends the code it reads to OpenAI. Run the tests for these seats with `node --test tests/codex-seats.test.mjs`.

When gauntlet itself runs inside Codex, none of this applies: every reviewer there is already a Codex subagent.

## How it runs in each tool

The review and QA rounds are scripts in `workflows/*.js`. Claude Code runs them with its Workflow tool. Codex has no Workflow tool, so it follows a short playbook per round in `workflows/codex/` and uses its own subagents, with the prompts read from the same `.js` files. In Codex, `crossexam` does one review round and skips the blast-radius proof and the lead-reviewer sorting, which need `pstack` (a Claude Code plugin). The full mapping of Claude-only tools to Codex is under **Running in Codex** in `skills/deliver/references/delivery-rules.md`.

The skills stop every simulator, app, server and browser tab they start, and keep build output inside the worktree, because a run can last hours on a busy laptop.
