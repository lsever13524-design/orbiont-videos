"""Orbiont ML: learns what makes views and plans the next videos. Pure code, no AI, no tokens. Runs in GitHub Actions.

Model  : reward = log(views at ~24h) - usual for that account. reward ~ effect[niche|format] + effect[hook pattern] + noise.
         Effects are fitted with shrinkage (few posts -> stay near 0), so one lucky video can't take over.
Choose : Thompson sampling: draw each effect from its uncertainty, pick the best combo. Uncertain = tried more,
         proven bad = dropped by itself. No fixed explore %, it explores less as it learns (self-tuning).
Speed  : scores a post at ~24h (not 48h-14d), learns from YouTube AND Instagram, and pools hook data across niches.
  python ml.py measure   -> pull YouTube views (own API key) into each posted row's history
  python ml.py plan      -> fit, write tonight.json (10 videos with format + hook), push report to Studio (studio_kv 'ml')
"""
import json, math, random, sys, time, statistics as st
sys.path.insert(0, "hooklab"); import hooklab as H
PER = {"main": 4, "gym": 4, "winterarc": 2}
FORMATS = ["vs_rating", "two_types", "pov_story", "expectation_reality", "rank_up", "when_rig", "story"]   # carousels are scored separately (no watch time)
LAM, AGE = 2.0, 24.0                     # shrinkage strength, scoring age in hours
now = time.time()
def ts(s): return H.parse_iso(s).timestamp() if s else None
def rows(): return H.sb("GET", "studio_videos?select=id,status,data&status=eq.posted") or []

def measure():
    """YouTube views for posted rows from the last 14 days via the public API (1 unit per 50 videos)."""
    R = [r for r in rows() if (r["data"].get("posted") or {}).get("yt") and not str(r["data"]["posted"]["yt"]).startswith("ERR")]
    R = [r for r in R if now - (ts(r["data"]["posted"].get("at")) or now) <= 14 * 86400]
    for i in range(0, len(R), 50):
        part = R[i:i + 50]; got = H.yt("videos", part="statistics", id=",".join(r["data"]["posted"]["yt"] for r in part)) or {}
        v = {x["id"]: int(x["statistics"].get("viewCount", 0)) for x in got.get("items", [])}
        for r in part:
            y = r["data"]["posted"]["yt"]
            if y not in v: continue
            h = round((now - ts(r["data"]["posted"]["at"])) / 3600, 1)
            vh = r["data"].get("vh") or []; vh.append([h, "yt", v[y]])
            H.sb("PATCH", "studio_videos?id=eq." + r["id"], {"data": {**r["data"], "vh": vh[-40:]}}, "return=minimal")
    print("measured", len(R))

def v_at_age(vh, plat):
    """views at ~24h for one platform; uses the snapshot nearest 24h and scales by sqrt(age) (views grow ~sqrt early on)."""
    s = [(h, v) for h, p, v in vh if p == plat and h >= 6]
    if not s: return None
    h, v = min(s, key=lambda x: abs(x[0] - AGE))
    return v * (AGE / h) ** 0.5

def quality(d, v):
    """Instagram watch behaviour -> extra signals (None when the post has no stats yet)
    watch = avg watch time / video length, skip = share of people who swiped away in the first seconds,
    eng = (likes + 2 comments + 3 shares + 3 saves) / views"""
    st_ = d.get("ig_stats") or {}
    if not st_ or not st_.get("views"): return None
    secs = float(d.get("seconds") or 25); w = (st_.get("ig_reels_avg_watch_time") or 0) / 1000.0
    eng = (st_.get("likes", 0) + 2 * st_.get("comments", 0) + 3 * st_.get("shares", 0) + 3 * st_.get("saved", 0)) / max(1, st_["views"])
    return {"watch": min(1.5, w / secs) if w else None, "skip": (st_.get("reels_skip_rate") / 100.0) if st_.get("reels_skip_rate") is not None else None, "eng": eng}

def samples():
    """one sample per post per platform. reward = views vs the account's usual (log), plus on Instagram:
    +1.5 x watch-ratio, -1.0 x skip-rate, +4 x engagement (each vs the account's median). Watch/skip show up within hours,
    so the machine learns long before view counts settle."""
    out = []
    for r in rows():
        d = r["data"]; vh = d.get("vh") or []
        for plat in ("yt", "ig"):
            v = v_at_age(vh, plat)
            if v is not None:
                out.append({"acct": plat + "_" + d.get("niche", "main"), "nf": f'{d.get("niche", "main")}|{d.get("format") if d.get("format") in FORMATS else H.fmt_key(d.get("format"))}',
                            "hook": d.get("hook_pattern") or "none", "y": math.log1p(v), "q": quality(d, v) if plat == "ig" else None})
    by = {}
    for s in out: by.setdefault(s["acct"], []).append(s)
    for acct, L in by.items():
        med = lambda k: st.median([x["q"][k] for x in L if x["q"] and x["q"].get(k) is not None] or [0])
        my, mw, mk, me = st.median([x["y"] for x in L]), med("watch"), med("skip"), med("eng")
        for s in L:
            s["r"] = s["y"] - my
            q = s["q"]
            if q:
                if q.get("watch") is not None: s["r"] += 1.5 * (q["watch"] - mw)
                if q.get("skip") is not None: s["r"] -= 1.0 * (q["skip"] - mk)
                s["r"] += 4.0 * (q["eng"] - me)
    return out

def fit(S):
    """backfitting ridge for two additive effects; returns {name: (mean, sd, n)} for each group."""
    E = {"nf": {}, "hook": {}}
    for _ in range(20):
        for g, o in (("nf", "hook"), ("hook", "nf")):
            acc = {}
            for s in S: acc.setdefault(s[g], []).append(s["r"] - E[o].get(s[o], 0))
            E[g] = {k: sum(v) / (len(v) + LAM) for k, v in acc.items()}
    res = [s["r"] - E["nf"].get(s["nf"], 0) - E["hook"].get(s["hook"], 0) for s in S]
    sig = max(0.3, (sum(x * x for x in res) / max(1, len(res) - 2)) ** 0.5) if len(res) > 4 else 0.7
    n = {"nf": {}, "hook": {}}
    for s in S:
        for g in n: n[g][s[g]] = n[g].get(s[g], 0) + 1
    return {g: {k: (E[g][k], sig / math.sqrt(n[g][k] + LAM), n[g][k]) for k in E[g]} for g in E}, sig, len(S)

def plan():
    S = samples(); M, sig, N = fit(S)
    D = H.load_data(); rng = random.Random()
    draw = lambda g, k: rng.gauss(*M[g].get(k, (0, sig / math.sqrt(LAM), 0))[:2])
    out = []
    for niche, k in PER.items():
        used = set()
        for _ in range(k):
            best = None
            for f in FORMATS:
                pats = [p["key"] for p in H.usable(D, f) if D["overrides"].get(p["key"]) != "block"] + ["none"]
                for p in pats:
                    if (f, p) in used: continue
                    sc = draw("nf", f"{niche}|{f}") + draw("hook", p) - (0.15 if any(x[0] == f for x in used) else 0)  # light variety push
                    if best is None or sc > best[0]: best = (sc, f, p)
            _, f, p = best; used.add((f, p)); hook = None
            if p != "none":
                for _ in range(20):
                    hook = H.fill(rng.choice(H.RULE_BY_KEY[p][4]), niche)
                    if len(hook.split()) <= H.cfg("max_hook_words", 8): break
            out.append({"niche": niche, "format": f, "seed": rng.randrange(10000, 99999), "hook": hook, "hook_pattern": p if hook else None})
    json.dump(out, open("tonight.json", "w"), indent=1)
    # report + feed hook results back into the Hook Lab (winner/loser) so the Hooks tab shows them
    for key, (m, sd, n) in M["hook"].items():
        if key in D["patterns"]:
            p = D["patterns"][key]; p["test"] = {"n": n, "lift": round(math.exp(m), 2)}
            if n >= 3 and p["status"] not in ("blocked",): p["status"] = "winner" if m - sd > 0 else "loser" if m + sd < 0 else "testing"
    H.save_json(H.DATA_PATH, D)
    try: H.push(D)
    except Exception as e: print("hook push failed", e)
    rep = {"updated": H.iso(H.now()), "samples": N, "noise": round(sig, 2),
           "formats": sorted([{"k": k, "lift": round(math.exp(m), 2), "sure": round(1 - min(1, sd / sig), 2), "n": n} for k, (m, sd, n) in M["nf"].items()], key=lambda x: -x["lift"]),
           "hooks": sorted([{"k": k, "lift": round(math.exp(m), 2), "n": n} for k, (m, sd, n) in M["hook"].items()], key=lambda x: -x["lift"])[:15],
           "plan": [{k: x[k] for k in ("niche", "format", "hook")} for x in out]}
    H.kv_set("ml", rep); print(json.dumps({"samples": N, "plan": len(out)}))

if __name__ == "__main__":
    {"measure": measure, "plan": plan}[sys.argv[1]]()
