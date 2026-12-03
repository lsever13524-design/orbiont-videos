# Workbench cell: latest views for recent posts + new comments. Claude replaces POSTS (brain.py recent) and SEEN (comment ids already in Studio).
# Also pulls REAL account totals (all videos, not only machine posts): YT channel views/subs/videos, IG followers/media + views/likes/comments of every Reel.
# Prints {"accounts": {...}, "views": {id: {"yt": n, "ig": n}}, "comments": [{cid, platform, account, post, where, author, text}]}
import json
from concurrent.futures import ThreadPoolExecutor
POSTS = __POSTS__; SEEN = set(__SEEN__)
IG = {"main": "orbiontapp", "gym": "gym", "winterarc": "winterarc"}; YT = {"main": "orbiont-main", "gym": "gym"}
ok = lambda x: x and not str(x).startswith("ERR")
views, com, acc = {}, [], {}
g = lambda r: (r or {}).get("data", {}) if isinstance(r, dict) else {}
for niche, a in YT.items():
    r, e = run_composio_tool("YOUTUBE_GET_CHANNEL_STATISTICS", {"mine": True, "part": "statistics"}, account=a)
    it = g(r).get("items") or g(r).get("channels") or []
    if e or not it: continue          # quota/error: keep last known numbers instead of writing zeros
    s = it[0].get("statistics", {})
    acc["yt_" + niche] = {"platform": "yt", "niche": niche, "views": int(s.get("viewCount", 0)), "followers": int(s.get("subscriberCount", 0)), "posts": int(s.get("videoCount", 0))}
for niche, a in IG.items():
    r, e = run_composio_tool("INSTAGRAM_GET_USER_INFO", {"ig_user_id": "me", "fields": "followers_count,media_count"}, account=a)
    if e: continue
    u = g(r)
    x = {"platform": "ig", "niche": niche, "views": 0, "likes": 0, "comments": 0, "followers": int(u.get("followers_count", 0)), "posts": int(u.get("media_count", 0))}
    items, aft = [], None
    while True:                       # every post on the account, all pages
        q = {"ig_user_id": "me", "limit": 100, "fields": "id,like_count,comments_count"}
        if aft: q["after"] = aft
        m = g(run_composio_tool("INSTAGRAM_GET_IG_USER_MEDIA", q, account=a)[0]); items += m.get("data", [])
        aft = (m.get("paging") or {}).get("cursors", {}).get("after") if (m.get("paging") or {}).get("next") else None
        if not aft: break
    for it in items: x["likes"] += int(it.get("like_count") or 0); x["comments"] += int(it.get("comments_count") or 0)
    def iv(it, a=a):
        r = g(run_composio_tool("INSTAGRAM_GET_IG_MEDIA_INSIGHTS", {"ig_media_id": it["id"], "metric": ["views"]}, account=a)[0])
        return sum(int((mm.get("values") or [{}])[0].get("value", 0)) for mm in r.get("data", []) if mm.get("name") == "views")
    with ThreadPoolExecutor(10) as ex: x["views"] = sum(ex.map(iv, items))
    acc["ig_" + niche] = x
for p in POSTS:
    v = {"yt": 0, "ig": 0}
    if ok(p.get("yt")):
        res, e = run_composio_tool("YOUTUBE_GET_VIDEO_DETAILS_BATCH", {"id": [p["yt"]], "parts": ["statistics"]}, account=YT[p["niche"]])
        it = (res or {}).get("data", {}).get("items") or (res or {}).get("data", {}).get("videos") or []
        if it: v["yt"] = int(it[0].get("statistics", {}).get("viewCount", 0))
        res, e = run_composio_tool("YOUTUBE_LIST_COMMENT_THREADS2", {"part": "snippet", "videoId": p["yt"], "maxResults": 20, "textFormat": "plainText"}, account=YT[p["niche"]])
        for t in (res or {}).get("data", {}).get("items", []):
            s = t["snippet"]["topLevelComment"]["snippet"]; cid = t["snippet"]["topLevelComment"]["id"]
            if cid not in SEEN and t["snippet"].get("totalReplyCount", 0) == 0:
                com.append({"cid": cid, "platform": "yt", "account": YT[p["niche"]], "post": p["id"], "where": "YouTube " + p["niche"], "author": s.get("authorDisplayName", ""), "text": s.get("textDisplay", "")[:300]})
    if ok(p.get("ig")):
        res, e = run_composio_tool("INSTAGRAM_GET_IG_MEDIA_INSIGHTS", {"ig_media_id": p["ig"], "metric": ["views"]}, account=IG[p["niche"]])
        for m in (res or {}).get("data", {}).get("data", []):
            if m.get("name") == "views": v["ig"] = int((m.get("values") or [{}])[0].get("value", 0))
        res, e = run_composio_tool("INSTAGRAM_GET_IG_MEDIA_COMMENTS", {"ig_media_id": p["ig"], "fields": "id,text,username,replies"}, account=IG[p["niche"]])
        for c in (res or {}).get("data", {}).get("data", []):
            if c["id"] not in SEEN and not (c.get("replies") or {}).get("data") and c.get("username") not in ("orbiontapp", "orbiont.gym", "orbiont.winterarc"):
                com.append({"cid": c["id"], "platform": "ig", "account": IG[p["niche"]], "post": p["id"], "where": "Instagram " + p["niche"], "author": c.get("username", ""), "text": c.get("text", "")[:300]})
    views[p["id"]] = v
print(json.dumps({"accounts": acc, "views": views, "comments": com}))
