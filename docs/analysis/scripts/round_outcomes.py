import json, glob, os, re, sys, datetime as dt
ROOT = os.path.expanduser("~/.claude/projects")
PROJECTS = os.environ.get("PROJECTS", "*")
SINCE = os.environ.get("SINCE", "2026-12-01")
UNTIL = os.environ.get("UNTIL", "2027-01-01")
ts = lambda s: dt.datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()
seen, rows = set(), []
for p in glob.glob(f"{ROOT}/*{PROJECTS}*/*.jsonl"):
    pending = {}
    for line in open(p):
        try: r = json.loads(line)
        except Exception: continue
        if r.get("type") not in ("user", "assistant") or not r.get("timestamp"): continue
        if not (SINCE <= r["timestamp"] < UNTIL): continue
        c = r["message"].get("content")
        if r["type"] == "assistant" and isinstance(c, list):
            for b in c:
                if isinstance(b, dict) and b.get("type") == "tool_use" and b.get("name") == "Workflow":
                    inp = b.get("input", {}); a = inp.get("args") if isinstance(inp.get("args"), dict) else {}
                    sp = os.path.basename(inp.get("scriptPath") or inp.get("name") or "inline")
                    spec = a.get("specPath") or a.get("spec") or ""
                    pending[b["id"]] = (ts(r["timestamp"]), sp, a, spec if isinstance(spec, str) else "")
        text = c if isinstance(c, str) else " ".join(x.get("text", "") for x in c if isinstance(x, dict)) if isinstance(c, list) else ""
        if "<task-notification>" not in text: continue
        for block in re.findall(r"<task-notification>(.*?)</task-notification>", text, re.S):
            tm = re.search(r"<tool-use-id>(\w+)</tool-use-id>", block); sm = re.search(r"<status>(\w+)</status>", block); rm = re.search(r"<result>(.*)</result>", block, re.S)
            if not tm: continue
            tid, status, res = tm.group(1), sm.group(1) if sm else "", rm.group(1) if rm else None
            if tid not in pending or tid in seen: continue
            seen.add(tid)
            start, sp, a, spec = pending.pop(tid)
            try: out = json.loads(res) if res else {}
            except Exception: out = {"_unparsed": True, "_raw": res[:9000] if res else ""}
            rows.append({"t": start, "dur": ts(r["timestamp"]) - start, "script": sp, "status": status, "round": a.get("round"), "final": bool(a.get("final")) or "final" in sp, "mode": a.get("mode"), "spec": spec, "since": bool(a.get("since")), "out": out})
json.dump(rows, open(sys.argv[1], "w"))
print(len(rows))
