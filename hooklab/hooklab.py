"""
Hook Lab for Orbiont: finds hooks that went viral, proves them, tests them on your videos.
No AI. Everything is rules, regex and counting.

  python hooklab.py hunt     find viral Shorts on YouTube, turn titles into hook patterns, prove patterns
  python hooklab.py assign   give each pending Studio video a hook (80% best proven, 20% new test)
  python hooklab.py check    48 h after posting, read views (and watch % if set up), score each pattern
  python hooklab.py daily    check + hunt + assign (what the scheduled task runs)
  python hooklab.py status   print the current patterns, no network

From gen.py (works offline, reads hooklab_data.json):
  from hooklab import pick_hook
  h = pick_hook("two_types", "gym")   # -> {"hook": "2 types of people at 6am", "pattern": "two_types_people"} or None

Needs: Python 3.9+. Optional for watch %: pip install google-auth (see README).
Secrets come from environment variables, never from this file:
  YOUTUBE_API_KEY        Google Cloud key with "YouTube Data API v3" enabled
  SUPABASE_SERVICE_KEY   Supabase service_role key (Project settings > API). Keep it on this PC only.
"""
import json, os, re, sys, math, random, statistics, time, urllib.parse, urllib.request, urllib.error
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
CFG_PATH = os.path.join(HERE, "config.json")
DATA_PATH = os.path.join(HERE, "hooklab_data.json")
LOG_PATH = os.path.join(HERE, "hooklab.log")

def now(): return datetime.now(timezone.utc)
def iso(d): return d.strftime("%Y-%m-%dT%H:%M:%SZ")
def parse_iso(s):
    try: return datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    except Exception: return None

def log(*a):
    line = f"[{datetime.now():%Y-%m-%d %H:%M}] " + " ".join(str(x) for x in a)
    print(line)
    try:
        with open(LOG_PATH, "a", encoding="utf-8") as f: f.write(line + "\n")
    except Exception: pass

def load_json(path, default):
    try:
        with open(path, encoding="utf-8") as f: return json.load(f)
    except FileNotFoundError: return default

def save_json(path, obj):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f: json.dump(obj, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)

CFG = load_json(CFG_PATH, {})
def cfg(key, default=None): return CFG.get(key, default)

# ---------------------------------------------------------------- hook rules
# Each rule: key, regex on the cleaned title, how it shows in Studio, our format, and fill templates
# used to write OUR version of the hook from the topic word lists in config.json.
RULES = [
 ("two_types_people", r"^(2|two) types of (people|guys|girls|gym ?goers|students|friends)\b", "2 types of people [X]", "two_types",
  ["2 types of people at {clock}", "2 types of people when {trig}", "2 types of people: {x} edition", "2 types of people on day {n}"]),
 ("which_type", r"^(which|what) (type|one) are you\b", "Which type are you?", "two_types",
  ["Which type are you?", "{a} or {b}: which are you?"]),
 ("expectation_reality", r"expectation\s*(vs\.?|v|versus|/)\s*reality", "[X]: expectation vs reality", "expectation_reality",
  ["{x}: expectation vs reality", "Expectation vs reality: {g}"]),
 ("day_n_of", r"^day \d+ (of|vs)\b", "Day [N] of [X]", "expectation_reality",
  ["Day {n} of {x}", "Day 1 vs day {n} of {x}"]),
 ("i_tried_for", r"^i tried .{2,40} for \d+ (days|weeks|months)", "I tried [X] for [time]", "expectation_reality",
  ["I tried {x} for {t}"]),
 ("pov_finally", r"^pov:? (you|when you) finally\b", "POV: you finally [X]", "pov_story",
  ["POV: you finally {fin}"]),
 ("pov_stopped", r"^pov:? you (stopped|quit|stop)\b", "POV: you stopped [X]", "pov_story",
  ["POV: you stopped {a}", "POV: you quit {a}"]),
 ("pov_you", r"^pov:? (you|your)\b", "POV: you [X]", "pov_story",
  ["POV: you chose {b}", "POV: people notice your {g}", "POV: {t} ago you started {x}", "POV: it is {clock} and you chose {b}"]),
 ("pov_other", r"^pov\b", "POV: [X]", "pov_story",
  ["POV: day {n} of {x}", "POV: your friends notice"]),
 ("rating_10", r"^rating\b.{0,40}(out of 10|/10|1 ?(to|-) ?10)|^rating every\b", "Rating [X] out of 10", "vs_rating",
  ["Rating {x} out of 10", "Rating every {cat}, 1 to 10"]),
 ("a_vs_b", r"^\w[\w' ]{1,30}\b(vs\.?|versus)\b [\w' ]{2,30}$", "[A] vs [B]", "vs_rating",
  ["{a} vs {b}", "{x} vs {y}"]),
 ("x_vs_hype", r"\bvs\.? (the )?hype\b", "[X] vs hype", "vs_rating",
  ["{x} vs hype"]),
 ("ranking_every", r"^ranking (every|all|the|my)\b", "Ranking every [X]", "rank_up",
  ["Ranking every {cat}, worst to best"]),
 ("level_1_to_10", r"^(level|lvl) ?\d+ ?(to|vs|-) ?(level|lvl)? ?\d+", "Level 1 to level 10 [X]", "rank_up",
  ["Level 1 to level 10: {x}", "{lvl} to {lvl2}: {x}"]),
 ("rank_up", r"\brank(ing)? up\b", "Ranking up [X]", "rank_up",
  ["Ranking up in real life", "From {lvl} to {lvl2} in {t}"]),
 ("what_rank", r"^what rank\b", "What rank is your [X]?", "rank_up",
  ["What rank is your {g}?"]),
 ("your_sign", r"^this is your sign\b", "This is your sign to [X]", "motivation",
  ["This is your sign to start {x}"]),
 ("nobody_tells", r"^nobody (tells|told|talks about)\b", "Nobody tells you [X]", "motivation",
  ["Nobody tells you this about {x}"]),
 ("stop_doing", r"^stop (doing|waiting|skipping|scrolling)\b", "Stop [X]", "motivation",
  ["Stop {a}", "Stop waiting for Monday"]),
 ("n_list", r"^\d+ (habits|signs|things|rules|mistakes|tips|ways)\b", "[N] habits / signs / mistakes", "motivation",
  ["{n} {cat}s that changed everything", "3 {cat}s nobody talks about"]),
 ("how_to_in", r"^how (to|i) .{2,40} in \d+ (days|weeks|months)", "How I [X] in [time]", "motivation",
  ["How I fixed {x} in {t}"]),
 ("wish_knew", r"^(things )?i wish i knew\b", "Things I wish I knew [X]", "motivation",
  ["What I wish I knew before {x}"]),
 ("talent_discipline", r"\b(discipline|consistency)\b.{0,20}\b(beats|over|>)\b", "Discipline beats [X]", "motivation",
  ["Discipline beats motivation", "Consistency beats talent"]),
]
COMPILED = [(k, re.compile(rx), label, fmt, fills) for k, rx, label, fmt, fills in RULES]
RULE_BY_KEY = {r[0]: r for r in COMPILED}
STOP = set("a an the my your our this that of to in on for and or with is are i you me".split())

def clean_title(t):
    t = re.sub(r"#\w+", " ", t or "")
    t = re.sub(r"@\w+", " ", t)
    t = re.sub(r"[^\x00-\x7F]+", " ", t)           # emojis, non-latin
    t = t.lower().replace("&amp;", "and").replace("&#39;", "'").replace("&quot;", '"')
    t = re.sub(r"[|\[\](){}\"!?.,;~*_]+", " ", t)
    return re.sub(r"\s+", " ", t).strip()

def is_english(t):
    letters = [c for c in (t or "") if c.isalpha()]
    return bool(letters) and sum(c.isascii() for c in letters) / len(letters) >= 0.85

def patterns_for(title):
    """Return [(pattern_key, label, format)] a title matches: known rules first, else an 'auto' opener."""
    c = clean_title(title)
    if len(c) < 4: return []
    hits = [(k, label, fmt) for k, rx, label, fmt, _ in COMPILED if rx.search(c)]
    if hits: return hits[:1]                       # most specific rule only, so one title = one vote
    words = c.split()
    if len(words) < 3: return []
    lead = [("[N]" if w.isdigit() else w) for w in words[:3]]
    if all(w in STOP or w == "[N]" for w in lead): return []
    return [("auto:" + " ".join(lead), " ".join(lead).capitalize() + " …", "any")]

# ---------------------------------------------------------------- HTTP helpers
def http(method, url, body=None, headers=None, timeout=30):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers=headers or {})
    if data is not None: req.add_header("Content-Type", "application/json")
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                raw = r.read()
                return json.loads(raw) if raw else None
        except urllib.error.HTTPError as e:
            msg = e.read().decode(errors="replace")[:300]
            if e.code in (429, 500, 502, 503) and attempt < 2: time.sleep(3 * (attempt + 1)); continue
            raise RuntimeError(f"{method} {url.split('?')[0]} -> {e.code}: {msg}")
        except urllib.error.URLError as e:
            if attempt < 2: time.sleep(3); continue
            raise RuntimeError(f"{method} {url.split('?')[0]} -> {e.reason}")

def yt(endpoint, **params):
    key = os.environ.get("YOUTUBE_API_KEY")
    if not key: raise SystemExit("Set YOUTUBE_API_KEY first (see README).")
    params["key"] = key
    return http("GET", "https://www.googleapis.com/youtube/v3/" + endpoint + "?" + urllib.parse.urlencode(params))

def sb(method, path, body=None, prefer=None):
    url = cfg("supabase_url", "").rstrip("/")
    key = os.environ.get("SUPABASE_SERVICE_KEY")
    if not url or not key: raise SystemExit("Set supabase_url in config.json and SUPABASE_SERVICE_KEY (see README).")
    h = {"apikey": key, "Authorization": "Bearer " + key}
    if prefer: h["Prefer"] = prefer
    return http(method, url + "/rest/v1/" + path, body, h)

def kv_get(key, default=None):
    rows = sb("GET", "studio_kv?select=value&key=eq." + urllib.parse.quote(key)) or []
    return rows[0]["value"] if rows else default

def kv_set(key, value):
    sb("POST", "studio_kv?on_conflict=key", {"key": key, "value": value}, "resolution=merge-duplicates,return=minimal")

def iso_dur(s):
    m = re.match(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", s or "")
    if not m: return 0
    d, h, mi, se = (int(x or 0) for x in m.groups())
    return d * 86400 + h * 3600 + mi * 60 + se

# ---------------------------------------------------------------- data file
def load_data():
    d = load_json(DATA_PATH, {})
    d.setdefault("videos", {}); d.setdefault("patterns", {}); d.setdefault("tests", []); d.setdefault("overrides", {})
    d.setdefault("seen", {})
    return d

# ---------------------------------------------------------------- 1+2+3: hunt and prove
def hunt(D):
    days = cfg("search_days", 30)
    after = iso(now() - timedelta(days=days))
    min_views = cfg("viral_min_views", 100000)
    ratio = cfg("viral_views_per_sub", 5)
    max_sec = cfg("short_max_seconds", 180)
    queries = cfg("queries", {})
    found = 0
    for topic, qs in queries.items():
        for q in qs:
            try:
                res = yt("search", part="snippet", type="video", q=q, videoDuration="short", order="viewCount",
                         publishedAfter=after, maxResults=50, relevanceLanguage=cfg("language", "en"),
                         regionCode=cfg("region", "US"), safeSearch="moderate")
            except RuntimeError as e:
                log("search failed:", q, e)
                if "quota" in str(e).lower(): log("YouTube quota used up for today, stopping hunt."); return found
                continue
            ids = [it["id"]["videoId"] for it in res.get("items", []) if it.get("id", {}).get("videoId")]
            ids = [i for i in ids if i not in D["seen"]]
            if not ids: continue
            vids = yt("videos", part="snippet,statistics,contentDetails", id=",".join(ids[:50])).get("items", [])
            chans = list({v["snippet"]["channelId"] for v in vids})
            subs = {}
            for i in range(0, len(chans), 50):
                for c in yt("channels", part="statistics", id=",".join(chans[i:i + 50])).get("items", []):
                    st = c.get("statistics", {})
                    subs[c["id"]] = None if st.get("hiddenSubscriberCount") else int(st.get("subscriberCount", 0))
            for v in vids:
                D["seen"][v["id"]] = iso(now())
                sn, st = v["snippet"], v.get("statistics", {})
                views = int(st.get("viewCount", 0))
                if iso_dur(v.get("contentDetails", {}).get("duration")) > max_sec: continue
                if not is_english(sn.get("title")): continue
                s = subs.get(sn["channelId"])
                if views < min_views: continue
                if s is not None and s > 0 and views < ratio * s: continue
                pats = patterns_for(sn["title"])
                if not pats: continue
                D["videos"][v["id"]] = {"title": sn["title"][:140], "channel": sn["channelId"],
                    "channel_name": sn.get("channelTitle", "")[:60], "views": views, "subs": s,
                    "likes": int(st.get("likeCount", 0) or 0), "published": sn.get("publishedAt"),
                    "topic": topic, "patterns": [p[0] for p in pats], "found": iso(now())}
                found += 1
    # forget old stuff so the proof stays fresh
    keep_after = now() - timedelta(days=cfg("keep_days", 120))
    D["videos"] = {k: v for k, v in D["videos"].items() if (parse_iso(v.get("published")) or now()) > keep_after}
    D["seen"] = {k: t for k, t in D["seen"].items() if (parse_iso(t) or now()) > now() - timedelta(days=days + 5)}
    log(f"hunt: {found} new viral videos, {len(D['videos'])} kept")
    return found

def prove(D):
    min_ch = cfg("proof_min_channels", 3)
    by = {}
    for vid, v in D["videos"].items():
        for p in v["patterns"]:
            by.setdefault(p, []).append((vid, v))
    old = D["patterns"]
    pats = {}
    for key, items in by.items():
        chans = {v["channel"] for _, v in items}
        views = [v["views"] for _, v in items]
        rule = RULE_BY_KEY.get(key)
        label, fmt = (rule[2], rule[3]) if rule else (key[5:].capitalize() + " …", "any")
        med = int(statistics.median(views))
        score = round(len(chans) * math.log10(max(med, 10)), 2)
        ex = sorted(items, key=lambda x: -x[1]["views"])
        seen_ch, examples = set(), []
        for vid, v in ex:                               # one example per channel = real proof
            if v["channel"] in seen_ch: continue
            seen_ch.add(v["channel"])
            examples.append({"id": vid, "title": v["title"], "views": v["views"], "channel": v["channel_name"]})
            if len(examples) >= 5: break
        proven = len(chans) >= min_ch
        status = "proven" if proven else "candidate"
        prev = old.get(key, {})
        if prev.get("status") in ("winner", "loser", "testing") and proven: status = prev["status"]
        ov = D["overrides"].get(key)
        if ov == "block": status = "blocked"
        elif ov == "allow" and status == "candidate": status = "proven"
        pats[key] = {"key": key, "label": label, "format": fmt, "auto": rule is None, "channels": len(chans),
                     "videos": len(items), "median_views": med, "score": score, "status": status,
                     "examples": examples, "topics": sorted({v["topic"] for _, v in items}),
                     "test": prev.get("test")}
    # keep patterns that were tested even if their proof videos aged out
    for key, p in old.items():
        if key not in pats and p.get("test"): pats[key] = {**p, "examples": p.get("examples", [])[:3]}
    D["patterns"] = pats
    n = sum(1 for p in pats.values() if p["status"] in ("proven", "testing", "winner"))
    log(f"prove: {len(pats)} patterns, {n} usable")

# ---------------------------------------------------------------- the brain: pick a hook
def fmt_key(s):
    s = str(s or "").lower()
    if re.search(r"two|2 ?type", s): return "two_types"
    if re.search(r"expect|reality", s): return "expectation_reality"
    if re.search(r"pov|story", s): return "pov_story"
    if re.search(r"vs|rating|rate", s): return "vs_rating"
    if re.search(r"rank", s): return "rank_up"
    return "motivation"

def topic_key(*parts):
    s = " ".join(str(p or "") for p in parts).lower()
    return "winterarc" if "winter" in s else "gym" if "gym" in s else "main"

def fill(tpl, topic):
    P = {**cfg("common_words", {}), **cfg("topic_words", {}).get(topic, cfg("topic_words", {}).get("main", {}))}
    x = random.choice(P.get("x", ["it"]))
    def rep(m):
        k = m.group(1)
        if k == "x": return x
        if k == "y":
            opts = [w for w in P.get("x", []) if w != x] or [x]; return random.choice(opts)
        return random.choice(P.get(k, [m.group(0)]))
    s = re.sub(r"\{(\w+)\}", rep, tpl)
    return s[:1].upper() + s[1:]

def usable(D, fmt):
    ps = [p for p in D["patterns"].values() if p["status"] in ("proven", "testing", "winner") and not p.get("auto")]
    exact = [p for p in ps if p["format"] == fmt]
    return exact or [p for p in ps if p["format"] == "motivation"]

def pick_hook(fmt, topic, D=None, recent=None):
    """80% best pattern so far, 20% a pattern with too few tests. Returns {'hook','pattern'} or None."""
    D = D or load_data()
    fmt = fmt if fmt in ("two_types", "expectation_reality", "pov_story", "vs_rating", "rank_up", "motivation") else fmt_key(fmt)
    cands = usable(D, fmt)
    if not cands: return None
    min_tests = cfg("min_tests", 3)
    def n(p): return (p.get("test") or {}).get("n", 0)
    untested = [p for p in cands if n(p) < min_tests]
    if untested and (random.random() < cfg("explore_share", 0.2) or len(untested) == len(cands)):
        p = max(untested, key=lambda p: (p["score"] - n(p) * 2, random.random()))
    else:
        tested = [p for p in cands if n(p) >= min_tests] or cands
        p = max(tested, key=lambda p: ((p.get("test") or {}).get("lift", 1.0), p["score"]))
    recent = set(recent or [])
    tpls = RULE_BY_KEY[p["key"]][4]
    for _ in range(20):
        h = fill(random.choice(tpls), topic)
        if h not in recent and len(h.split()) <= cfg("max_hook_words", 8): break
    return {"hook": h, "pattern": p["key"]}

# ---------------------------------------------------------------- 4a: give pending videos a hook
def assign(D):
    rows = sb("GET", "studio_videos?select=id,status,data") or []
    recent = [r["data"].get("hook") for r in rows if (r.get("data") or {}).get("hook")]
    done = 0
    for r in rows:
        d = r.get("data") or {}
        if (r.get("status") or "pending") != "pending" or d.get("hook"): continue
        pick = pick_hook(fmt_key(d.get("format") or r["id"]), topic_key(r["id"], d.get("file"), d.get("title")), D, recent)
        if not pick: continue
        d = {**d, "hook": pick["hook"], "hook_pattern": pick["pattern"]}
        if cfg("hook_in_caption", True):
            d["caption"] = pick["hook"] + ("\n\n" + d["caption"] if d.get("caption") else "")
        if cfg("hook_as_title", False): d["title"] = pick["hook"]
        sb("PATCH", "studio_videos?id=eq." + urllib.parse.quote(r["id"]), {"data": d, "updated_at": iso(now())}, "return=minimal")
        recent.append(pick["hook"]); done += 1
    log(f"assign: {done} videos got a hook")

# ---------------------------------------------------------------- 4b: measure and score
YT_ID = re.compile(r"(?:v=|shorts/|youtu\.be/)([\w-]{11})")
def yt_id_of(d):
    for k in ("yt_id", "youtube_id", "yt", "youtubeId"):
        v = d.get(k)
        if isinstance(v, str) and re.fullmatch(r"[\w-]{11}", v): return v
    for k in ("url", "yt_url", "youtube_url", "link"):
        m = YT_ID.search(str(d.get(k) or ""))
        if m: return m.group(1)
    return None

def own_uploads():
    ch = cfg("my_youtube_channel_ids", [])
    out = {}
    for c in ch:
        info = yt("channels", part="contentDetails", id=c).get("items", [])
        if not info: continue
        pl = info[0]["contentDetails"]["relatedPlaylists"]["uploads"]
        res = yt("playlistItems", part="snippet", playlistId=pl, maxResults=50)
        for it in res.get("items", []):
            sn = it["snippet"]
            out[sn["resourceId"]["videoId"]] = {"title": sn["title"], "published": sn["publishedAt"]}
    return out

def watch_pct(video_id, start):
    """Average % watched from YouTube Analytics. Needs google-auth and youtube_token.json (see README)."""
    tok = os.path.join(HERE, cfg("youtube_token_file", "youtube_token.json"))
    if not os.path.exists(tok): return None
    try:
        from google.oauth2.credentials import Credentials
        from google.auth.transport.requests import Request
    except ImportError:
        return None
    creds = Credentials.from_authorized_user_file(tok)
    if not creds.valid:
        creds.refresh(Request())
        with open(tok, "w") as f: f.write(creds.to_json())
    q = urllib.parse.urlencode({"ids": "channel==MINE", "startDate": start, "endDate": now().strftime("%Y-%m-%d"),
                                "metrics": "views,averageViewPercentage", "filters": "video==" + video_id})
    try:
        r = http("GET", "https://youtubeanalytics.googleapis.com/v2/reports?" + q, headers={"Authorization": "Bearer " + creds.token})
        rows = r.get("rows") or []
        return round(rows[0][1], 1) if rows else None
    except RuntimeError as e:
        log("analytics:", e); return None

def check(D):
    rows = sb("GET", "studio_videos?select=id,status,data") or []
    tests = {t["studio_id"]: t for t in D["tests"]}
    uploads = None
    for r in rows:
        d = r.get("data") or {}
        if r.get("status") != "posted" or not d.get("hook_pattern"): continue
        t = tests.get(r["id"]) or {"studio_id": r["id"], "pattern": d["hook_pattern"], "hook": d.get("hook"),
                                     "format": fmt_key(d.get("format") or r["id"]), "topic": topic_key(r["id"], d.get("file"))}
        if not t.get("yt_id"):
            t["yt_id"] = yt_id_of(d)
            if not t["yt_id"]:
                if uploads is None:
                    try: uploads = own_uploads()
                    except RuntimeError as e: log("uploads:", e); uploads = {}
                want = {str(d.get("title") or "").strip().lower(), str(d.get("hook") or "").strip().lower()} - {""}
                for vid, u in uploads.items():
                    if u["title"].strip().lower() in want: t["yt_id"] = vid; t["posted"] = u["published"]; break
        tests[r["id"]] = t
    hours = cfg("measure_after_hours", 48)
    todo = [t for t in tests.values() if t.get("yt_id") and t.get("views") is None]
    for i in range(0, len(todo), 50):
        chunk = todo[i:i + 50]
        res = yt("videos", part="statistics,snippet", id=",".join(t["yt_id"] for t in chunk)).get("items", [])
        by = {v["id"]: v for v in res}
        for t in chunk:
            v = by.get(t["yt_id"])
            if not v: continue
            pub = parse_iso(v["snippet"]["publishedAt"]); t["posted"] = v["snippet"]["publishedAt"]
            if not pub or now() - pub < timedelta(hours=hours): continue     # too early, same age for everyone
            st = v.get("statistics", {})
            t["views"] = int(st.get("viewCount", 0)); t["likes"] = int(st.get("likeCount", 0) or 0)
            t["watch_pct"] = watch_pct(t["yt_id"], pub.strftime("%Y-%m-%d"))
            t["measured"] = iso(now())
    D["tests"] = list(tests.values())
    score_tests(D)
    log(f"check: {sum(1 for t in D['tests'] if t.get('views') is not None)} measured, "
        f"{sum(1 for t in D['tests'] if t.get('views') is None)} waiting")

def score_tests(D):
    """Compare each pattern with your usual result for that format: lift 1.3 = 30% more views than usual."""
    done = [t for t in D["tests"] if t.get("views") is not None]
    base = {}
    for f in {t["format"] for t in done}:
        base[f] = statistics.median([t["views"] for t in done if t["format"] == f]) or 1
    wbase = statistics.median([t["watch_pct"] for t in done if t.get("watch_pct") is not None] or [0]) or None
    min_tests = cfg("min_tests", 3)
    for key, p in D["patterns"].items():
        mine = [t for t in done if t["pattern"] == key]
        waiting = sum(1 for t in D["tests"] if t["pattern"] == key and t.get("views") is None)
        if not mine and not waiting: continue
        lifts = [t["views"] / max(base[t["format"]], 1) for t in mine]
        lift = round(statistics.mean(lifts), 2) if lifts else None
        w = [t["watch_pct"] for t in mine if t.get("watch_pct") is not None]
        p["test"] = {"n": len(mine), "waiting": waiting, "lift": lift, "avg_views": int(statistics.mean([t["views"] for t in mine])) if mine else None,
                     "watch_pct": round(statistics.mean(w), 1) if w else None,
                     "watch_lift": round(statistics.mean(w) / wbase, 2) if w and wbase else None}
        if p["status"] == "blocked": continue
        if len(mine) >= min_tests and lift is not None:
            p["status"] = "winner" if lift >= cfg("winner_lift", 1.2) else "loser" if lift <= cfg("loser_lift", 0.7) else "testing"
        elif p["status"] in ("proven", "candidate") and (mine or waiting):
            p["status"] = "testing"

# ---------------------------------------------------------------- sync with Studio
def pull_overrides(D):
    D["overrides"] = kv_get("hook_lab_overrides", {}) or {}

def push(D):
    pats = sorted(D["patterns"].values(), key=lambda p: ({"winner": 0, "testing": 1, "proven": 2, "candidate": 3, "loser": 4, "blocked": 5}[p["status"]], -p["score"]))
    kv_set("hook_lab", {"updated": iso(now()), "patterns": pats[:cfg("studio_max_patterns", 60)],
                        "tests": sorted(D["tests"], key=lambda t: t.get("posted") or "", reverse=True)[:40]})

def run(cmd):
    D = load_data()
    if cmd == "status":
        for p in sorted(D["patterns"].values(), key=lambda p: -p["score"])[:40]:
            t = p.get("test") or {}
            print(f"{p['status']:9} {p['channels']:>3} ch  {p['median_views']:>10,} med  {p['label'][:40]:40} tests:{t.get('n',0)} lift:{t.get('lift')}")
        return
    if cmd in ("hunt", "daily", "check", "assign"):
        try: pull_overrides(D)
        except (RuntimeError, SystemExit) as e: log("overrides not loaded:", e)
    if cmd in ("check", "daily"):
        try: check(D)
        except RuntimeError as e: log("check failed:", e)
    if cmd in ("hunt", "daily"):
        hunt(D)
    prove(D); score_tests(D)
    save_json(DATA_PATH, D)
    if cmd in ("assign", "daily"):
        try: assign(D)
        except RuntimeError as e: log("assign failed:", e)
    try: push(D)
    except RuntimeError as e: log("push to Studio failed:", e)
    save_json(DATA_PATH, D)

if __name__ == "__main__":
    c = sys.argv[1] if len(sys.argv) > 1 else "status"
    if c not in ("hunt", "assign", "check", "daily", "status"):
        print(__doc__); sys.exit(1)
    run(c)
