import sys, subprocess, math; sys.path.insert(0, __import__('os').path.dirname(__file__))
import cairo, rig
W, H, FPS = 1080, 1920, 30
KEYS = [(0.0, "walk", "neutral"), (1.6, "stand", "neutral"), (1.9, "wave", "happy"), (2.9, "laugh", "laugh"), (4.0, "point", "smug"), (5.0, "cheer", "happy"), (6.2, None, None)]
p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                      "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "/tmp/rig.mp4"], stdin=subprocess.PIPE)
surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); c = cairo.Context(surf)
prev = rig.WALK(1.6)
for f in range(int(6.2 * FPS)):
    t = f / FPS
    c.set_source_rgb(0.93, 0.80, 0.80); c.paint(); c.set_source_rgb(0.08, 0.08, 0.08); c.set_line_width(6); c.move_to(0, 1700); c.line_to(W, 1700); c.stroke()
    i = max(j for j in range(len(KEYS) - 1) if KEYS[j][0] <= t); t0, name, face = KEYS[i]
    if name == "walk":
        pose = rig.WALK(t); x = -200 + (540 + 200) * rig.ease(t / 1.6) if t < 1.6 else 540
    else:
        a = KEYS[i - 1][1]; pa = rig.WALK(1.6) if a in ("walk", "stand") and i == 1 else rig.POSES[a] if a in rig.POSES else {}
        u = rig.ease((t - t0) / 0.3); pose = rig.lerp_pose(pa, rig.POSES[name], u); x = 540
        if name == "laugh": pose["bob"] = pose.get("bob", 0) - abs(math.sin(t * 14)) * 18; pose["torso"] += math.sin(t * 14) * 3
        if name == "wave": pose["r_el"] = -55 + math.sin(t * 12) * 30
        if name == "cheer": pose["bob"] = -abs(math.sin(t * 9)) * 60
    rig.draw_real(c, x, 1700, 1250, pose, face, t, talk=(name == "laugh"))
    p.stdin.write(surf.get_data())
p.stdin.close(); p.wait()
