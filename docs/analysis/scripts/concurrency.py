import json, os, statistics as st, sys
from deliver_timeline import records, ts, unique_runs

HUMAN_GAP = 120


def human_text(r):
    if r.get("type") != "user" or r.get("isMeta") or r.get("toolUseResult"):
        return False
    c = r.get("message", {}).get("content")
    text = c if isinstance(c, str) else " ".join(b.get("text", "") for b in c or [] if isinstance(b, dict) and b.get("type") == "text")
    if not text.strip() or any(m in text for m in ("<task-notification>", "<system-reminder>", "<command-name>", "Continue from where you left off", "This session is being continued")):
        return False
    return not any(isinstance(b, dict) and b.get("type") == "tool_result" for b in (c if isinstance(c, list) else []))


def idle_gaps(run):
    end = run["start"] + run["dur"]
    recs = [r for r in records(run["file"]) if run["start"] <= ts(r["timestamp"]) <= end]
    gaps = []
    for prev, cur in zip(recs, recs[1:]):
        a, b = ts(prev["timestamp"]), ts(cur["timestamp"])
        if b - a >= HUMAN_GAP and human_text(cur):
            gaps.append((a, b))
    return gaps


def overlap_count(intervals, t, skip):
    return sum(1 for i, (a, b) in enumerate(intervals) if i != skip and a <= t < b)


def pct(xs, p):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(p * len(xs)))] if xs else 0


def main():
    runs = json.load(open(sys.argv[1]))["runs"]
    spans = [(r["start"], r["start"] + r["dur"]) for r in runs]
    edges = sorted({t for s in spans for t in s})
    weighted = {}
    for a, b in zip(edges, edges[1:]):
        n = sum(1 for s, e in spans if s <= a < e)
        weighted[n] = weighted.get(n, 0) + (b - a)
    busy = sum(v for k, v in weighted.items() if k > 0)
    mean_running = sum(k * v for k, v in weighted.items()) / busy

    waits = []
    for i, r in enumerate(runs):
        for w in r["waits"]:
            waits.append(("ask", i, r["start"] + w["s"], r["start"] + w["e"]))
        for a, b in idle_gaps(r):
            if not any(r["start"] + w["s"] <= a <= r["start"] + w["e"] for w in r["waits"]):
                waits.append(("idle", i, a, b))
    intervals = [(a, b) for _, _, a, b in waits]
    rows = []
    for k, (kind, i, a, b) in enumerate(waits):
        running = sum(1 for j, (s, e) in enumerate(spans) if j != i and s <= a < e)
        waiting = overlap_count(intervals, a, k)
        rows.append({"kind": kind, "run": i, "s": a, "dur": b - a, "running": running, "waiting": waiting})

    def bucket(n):
        return "0-1" if n <= 1 else "2-4" if n <= 4 else "5-8" if n <= 8 else "9+"

    by = {}
    for r in rows:
        by.setdefault(bucket(r["waiting"]), []).append(r["dur"] / 60)
    total_wait = sum(r["dur"] for r in rows)
    shared = sum(r["dur"] for r in rows if r["waiting"] >= 1)
    out = {
        "runs": len(runs),
        "peak_running": max(weighted),
        "mean_running_while_any": round(mean_running, 1),
        "hours_by_running": {k: round(v / 3600, 1) for k, v in sorted(weighted.items())},
        "waits": {"ask": sum(r["kind"] == "ask" for r in rows), "idle": sum(r["kind"] == "idle" for r in rows)},
        "wait_hours": {"ask": round(sum(r["dur"] for r in rows if r["kind"] == "ask") / 3600), "idle": round(sum(r["dur"] for r in rows if r["kind"] == "idle") / 3600)},
        "share_of_wait_with_another_waiting": round(shared / total_wait, 2),
        "minutes_by_others_waiting": {k: {"n": len(v), "median": round(st.median(v), 1), "p75": round(pct(v, .75), 1), "mean": round(st.mean(v), 1)} for k, v in sorted(by.items())},
    }
    json.dump({"summary": out, "rows": rows}, open(sys.argv[2], "w"))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    sys.exit(main())
