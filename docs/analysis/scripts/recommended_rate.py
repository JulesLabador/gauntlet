import json, glob, os, re, collections, sys
ROOT = os.path.expanduser("~/.claude/projects")
PROJECTS = os.environ.get("PROJECTS", "*")
SINCE = os.environ.get("SINCE", "2026-12-01")
UNTIL = os.environ.get("UNTIL", "2027-01-01")
CMD = re.compile(r"<command-name>/gauntlet:([\w-]+)</command-name>")
seen = set()
stats = collections.defaultdict(collections.Counter)
overrides = collections.defaultdict(list)
files = []
for p in glob.glob(f"{ROOT}/*{PROJECTS}*/*.jsonl"):
    first = None
    with open(p) as fh:
        for line in fh:
            if '"timestamp"' in line:
                try: first = json.loads(line).get("timestamp"); break
                except Exception: pass
    files.append((first or "", p))
for _, p in sorted(files):
    stage = "outside gauntlet"
    for line in open(p):
        try: r = json.loads(line)
        except Exception: continue
        ts = r.get("timestamp", "")
        c = r.get("message", {}).get("content") if isinstance(r.get("message"), dict) else None
        if isinstance(c, str):
            m = CMD.search(c)
            if m: stage = m.group(1)
        if r.get("type") == "assistant" and isinstance(c, list):
            for b in c:
                if isinstance(b, dict) and b.get("type") == "tool_use" and b.get("name") == "Skill":
                    s = str(b.get("input", {}).get("skill", ""))
                    if s.startswith("gauntlet:") and s.split(":")[1] in ("grill", "grill-lite", "deliver", "deliver-lite", "fix") :
                        stage = s.split(":")[1]
        t = r.get("toolUseResult")
        if not (isinstance(t, dict) and "answers" in t and "questions" in t): continue
        if r.get("uuid") in seen or not (SINCE <= ts < UNTIL): continue
        seen.add(r.get("uuid"))
        answers = t.get("answers") or {}
        for q in t["questions"]:
            opts = [o.get("label", "") for o in q.get("options", [])]
            if not opts: continue
            rec = next((o for o in opts if "recommended" in o.lower()), None)
            if rec is None: continue
            a = answers.get(q.get("question"))
            if a is None: kind = "no answer"
            elif q.get("multiSelect"):
                kind = "multi-select"
            elif a.strip() == rec.strip(): kind = "recommended"
            elif a.strip() in [o.strip() for o in opts]: kind = "other option"
            else: kind = "own answer"
            stats[stage][kind] += 1
            if kind in ("other option", "own answer"):
                overrides[stage].append((q.get("header", ""), q.get("question", "")[:140], a[:140]))
order = ["recommended", "other option", "own answer", "multi-select", "no answer"]
print(f"{'stage':18}" + "".join(f"{k:>14}" for k in order) + f"{'rec rate':>10}")
tot = collections.Counter()
for s, c in sorted(stats.items(), key=lambda x: -sum(x[1].values())):
    tot.update(c)
    single = c["recommended"] + c["other option"] + c["own answer"]
    print(f"{s:18}" + "".join(f"{c[k]:>14}" for k in order) + f"{(c['recommended']/single*100 if single else 0):>9.0f}%")
single = tot["recommended"] + tot["other option"] + tot["own answer"]
print(f"{'ALL':18}" + "".join(f"{tot[k]:>14}" for k in order) + f"{tot['recommended']/single*100:>9.0f}%")
json.dump(overrides, open(sys.argv[1], "w"), indent=1)
