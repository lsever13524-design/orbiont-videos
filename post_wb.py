# Workbench cell: upload + post a list of jobs. Claude replaces JOBS with the real list before sending.
# job = {"id","niche","title","caption","yt":bool,"ig":bool,"n":slot index}; posts are spread out by random waits; niche main -> YT orbiont-main + IG orbiontapp; gym -> YT gym + IG gym; winterarc -> IG winterarc
import json, requests, time, random
from concurrent.futures import ThreadPoolExecutor
JOBS = __JOBS__
RAW = "https://raw.githubusercontent.com/lsever13524-design/orbiont-videos/main/v/"
YT = {"main": "orbiont-main", "gym": "gym"}; IG = {"main": "orbiontapp", "gym": "gym", "winterarc": "winterarc"}
FB_PAGE = "1434740286393091"   # Facebook Page "Orbiont"

def one(j):
    time.sleep(j.get("n", 0) * random.randint(60, 100) + random.randint(0, 20))   # look human: no two posts at once
    r = {"id": j["id"], "niche": j["niche"], "format": j.get("format", "vs_rating"), "title": j["title"], "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    if j.get("kind") == "carousel":   # Instagram carousel: slides are public JPEGs on the Studio site
        urls = [f"https://raw.githubusercontent.com/lsever13524-design/orbiont-videos/main/site/c/{j['id']}/{i}.jpg" for i in range(1, int(j.get("slides", 7)) + 1)]
        res, e = run_composio_tool("INSTAGRAM_CREATE_CAROUSEL_CONTAINER", {"ig_user_id": "me", "child_image_urls": urls,
            "caption": j["caption"].replace("orbiontapp.com", "link in bio")}, account=IG[j["niche"]])
        d = (res or {}).get("data", {}); cid = d.get("id") or d.get("creation_id") or (d.get("data") or {}).get("id")
        if cid and not j.get("dry"):
            res, e = run_composio_tool("INSTAGRAM_POST_IG_USER_MEDIA_PUBLISH", {"ig_user_id": "me", "creation_id": cid, "max_wait_seconds": 60}, account=IG[j["niche"]])
            r["ig"] = (res or {}).get("data", {}).get("id") or ("ERR " + str(e)[:120])
        else: r["ig"] = ("DRY container " + str(cid)) if cid else "ERR " + str(e)[:160]
        return r
    p = f"/tmp/{j['id']}.mp4"; open(p, "wb").write(requests.get(RAW + j["id"] + ".mp4", timeout=90).content)
    up, err = upload_local_file(p); up = up.get("data", up) if isinstance(up, dict) else {}
    key = up.get("s3key"); url = requests.head(up.get("s3_url"), allow_redirects=True, timeout=30).url
    link = "https://orbiontapp.com/?utm_source=youtube&utm_medium=social&utm_campaign=" + j["niche"]
    if j["niche"] in YT and j.get("yt", True):
        res, e = run_composio_tool("YOUTUBE_MULTIPART_UPLOAD_VIDEO", {"title": j["title"][:90] + " #shorts", "description": j["caption"].replace("orbiontapp.com", link),
            "categoryId": "22", "privacyStatus": "public", "videoFile": {"name": j["id"] + ".mp4", "mimetype": "video/mp4", "s3key": key}}, account=YT[j["niche"]])
        r["yt"] = ((res or {}).get("data", {}).get("video") or {}).get("id") or ("ERR " + str(e)[:120])
    if j["niche"] == "main" and j.get("fb", j.get("ig", True)):   # Facebook Page "Orbiont": main videos, same slot as the Instagram post
        res, e = run_composio_tool("FACEBOOK_PUBLISH_PAGE_REEL", {"page_id": FB_PAGE, "video": {"name": j["id"] + ".mp4", "mimetype": "video/mp4", "s3key": key},
            "description": j["caption"].replace("#shorts ", "").replace("orbiontapp.com", "orbiontapp.com/?utm_source=facebook&utm_campaign=main"), "video_state": "PUBLISHED"})
        r["fb"] = ((res or {}).get("data") or {}).get("video_id") or ("ERR " + str(e)[:120])
    if not j.get("ig", True): return r
    res, e = run_composio_tool("INSTAGRAM_POST_IG_USER_MEDIA", {"ig_user_id": "me", "media_type": "REELS", "video_url": url,
        "caption": j["caption"].replace("#shorts ", "").replace("orbiontapp.com", "link in bio"), "share_to_feed": True}, account=IG[j["niche"]])
    cid = (res or {}).get("data", {}).get("id")
    if cid:
        res, e = run_composio_tool("INSTAGRAM_POST_IG_USER_MEDIA_PUBLISH", {"ig_user_id": "me", "creation_id": cid, "max_wait_seconds": 150, "poll_interval_seconds": 5}, account=IG[j["niche"]])
        r["ig"] = (res or {}).get("data", {}).get("id") or ("ERR " + str(e)[:120])
    else: r["ig"] = "ERR " + str(e)[:120]
    return r
with ThreadPoolExecutor(6) as ex: print(json.dumps(list(ex.map(one, JOBS))))
