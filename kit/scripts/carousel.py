"""Instagram carousels (4:5, 1080x1350 JPEG, 5-8 slides). Reuses every pose, the skeleton guy in any pose, and any
image dropped into kit/assets/carousel/ (new images are picked up automatically; name them with a mood word:
sad_..., win_..., gym_..., funny_... so the picker knows where they fit).

  python carousel.py OUT_DIR --seed N --niche main|gym|winterarc [--kind list|types|rank]
  -> OUT_DIR/1.jpg ... N.jpg and prints {"slides": N, "title": ..., "caption": ..., "kind": ...}
"""
import sys, os, json, random, math, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cairo
from kit import draw_pose, FONT_HAND, FONT_BADGE, INK, POSES
import gen, rig
from gen import fit, hand

W, H = 1080, 1350
BG = {"main": (0.96, 0.90, 0.86), "gym": (0.90, 0.93, 0.97), "winterarc": (0.88, 0.93, 0.98)}
HANDLE = {"main": "@orbiontapp", "gym": "@orbiont.gym", "winterarc": "@orbiont.winterarc"}
EXTRA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "carousel")

# image moods -> poses (kit poses, skeleton poses "rig:<pose>:<face>", and dropped-in images "img:<file>")
BAD = ["skinny_alarm0", "skinny_bed", "skinny_couch", "skinny_chips", "skinny_cry0", "sk_facepalm", "skinny_struggle", "skinny_horror",
       "rig:sad:sad", "rig:facepalm:sad", "rig:shrug:neutral"]
GOOD = ["skinny_lockin0", "skinny_proud", "skinny_dumbbell", "sk_run", "sk_hips", "sk_jump", "skinny_desk_night", "jacked_flex", "jacked_shades",
        "jacked_crossed", "jk_backflex", "rig:cheer:happy", "rig:hips:smug", "rig:flex:lockin", "rig:point:smug"]
GYM = ["skinny_dumbbell", "squat0", "tread0", "jacked_curl", "jacked_bar", "jacked_flex", "rig:flex:lockin", "skinny_struggle"]
FUNNY = ["jk_laughpoint", "skinny_shocked", "skinny_smug", "rig:laugh:laugh", "skinny_wipe", "jk_headgrab"]

def extra(mood):
    return ["img:" + os.path.basename(f) for f in glob.glob(os.path.join(EXTRA, "*.png")) + glob.glob(os.path.join(EXTRA, "*.jpg"))
            if os.path.basename(f).lower().startswith(mood)]
def pool(mood):
    base = {"bad": BAD, "good": GOOD, "gym": GYM, "funny": FUNNY}[mood]
    return [p for p in base if p.startswith(("rig:", "img:")) or os.path.exists(os.path.join(POSES, p + ".png"))] + extra({"bad": "sad", "good": "win"}.get(mood, mood))

LISTS = {
    "main": [("5 SIGNS YOU NEED A PLAN", "bad", ["you snooze 9 alarms", "\"diet starts monday\" (3rd monday)", "your to-do list has a to-do list",
              "you plan to plan tomorrow", "bed rotting counts as rest", "you watch productivity videos instead"]),
             ("THINGS PEOPLE WITH A PLAN DO", "good", ["done by 9am. every day.", "phone stays in the other room", "one small move. daily.",
              "they don't wait for monday", "boring days, big results", "they write it down"])],
    "gym": [("5 SIGNS YOU SKIP LEG DAY", "bad", ["stairs are your enemy", "\"i'll do legs tomorrow\"", "chicken legs, bear chest",
             "you only train mirror muscles", "your gym bag lives in the car", "you watch gym reels on the couch"]),
            ("GYM RULES NOBODY TELLS YOU", "gym", ["consistency beats motivation", "track every lift", "sleep is a supplement",
             "same plan for 12 weeks", "leg day is not optional", "progress pics every sunday"])],
    "winterarc": [("WINTER ARC RULES", "good", ["wake up before the sun", "train 4x a week. no excuses.", "no sugar on weekdays",
                   "read 10 pages a day", "phone off at 10pm", "track everything", "tell nobody. show them in spring."]),
                  ("SIGNS YOU'RE NOT IN YOUR WINTER ARC", "bad", ["you're still \"getting ready\"", "5 more minutes (x9)",
                   "you skipped day 2", "\"it's too cold for the gym\"", "you're watching other people's winter arc"])]}
RANKS = [("BRONZE", "no plan, just vibes", "bad"), ("SILVER", "has a plan. doesn't open it.", "bad"), ("GOLD", "shows up 3x a week", "gym"),
         ("DIAMOND", "done by 9am. daily.", "good"), ("LEGEND", "doesn't need motivation", "good")]

def _bg(c, niche):
    c.set_source_rgb(*BG.get(niche, BG["main"])); c.paint()

def _text(c, txt, cy, size, col=INK, font=FONT_HAND, outline=True, maxw=W - 120):
    c.save(); c.select_font_face(font, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD); c.set_font_size(size)
    words = txt.split(); lines = [txt]
    if c.text_extents(txt).x_advance > maxw and len(words) > 1:       # wrap to 2-3 balanced lines
        n = 2 if c.text_extents(txt).x_advance < maxw * 1.8 else 3; per = math.ceil(len(words) / n)
        lines = [" ".join(words[i:i + per]) for i in range(0, len(words), per)]
    for j, ln in enumerate(lines):
        e = c.text_extents(ln); k = min(1, maxw / e.x_advance); y = cy + (j - (len(lines) - 1) / 2) * size * 1.12
        c.save(); c.translate(W / 2, y); c.scale(k, k); c.move_to(-e.x_advance / 2, size * 0.35); c.text_path(ln)
        if outline: c.set_source_rgb(1, 1, 1); c.set_line_width(size * 0.16); c.set_line_join(cairo.LINE_JOIN_ROUND); c.stroke_preserve()
        c.set_source_rgb(*col); c.fill(); c.restore()
    c.restore()

def _image(c, p, cx, feet, hmax, wmax=900):
    if p.startswith("rig:"):
        _, pose, face = p.split(":"); rig.draw_real(c, cx, feet, hmax * 0.95, rig.POSES.get(pose, {}), face, 0.5); return
    if p.startswith("img:"):
        s = cairo.ImageSurface.create_from_png(os.path.join(EXTRA, p[4:])) if p.endswith(".png") else None
        if s is None: return
        k = min(hmax / s.get_height(), wmax / s.get_width()); c.save(); c.translate(cx - s.get_width() * k / 2, feet - s.get_height() * k)
        c.scale(k, k); c.set_source_surface(s, 0, 0); c.paint(); c.restore(); return
    draw_pose(c, p, cx, feet, fit(p, hmax, wmax))

def _chrome(c, i, n, niche):
    c.save(); c.select_font_face(FONT_HAND, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD); c.set_font_size(30); c.set_source_rgb(*INK)
    c.move_to(40, H - 36); c.show_text(HANDLE.get(niche, "@orbiontapp"))
    t = f"{i}/{n}"; e = c.text_extents(t); c.move_to(W - 40 - e.x_advance, H - 36); c.show_text(t); c.restore()

def build(seed, niche="main", kind=None):
    rng = random.Random(seed); kind = kind or rng.choice(["list", "list", "types", "rank"]); slides = []
    if kind == "list":
        title, mood, items = rng.choice(LISTS.get(niche, LISTS["main"])); items = rng.sample(items, min(5, len(items)))
        slides.append(("title", title, rng.choice(pool(mood))))
        for k, it in enumerate(items, 1): slides.append(("item", f"{k}. {it}", rng.choice(pool(mood if rng.random() < 0.75 else "funny"))))
    elif kind == "types":
        title = {"gym": "2 TYPES OF GYM PEOPLE", "winterarc": "2 TYPES OF PEOPLE THIS WINTER"}.get(niche, "2 TYPES OF PEOPLE")
        import moves; pairs = rng.sample(moves.PAIRS if hasattr(moves, "PAIRS") else [], 0)
        lines = [("snoozed 9 alarms", "6am. dressed. scary."), ("watching gym reels", "actually training"), ("\"diet starts monday\"", "meal prepped"),
                 ("panic at 2am", "done by 9"), ("\"i'll start tomorrow\"", "started yesterday"), ("bed rotting", "touched grass")]
        slides.append(("title", title, rng.choice(pool("funny"))))
        for a, b in rng.sample(lines, 4): slides.append(("pair", (a, b), (rng.choice(pool("bad")), rng.choice(pool("good")))))
    else:
        title = "RANK YOURSELF HONESTLY"; slides.append(("title", title, rng.choice(pool("funny"))))
        for name, line, mood in RANKS: slides.append(("rank", (name, line), rng.choice(pool(mood))))
    slides.append(("cta", rng.choice(["SAVE THIS FOR MONDAY.", "SEND THIS TO YOUR GYM BRO.", "WHICH ONE ARE YOU? COMMENT."]), None))
    return kind, title, slides

def render(out, seed, niche="main", kind=None):
    os.makedirs(out, exist_ok=True); kind, title, slides = build(seed, niche, kind); n = len(slides)
    for i, (typ, txt, img) in enumerate(slides, 1):
        s = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H); c = cairo.Context(s); _bg(c, niche)
        if typ == "title":
            _text(c, txt, 190, 100, font=FONT_BADGE); _image(c, img, W / 2, 1190, 740); _text(c, "swipe for more >>", 1255, 46)
        elif typ == "item":
            _text(c, txt, 200, 84); _image(c, img, W / 2, 1230, 900)
        elif typ == "pair":
            a, b = txt; ia, ib = img
            for half, (lab, cap, im, col) in enumerate((("NO PLAN", a, ia, (0.93, 0.84, 0.82)), ("HAS A PLAN", b, ib, (0.86, 0.92, 0.84)))):
                y0 = half * H / 2; c.save(); c.rectangle(0, y0, W, H / 2); c.clip(); c.set_source_rgb(*col); c.paint()
                _text(c, lab, y0 + 70, 64, font=FONT_BADGE); _image(c, im, W / 2, y0 + 560, 430); _text(c, cap, y0 + 615, 54); c.restore()
            c.set_source_rgb(*INK); c.set_line_width(8); c.move_to(0, H / 2); c.line_to(W, H / 2); c.stroke()
        elif typ == "rank":
            name, line = txt; _text(c, name, 170, 120, font=FONT_BADGE); _text(c, line, 300, 64); _image(c, img, W / 2, 1230, 820)
        else:
            _text(c, txt, 420, 96, font=FONT_BADGE); _text(c, "plan yours free:", 640, 60); _text(c, "orbiontapp.com", 740, 84, font=FONT_BADGE)
            _image(c, "rig:point:smug", W / 2, 1230, 420)
        _chrome(c, i, n, niche)
        from PIL import Image
        buf = bytes(s.get_data()); im = Image.frombuffer("RGBA", (W, H), buf, "raw", "BGRA", 0, 1).convert("RGB")
        im.save(os.path.join(out, f"{i}.jpg"), quality=90)
    tags = {"gym": "#gym #gymtok #glowup #fitness", "winterarc": "#winterarc #discipline #lockin #glowup"}.get(niche, "#discipline #productivity #glowup #selfimprovement")
    cap = f"{title.capitalize()} 👇 which one are you?\n{tags}\nPlan yours free: orbiontapp.com"
    return {"slides": n, "title": title.capitalize(), "caption": cap, "kind": kind}

if __name__ == "__main__":
    a = sys.argv[1:]; out = a[0]; seed = int(a[a.index("--seed") + 1]) if "--seed" in a else random.randrange(99999)
    niche = a[a.index("--niche") + 1] if "--niche" in a else "main"; kind = a[a.index("--kind") + 1] if "--kind" in a else None
    print(json.dumps(render(out, seed, niche, kind)))
