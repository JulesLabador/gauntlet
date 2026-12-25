# Delivery baseline: December 2026

Measured on 2026-12-24 from one product repo's Claude Code session logs (December 1-24), before gauntlet 0.13.0. Compare a later month against these numbers to see whether 0.13.0-0.18.0 worked. How to rerun: [README.md](README.md).

## Throughput

- 352 PRs opened in the month (311 merged).
- 167 `/gauntlet:deliver` runs, 141 reached "ready to merge". Median run 2.5 hours; 817 run-hours in all.
- At most 9 deliver runs at once; 2.5 on average while any ran. (Runs of `deliver-lite`, `review`, `fix` and other projects are not counted, so the real number of sessions at once was higher.)

## Where a run's time goes

Median minutes per run, and total hours across all runs:

| Phase | Median min | Total h |
|---|---|---|
| Setup | 4 | 36 |
| Implement | 23 | 94 |
| QA loop | 14 | 62 |
| Review loop | 11 | 75 |
| PR and CI | 17 | 208 |
| Final pass | 26 | 148 |
| Report | 9 | 194 |

## Questions to the user

- 486 questions; median answer 1.7 minutes.
- 302 hours of runs waiting on a question, but 247 of those come from 20 questions left open overnight or over a weekend (8-20 hours each). Questions answered within 4 hours total 51 hours.
- Running more deliveries at once did not slow answers (median 1.5-2.5 minutes at every level). Questions that piled up did: with no or one other question open, median 1.6 minutes; two others open, 4.5 minutes; three or more, 29 minutes. Only 44 questions hit that, but they hold 83 of the 302 hours.
- After a question open 4 hours or more was answered, the run needed a median of 58 more minutes to finish (up to 5.5 hours).
- 102 more hours the run stopped and waited for a typed message instead of a question; 54 of those in Report.
- 585 of 619 question rounds came after the review loop began.
- The recommended option was picked 57% of the time in deliver, 64% overall. A round of four questions cost 0.5 minutes a question; a round of one cost 1.1 minutes.

## QA

- 525 QA rounds. 27% of non-final rounds found a real bug (132 bugs); final rounds 9% (18 bugs).
- 65 rounds were blocked by their environment (stack down, sign-in, missing tool).
- 81 rounds re-ran only because proof (screenshot, video, evidence file) was missing.

## Review

- 615 review rounds.
- A deep whole-branch review led to about 2.2-2.4 fixes each time it ran, however many deep reviews came before. A shallow review of the latest fixes led to about 0.9.
- 45 P1 findings appeared in round 4 or later; 63% of round 4+ fixes were in files not fixed earlier (new issues, not churn). The Codex reviewers found most of the late ones.

## CI

Sampled from the latest 1,000 runs in December; 637 were on the author's branches.

- 132 failed and 120 were canceled.
- Failures by job: database tests 45, unit tests 41, frontend tests 37, lint 27, typecheck 26. None passed on a rerun.
- The default branch failed 20 of its 127 finished runs.

## What changed, and the number each change should move

| Version | Change | Should move |
|---|---|---|
| 0.13.0 | One grill picks quick, full or stacked; stacked PRs with one evidence page; CI runs the full suites; lighter models for mechanical agents | Run-hours for small changes; PRs per month |
| 0.14.0 | Question rounds: four at a time, asked while work runs, a round page with mockups | Minutes a question; share of question rounds after the review loop began (585 of 619) |
| 0.15.0 | QA preflight | Rounds blocked by environment (65) |
| 0.15.0 | Missing proof retaken in the same round | Rounds re-run only for proof (81) |
| 0.15.0 | Touched test suites run before each push; one push per stage | CI failed runs (132) and canceled runs (120) |
| 0.17.0 | Review round 1 asks every reviewer again until two passes find nothing new | P1s found in round 4+ (45); deep review fixes in the final pass; review loop hours (75) |
| 0.18.0 | A run asks only when nothing independent is left, so work not tied to the answer is done before it waits | Minutes from a long-open answer to run end (58) |

## Known limits

- Phases come from markers in the logs, so a run that skipped or repeated a step can blur phase boundaries.
- A session that forks or resumes copies its history into a new log file. Runs are counted once per worktree and start minute; an earlier count of 250 runs and 961 hours double-counted these.
- QA, review and CI counts were classified by hand from workflow results and CI logs; rerun them with the same definitions above.
