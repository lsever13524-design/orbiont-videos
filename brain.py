"""Orbiont video brain: picks tonight's formats per niche (Thompson sampling) and learns from views.

  python brain.py plan           -> tonight.json: 2 videos per niche (main, gym, winterarc)
  python brain.py due            -> posts that need stats (posted 2-14 days ago, not scored yet)
  python brain.py learn s.json   -> s.json = {"<post id>": views, ...}; updates the arms
  python brain.py record p.json  -> p.json = [{"id","niche","format","yt","ig"}, ...] newly posted
  python brain.py report         -> one line per arm
Arms = niche|format. A post "wins" if its views beat the median of scored posts in its niche
(first posts: beat 100 views). 20% of picks are random experiments.
"""
import json, random, sys, time, statistics, os
F = os.path.join(os.path.dirname(os.path.abspath(__file__)), "brain.json")
NICHES = ["main", "gym", "winterarc"]
FORMATS = ["vs_rating", "two_types", "pov_story", "expectation_reality", "rank_up"]

def load():
    if os.path.exists(F): return json.load(open(F))
    return {"arms": {f"{n}|{f}": {"a": 1, "b": 1} for n in NICHES for f in FORMATS}, "posts": []}

def save(b): json.dump(b, open(F, "w"), indent=1)

PER = {"main": 4, "gym": 4, "winterarc": 2}   # YT 4/day (main, gym), IG 2/day (all)

def plan(b, per=None):
    rng = random.Random(); out = []
    for n in NICHES:
        picked = []
        for _ in range(PER[n] if per is None else per):
            if rng.random() < 0.2: f = rng.choice(FORMATS)                       # experiment
            else: f = max(FORMATS, key=lambda f: rng.betavariate(b["arms"][f"{n}|{f}"]["a"], b["arms"][f"{n}|{f}"]["b"]))
            if f in picked: f = rng.choice([x for x in FORMATS if x not in picked])
            picked.append(f); out.append({"niche": n, "format": f, "seed": rng.randrange(10000, 99999)})
    return out

def due(b, now=None):
    now = now or time.time()
    return [p for p in b["posts"] if "views" not in p and 2 * 86400 <= now - p["t"] <= 14 * 86400]

def learn(b, stats):
    for p in b["posts"]:
        if p["id"] in stats and "views" not in p:
            p["views"] = int(stats[p["id"]])
            scored = [q["views"] for q in b["posts"] if q.get("views") is not None and q["niche"] == p["niche"] and q is not p]
            bar = statistics.median(scored) if len(scored) >= 3 else 100
            arm = b["arms"][f"{p['niche']}|{p['format']}"]
            arm["a" if p["views"] > bar else "b"] += 1

if __name__ == "__main__":
    b = load(); cmd = sys.argv[1]
    if cmd == "plan":
        t = plan(b); json.dump(t, open("tonight.json", "w"), indent=1); print(json.dumps(t))
    elif cmd == "due": print(json.dumps([{k: p[k] for k in ("id", "niche", "yt", "ig") if k in p} for p in due(b)]))
    elif cmd == "learn": learn(b, json.load(open(sys.argv[2]))); save(b); print("learned")
    elif cmd == "record":
        for p in json.load(open(sys.argv[2])): p.setdefault("t", time.time()); b["posts"].append(p)
        save(b); print("recorded", len(b["posts"]))
    elif cmd == "recent":   # posts from the last 14 days, for engage_wb.py
        now = time.time(); print(json.dumps([{k: p[k] for k in ("id", "niche", "yt", "ig") if k in p} for p in b["posts"] if now - p["t"] <= 14 * 86400]))
    elif cmd == "update":   # engage_wb output -> latest views per post -> stats.json for the Studio
        e = json.load(open(sys.argv[2])); vw = e.get("views", {})
        for p in b["posts"]:
            if p["id"] in vw: p["last"] = vw[p["id"]]
        L = lambda p, k: (p.get("last") or {}).get(k, 0)
        tot = sum(L(p, "yt") + L(p, "ig") for p in b["posts"]); hist = b.setdefault("history", [])
        d = time.strftime("%d.%m"); prev = hist[-1]["total"] if hist else 0
        hist[:] = [h for h in hist if h["d"] != d] + [{"d": d, "total": tot}]; hist[:] = hist[-30:]
        byn = {n: sum(L(p, "yt") + L(p, "ig") for p in b["posts"] if p["niche"] == n) for n in NICHES}
        top = sorted(b["posts"], key=lambda p: -(L(p, "yt") + L(p, "ig")))[:5]
        st = {"total": tot, "yt": sum(L(p, "yt") for p in b["posts"]), "ig": sum(L(p, "ig") for p in b["posts"]), "posts": len(b["posts"]),
              "today": max(0, tot - prev), "comments": b.get("comments", 0) + len(e.get("comments", [])), "byNiche": byn, "history": hist,
              "top": [{"id": p["id"], "title": p.get("title", p["format"]), "views": L(p, "yt") + L(p, "ig")} for p in top],
              "updated": time.strftime("%d.%m %H:%M UTC")}
        b["comments"] = st["comments"]; json.dump(st, open("stats.json", "w")); print(json.dumps({"total": tot, "new_comments": len(e.get("comments", []))}))
    elif cmd == "report":
        for k, v in sorted(b["arms"].items(), key=lambda kv: -kv[1]["a"] / (kv[1]["a"] + kv[1]["b"])):
            print(f"{k:32s} win {v['a'] - 1} lose {v['b'] - 1}")
    save(b)
