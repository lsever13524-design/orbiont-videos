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
FORMATS = ["vs_rating", "two_types", "pov_story", "expectation_reality", "rank_up", "when_rig", "story"]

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
    elif cmd == "ingest":   # engage_wb output -> ONE SQL statement block for execute_sql (stats + Instagram view snapshots for the ML)
        e = json.load(open(sys.argv[2])); A = b.setdefault("acc", {}); A.update(e.get("accounts", {}))
        S = lambda k, f=lambda a: True: sum(a.get(k, 0) for a in A.values() if f(a))
        tot = S("views"); hist = b.setdefault("history", []); d = time.strftime("%d.%m"); prev = ([h["total"] for h in hist if h["d"] != d] or [tot])[-1]
        hist[:] = ([h for h in hist if h["d"] != d] + [{"d": d, "total": tot}])[-30:]
        st = {"total": tot, "yt": S("views", lambda a: a["platform"] == "yt"), "ig": S("views", lambda a: a["platform"] == "ig"), "followers": S("followers"),
              "likes": S("likes"), "comments": S("comments"), "posts": S("posts"), "today": max(0, tot - prev),
              "byNiche": {n: S("views", lambda a, n=n: a["niche"] == n) for n in NICHES}, "accounts": A,
              "missing": sorted({"yt_main", "yt_gym", "ig_main", "ig_gym", "ig_winterarc"} - set(e.get("accounts", {}))), "history": hist, "updated": time.strftime("%d.%m %H:%M UTC")}
        q = lambda s: "'" + str(s).replace("'", "''") + "'"
        sql = [f"insert into studio_kv(key,value) values ('stats',{q(json.dumps(st))}::jsonb) on conflict (key) do update set value=excluded.value, updated_at=now();"]
        if e.get("igv"):
            igs = e.get("igs", {})
            vals = ",".join(f"({q(k)},{int(v)},{q(json.dumps(igs.get(k, {})))}::jsonb)" for k, v in e["igv"].items())
            sql.append("update studio_videos s set data = jsonb_set(s.data,'{vh}', coalesce(s.data->'vh','[]'::jsonb) || jsonb_build_array(jsonb_build_array("
                       "round((extract(epoch from now()-(s.data->'posted'->>'at')::timestamptz)/3600)::numeric,1),'ig',x.v))) || jsonb_build_object('ig_stats', x.s) "
                       f"from (values {vals}) as x(id,v,s) where s.data->'posted'->>'ig' = x.id and s.data->'posted' ? 'at';")
        open("ingest.sql", "w").write("\n".join(sql)); print(json.dumps({"total": tot, "missing": st["missing"], "igv": len(e.get("igv", {})), "comments": len(e.get("comments", []))}))
    elif cmd == "report":
        for k, v in sorted(b["arms"].items(), key=lambda kv: -kv[1]["a"] / (kv[1]["a"] + kv[1]["b"])):
            print(f"{k:32s} win {v['a'] - 1} lose {v['b'] - 1}")
    save(b)
