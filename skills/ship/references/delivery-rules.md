# Delivery rules

Used by the `ship` and `ship-review` skills.

## Worktree tripwire

Worktree mode exists so the user can run several deliveries at once, one per window, without the windows colliding on files or branches. The risk it introduces: a change accidentally lands in the **main checkout** instead of the worktree. Three layers stop that. The first two make it unlikely; the third makes a slip impossible to miss.

1. **Record the tripwire baseline first, while still in the main checkout.** Capture the main checkout root and its exact current dirty state:
   ```bash
   MAIN_ROOT="$(git rev-parse --show-toplevel)"
   git -C "$MAIN_ROOT" status --porcelain > "$SCRATCHPAD/main_baseline.txt"
   ```
   `$SCRATCHPAD` here means your session scratchpad directory (given in your environment). Keep the baseline file there so it lives outside both checkouts. Saving the baseline (instead of demanding a clean main checkout) means any uncommitted work the user already had is tolerated; only **new** changes are caught.

2. **Enter the worktree with `EnterWorktree`, not `git worktree add`.** `EnterWorktree` switches the whole session's working directory into the worktree, so the harness itself treats the worktree as the project root. Relative paths and the default shell directory all re-point. Pass the branch name as the worktree `name` so the branch follows the repo convention.

3. **Pin the worktree root and only ever build paths from it:**
   ```bash
   WORKTREE_ROOT="$(git rev-parse --show-toplevel)"
   ```
   From here on, every file path must be relative, or built from `$WORKTREE_ROOT`. Never reuse an absolute path captured before entering the worktree, and never type a path under `$MAIN_ROOT`.

4. **The tripwire (run it before and after every commit).** Compare the main checkout's current state to the baseline:
   ```bash
   git -C "$MAIN_ROOT" status --porcelain | diff - "$SCRATCHPAD/main_baseline.txt"
   ```
   If the diff is non-empty, a change leaked into the main area. **Stop the whole run immediately.** Do not commit, do not continue. Report which files leaked and that the run was halted. Recovering silently is not allowed; the halt is the safety guarantee.

## Branch

Derive the username from GitHub so the skill works for whoever runs it (do not hardcode a name): `gh api user --jq .login`. Follow the repo's branch convention if it documents one; otherwise use `<user>/<MMM-DD>-<slug>` (lowercase month-day from `date +%b-%d`).

## Commit discipline

- **One logical unit per commit.** Never bundle ten unrelated changes into one commit. The user reads the diff commit by commit to understand the change; a giant commit defeats that.
- **Code commits come first, then test commits, then doc commits.** Group all the code commits together so the user can read the code evolution top to bottom without test or doc noise. Tests and docs are never mixed into a code commit.
- **Commit messages:** imperative subject; the body explains *why*, and any wire-contract or migration implication.
- **Stage by explicit path.** Another session may share the checkout; never `git commit -a` or `git add -A`.
- In worktree mode, run the **tripwire** before and after each commit.

While implementing, follow the repo's own `CLAUDE.md`, `AGENTS.md`, `.claude/rules/` and docs: read the relevant doc before editing that area, and update it after.

**Keep a running decisions log as you go.** Every time you make a judgement call (which approach, which name, how to read an ambiguous ticket, a trade-off with real pros and cons), append it to the skill's decisions log right then, with the four facts the report needs (see the report rules). Writing it live, not reconstructing it at the end, is the only way the report ends up complete.

## Report rules

This is the part that usually goes wrong. The reader did not see the session: they do not know the ticket, the codebase area, the alternatives that were on the table, or why one was picked. A common failure is writing the report as if they were here: bare references ("went with the earlier approach"), undefined names, no statement of what the alternatives even were.

Write for a non-native English reader who walked in cold. Plain, common words. Short sentences, one idea each. No invented terms, no chat shorthand like "for v1" or "the earlier approach". Active voice.

The report is a list of every judgement call made, from the first choice of how to approach the problem, through each decision during implementation, through each response to a review finding. For **each** call, state all four of these explicitly, because the reader knows none of them:

1. **What the decision was**: name the thing in plain words. Not "went with option B"; say what option B is.
2. **What the alternatives were**: what else was on the table, stated concretely. If the reader does not know the choices, "why this one" is meaningless.
3. **Why this one**: the actual reason, in one or two plain sentences.
4. **What it affects going forward**: if this constrains or shapes future work (a new data model, a public API, a migration, a pattern others will copy), say so. If it affects nothing later, say "no downstream impact" so the reader knows it was considered.

Group the report into: **Approach** (the top-level how), **Decisions during implementation**, **Responses to reviews**. End with a short **Open questions / follow-ups** list if any remain. If a decision had real pros and cons on both sides, name the cons you accepted, not just the upside.

## Fix or escalate

Fix without asking when the finding is a confirmed bug, or the spec (Decisions, Out of scope) or a written repo rule already decides it. Escalate everything else. These always escalate, whatever the spec says:
- a wire contract change (request or response shape, a stream event, a stored payload)
- migration shape
- a new dependency
- anything the repo's CLAUDE.md or AGENTS.md says an agent must not do on its own
- dismissing a real P0 or P1
- two reviewers disagreeing on what the code should do

## Stop rules

A loop stops after a round with no new valid findings or confirmed bugs, or after **5 rounds**. Hitting the cap escalates as "not converging" with the open items. A finding the ledger says was fixed coming back escalates at once.

## Asking the user

AskUserQuestion blocks the session, so batch. Append each escalation to `questions.md` (question, 2–4 options with the recommended one first, what it blocks). Keep working on everything it does not block. Ask only when no independent work is left:

1. If the code is pushable, push and open (or keep) the PR as a draft with the open decisions in its body, so CI and bots run while you wait.
2. Send a PushNotification: "<feature>: N decisions need you".
3. Ask all queued questions in one AskUserQuestion round (up to 4 per call, several calls in a row if needed). Write each in plain, high-level words: what goes wrong for a user, the options, the recommended one first. No file or code detail unless the user asks.
4. Log each answer in `decisions.md`, apply it, and resume from `state.md`.
