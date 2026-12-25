import json, statistics as st, sys

PHASES = ["Setup", "Implement", "QA loop", "Review loop", "PR and CI", "Final pass", "Report"]


def main(timeline_path, concurrency_path):
    runs = json.load(open(timeline_path))["runs"]
    waits = json.load(open(concurrency_path))
    asks = [r for r in waits["rows"] if r["kind"] == "ask"]
    per_phase = {p: [] for p in PHASES}
    for r in runs:
        totals = {}
        for ph in r["phases"]:
            totals[ph["phase"]] = totals.get(ph["phase"], 0) + ph["e"] - ph["s"]
        for p, v in totals.items():
            per_phase[p].append(v / 60)
    out = {
        "runs": len(runs),
        "reached_ready": sum(r["ready"] for r in runs),
        "run_hours_median": round(st.median(r["dur"] for r in runs) / 3600, 1),
        "run_hours_total": round(sum(r["dur"] for r in runs) / 3600),
        "phase_minutes_median": {p: round(st.median(v)) for p, v in per_phase.items() if v},
        "phase_hours_total": {p: round(sum(v) / 60) for p, v in per_phase.items() if v},
        "questions": len(asks),
        "question_answer_minutes_median": round(st.median(r["dur"] for r in asks) / 60, 1),
        "question_hours_total": round(sum(r["dur"] for r in asks) / 3600),
        "question_hours_from_waits_under_4h": round(sum(r["dur"] for r in asks if r["dur"] < 4 * 3600) / 3600),
        "minutes_from_long_answer_to_run_end_median": round(st.median(
            (runs[r["run"]]["start"] + runs[r["run"]]["dur"] - r["s"] - r["dur"]) / 60 for r in asks if r["dur"] >= 4 * 3600)),
        "overlap": {k: waits["summary"][k] for k in ("peak_running", "mean_running_while_any", "wait_hours")},
    }
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:3]))
