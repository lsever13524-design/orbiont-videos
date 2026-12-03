#!/bin/bash
# Daily render (GitHub Actions or by hand): ml.py plan wrote tonight.json -> render each, 540p preview into site/p, add to Studio as pending.
set -e
cd "$(dirname "$0")"
python3 -c "import cairo" 2>/dev/null || pip install -q --break-system-packages pycairo >/dev/null 2>&1
mkdir -p v site/p
D=$(date +%Y%m%d)
python3 - "$D" <<'PY'
import json, sys, subprocess
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, "hooklab"); import hooklab as H
d = sys.argv[1]
HOOK = {"when_rig": "Which one is you? 😂", "vs_rating": "Who wins? 👀", "two_types": "Which one are you? 👀", "pov_story": "POV: you finally made a plan 😤",
        "expectation_reality": "Expectation vs reality 💀", "rank_up": "What rank are you? 🏆"}
TAGS = {"main": "#shorts #glowup #discipline #animation", "gym": "#shorts #gym #gymtok #glowup #animation", "winterarc": "#winterarc #discipline #lockin #animation"}
TGT = {"main": "YouTube Orbiont (+ Instagram @orbiontapp if first)", "gym": "YouTube Glow-Up Grid (+ Instagram @orbiont.gym if first)", "winterarc": "Instagram @orbiont.winterarc"}
def one(s):
    vid = f"{d}_{s['niche']}_{s['format']}_{s['seed']}"
    cmd = ["python3", "kit/scripts/moves.py", "random", f"v/{vid}.mp4", "--seed", str(s["seed"]), "--format", s["format"], "--niche", s["niche"]]
    if s.get("hook"): cmd += ["--hook", s["hook"]]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode: print("FAIL", vid, r.stderr[-300:], file=sys.stderr); return None
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", f"v/{vid}.mp4", "-vf", "scale=540:960", "-c:v", "libx264", "-preset", "veryfast", "-crf", "30",
                    "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart", f"site/p/{vid}.mp4"], check=True)
    t = s.get("hook") or HOOK[s["format"]]
    if s["niche"] == "winterarc" and not s.get("hook"): t = t.replace("POV: you finally made a plan", "POV: your Winter Arc starts today") + " ❄️"
    data = {"batch": int(d), "file": vid + ".mp4", "title": t, "caption": f"{t}\n{TAGS[s['niche']]}\nPlan yours free: orbiontapp.com", "niche": s["niche"],
            "format": s["format"], "seconds": 30, "targets": TGT[s["niche"]], "hook": s.get("hook"), "hook_pattern": s.get("hook_pattern")}
    return {"id": vid, "status": "pending", "batch": int(d), "data": data}
with ThreadPoolExecutor(4) as ex: rows = [r for r in ex.map(one, json.load(open("tonight.json"))) if r]
H.sb("POST", "studio_videos?on_conflict=id", rows, "resolution=merge-duplicates,return=minimal")
print(json.dumps({"rendered": len(rows)}))
PY
rm -f v/*.wav
