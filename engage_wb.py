# Workbench cell: latest views for recent posts + new comments. Claude replaces POSTS (brain.py recent) and SEEN (comment ids already in Studio).
# Prints {"views": {id: {"yt": n, "ig": n}}, "comments": [{cid, platform, account, post, where, author, text}]}
import json
POSTS = __POSTS__; SEEN = set(__SEEN__)
IG = {"main": "orbiontapp", "gym": "gym", "winterarc": "winterarc"}; YT = {"main": "orbiont-main", "gym": "gym"}
ok = lambda x: x and not str(x).startswith("ERR")
views, com = {}, []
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
print(json.dumps({"views": views, "comments": com}))
