# Workbench cell: post approved replies. Claude replaces REPLIES with [{"rid","platform","account","cid","draft"}]. Prints {rid: "ok"|"ERR ..."}.
import json, time, random
REPLIES = __REPLIES__; out = {}
for r in REPLIES:
    if r["platform"] == "yt": res, e = run_composio_tool("YOUTUBE_CREATE_COMMENT_REPLY", {"parentId": r["cid"], "textOriginal": r["draft"]}, account=r["account"])
    else: res, e = run_composio_tool("INSTAGRAM_POST_IG_COMMENT_REPLIES", {"ig_comment_id": r["cid"], "message": r["draft"][:300]}, account=r["account"])
    out[r["rid"]] = "ok" if (res or {}).get("successful", res is not None and not e) else "ERR " + str(e)[:100]
    time.sleep(random.randint(20, 90))
print(json.dumps(out))
