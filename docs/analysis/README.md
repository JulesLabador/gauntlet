# Delivery analysis log

One file per measurement, named by month: `2026-12-baseline.md` is the first. Add a new file for each later check and compare it against the baseline; never edit an old one.

## Rerun

The scripts read `~/.claude/projects/*<PROJECTS>*/*.jsonl` between `SINCE` and `UNTIL`.

```sh
cd docs/analysis/scripts
export PROJECTS=<part of the project folder name> SINCE=2027-01-01 UNTIL=2027-02-01
python3 deliver_timeline.py /tmp/timeline.json      # deliver runs, phases, questions
python3 concurrency.py /tmp/timeline.json /tmp/overlap.json   # runs at once, waits, piled-up questions
python3 summary.py /tmp/timeline.json /tmp/overlap.json       # the numbers in the baseline's tables
python3 round_outcomes.py /tmp/rounds.json          # every QA and review round's result
python3 recommended_rate.py /tmp/overrides.json     # how often the recommended option was picked
```

CI numbers come from `gh run list` on the author's branches for the same dates.
