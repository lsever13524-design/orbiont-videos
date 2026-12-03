#!/bin/bash
# Nightly render: brain picks 10 videos (main 4, gym 4, winterarc 2), render them, make previews, push. Prints a short JSON summary.
set -e
cd "$(dirname "$0")"
python3 -c "import cairo" 2>/dev/null || pip install -q --break-system-packages pycairo >/dev/null 2>&1
fc-list | grep -qi "comic relief" || echo "WARN: Comic Relief font missing" >&2
python3 brain.py plan >/dev/null
mkdir -p v previews
D=$(date +%Y%m%d)
python3 - "$D" <<'EOF'
import json, sys, subprocess
d = sys.argv[1]; out = []
for s in json.load(open("tonight.json")):
    vid = f"{d}_{s['niche']}_{s['format']}_{s['seed']}"
    r = subprocess.run(["python3", "kit/scripts/moves.py", "random", f"v/{vid}.mp4", "--seed", str(s["seed"]),
                        "--format", s["format"], "--niche", s["niche"]], capture_output=True, text=True)
    if r.returncode: print("FAIL", vid, r.stderr[-300:], file=sys.stderr); continue
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", f"v/{vid}.mp4", "-vf", "scale=540:960", "-c:v", "libx264",
                    "-preset", "veryfast", "-crf", "30", "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart",
                    f"previews/{vid}.mp4"], check=True)
    hook = {"vs_rating": "Who wins? 👀", "two_types": "Which one are you? 👀", "pov_story": "POV: you finally made a plan 😤",
            "expectation_reality": "Expectation vs reality 💀", "rank_up": "What rank are you? 🏆"}[s["format"]]
    tags = {"main": "#shorts #glowup #discipline #animation", "gym": "#shorts #gym #gymtok #glowup #animation",
            "winterarc": "#winterarc #discipline #lockin #animation"}[s["niche"]]
    if s["niche"] == "winterarc": hook = hook.replace("POV: you finally made a plan", "POV: your Winter Arc starts today") + " ❄️"
    out.append(dict(s, id=vid, title=hook, caption=f"{hook}\n{tags}\nPlan yours free: orbiontapp.com"))
json.dump(out, open("tonight.json", "w"), indent=1)
print(json.dumps(out))
EOF
rm -f v/*.wav
git add v brain.json tonight.json >/dev/null
git -c user.name=Orbiont -c user.email=noreply@orbiontapp.com commit -qm "Render $D" || true
git -c push.negotiate=true push -q origin HEAD 2>/dev/null || git push -q origin HEAD
