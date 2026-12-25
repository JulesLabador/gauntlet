# Stacked delivery

/deliver runs this in place of its Steps 1–4 when the spec's `## Delivery` says `Mode: stacked`. Each `### PR k` heading becomes one pull request, branched from the one before it, so every PR shows the user only its own slice. QA runs once, on the **top** of the stack (the last PR's branch, holding every PR), because that is what users finally get. The user reads one evidence page and merges each PR in order.

Steps 0 and 5 of /deliver still apply, with one state folder and one evidence folder for the whole stack. Record in `state.md`, per PR: its number, branch, base branch, PR number and step.

## Restack

To **restack** is to move every later branch onto the commits now under it. After any commit lands on PR k's branch, switch to the top branch and run `git rebase --update-refs <PR k branch>`. `--update-refs` moves every branch in between with it. Resolve a conflict per `mattpocock-skills:resolving-merge-conflicts`. Then push each branch that moved, with `git push --force-with-lease origin <branch>`. These branches belong to this run, so force-pushing them is allowed. Done when `git log --oneline <PR k branch>..<top>` shows only later PRs' commits, and every branch matches its remote.

**Fixes land where they belong.** A fix made on the top branch is committed as `git commit --fixup=<commit in the PR that owns the code>`. After the round, fold the fixes in with `GIT_SEQUENCE_EDITOR=: git rebase -i --autosquash --update-refs $(git merge-base origin/main HEAD)` from the top branch, then push as above.

## Step 1: Build, bottom up

For k = 1 to N, in order:
1. **Branch.** `<branch>-pr<k>`, made from `origin/main` for PR 1 and from PR k−1's branch otherwise.
2. **Implement** per /deliver Step 1, with one implementer whose scope is PR k's Decisions and Acceptance items. Code a later PR owns is out of its reach. Verify it per **Verify their work**, against PR k's items only.
3. **Push and open** a draft PR with `gh pr create --draft --base <PR k−1 branch, or main>`, titled `<ticket prefix> <PR name> (k/N)`. Its body: a summary in two sentences, its Acceptance items, "Part k of N. Merge after #<PR k−1>.", and "Evidence for the whole stack: `<evidence folder>/index.html` (on the author's machine)". CI starts on it now.

Done when every PR is open as a draft and each branch passed the **Local checks**.

## Step 2: Combined QA

On the top branch, run `gauntlet:e2e` with `--state <abs state folder> <spec path>`, covering every Acceptance item of the spec. Commit its fixes per **Fixes land where they belong**, and fold them in once it returns.

## Step 3: Review each PR

For k = 1 to N, in order: switch to PR k's branch and run the local review loop of `gauntlet:review` Step 1 on it, with round 1 passing `since: <sha of PR k−1's branch tip>` (none for PR 1), so the reviewers see only PR k. Commit its fixes on PR k's branch, then **restack** before moving on to PR k+1.

Then run `gauntlet:pr-review-wait` for every PR, each wait in the background at once. Fix a failure on the branch of the PR that failed, and **restack**.

## Step 4: Final pass

On the top branch: `gauntlet:e2e --final` for the whole spec, and one `ship-local-review-round` with `mode: "deep"` and no `since`, which reviews the whole stack against `origin/main`. Fixes follow **Fixes land where they belong**. If the final pass finds something a second time, escalate it as "not converging".

## Step 5: Evidence and hand-off

1. Write `briefing.json` per /deliver Step 5. Add `pull_requests`, one entry per PR in merge order: title, url, base, code lines and test lines (`git diff --numstat <base>...<branch>`, split by test files), the Acceptance items it delivers, and its CI state.
2. Mark every PR ready for review. Then put one `actions` entry per PR in the briefing: "Merge #<n>". The first one comes with "then tell me, and I restack the rest".

Done when every PR is green and ready, and the page lists them in merge order.

## After each merge

The user merges the PRs in order, usually as a squash, and then resumes the run (`/gauntlet:deliver <spec>` reads `state.md`). For the next PR still open:
1. `git fetch origin`, then from the top branch `git rebase --update-refs --onto origin/main <merged PR's branch>`, then push every moved branch per **Restack**.
2. `gh pr edit <next PR> --base main`.
3. Run `gauntlet:pr-review-wait` on it, then report "#<n> is ready to merge".

When the last PR has merged, finish **Cleanup** step 6 for every branch in the stack.
