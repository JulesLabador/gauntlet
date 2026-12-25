import json, glob, os, re, sys, statistics as st, datetime as dt

ROOT = os.path.expanduser("~/.claude/projects")
PROJECTS = os.environ.get("PROJECTS", "*")
SINCE = os.environ.get("SINCE", "2026-12-01")
UNTIL = os.environ.get("UNTIL", "2027-01-01")
CMD = re.compile(r"<command-name>/gauntlet:([\w-]+)</command-name>")
PHASES = ["Setup", "Implement", "QA loop", "Review loop", "PR and CI", "Final pass", "Report"]


def ts(s):
    return dt.datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()


def records(path):
    out = []
    for line in open(path):
        try:
            r = json.loads(line)
        except Exception:
            continue
        if r.get("type") in ("user", "assistant") and r.get("timestamp"):
            out.append(r)
    out.sort(key=lambda r: r["timestamp"])
    return out


def unique_runs(runs):
    groups = {}
    for r in runs:
        groups.setdefault((os.path.dirname(r["file"]), round(r["start"] / 60)), []).append(r)
    return [max(v, key=lambda r: r["dur"]) for v in groups.values()]


def main(out_path):
    seen = set()
    runs, rounds = [], []
    files = [(records(p), p) for p in glob.glob(f"{ROOT}/*{PROJECTS}*/*.jsonl")]
    files = [(recs, p) for recs, p in files if recs]
    files.sort(key=lambda x: x[0][0]["timestamp"])
    for recs, p in files:
        fresh = [r for r in recs if r.get("uuid") not in seen]
        seen.update(r.get("uuid") for r in recs)
        run = None
        pending = {}
        for r in fresh:
            if not (SINCE <= r["timestamp"] < UNTIL):
                continue
            t = ts(r["timestamp"])
            c = r["message"].get("content")
            if isinstance(c, str):
                m = CMD.search(c)
                if m:
                    if run:
                        runs.append(run)
                    run = {"start": t, "end": t, "marks": [("Setup", t)], "bars": [], "asks": [], "file": p} if m.group(1) == "deliver" else None
                for tid in re.findall(r"<tool-use-id>(\w+)</tool-use-id>", c):
                    if tid in pending:
                        kind, start, label = pending.pop(tid)
                        if run:
                            run["bars"].append((kind, start, t, label))
            if r["type"] == "assistant" and isinstance(c, list):
                for b in c:
                    if not isinstance(b, dict) or b.get("type") != "tool_use":
                        continue
                    n, inp = b["name"], b.get("input", {})
                    if n == "AskUserQuestion":
                        qs = inp.get("questions", [])
                        pending[b["id"]] = ("ask", t, {
                            "n": len(qs),
                            "chars": sum(len(q.get("question", "")) + sum(len(o.get("label", "")) + len(o.get("description", "")) for o in q.get("options", [])) for q in qs),
                            "mockup": any(re.search(r"\.html|mockup|round-\d", q.get("question", ""), re.I) for q in qs),
                            "file_refs": sum(len(re.findall(r"[\w/.-]+\.(?:ts|tsx|py|js|sql|md)\b|:\d+\b", q.get("question", "") + json.dumps(q.get("options", [])))) for q in qs),
                        })
                    if not run:
                        continue
                    if n == "Skill":
                        s, a = str(inp.get("skill", "")), str(inp.get("args", ""))
                        if s == "gauntlet:e2e":
                            run["marks"].append(("Final pass" if "--final" in a else "QA loop", t))
                        elif s == "gauntlet:review":
                            run["marks"].append(("Review loop", t))
                        elif s == "gauntlet:pr-review-wait":
                            run["marks"].append(("PR and CI", t))
                    elif n == "Agent":
                        pending[b["id"]] = ("agent", t, inp.get("description", ""))
                        if not any(m[0] == "Implement" for m in run["marks"]):
                            run["marks"].append(("Implement", t))
                    elif n == "Workflow":
                        sp = os.path.basename(inp.get("scriptPath") or "") or "inline"
                        pending[b["id"]] = ("workflow", t, sp)
                        args = inp.get("args") if isinstance(inp.get("args"), dict) else {}
                        is_final = "final" in sp or args.get("final") is True
                        if is_final:
                            run["marks"].append(("Final pass", t))
                        elif "qa" in sp:
                            run["marks"].append(("QA loop", t))
                        elif "review" in sp:
                            run["marks"].append(("Review loop", t))
                    elif n in ("Write", "Bash") and "briefing.json" in json.dumps(inp):
                        if not any(m[0] == "Report" for m in run["marks"]):
                            run["marks"].append(("Report", t))
                    elif n == "Bash" and re.search(r"gh pr create", inp.get("command", "")):
                        if not any(m[0] in ("PR and CI", "Final pass", "Report") for m in run["marks"]):
                            run["marks"].append(("PR and CI", t))
                    elif n == "Bash" and re.search(r"gh (pr checks|run watch)|wait_for_pr_ci|^sleep", inp.get("command", "")):
                        pending[b["id"]] = ("ci", t, "")
                    elif n == "PushNotification" and "ready to merge" in json.dumps(inp).lower():
                        run["ready"] = t
            if r["type"] == "user" and isinstance(c, list):
                for b in c:
                    if isinstance(b, dict) and b.get("type") == "tool_result" and b.get("tool_use_id") in pending:
                        kind, start, label = pending[b["tool_use_id"]]
                        if kind == "ask":
                            pending.pop(b["tool_use_id"])
                            label.update({"wait": t - start, "stage": "deliver" if run else "other"})
                            rounds.append(label)
                            if run:
                                run["asks"].append((start, t))
                        elif kind in ("agent", "workflow") and t - start > 20:
                            pending.pop(b["tool_use_id"])
                            if run:
                                run["bars"].append((kind, start, t, label))
                        elif kind == "ci":
                            pending.pop(b["tool_use_id"])
                            if run:
                                run["bars"].append((kind, start, t, label))
            if run:
                run["end"] = t
        if run:
            runs.append(run)

    out = []
    for r in runs:
        end = r.get("ready") or r["end"]
        if end - r["start"] < 600 or end - r["start"] > 36 * 3600:
            continue
        marks = sorted(r["marks"], key=lambda m: m[1])
        order = {p: i for i, p in enumerate(PHASES)}
        cleaned = []
        for name, t in marks:
            if cleaned and order[name] <= order[cleaned[-1][0]] and name != "QA loop":
                continue
            if cleaned and name == "QA loop" and order[cleaned[-1][0]] > order["QA loop"]:
                continue
            cleaned.append((name, t))
        phases = []
        for i, (name, t) in enumerate(cleaned):
            nxt = cleaned[i + 1][1] if i + 1 < len(cleaned) else end
            if nxt > t:
                phases.append({"phase": name, "s": t - r["start"], "e": min(nxt, end) - r["start"]})
        waits = [{"s": a - r["start"], "e": b - r["start"]} for a, b in r["asks"] if a < end]
        bars = [{"kind": k, "s": a - r["start"], "e": min(b, end) - r["start"], "label": l} for k, a, b, l in r["bars"] if a < end]
        out.append({"file": r["file"], "start": r["start"], "dur": end - r["start"], "ready": bool(r.get("ready")), "phases": phases, "waits": waits, "bars": bars})
    out = unique_runs(out)
    json.dump({"runs": out, "rounds": rounds}, open(out_path, "w"))
    print("runs", len(out), "ready", sum(r["ready"] for r in out), "rounds", len(rounds))


if __name__ == "__main__":
    main(sys.argv[1])
