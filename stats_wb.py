# Workbench cell: views per post. Claude replaces DUE with `python brain.py due` output. Prints {"<id>": views}.
import json
DUE = __DUE__
IG = {"main": "orbiontapp", "gym": "gym", "winterarc": "winterarc"}; YT = {"main": "orbiont-main", "gym": "gym"}
out = {}
for p in DUE:
    v = 0
    if p.get("yt") and not str(p["yt"]).startswith("ERR"):
        res, e = run_composio_tool("YOUTUBE_GET_VIDEO_DETAILS_BATCH", {"id": [p["yt"]], "parts": ["statistics"]}, account=YT.get(p["niche"], "orbiont-main"))
        items = (res or {}).get("data", {}).get("items") or (res or {}).get("data", {}).get("videos") or []
        if items: v += int(items[0].get("statistics", {}).get("viewCount", 0))
    if p.get("ig") and not str(p["ig"]).startswith("ERR"):
        res, e = run_composio_tool("INSTAGRAM_GET_IG_MEDIA_INSIGHTS", {"ig_media_id": p["ig"], "metric": ["views"]}, account=IG[p["niche"]])
        for m in (res or {}).get("data", {}).get("data", []):
            if m.get("name") == "views": v += int((m.get("values") or [{}])[0].get("value", 0))
    out[p["id"]] = v
print(json.dumps(out))
