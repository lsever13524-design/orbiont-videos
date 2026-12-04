"""Orbiont character kit: tiny animation library for the doodle guy.

Everything a video needs: load poses, place / walk the character, hand-lettered captions
that pop in, rank badges, sparkles, shakes, flashes, and a renderer that writes an MP4.

    from kit import *
    def scene(c, t): ...draw one frame at time t (seconds)...
    render([(scene, 3.0), (scene2, 2.5)], "out.mp4")
"""
import os, json, math, random, subprocess
import cairo

W, H, FPS = 1080, 1920, 30
HERE = os.path.dirname(os.path.abspath(__file__))
POSES = os.path.join(HERE, "..", "assets", "poses")
ICON = os.path.join(HERE, "..", "assets", "orbiont_icon.png")
PINK = (230 / 255, 202 / 255, 198 / 255)
INK = (0.10, 0.09, 0.09)
FONT_HAND = "Comic Relief"      # hand-lettered captions
FONT_BADGE = "Archivo Black"    # rank badges / logo

_anchors = json.load(open(os.path.join(POSES, "anchors.json")))
_cache = {}

def pose(name):
    if name not in _cache:
        _cache[name] = cairo.ImageSurface.create_from_png(os.path.join(POSES, f"{name}.png"))
    return _cache[name]

# ---------------------------------------------------------------- easing
def clamp(x, a=0.0, b=1.0): return max(a, min(b, x))
def ease(u): u = clamp(u); return u * u * (3 - 2 * u)
def ease_out(u): u = clamp(u); return 1 - (1 - u) ** 3
def ease_out_back(u, s=1.9):
    u = clamp(u) - 1; return u * u * ((s + 1) * u + s) + 1
def pop(t, dur=0.28): return max(0.001, ease_out_back(t / dur))

# ---------------------------------------------------------------- character
def draw_pose(c, name, x, feet_y, height, flip=False, rot=0.0, sx=1.0, sy=1.0, alpha=1.0, shadow=True):
    """Draw pose `name` with its head centre at x and its feet on feet_y, `height` px tall."""
    s = pose(name); a = _anchors[name]
    k = height / s.get_height()
    if shadow:
        c.save(); c.translate(x, feet_y + 4); c.scale(1, 0.12)
        c.set_source_rgba(0.45, 0.30, 0.30, 0.22 * alpha); c.arc(0, 0, height * 0.26 * sx, 0, 6.29); c.fill(); c.restore()
    c.save(); c.translate(x, feet_y); c.rotate(rot); c.scale(k * sx * (-1 if flip else 1), k * sy)
    c.translate(-a["head_x"], -s.get_height())
    c.set_source_surface(s, 0, 0); c.get_source().set_filter(cairo.FILTER_BEST); c.paint_with_alpha(alpha)
    c.restore()

def breathe(t, amt=0.012, speed=2.4):
    """(sx, sy) for a subtle idle breathing squash."""
    b = math.sin(t * speed) * amt
    return 1 - b * 0.5, 1 + b

def walk_frame(who, t, fps_anim=8.0):
    return f"{who}_walk{int(t * fps_anim) % 6}"

def walk(c, who, t, x0, x1, feet_y, height, dur, fps_anim=8.0):
    """Walk `who` ('skinny' / 'jacked') from x0 to x1 over `dur` seconds. Returns current x."""
    u = clamp(t / dur); x = x0 + (x1 - x0) * u
    draw_pose(c, walk_frame(who, t, fps_anim), x, feet_y, height, flip=x1 < x0)
    return x

# ---------------------------------------------------------------- text
def caption(c, lines, cy=330, size=96, t=None, color=INK, box=None):
    """Hand-lettered caption; letters jitter slightly like the doodle meme. Pops in if t is given."""
    c.save()
    if t is not None:
        s = 0.6 + 0.4 * pop(t); c.translate(W / 2, cy); c.scale(s, s); c.translate(-W / 2, -cy)
    c.select_font_face(FONT_HAND); c.set_font_size(size)
    lh = size * 1.12; y0 = cy - lh * (len(lines) - 1) / 2
    boil = int((t or 0) * 7.5)
    for li, line in enumerate(lines):
        widths = [c.text_extents(ch).x_advance * 1.04 for ch in line]
        x = W / 2 - sum(widths) / 2; y = y0 + li * lh
        if box:
            c.set_source_rgba(*box); c.rectangle(x - 24, y - size * 0.86, sum(widths) + 48, size * 1.1); c.fill()
        for i, ch in enumerate(line):
            r = random.Random(f"{li}{i}{ch}{boil}")
            c.save(); c.translate(x + r.uniform(-1.5, 1.5), y + r.uniform(-2.5, 2.5)); c.rotate(r.uniform(-0.04, 0.04))
            c.set_source_rgb(*color); c.move_to(0, 0); c.show_text(ch); c.restore()
            x += widths[i]
    c.restore()

# ---------------------------------------------------------------- rank badges (Orbiont's real ranks)
TIERS = {
    "bronze": ((0.86, 0.52, 0.30), (0.58, 0.28, 0.12), (0.40, 0.18, 0.08)),
    "iron": ((0.75, 0.75, 0.78), (0.45, 0.46, 0.50), (0.25, 0.26, 0.30)),
    "silver": ((0.90, 0.92, 0.95), (0.55, 0.60, 0.68), (0.30, 0.34, 0.42)),
    "gold": ((1.00, 0.86, 0.35), (0.85, 0.60, 0.08), (0.50, 0.32, 0.02)),
    "platinum": ((0.80, 0.98, 0.95), (0.40, 0.75, 0.72), (0.15, 0.40, 0.40)),
    "diamond": ((0.75, 0.90, 1.00), (0.35, 0.60, 0.95), (0.15, 0.25, 0.60)),
    "legend": ((0.55, 0.98, 1.00), (0.10, 0.70, 0.88), (0.05, 0.30, 0.50)),
}
RANKS = {"bronze": "BRONZE SLACKER", "iron": "IRON APPRENTICE", "silver": "SILVER GRINDER", "gold": "GOLD HUSTLER",
         "platinum": "PLATINUM OPERATOR", "diamond": "DIAMOND STRATEGIST", "legend": "LEGEND OF THE GRID"}

def _grad(y0, y1, a, b):
    g = cairo.LinearGradient(0, y0, 0, y1); g.add_color_stop_rgb(0, *a); g.add_color_stop_rgb(1, *b); return g

def _shield(c, cx, cy, s, tier):
    hi, mid, dk = TIERS[tier]
    pts = [(-1, -0.9), (0, -1.15), (1, -0.9), (0.95, 0.15), (0, 1.15), (-0.95, 0.15)]
    c.new_path()
    for i, (x, y) in enumerate(pts): (c.move_to if i == 0 else c.line_to)(cx + x * s, cy + y * s)
    c.close_path(); c.set_source(_grad(cy - s, cy + s, hi, mid)); c.fill_preserve()
    c.set_source_rgb(*dk); c.set_line_width(s * 0.12); c.stroke()
    gem = [(0, -0.55), (0.45, -0.05), (0, 0.6), (-0.45, -0.05)]
    c.new_path()
    for i, (x, y) in enumerate(gem): (c.move_to if i == 0 else c.line_to)(cx + x * s, cy + y * s)
    c.close_path(); c.set_source(_grad(cy - s * .6, cy + s * .6, mid, dk)); c.fill()

def _wings(c, cx, cy, s):
    hi, mid, dk = TIERS["legend"]
    for sg in (-1, 1):
        for k in range(4):
            bx = cx + sg * s * (0.85 + k * 0.05); by = cy - s * (0.25 - k * 0.22)
            c.new_path(); c.move_to(bx, by)
            c.curve_to(bx + sg * s * (0.9 - k * .12), by - s * (0.55 - k * .1), bx + sg * s * (1.7 - k * .25), by - s * (0.35 - k * .15), bx + sg * s * (1.9 - k * .3), by - s * (0.6 - k * .25))
            c.curve_to(bx + sg * s * (1.4 - k * .2), by + s * 0.15, bx + sg * s * 0.6, by + s * 0.2, bx, by + s * 0.18)
            c.close_path(); c.set_source(_grad(by - s, by + s * .3, hi, mid)); c.fill_preserve()
            c.set_source_rgb(*dk); c.set_line_width(s * 0.05); c.stroke()

def _btext(c, text, cx, cy, size, tier):
    hi, mid, dk = TIERS[tier]
    c.select_font_face(FONT_BADGE); c.set_font_size(size)
    e = c.text_extents(text); x = cx - e.x_advance / 2; y = cy + size * 0.36
    c.new_path(); c.move_to(x, y); c.text_path(text)
    c.set_source_rgb(*dk); c.set_line_width(size * 0.075); c.set_line_join(cairo.LINE_JOIN_ROUND); c.stroke_preserve()
    c.set_source(_grad(y - size * 0.8, y, hi, mid)); c.fill()

def badge(c, tier, t, cy=600, text=None):
    """Rank badge that pops in at t=0. tier: bronze/iron/silver/gold/platinum/diamond/legend."""
    text = text or RANKS[tier]
    if t < 0: return
    s = pop(t)
    c.save(); c.translate(W / 2, cy); c.scale(s, s); c.translate(-W / 2, -cy)
    if tier == "legend":
        _wings(c, W / 2, cy - 120, 95); _shield(c, W / 2, cy - 120, 95, tier); _btext(c, text, W / 2, cy + 70, 80, tier)
    else:
        c.select_font_face(FONT_BADGE); c.set_font_size(80); tw = c.text_extents(text).x_advance
        fit = min(1.0, (W - 90) / (tw + 150))          # long rank names shrink to fit the screen
        c.translate(W / 2, cy); c.scale(fit, fit); c.translate(-W / 2, -cy)
        x0 = W / 2 - (tw + 150) / 2
        _shield(c, x0 + 55, cy, 56, tier); _btext(c, text, x0 + 150 + tw / 2, cy, 80, tier)
    c.restore()

# ---------------------------------------------------------------- fx
def sparkle(c, x, y, r, a=1.0):
    if r <= 0 or a <= 0: return
    c.save(); c.translate(x, y)
    g = cairo.RadialGradient(0, 0, 0, 0, 0, r * 1.3); g.add_color_stop_rgba(0, 1, 1, 1, .9 * a); g.add_color_stop_rgba(1, 1, 1, 1, 0)
    c.set_source(g); c.arc(0, 0, r * 1.3, 0, 6.29); c.fill()
    c.set_source_rgba(1, 1, 1, a); c.new_path()
    for i in range(8):
        ang = i * math.pi / 4; rr = r if i % 2 == 0 else r * 0.12
        c.line_to(rr * math.cos(ang), rr * math.sin(ang))
    c.close_path(); c.fill(); c.restore()

def sparkles(c, t, cx, cy, spread=300, n=6, size=40):
    for i in range(n):
        r = random.Random(i * 17); ph = t * r.uniform(3, 6) + i
        sparkle(c, cx + r.uniform(-spread, spread), cy + r.uniform(-spread * .8, spread * .8), size * abs(math.sin(ph)), abs(math.sin(ph)))

def sweat(c, x, y, t, n=3):
    for i in range(n):
        ph = (t * 1.6 + i / n) % 1
        px = x + (-1) ** i * (90 + i * 14) + (-1) ** i * ph * 30; py = y - 40 + ph * 90
        c.save(); c.translate(px, py); c.set_source_rgb(0.62, 0.82, 0.95)
        c.move_to(0, -18); c.curve_to(10, -4, 12, 10, 0, 12); c.curve_to(-12, 10, -10, -4, 0, -18); c.fill_preserve()
        c.set_source_rgb(*INK); c.set_line_width(3); c.stroke(); c.restore()

def shake(c, t, amt):
    r = random.Random(int(t * FPS)); c.translate(r.uniform(-amt, amt), r.uniform(-amt, amt))

def flash(c, t, dur=0.25):
    a = clamp(1 - t / dur)
    if a > 0: c.set_source_rgba(1, 1, 1, a); c.paint()

def ground(c, y=1500, color=INK):
    c.set_source_rgb(*color); c.set_line_width(7); c.move_to(-20, y); c.line_to(W + 20, y); c.stroke()

def icon(c, x, y, size, radius=0.22):
    s = cairo.ImageSurface.create_from_png(ICON); k = size / max(s.get_width(), s.get_height())
    r = size * radius
    c.save(); c.new_path()
    c.arc(x + r, y + r, r, math.pi, 1.5 * math.pi); c.arc(x + size - r, y + r, r, 1.5 * math.pi, 0)
    c.arc(x + size - r, y + size - r, r, 0, .5 * math.pi); c.arc(x + r, y + size - r, r, .5 * math.pi, math.pi); c.close_path(); c.clip()
    c.translate(x, y); c.scale(k, k); c.set_source_surface(s, 0, 0); c.paint(); c.restore()

# ---------------------------------------------------------------- rendering
def render(scenes, out, bg=PINK, stills=None):
    """scenes: list of (draw_fn(c, t), seconds). Hard cuts between scenes.
    stills: optional list of global times -> writes <out>_still_<t>.png instead of a video."""
    starts, acc = [], 0.0
    for fn, d in scenes: starts.append(acc); acc += d
    def frame(gt):
        i = max(k for k, s in enumerate(starts) if s <= gt + 1e-9)
        surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); c = cairo.Context(surf)
        c.set_source_rgb(*bg); c.paint()
        scenes[i][0](c, gt - starts[i]); return surf
    if stills:
        for t in stills: frame(t).write_to_png(f"{os.path.splitext(out)[0]}_still_{t}.png")
        return
    tmp = out + ".part.mp4"
    p = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                          "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", "-tune", "animation", "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-f", "mp4", tmp],
                         stdin=subprocess.PIPE)
    for f in range(int(round(acc * FPS))):
        s = frame(f / FPS); s.flush(); p.stdin.write(bytes(s.get_data()))
    p.stdin.close()
    if p.wait() == 0: os.replace(tmp, out)
    return out
