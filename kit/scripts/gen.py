"""Orbiont video generator: recipe JSON -> finished short (1080x1920, 30 fps, with sound).

    python scripts/gen.py videos/recipes/looks_money.json out.mp4          full render
    python scripts/gen.py videos/recipes/looks_money.json t.mp4 2.0 5.5    stills at those seconds
    python scripts/gen.py recipe.json out.mp4 --seed 7                     another variation

Format: "X vs Y vs A PLAN". A judge scores each contestant, the plan guy gets laughed at, locks in,
a day montage, the reveal scores past 10/10, the others break down, Orbiont end card.

Recipe keys (see videos/recipes/*.json):
  title        ["LOOKS", "vs MONEY", "vs A PLAN"]
  label        score name shown on top ("ATTRACTION")
  judge        {"meh": face, "wow": face, "no": face, "love": face}  close-up face poses
  contestants  list of {tag, enter: slide|walk|car|run, pose, hit: {pose, fx: burst|money|speed|sparkle},
                        scores: ["6/10","7/10"], judge: meh|wow, fail?: {label, pose, score}}
  plan         {tag, walk, pose, score, mock, lockin, montage: [[pose|loop*, label], ...],
                reveal, hero, final, losers: [face, pose]}
  end          {lines: [..], pose}
Every video gets a seed: shot lengths, camera push direction, burst centres and money paths vary,
so a batch of videos from the same recipe family never looks copy-pasted.
"""
import sys, os, math, random, json, zlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kit import *
from fx2 import *
from sfx import Track
import kit, cairo

GREEN = (0.45, 0.78, 0.42)
for _n in os.listdir(POSES):                                   # poses without anchors: centred head
    if _n.endswith(".png") and _n[:-4] not in kit._anchors:
        _s = pose(_n[:-4]); kit._anchors[_n[:-4]] = {"head_x": _s.get_width() / 2, "w": _s.get_width(), "h": _s.get_height()}

# ================================================================ drawing helpers
def boil(c, t, seed, amt=1.0):
    r = random.Random(f"{seed}-{int(t * 15)}")
    c.translate(W / 2, H / 2); c.rotate(r.uniform(-.006, .006) * amt)
    k = 1 + r.uniform(-.006, .006) * amt; c.scale(k, k); c.translate(-W / 2 + r.uniform(-3, 3) * amt, -H / 2 + r.uniform(-3, 3) * amt)

LIFE = False  # off: whole-drawing sway also moved beds/desks and looked shaky. Real movement needs the cut-out rig.
LIFE_OLD = True  # characters breathe, sway and land with squash & stretch instead of standing like stickers

def alive(t, seed, h):
    """(rot, sx, sy) for a living pose. All pivot on the feet, so nobody slides or floats.
    - pop-in: squash on landing, overshoot, settle (first ~0.35 s of the shot)
    - breathing: slow stretch up/down; sway: small lean, own phase per character"""
    if not LIFE: return 0.0, 1.0, 1.0
    ph = (zlib.crc32(str(seed).encode()) % 628) / 100.0
    big_ = h > 1500                                   # close-ups move less
    a_s = 0.008 if big_ else 0.015; a_r = 0.006 if big_ else 0.016
    sy = 1 + a_s * math.sin(t * 2 * math.pi / 1.7 + ph); sx = 1 - a_s * 0.5 * math.sin(t * 2 * math.pi / 1.7 + ph)
    rot = a_r * math.sin(t * 2 * math.pi / 2.6 + ph)
    if 0 <= t < 0.35:                                  # landing: squash -> stretch -> settle
        u = t / 0.35; k = math.exp(-4 * u) * math.cos(u * 2.6 * math.pi)
        amt = 0.05 if big_ else 0.11
        sy *= 1 - amt * k; sx *= 1 + amt * 0.6 * k
    return rot, sx, sy

def big(c, name, x, top, h, t, seed, flip=False, shadow=False):
    rot, sx, sy = alive(t, seed, h)
    c.save(); boil(c, t, seed); draw_pose(c, name, x, top + h, h, flip=flip, rot=rot, sx=sx, sy=sy, shadow=shadow); c.restore()

def face(c, name, t, seed, w=1500, bottom=2200, cx=540):
    s = pose(name); h = w * s.get_height() / s.get_width(); big(c, name, cx, bottom - h, h, t, seed)

FACE_FIT = {"gf_": dict(w=1300, bottom=2050, cx=370), "skf_": dict(w=1450, bottom=2250), "jkf_": dict(w=1550, bottom=2080)}
def face_auto(c, name, t, seed):
    for p, kw in FACE_FIT.items():
        if name.startswith(p): return face(c, name, t, seed, **kw)
    return big(c, name, 540, 520, 2600, t, seed)               # older full-body judge poses (ex_*)

def fit(name, hmax, wmax=1000):
    """height that keeps a pose within hmax tall and wmax wide (wide poses like beds/couches)"""
    s = pose(loopname(name, 0)); return min(hmax, wmax * s.get_height() / s.get_width())

def place(c, name, t, seed, hmax, feet=2100 - 0, x=540, flip=False):
    """draw a full pose fitted to the frame; tall poses use top-anchoring like before, wide ones stand on 'feet'"""
    h = fit(name, hmax)
    if h < hmax * 0.98: feet = min(feet, 1820)          # wide poses stand on the floor, not off-screen
    top = feet - h
    big(c, loopname(name, t), x, top, h, t, seed, flip=flip)

def push(c, t, dur, z0=1.0, z1=1.07, cx=540, cy=960):
    z = z0 + (z1 - z0) * ease(t / dur); zoom_on(c, cx, cy, z)

def hand(c, text, cy, size, col=INK, seed=0, t=0.0):
    c.save(); c.select_font_face(FONT_HAND, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD); c.set_font_size(size)
    widths = [c.text_extents(ch).x_advance * 1.03 for ch in text]
    if sum(widths) > W - 60:
        k = (W - 60) / sum(widths); c.set_font_size(size * k); widths = [w_ * k for w_ in widths]
    x = W / 2 - sum(widths) / 2
    for i, ch in enumerate(text):
        r = random.Random(f"{seed}{i}{ch}{int(t * 7.5)}")
        c.save(); c.translate(x + r.uniform(-2, 2), cy + r.uniform(-3, 3)); c.rotate(r.uniform(-.045, .045))
        c.new_path(); c.move_to(0, 0); c.text_path(ch)
        c.set_source_rgb(1, 1, 1); c.set_line_width(size * 0.17); c.set_line_join(cairo.LINE_JOIN_ROUND); c.stroke_preserve()
        c.set_source_rgb(*col); c.fill(); c.restore(); x += widths[i]
    c.restore()

HOOK_LINE = None        # set by moves.py --hook for formats with their own title (vs_rating)
TEMPO_OVERRIDE = None   # set by moves.make_random to fit a video into MAX_SECONDS

def score_val(v):
    a, b = v.split("/"); return float(a) / float(b)

def score(c, label, val, t_changed, t, cy=95):
    """score block in the top band (above the heads): label, then the value on a white sticker so it never sits on a face"""
    hand(c, label, cy, 84, seed=1, t=t)
    c.save()
    s = 0.6 + 0.4 * pop(t_changed, 0.25) if 0 <= t_changed < 1 else 1
    vy = cy + 120; c.translate(W / 2, vy); c.scale(s, s); c.translate(-W / 2, -vy)
    bw, bh = 330, 150; c.new_path(); r_ = 36; x0, y0 = W / 2 - bw / 2, vy - bh / 2
    c.arc(x0 + bw - r_, y0 + r_, r_, -1.5708, 0); c.arc(x0 + bw - r_, y0 + bh - r_, r_, 0, 1.5708)
    c.arc(x0 + r_, y0 + bh - r_, r_, 1.5708, 3.1416); c.arc(x0 + r_, y0 + r_, r_, 3.1416, 4.7124); c.close_path()
    c.set_source_rgb(1, 1, 1); c.fill_preserve(); c.set_source_rgb(*INK); c.set_line_width(7); c.stroke()
    f = score_val(val); col = (0.85, 0.15, 0.15) if f < 0.4 else (0.10, 0.60, 0.22) if f > 1 else INK
    hand(c, val, vy + 45, 130, col, seed=2, t=t); c.restore()

def word(c, text, cx, cy, size, t, rot=0.0):
    if t < 0: return
    s = pop(t, 0.22); c.save(); c.translate(cx, cy); c.rotate(rot); c.scale(s, s)
    c.select_font_face(FONT_BADGE); c.set_font_size(size); e = c.text_extents(text)
    if e.x_advance > W - 80: c.set_font_size(size * (W - 80) / e.x_advance); e = c.text_extents(text)
    c.move_to(-e.x_advance / 2, size * 0.35); c.text_path(text)
    c.set_source_rgb(1, 1, 1); c.set_line_width(size * 0.16); c.set_line_join(cairo.LINE_JOIN_ROUND); c.stroke_preserve()
    c.set_source_rgb(*INK); c.fill(); c.restore()

def tag(c, text, t):
    if t < 0: return
    s = pop(t, 0.25); c.save(); c.translate(W / 2, 1740); c.scale(s, s)
    c.select_font_face(FONT_BADGE); c.set_font_size(84); e = c.text_extents(text)
    rrect(c, -e.x_advance / 2 - 36, -70, e.x_advance + 72, 120, 26); c.set_source_rgb(*INK); c.fill()
    c.set_source_rgb(1, 1, 1); c.move_to(-e.x_advance / 2, 26); c.show_text(text); c.restore()

def speed_lines(c, t, y0=500, y1=1500, n=26, dirx=1, seed=0):
    for i in range(n):
        r = random.Random(i * 31 + int(t * 15) * 7 + seed)
        y = r.uniform(y0, y1); L = r.uniform(180, 520); x = r.uniform(-200, W + 200)
        c.set_source_rgba(*INK, 0.55); c.set_line_width(r.uniform(3, 7)); c.move_to(x, y); c.line_to(x + L * dirx, y); c.stroke()

def radial_lines(c, t, cx=540, cy=900, seed=0):
    """zoom lines toward the centre (for 'run at camera')"""
    for i in range(40):
        r = random.Random(i * 13 + int(t * 15) * 5 + seed); a = r.uniform(0, 6.283); r0 = r.uniform(420, 700); L = r.uniform(150, 500)
        c.set_source_rgba(*INK, 0.5); c.set_line_width(r.uniform(3, 8))
        c.move_to(cx + math.cos(a) * r0, cy + math.sin(a) * r0); c.line_to(cx + math.cos(a) * (r0 + L), cy + math.sin(a) * (r0 + L)); c.stroke()

def bill(c, x, y, rot, s):
    c.save(); c.translate(x, y); c.rotate(rot); c.scale(s, s)
    rrect(c, -70, -34, 140, 68, 8); c.set_source_rgb(*GREEN); c.fill_preserve(); c.set_source_rgb(*INK); c.set_line_width(5); c.stroke()
    c.new_path(); c.arc(0, 0, 20, 0, 6.29); c.set_source_rgb(0.75, 0.92, 0.70); c.fill_preserve(); c.set_source_rgb(*INK); c.set_line_width(3); c.stroke()
    c.select_font_face(FONT_BADGE); c.set_font_size(30); c.move_to(-9, 11); c.show_text("$"); c.restore()

def money_burst(c, t, cx, cy, n, seed):
    for i in range(n):
        r = random.Random(i * 97 + n + seed); ang = r.uniform(0, 6.283); sp = r.uniform(500, 1400)
        x = cx + math.cos(ang) * sp * t; y = cy + math.sin(ang) * sp * t + 900 * t * t
        bill(c, x, y, r.uniform(-3, 3) + t * r.uniform(-8, 8), r.uniform(0.9, 1.6))

def loopname(p, t):
    """'skinny_lockin*' -> skinny_lockin0..3 cycling at 10 fps; 'tread*' -> tread0/1 only"""
    if not p.endswith("*"): return p
    base = p[:-1]; frames = (0, 1) if base == "tread" else (0, 1, 2, 3)
    return f"{base}{frames[int(t * 10) % len(frames)]}"

# ================================================================ generator
class Video:
    def __init__(self, recipe, seed=None):
        self.r = recipe; self.seed = seed if seed is not None else recipe.get("seed", 1)
        self.rng = random.Random(self.seed); self.shots = []; self.sfx = []; self.label = recipe.get("label", "ATTRACTION")
        self.val = None; self.val_t = -9.0           # current score and the global time it last changed
        self.tempo = TEMPO_OVERRIDE or recipe.get("tempo", 1.12)          # >1 = slower (1.0 = the original fast cut)

    def d(self, base):                                    # +-10% shot length per seed
        return round(base * self.rng.uniform(0.9, 1.1), 2)

    def add(self, dur, fn, sounds=(), score_steps=None):
        """score_steps: [(t_in_shot, value), ...] applied before fn draws; the score block is drawn on top."""
        start = sum(d for _, d in self.shots); k = self.tempo
        for name, at, *kw in sounds: self.sfx.append((name, start + at * k, kw[0] if kw else {}))
        steps = list(score_steps) if score_steps else []
        show = score_steps is not None
        v0 = self.val
        for _, v in steps: self.val = v
        label = self.label
        def scene(c, t, v0=v0, steps=steps, show=show):
            c.save(); fn(c, t); c.restore()                # camera moves never leak into the score
            if show:
                v, tc = v0, -9
                for at, val in steps:
                    if t >= at: v, tc = val, at
                if v: score(c, label, v, t - tc, t)
        self.shots.append(((lambda c, t, f=scene, k=k: f(c, t / k)), dur * k))

    def rpush(self):                                       # random push-in or pull-out per shot
        return (1.0, 1.07) if self.rng.random() < 0.6 else (1.08, 1.0)

    # ------------------------------------------------------------ shots
    def title(self):
        lines = self.r["title"]; dur = 0.45 * len(lines) + 0.15
        rots = [self.rng.uniform(-0.07, 0.07) for _ in lines]
        ys = [960 + (i - (len(lines) - 1) / 2) * 320 for i in range(len(lines))]
        def s(c, t):
            for i, (w_, y) in enumerate(zip(lines, ys)):
                if t >= i * 0.45:
                    c.save()
                    if t - i * 0.45 < 0.15: shake(c, t, 14)
                    word(c, w_, W / 2, y, 230, t - i * 0.45, rot=rots[i]); c.restore()
            if HOOK_LINE:   # Hook Lab hook as the opening line above the title, 2 lines so it stays big
                w = HOOK_LINE.split(); h = (len(w) + 1) // 2
                for j, ln in enumerate([" ".join(w[:h]), " ".join(w[h:])]):
                    if ln: hand(c, ln, 260 + j * 115, 100, t=t)
        self.add(dur, s, [("thud", i * 0.45) for i in range(len(lines))])

    def enter(self, k, who):
        dur = self.d(1.1); z = self.rpush(); seed = f"en{k}"; kind = who.get("enter", "slide"); p = who["pose"]
        if kind == "car":
            def s(c, t):
                speed_lines(c, t, 600, 1500, 34, -1, seed=k)
                x = -500 + 1040 * ease_out(t / 0.42); c.save()
                if 0.42 < t < 0.6: shake(c, t, 12)
                big(c, p, x, 820, 640, t, seed); c.restore(); tag(c, who["tag"], t - 0.45)
            snd = [("whoosh", 0.0, {"d": 0.5}), ("thud", 0.42)]
        elif kind == "run":
            def s(c, t):
                radial_lines(c, t, seed=k); u = ease_out(t / 0.6); h = 700 + 1000 * u
                big(c, p, 540, 1700 - h, h, t, seed); tag(c, who["tag"], t - 0.45)
            snd = [("whoosh", 0.0, {"d": 0.6}), ("thud", 0.6)]
        elif kind == "jwalk":
            def s(c, t):
                push(c, t, dur, 1.0, 1.05, 540, 1200); ground(c, 1720)
                x = 1250 - 710 * ease_out(t / 0.75); nm = walk_frame("jacked", t, 9) if t < 0.75 else p
                c.save(); boil(c, t, seed); draw_pose(c, nm, x, 1720, fit(nm, 1350, 900), flip=(t < 0.75)); c.restore()
                tag(c, who["tag"], t - 0.3)
            snd = [("whoosh", 0.0, {"d": 0.3}), ("pop", 0.75)]
        elif kind == "walk":
            wk = who.get("walk", "skinny")
            def s(c, t):
                push(c, t, dur, *z)
                x = 1100 - 560 * ease_out(t / 0.55)
                big(c, walk_frame(wk, t, 10) if t < 0.55 else p, x, 520, 1250, t, seed, flip=True); tag(c, who["tag"], t - 0.15)
            snd = [("pop", 0.0, {"pitch": 1.1})]
        else:
            side = self.rng.choice((-1, 1))
            def s(c, t):
                push(c, t, dur, *z)
                if t < 0.45: speed_lines(c, t, dirx=side, seed=k)
                x = 540 - side * 760 * (1 - ease_out(t / 0.45))
                place(c, p, t, seed, 1500, feet=1760, x=x); tag(c, who["tag"], t - 0.3)
            snd = [("whoosh", 0.0)]
        self.add(dur, s, snd, score_steps=[] if self.val else None)

    def hit(self, k, who):
        h = who["hit"]; fx = h.get("fx", "burst"); dur = self.d(1.35); p = h["pose"]; seed = f"hi{k}"
        sc = who["scores"]; steps = [(0.55, sc[0])] + ([(0.8, sc[1])] if len(sc) > 1 and fx == "money" else [])
        bx, by = 540 + self.rng.uniform(-60, 60), 800 + self.rng.uniform(-80, 80)
        def s(c, t):
            if fx in ("burst", "money", "sparkle"): burst_bg(c, t, bx, by)
            if fx == "speed": radial_lines(c, t, 540, 900, seed=k)
            c.save()
            if t < 0.2: shake(c, t, 18)
            push(c, t, dur, 1.1, 1.0)
            if fx == "money": money_burst(c, t, 540, 1000, 30, self.seed)
            place(c, p, t, seed, 1650, feet=2100)
            c.restore()
            if fx == "money": money_burst(c, max(0, t - 0.15), 540, 1300, 8, self.seed)
            else: sparkles(c, t, 540, 700, 380, 8, 56)
            flash(c, t, 0.12)
        snd = [("boing", 0.0), ("sparkle", 0.1), ("ding", 0.55)]
        if fx == "money": snd = [("coin", 0.0), ("coin", 0.12), ("coin", 0.24), ("coin", 0.36), ("ding", 0.55, {"pitch": 1.12}), ("ding", 0.8, {"pitch": 1.25})]
        self.add(dur, s, snd, score_steps=steps)

    # ------------------------------------------------------------ two characters in one shot
    def body_map(self):
        J = self.r["judge"]
        if "body" in J: return J["body"]
        if J.get("meh", "").startswith(("gf_", "ex_")): return {"meh": "ex_crossed", "wow": "ex_shocked", "no": "ex_turn", "love": "fl_hearts"}
        return {"meh": "jacked_crossed", "wow": "jacked_reaction", "no": "jk_laughpoint", "love": "jk_headgrab"}

    def girl_judge(self):
        return self.r["judge"].get("meh", "").startswith(("gf_", "ex_"))

    def two(self, c, t, seed, left, right, hl=1150, hr=1150, floor=1780, xl=290, xr=790, flipl=False, flipr=False, sl=1.0, sr=1.0):
        ground(c, floor)
        for nm, x, h, fl, sq, sd in ((left, xl, hl, flipl, sl, "L"), (right, xr, hr, flipr, sr, "R")):
            if not nm: continue
            hh = fit(nm, h, 560)
            c.save(); boil(c, t, f"{seed}{sd}")
            draw_pose(c, loopname(nm, t), x, floor, hh, flip=fl, sx=1 / sq, sy=sq); c.restore()

    def judge(self, k, mood, new=None, other=None):
        dur = self.d(1.1); B = self.body_map(); faces = self.r.get("face_moods", ["no", "love"])
        snd = {"meh": [("pop", 0.35, {"pitch": 1.3})], "wow": [("boing", 0.3)],
               "no": [("buzz", 0.05, {"d": 0.25})], "love": [("sparkle", 0.0, {"seed": 2}), ("pop", 0.1, {"pitch": 1.5})]}.get(mood, [("buzz", 0.3, {"d": 0.2})])
        if mood in faces or not other or mood not in B:
            f = self.r["judge"][mood]; z = self.rpush()
            def s(c, t):
                c.save(); push(c, t, dur, *z, 540, 900); face_auto(c, f, t, f"ju{k}"); c.restore()
                if mood == "love": hearts(c, 540, 1000, t, 8, 360)
        else:
            before, after = B.get("meh"), B[mood]
            def s(c, t):
                push(c, t, dur, 1.0, 1.05, 540, 1200)
                jp = before if t < 0.3 else after
                sq = 1 + 0.08 * max(0, 1 - abs(t - 0.33) / 0.12)            # squash when she reacts
                c.save()
                if mood == "wow" and 0.3 < t < 0.45: shake(c, t, 10)
                self.two(c, t, f"jj{k}", jp, other, sl=sq); c.restore()
                if mood == "wow" and t > 0.3: word(c, "!!", 290, 760, 150, t - 0.3, rot=-0.1)
                if mood == "meh" and t > 0.3: word(c, "...", 290, 820, 120, t - 0.3)
        self.add(dur, s, snd, score_steps=[(0.35, new)] if new else [])

    def fail(self, k, f):
        """contestant collapses later: label (e.g. DAY 3) + pose, score drops"""
        dur = self.d(1.2); p = f["pose"]
        def s(c, t):
            push(c, t, dur, 1.0, 1.05, 540, 1100)
            if p.startswith(("jkf_", "skf_", "gf_")): face_auto(c, p, t, f"fa{k}")
            else: ground(c, 1720); place(c, p, t, f"fa{k}", 1150, feet=1720); sweat(c, 540, 820, t, 3)
            tag(c, f["label"], t - 0.1)
        self.add(dur, s, [("sad_ding", 0.3)], score_steps=[(0.45, f["score"])])

    # ------------------------------------------------------------ the plan arc
    def plan(self):
        P = self.r["plan"]; B = self.body_map(); girl = self.girl_judge(); wk = P.get("walk", "skinny")
        # he walks in next to the judge, score drops when he stops
        dur = self.d(1.6)
        def s(c, t):
            push(c, t, dur, 1.0, 1.04, 540, 1200)
            u = ease_out(t / 0.8); x = 1250 - 460 * u
            right = walk_frame(wk, t, 10) if t < 0.8 else P["pose"]
            self.two(c, t, "pw", B["meh"], None)
            c.save(); boil(c, t, "pwR"); draw_pose(c, right, x, 1720, fit(right, 1000, 560), flip=(t < 0.8)); c.restore()
            tag(c, P["tag"], t - 0.2)
        self.add(dur, s, [("pop", 0.0, {"pitch": 1.1}), ("sad_ding", 0.85)], score_steps=[(0.85, P["score"])])
        self.judge(9, "no")
        if P.get("mock"):
            dm = self.d(1.2); mk = P["mock"]
            def m(c, t):
                push(c, t, dm, 1.0, 1.06, 540, 1200)
                if mk.startswith(("jkf_", "skf_", "gf_")): face_auto(c, mk, t, "mo")
                else:
                    hop = 1 + 0.05 * abs(math.sin(t * 14))                   # laughing bounce
                    self.two(c, t, "mo", mk, "sk_facepalm" if t > 0.35 else P["pose"], hl=1100, sl=hop)
                    if t > 0.1: word(c, "HAHA", 300, 640, 110, t - 0.1, rot=-0.12)
            self.add(dm, m, [("pop", 0.0, {"pitch": 0.7}), ("mumble", 0.1, {"n_syll": 4, "pitch": 0.8})], score_steps=[])
        # lock in
        def lf(c, t):
            burst_bg(c, t, 540, 1150); c.save()
            if t < 0.15: shake(c, t, 14)
            push(c, t, 0.6, 1.1, 1.0, 540, 1200); face_auto(c, P["lockin"], t, "lk"); c.restore(); flash(c, t, 0.08)
        self.add(0.6, lf, [("thud", 0.0), ("sparkle", 0.05)])
        for i, (p, label) in enumerate(P["montage"]):
            if p == "FALL":                                                  # treadmill fail: tread0..3, he flies off
                def fs(c, t, label=label):
                    fr = 0 if t < 0.3 else 1 if t < 0.5 else 2 if t < 0.7 else 3
                    c.save()
                    if 0.7 < t < 0.9: shake(c, t, 16)
                    push(c, t, 1.1, 1.0, 1.08, 540, 1300); place(c, f"tread{fr}", t, "fall", 1200, feet=1820); c.restore()
                    if t > 0.75: dizzy_stars(c, 380, 1150, t)
                    hand(c, label, 290, 150, seed=5, t=t)
                self.add(1.1, fs, [("whoosh", 0.45, {"d": 0.3}), ("thud", 0.7), ("boing", 0.8)])
                continue
            dur = 1.2 if i == 0 else 0.6
            def ms(c, t, p=p, label=label, i=i, dur=dur):
                if i == 0: push(c, t, dur, 1.0, 1.12, 540, 900)
                else: push(c, t, dur, 1.06, 1.0)
                place(c, p, t, f"mt{i}", 1350 if i else 1500, feet=1820 if i else 1920)
                if p == "skinny_struggle": sweat(c, 540, 700, t)
                sc = pop(t + 0.05, 0.2); c.save(); c.translate(W / 2, 250); c.scale(sc, sc); c.translate(-W / 2, -250)
                hand(c, label, 290, 150, seed=5, t=t); c.restore()
                if i: flash(c, t, 0.08)
            snd = [("click", x * 0.13, {"seed": x % 4}) for x in range(8)] if i == 0 else [("whoosh", 0.0, {"d": 0.2})]
            self.add(dur, ms, snd)
        final_day = P.get("final_day", "DAY 365")
        def wh(c, t):
            c.set_source_rgb(1, 1, 1); c.paint(); sc = pop(t, 0.22); c.save(); c.translate(W / 2, 960); c.scale(sc, sc); c.translate(-W / 2, -960)
            hand(c, final_day, 1010, 170, seed=6, t=t); c.restore()
        self.add(0.4, wh, [("whoosh", 0.0, {"d": 0.35})])
        # the new him walks in, the judge does a double take
        dw = 1.5
        def jw(c, t):
            push(c, t, dw, 1.0, 1.05, 540, 1200)
            u = ease_out(t / 0.9); x = 1300 - 520 * u
            jp = B["meh"] if t < 0.8 else B.get("wow", B["meh"])
            sq = 1 + 0.09 * max(0, 1 - abs(t - 0.83) / 0.12)
            c.save()
            if 0.8 < t < 0.95: shake(c, t, 10)
            self.two(c, t, "jw", jp, None, sl=sq)
            nm = walk_frame("jacked", t, 9) if t < 0.9 else "jacked_stand"
            boil(c, t, "jwR"); draw_pose(c, nm, x, 1720, fit(nm, 1150, 600), flip=(t < 0.9)); c.restore()
            if t > 0.8: word(c, "!!", 290, 760, 150, t - 0.8, rot=-0.1)
        self.add(dw, jw, [("whoosh", 0.0, {"d": 0.4}), ("boing", 0.8)], score_steps=[])
        # reveal: score climbs past 10
        ladder = P.get("ladder", ["6/10", "9/10", "10/10"]) + [P["final"]]; ts = [0.0, 0.3, 0.55, 0.85]   # starts at once: no stale low score on the reveal
        dur = 2.0; bx = 540 + self.rng.uniform(-50, 50)
        def rv(c, t):
            burst_bg(c, t, bx, 760); c.save()
            if t < 0.25 or 0.85 < t < 1.05: shake(c, t, 20)
            push(c, t, dur, 1.12, 1.0, 540, 900); big(c, P["reveal"], 540, 450, 1700, t, "rv"); c.restore()
            sparkles(c, t, 540, 800, 420, 10, 64); flash(c, t, 0.15)
        self.add(dur, rv, [("boing", 0.0), ("sparkle", 0.0)] + [("ding", a, {"pitch": 1 + 0.17 * i}) for i, a in enumerate(ts)] + [("thud", 0.85)],
                 score_steps=list(zip(ts, ladder)))
        self.judge(10, "love")
        if girl:                                                             # she runs over and hugs him
            dh = 1.4
            def hg(c, t):
                push(c, t, dh, 1.0, 1.06, 540, 1100); ground(c, 1720)
                if t < 0.55:
                    x = -150 + 520 * ease_out(t / 0.55)
                    c.save(); boil(c, t, "hgL"); draw_pose(c, walk_frame("ex", t, 14), x, 1720, 980); c.restore()
                    c.save(); boil(c, t, "hgR"); draw_pose(c, "jacked_stand", 690, 1720, 1150); c.restore()
                else:
                    sq = 1 + 0.07 * max(0, 1 - abs(t - 0.6) / 0.12)
                    big(c, "fl_hug", 560, 1720 - 1250 * sq, 1250 * sq, t, "hg")
                    hearts(c, 560, 900, t - 0.55, 9, 380)
            self.add(dh, hg, [("whoosh", 0.0, {"d": 0.3}), ("pop", 0.55, {"pitch": 1.4}), ("sparkle", 0.6, {"seed": 4})])
        # the others break down
        L = P.get("losers", ["jk_headgrab", "jk_knees"])
        dl = self.d(1.2)
        def lo(c, t):
            push(c, t, dl, 1.0, 1.05, 540, 1200)
            if t < 0.2: shake(c, t, 10)
            self.two(c, t, "lo", L[0], L[1] if len(L) > 1 else None, hl=1050, hr=1050)
            sweat(c, 290, 900, t, 3)
        self.add(dl, lo, [("boing", 0.0), ("sad_ding", 0.4)])
        if girl and P.get("ko", True):
            dk = 1.1
            def ko(c, t):
                push(c, t, dk, 1.06, 1.0, 540, 1300); ground(c, 1720)
                fall = ease_out(min(1, t / 0.25)); c.save()
                if 0.22 < t < 0.4: shake(c, t, 14)
                big(c, "fl_ko", 540, 1720 - 560, 560, t, "ko"); c.restore()
                dizzy_stars(c, 330, 1240, t)
                hand(c, "*faints*", 600, 120, seed=7, t=t)
            self.add(dk, ko, [("thud", 0.2), ("wahwah", 0.3, {"n_syll": 3, "pitch": 0.8})])

    def end(self):
        E = self.r.get("end", {}); lines = E.get("lines", ["HE JUST", "HAD A PLAN"]); p = E.get("pose", "sk_point")
        def s(c, t):
            ground(c, 1820); big(c, p, 540, 880, 940, t, "en")
            for i, l in enumerate(lines): hand(c, l, 230 + i * 160, 140, t=t, seed=3 + i)
            a = pop(t - 0.3); c.save(); c.translate(540, 600); c.scale(a, a); icon(c, -330, -90, 180)
            c.select_font_face(FONT_BADGE); c.set_font_size(136); c.set_source_rgb(*INK); c.move_to(-125, 48); c.show_text("Orbiont"); c.restore()
            if t > 0.5:
                c.select_font_face(FONT_HAND, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD); c.set_font_size(58)
                txt = "free AI planner - orbiontapp.com"; e = c.text_extents(txt); c.move_to(W / 2 - e.x_advance / 2, 790); c.set_source_rgb(*INK); c.show_text(txt)
        self.add(2.4, s, [("pop", 0.15), ("ding", 0.5)])

    def build(self):
        self.title()
        for k, who in enumerate(self.r["contestants"]):
            self.enter(k, who); self.hit(k, who)
            sc = who["scores"]; other = who.get("stand", who["pose"] if who.get("enter") != "car" else who["hit"]["pose"])
            self.judge(k, who.get("judge", "meh"), sc[-1] if len(sc) > 1 and who["hit"].get("fx") != "money" else None, other=loopname(other, 0))
            if who.get("fail"): self.fail(k, who["fail"])
        self.plan(); self.end()
        return self

# ================================================================ random recipes
GOOD = {   # things that score high at first
    "LOOKS": dict(enter="jwalk", pose="jacked_shades", hit=dict(pose="jacked_flex", fx="burst")),
    "MONEY": dict(enter="car", pose="car_jacked", hit=dict(pose="jacked_shades", fx="money")),
    "MOTIVATION": dict(enter="run", pose="jk_run", hit=dict(pose="jacked_curl", fx="speed"), fail=dict(label="DAY 3", pose="jacked_bar")),
    "TALENT": dict(enter="slide", pose="jacked_crossed", hit=dict(pose="jk_backflex", fx="sparkle"), fail=dict(label="DAY 30", pose="jacked_phone")),
    "CONFIDENCE": dict(enter="jwalk", pose="jk_lowcross", hit=dict(pose="jacked_shades", fx="sparkle")),
    "GYM SELFIES": dict(enter="slide", pose="jacked_phone", hit=dict(pose="jk_backflex", fx="burst"), fail=dict(label="NO RESULTS", pose="jk_headgrab")),
    "HYPE": dict(enter="run", pose="jk_run", hit=dict(pose="jk_laughpoint", fx="burst"), fail=dict(label="DAY 2", pose="jk_knees")),
}
BAD = {    # things that score low
    "SLEEPING IN": dict(enter="slide", pose="skinny_bed", hit=dict(pose="skinny_alarm*", fx="burst")),
    "SCROLLING": dict(enter="slide", pose="skinny_couch", hit=dict(pose="skinny_chips", fx="speed")),
    "ALL-NIGHTERS": dict(enter="slide", pose="skinny_desk_night", hit=dict(pose="skinny_cry*", fx="burst")),
    "OVERTHINKING": dict(enter="walk", pose="skinny_shocked", hit=dict(pose="skinny_horror", fx="speed")),
    "EXCUSES": dict(enter="walk", pose="sk_facepalm", hit=dict(pose="skinny_struggle", fx="burst")),
}
JUDGES = [
    {"meh": "gf_eyeroll", "wow": "gf_shocked", "no": "gf_disgust", "love": "gf_love"},
    {"meh": "gf_eyeroll", "wow": "gf_shocked", "no": "gf_laughpoint", "love": "gf_blush"},
    {"meh": "jkf_shades", "wow": "jkf_scream", "no": "jkf_laugh", "love": "jkf_love"},
    {"meh": "jkf_jealous", "wow": "jkf_scream", "no": "jkf_laugh", "love": "jkf_love"},
]
LABELS = ["ATTRACTION", "RESULTS", "YOUR FUTURE", "AURA", "GLOW-UP", "RESPECT"]
PLAN_MONTAGE = ["skinny_dumbbell", "tread*", "sk_run", "skinny_desk_night", "skinny_struggle"]
ENDS = [["HE JUST", "HAD A PLAN"], ["SAME GUY.", "DIFFERENT PLAN."], ["MOTIVATION FADES.", "A PLAN DOESN'T."],
        ["NO TALENT.", "JUST A PLAN."], ["START TODAY.", "NOT MONDAY."]]

NICHE_GOOD = {"gym": ["LOOKS", "GYM SELFIES", "MOTIVATION", "HYPE", "CONFIDENCE"], "winterarc": ["MOTIVATION", "HYPE", "TALENT", "CONFIDENCE"]}
NICHE_BAD = {"gym": ["SLEEPING IN", "EXCUSES"], "winterarc": ["SLEEPING IN", "SCROLLING", "EXCUSES", "OVERTHINKING"]}

def random_recipe(seed, niche="main"):
    r = random.Random(seed); n_good = r.choice((1, 2))
    G = NICHE_GOOD.get(niche, sorted(GOOD)); B = NICHE_BAD.get(niche, sorted(BAD))
    picks = r.sample(G, n_good) + r.sample(B, 2 - n_good)
    r.shuffle(picks); judge = r.choice(JUDGES); contestants = []
    for name in picks:
        base = dict(GOOD.get(name) or BAD[name]); good = name in GOOD
        a = r.randint(6, 9) if good else r.randint(2, 4); b = min(10, a + r.randint(0, 2)) if good else max(1, a - r.randint(1, 2))
        c = {"tag": name, "enter": base["enter"], "pose": base["pose"], "hit": base["hit"], "scores": [f"{a}/10", f"{b}/10"],
             "judge": ("wow" if b >= 8 else "meh") if good else "meh"}
        if base.get("fail") and r.random() < 0.35: c["fail"] = dict(base["fail"], score=f"{r.randint(2, 4)}/10")
        contestants.append(c)
    days = [r.randint(a, b) for a, b in ((3, 14), (20, 60), (75, 150), (170, 280))]
    mont = [["skinny_lockin*", "DAY 1"], ["FALL", "DAY 2"]] + [[p, f"DAY {d}"] for p, d in zip(r.sample(PLAN_MONTAGE, 2), days[1:])]   # 4 days: shorter video
    fin = r.choice(["11/10", "12/10", "100/10"])
    if niche == "winterarc": fin_day = "DAY 90"
    return {"title": [picks[0], f"vs {picks[1]}", "vs A PLAN"], "label": "WINTER ARC" if niche == "winterarc" else r.choice(LABELS), "seed": seed, "judge": judge,
            "contestants": contestants,
            "plan": {"tag": "A PLAN", "pose": r.choice(["skinny_blank", "sk_hips", "skinny_proud"]), "score": f"{r.randint(1, 3)}/10",
                     "mock": "jk_laughpoint", "lockin": "skf_lockin", "montage": mont,
                     "final_day": "DAY 90" if niche == "winterarc" else f"DAY {r.choice([180, 365, 400])}", "reveal": "jacked_flex", "hero": r.choice(["jk_lowcross", "jk_backflex"]),
                     "final": fin, "losers": r.sample(["jk_headgrab", "jk_knees", "jacked_reaction"], 1)},
            "end": {"lines": r.choice(ENDS), "pose": r.choice(["sk_point", "sk_hips", "sk_jump"])}}

def render_recipe(path, out, stills=None, seed=None):
    if path.startswith("random"):
        recipe = random_recipe(seed if seed is not None else random.randrange(1, 10**6))
        json.dump(recipe, open(out[:-4] + "_recipe.json", "w"), indent=1)     # keep what was made
    else: recipe = json.load(open(path))
    v = Video(recipe, seed).build()
    total = sum(d for _, d in v.shots)
    if stills: render(v.shots, out, stills=stills); return total, len(v.shots)
    silent = out[:-4] + "_silent.mp4"; render(v.shots, silent)
    tr = Track(total)
    for name, at, kw in v.sfx: tr.add(name, at, gain=0.8, **kw)
    tr.mux(silent, out); os.remove(silent)
    return total, len(v.shots)

if __name__ == "__main__":
    args = [a for a in sys.argv[1:]]; seed = None
    if "--seed" in args: i = args.index("--seed"); seed = int(args[i + 1]); del args[i:i + 2]
    recipe, out = args[0], args[1]; stills = [float(x) for x in args[2:]]
    total, n = render_recipe(recipe, out, stills or None, seed)
    print(f"{out}: {total:.1f}s, {n} shots")
