# Workbench cell (DAY run). Claude replaces only __SINCE__ (ISO time of the last run, e.g. "2026-12-03T10:00:00Z").
# Pulls REAL account totals, per-Reel views of the last 14 days (for the ML), and new comments since SINCE. No lists to pass in.
import json, datetime as dt
from concurrent.futures import ThreadPoolExecutor
SINCE = "__SINCE__"
IG = {"main": "orbiontapp", "gym": "gym", "winterarc": "winterarc"}; YT = {"main": ("orbiont-main", "UC7EMJqL9STCs05Yt2ofKYlw"), "gym": ("gym", "UCHyFu0hp9EwJfcx_x0Aq6Fw")}
ME = ("orbiontapp", "orbiont.gym", "orbiont.winterarc")
g = lambda r: (r or {}).get("data", {}) if isinstance(r, dict) else {}
T = lambda s: dt.datetime.fromisoformat(str(s).replace("Z", "+00:00").replace("+0000", "+00:00"))
since, cut = T(SINCE), dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=14)
acc, igv, igs, com = {}, {}, {}, []
for niche, (a, cid) in YT.items():
    r, e = run_composio_tool("YOUTUBE_GET_CHANNEL_STATISTICS", {"mine": True, "part": "statistics"}, account=a)
    it = g(r).get("items") or g(r).get("channels") or []
    if not e and it:
        s = it[0].get("statistics", {})
        acc["yt_" + niche] = {"platform": "yt", "niche": niche, "views": int(s.get("viewCount", 0)), "followers": int(s.get("subscriberCount", 0)), "posts": int(s.get("videoCount", 0))}
    r, e = run_composio_tool("YOUTUBE_LIST_COMMENT_THREADS2", {"part": "snippet", "allThreadsRelatedToChannelId": cid, "maxResults": 50, "textFormat": "plainText", "order": "time"}, account=a)
    for t in g(r).get("items", []):
        c = t["snippet"]["topLevelComment"]; s = c["snippet"]
        if T(s["publishedAt"]) > since and t["snippet"].get("totalReplyCount", 0) == 0:
            com.append({"cid": c["id"], "platform": "yt", "account": a, "where": "YouTube " + niche, "author": s.get("authorDisplayName", ""), "text": s.get("textDisplay", "")[:300]})
for niche, a in IG.items():
    r, e = run_composio_tool("INSTAGRAM_GET_USER_INFO", {"ig_user_id": "me", "fields": "followers_count,media_count"}, account=a)
    if e: continue
    u = g(r); x = {"platform": "ig", "niche": niche, "views": 0, "likes": 0, "comments": 0, "followers": int(u.get("followers_count", 0)), "posts": int(u.get("media_count", 0))}
    items, aft = [], None
    while True:
        q = {"ig_user_id": "me", "limit": 100, "fields": "id,timestamp,like_count,comments_count"}
        if aft: q["after"] = aft
        m = g(run_composio_tool("INSTAGRAM_GET_IG_USER_MEDIA", q, account=a)[0]); items += m.get("data", [])
        aft = (m.get("paging") or {}).get("cursors", {}).get("after") if (m.get("paging") or {}).get("next") else None
        if not aft: break
    for it in items: x["likes"] += int(it.get("like_count") or 0); x["comments"] += int(it.get("comments_count") or 0)
    MET = ["views", "reach", "likes", "comments", "shares", "saved", "ig_reels_avg_watch_time", "reels_skip_rate"]
    def iv(it, a=a):
        """all watch + engagement metrics for one post; non-reels don't have watch metrics, so retry without them"""
        out = {}
        for mets in (MET, MET[:6]):
            r, e = run_composio_tool("INSTAGRAM_GET_IG_MEDIA_INSIGHTS", {"ig_media_id": it["id"], "metric": mets}, account=a)
            for mm in g(r).get("data", []):
                v = (mm.get("values") or [{}])[0].get("value", 0)
                if isinstance(v, (int, float)): out[mm.get("name")] = v
            if out: break
        return out
    with ThreadPoolExecutor(10) as ex: st_ = list(ex.map(iv, items))
    vs = [int(m.get("views", 0)) for m in st_]
    x["views"] = sum(vs); acc["ig_" + niche] = x
    for it, v in zip(items, vs):
        if T(it["timestamp"]) > cut: igv[it["id"]] = v; igs[it["id"]] = st_[items.index(it)]
    for it in items:
        if T(it["timestamp"]) > cut and it.get("comments_count"):
            r = g(run_composio_tool("INSTAGRAM_GET_IG_MEDIA_COMMENTS", {"ig_media_id": it["id"], "fields": "id,text,username,timestamp,replies"}, account=a)[0])
            for c in r.get("data", []):
                if c.get("username") not in ME and not (c.get("replies") or {}).get("data") and T(c["timestamp"]) > since:
                    com.append({"cid": c["id"], "platform": "ig", "account": a, "where": "Instagram " + niche, "author": c.get("username", ""), "text": c.get("text", "")[:300]})
out = {"accounts": acc, "igv": igv, "igs": igs, "comments": com}
open("/tmp/e.json", "w").write(json.dumps(out)); print(json.dumps(out))
