# gauntlet

Takes a feature from an agreed spec to a merge-ready pull request, with as little of your time as possible. It writes the code, proves it works live with screenshots and videos, runs several independent code reviewers, opens the PR, and gets CI green. It stops only for decisions the spec does not settle. Merging stays with you.

Works in **Claude Code** and **Codex**.

## Install

### Requirements

- `git`, `jq`, and the GitHub CLI `gh`, signed in (`gh auth login`).
- A GitHub repo with an `origin` remote and a `main` branch.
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

In Claude Code, type the slash command. In Codex, mention the skill with `$` (for example `$gauntlet:ship`) or ask for it by name ("run gauntlet ship on .specs/csv-export.md").

| Skill | What it does | Arguments |
|---|---|---|
| `grill` | Questions you about a plan until every decision is settled, then writes the spec and an HTML explainer of its decisions. | your idea, in words |
| `grill-lite` | Up to three rounds of questions on a small change, then a tight spec and its HTML explainer. | your idea, in words |
| `ship` | The whole run: spec → code → live QA → review → PR → CI → ready to merge. | `<spec path \| bug description> [--testers 2]` |
| `ship-lite` | The same stages, each run once: code → one live check per Acceptance item → one shallow review → PR → CI. For small changes. | a spec path, or a description of the change |
| `e2e` | Proves each Acceptance item live on its real surface, with screenshots or video, and fixes what fails. | `[spec path] [--testers 2]` |
| `review` | Commits the branch, runs a review loop that fixes real bugs, opens the PR, and gets CI green. | `[spec path or what the branch should do]` |
| `crossexam` | One review of a diff by several independent reviewers — including a spec check, and with `--max` in Claude Code a proof of the change's safety by running real code — deduplicated, checked and sorted by a lead reviewer. Changes nothing. | `[branch, SHA, "last N commits", or empty for uncommitted] [--rules \| --shallow \| --max] [--spec <path>]` |
| `pr-review-wait` | Waits for CI, fixes what fails, and answers any review comment a person left. | `<PR number or URL>` |
| `write-tests` | Picks the cheapest test that proves a behaviour (unit first, UI tests only for what a running UI alone shows) and writes it on fakes: no real accounts, backend or live data. The other skills follow it whenever they write a test. | what you're testing, or a slow suite |

In Claude Code, `ship` and `ship-lite` run only when you call them. The other skills, and in Codex all nine, can also start on their own when your request matches them.

## The spec

`ship` and `e2e` work from a spec file in `.specs/`. `grill` writes it for you, but you can write it by hand. It needs these exact headings:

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
```

Every Acceptance item starts with the surface where it is tested: `[api]`, `[web]`, `[desktop]`, `[ios]` or `[cli]`. QA tests each item there and saves proof. For a bug fix, add a `## Bug` section with repro steps and expected vs actual results; `ship` can write that spec for you from a plain bug description.

## Example: a feature from idea to merge-ready PR

**1. Settle the design.** In your repo, on `main`:

```
/gauntlet:grill Let users export the reports table as CSV
```

(In Codex: `$gauntlet:grill Let users export the reports table as CSV`.) Answer the questions it asks. When you agree, it writes `.specs/csv-export.md`. Read it; this is the contract for everything that follows.

**2. Ship it.**

```
/gauntlet:ship .specs/csv-export.md
```

(In Codex: `$gauntlet:ship .specs/csv-export.md`.) You can walk away now. `ship`:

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
- **Briefing**: at the end of every run, ready or not, the same `index.html` opens with a briefing on top: what changed, how it works end to end, what only you can do, the decisions made, what is verified and what isn't, follow-ups and links (PR, ticket, walkthrough videos). The evidence follows below it.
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
/gauntlet:ship "Saving a report with an emoji title crashes the page"   # bug fix
/gauntlet:ship-lite "Delete failed uploads after 30 days"                # small change, one pass per stage
```

In Codex, write the same with `$` instead of `/`.

## How it runs in each tool

The review and QA rounds are scripts in `workflows/*.js`. Claude Code runs them with its Workflow tool. Codex has no Workflow tool, so it follows a short playbook per round in `workflows/codex/` and uses its own subagents, with the prompts read from the same `.js` files. In Codex, `crossexam` does one review round and skips the blast-radius proof and the lead-reviewer sorting, which need `pstack` (a Claude Code plugin). The full mapping of Claude-only tools to Codex is under **Running in Codex** in `skills/ship/references/delivery-rules.md`.

The skills stop every simulator, app, server and browser tab they start, and keep build output inside the worktree, because a run can last hours on a busy laptop.
