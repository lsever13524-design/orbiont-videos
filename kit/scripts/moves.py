"""Orbiont MOVE LIBRARY: reusable beats the video machine combines into videos.

Every move is a method on Reel that appends one shot (picture + sounds). Moves are registered in MOVES
with a category and a one-line description, so a planner (or the brain) can pick them by category.

    from moves import Reel, MOVES, FORMATS, make_random
    r = Reel({"label": None}, seed=3)
    r.enter_drop("skinny_proud", tag="ME"); r.react_double_take("ex_crossed", "ex_shocked", "jacked_stand")
    r.render("out.mp4")

Formats (FORMATS) are small scripts that pick moves + topics at random:
    vs_rating, two_types, pov_story, expectation_reality
    python scripts/moves.py random out.mp4 [--seed N] [--format two_types]
    python scripts/moves.py preview out.mp4        one labelled clip of every move
"""
import sys, os, math, random, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen
from gen import *          # Video, helpers (big, place, fit, face_auto, push, hand, word, tag, speed_lines, ...)

FLOOR = 1780
MOVES = {}
NICHE = "main"           # main | gym | winterarc (set by make_random)

def snow(c, t, n=70):
    """falling snow overlay for the Winter Arc niche"""
    for i in range(n):
        r = random.Random(i * 31); sp = r.uniform(120, 260); x0 = r.uniform(0, W); ph = r.uniform(0, H)
        y = (ph + t * sp) % (H + 40) - 20; x = x0 + math.sin(t * r.uniform(0.6, 1.4) + i) * 30; rad = r.uniform(4, 11)
        c.new_path(); c.arc(x, y, rad, 0, 6.29); c.set_source_rgba(1, 1, 1, 0.85); c.fill()
def move(category, desc):
    def deco(fn):
        MOVES[fn.__name__] = (category, desc); return fn
    return deco

def dust(c, x, y, t, n=7):
    """landing dust puffs"""
    if t < 0 or t > 0.5: return
    u = t / 0.5
    for i in range(n):
        r = random.Random(i * 7); s = (-1) ** i
        px = x + s * (60 + 220 * u * r.uniform(0.6, 1.2)); py = y - 30 * u * r.uniform(0.5, 1.5)
        c.new_path(); c.arc(px, py, 26 + 40 * u, 0, 6.29); c.set_source_rgba(1, 1, 1, 0.9 * (1 - u)); c.fill_preserve()
        c.set_source_rgba(*INK, 0.6 * (1 - u)); c.set_line_width(4); c.stroke()

def head_point(name, x, feet, h):
    """approx head centre of a drawn pose (for punch-in zooms)"""
    s = pose(name); k = h / s.get_height(); return x, feet - h + s.get_height() * 0.16 * k

class Reel(Video):
    def __init__(self, recipe=None, seed=1):
        recipe = dict(recipe or {}); recipe.setdefault("label", None); recipe.setdefault("judge", {"meh": "gf_eyeroll"})
        super().__init__(recipe, seed); self.label = recipe.get("label")

    def add(self, dur, fn, sounds=(), score_steps=None):
        if NICHE == "winterarc":
            base = fn
            def fn(c, t, base=base):
                base(c, t); snow(c, t)
        return super().add(dur, fn, sounds, score_steps)

    def ns(self):                                         # no score unless a label is set
        return [] if self.label else None

    def solo(self, c, t, name, seed, h=1350, x=540, flip=False, sx=1.0, sy=1.0, floor=FLOOR):
        hh = fit(name, h, 900); c.save(); boil(c, t, seed)
        draw_pose(c, loopname(name, t), x, floor, hh, flip=flip, sx=sx, sy=sy); c.restore()

    # ============================================================ ENTRANCES
    @move("entrance", "slides in fast from the side with speed lines")
    def enter_slide(self, p, tag_text=None, dur=1.0):
        side = self.rng.choice((-1, 1)); z = self.rpush()
        def s(c, t):
            push(c, t, dur, *z)
            if t < 0.4: speed_lines(c, t, dirx=side)
            x = 540 - side * 800 * (1 - ease_out(t / 0.4)); ground(c, FLOOR); self.solo(c, t, p, "es", x=x)
            if tag_text: tag(c, tag_text, t - 0.3)
        self.add(dur, s, [("whoosh", 0.0)], self.ns())

    @move("entrance", "walks in with a real walk cycle (skinny / jacked / ex) and stops in a pose")
    def enter_walk(self, who, p, tag_text=None, dur=1.3):
        def s(c, t):
            push(c, t, dur, 1.0, 1.05, 540, 1200); ground(c, FLOOR)
            x = 1250 - 710 * ease_out(t / 0.8); nm = walk_frame(who, t, 9) if t < 0.8 else p
            self.solo(c, t, nm, "ew", x=x, flip=t < 0.8, h=1350 if who != "skinny" else 1250)
            if tag_text: tag(c, tag_text, t - 0.3)
        self.add(dur, s, [("whoosh", 0.0, {"d": 0.3}), ("pop", 0.8)], self.ns())

    @move("entrance", "drops in from the sky, squashes on landing with dust")
    def enter_drop(self, p, tag_text=None, dur=1.2):
        def s(c, t):
            ground(c, FLOOR); u = min(1, t / 0.4); y = -1600 + (FLOOR + 1600) * u * u
            land = t - 0.4; sq = 1 - 0.18 * max(0, 1 - abs(land - 0.05) / 0.12) if land > 0 else 1
            c.save()
            if 0.4 < t < 0.55: shake(c, t, 16)
            self.solo(c, t, p, "ed", floor=min(y, FLOOR), sx=1 / sq, sy=sq); c.restore()
            dust(c, 540, FLOOR, land)
            if tag_text: tag(c, tag_text, t - 0.5)
        self.add(dur, s, [("whoosh", 0.0, {"d": 0.4, "up": False}), ("thud", 0.4), ("boing", 0.45)], self.ns())

    @move("entrance", "peeks in from the edge of the frame, then pops into the middle")
    def enter_peek(self, p, tag_text=None, dur=1.4):
        def s(c, t):
            ground(c, FLOOR)
            if t < 0.7: x = W + 120 - 260 * ease_out(t / 0.3); rot = -0.25
            else: x = W + 140 - (W + 140 - 540) * ease_out((t - 0.7) / 0.2); rot = 0
            c.save(); c.translate(x, FLOOR); c.rotate(rot); c.translate(-x, -FLOOR); self.solo(c, t, p, "ep", x=x); c.restore()
            if 0.25 < t < 0.7: word(c, "?", 760, 700, 140, t - 0.25)
            if tag_text: tag(c, tag_text, t - 0.9)
        self.add(dur, s, [("pop", 0.25, {"pitch": 1.4}), ("whoosh", 0.7, {"d": 0.2})], self.ns())

    @move("entrance", "runs straight at the camera with zoom lines")
    def enter_run(self, p, tag_text=None, dur=1.1):
        def s(c, t):
            radial_lines(c, t); u = ease_out(t / 0.6); h = 700 + 1000 * u
            big(c, p, 540, 1700 - h, h, t, "er")
            if tag_text: tag(c, tag_text, t - 0.45)
        self.add(dur, s, [("whoosh", 0.0, {"d": 0.6}), ("thud", 0.6)], self.ns())

    @move("entrance", "drives in by car and screeches to a stop")
    def enter_car(self, tag_text=None, dur=1.2, p="car_jacked"):
        def s(c, t):
            speed_lines(c, t, 600, 1500, 34, -1); x = -500 + 1040 * ease_out(t / 0.42); c.save()
            if 0.42 < t < 0.6: shake(c, t, 12)
            big(c, p, x, 820, 640, t, "ec"); c.restore()
            if tag_text: tag(c, tag_text, t - 0.45)
        self.add(dur, s, [("whoosh", 0.0, {"d": 0.5}), ("thud", 0.42)], self.ns())

    # ============================================================ REACTIONS (two characters)
    @move("reaction", "left character does a double take at the right one (!!)")
    def react_double_take(self, before, after, other, dur=1.2):
        def s(c, t):
            push(c, t, dur, 1.0, 1.05, 540, 1200); sq = 1 + 0.09 * max(0, 1 - abs(t - 0.45) / 0.12)
            c.save()
            if 0.42 < t < 0.55: shake(c, t, 10)
            self.two(c, t, "dt", before if t < 0.42 else after, other, sl=sq); c.restore()
            if t > 0.42: word(c, "!!", 290, 700, 150, t - 0.42, rot=-0.1)
        self.add(dur, s, [("boing", 0.42)], self.ns())

    @move("rig", "the REAL skinny guy on a skeleton does an action: wave|laugh|point|cheer|shrug|facepalm|sad|flex|hips (optional walk-in)")
    def rig_act(self, action="laugh", face=None, enter=False, dur=1.5, label=None):
        import rig
        face = face or {"laugh": "laugh", "cheer": "happy", "wave": "happy", "point": "smug", "sad": "sad", "facepalm": "sad",
                        "shrug": "neutral", "flex": "lockin", "hips": "smug"}.get(action, "neutral")
        walk = 0.9 if enter else 0.0
        def s(c, t):
            x = 540
            if t < walk:
                pose = rig.WALK(t); x = -260 + 800 * rig.ease(t / walk); f = "neutral"
            else:
                u = t - walk; pose = rig.lerp_pose(rig.WALK(walk) if enter else {}, rig.POSES.get(action, {}), rig.ease(u / 0.28)); f = face
                if action == "wave": pose["r_el"] += math.sin(u * 13) * 30
                if action == "laugh": pose["bob"] -= abs(math.sin(u * 15)) * 16; pose["torso"] += math.sin(u * 15) * 3
                if action == "cheer": pose["bob"] -= abs(math.sin(u * 8)) * 70
                if action == "facepalm": pose["head"] += math.sin(u * 9) * 5
                if action == "sad": pose["bob"] += min(1, u) * 10
                if action == "point": pose["r_sh"] += math.sin(min(1, u * 3) * math.pi) * 6
            rig.draw_real(c, x, 1820, 1300, pose, f, t, talk=(action == "laugh"))
            if label:   # caption on top, wrapped to 2 lines so it stays big
                w_ = label.split(); h_ = (len(w_) + 1) // 2 if len(label) > 18 else len(w_)
                for j, ln in enumerate([" ".join(w_[:h_]), " ".join(w_[h_:])]):
                    if ln: hand(c, ln, 300 + j * 125, 112, t=t)
            if action == "laugh" and t > walk + 0.15: word(c, "HAHA", 760, 520, 110, t - walk - 0.15, rot=0.12)
        snd = {"laugh": [("mumble", walk + 0.1, {"n_syll": 4, "pitch": 0.9})], "cheer": [("boing", walk)], "sad": [("sad_ding", walk + 0.2)],
               "wave": [("pop", walk)], "point": [("pop", walk)], "facepalm": [("pop", walk + 0.1, {"pitch": 0.7})]}.get(action, [("pop", walk)])
        self.add(dur + walk, s, snd, self.ns())

    @move("reaction", "one laughs and points (HAHA), the other facepalms")
    def react_laugh_point(self, laugher="jk_laughpoint", target="skinny_blank", target_after="sk_facepalm", dur=1.3):
        def s(c, t):
            push(c, t, dur, 1.0, 1.06, 540, 1200); hop = 1 + 0.05 * abs(math.sin(t * 14))
            self.two(c, t, "lp", laugher, target_after if t > 0.4 else target, hl=1200, sl=hop)
            if t > 0.1: word(c, "HAHA", 300, 600, 110, t - 0.1, rot=-0.12)
        self.add(dur, s, [("pop", 0.0, {"pitch": 0.7}), ("mumble", 0.1, {"n_syll": 4, "pitch": 0.8})], self.ns())

    @move("reaction", "one character walks out of frame, the other is left alone (...)")
    def react_walk_off(self, walker="ex", stays="skinny_blank", dur=1.6):
        def s(c, t):
            push(c, t, dur, 1.0, 1.04, 540, 1200); ground(c, FLOOR)
            x = 300 - 900 * ease(t / 1.1)
            self.solo(c, t, walk_frame(walker, t, 9), "wo", x=x, flip=True, h=1150)
            self.solo(c, t, stays, "wo2", x=790, h=1150)
            if t > 0.9: word(c, "...", 790, 520, 130, t - 0.9)
        self.add(dur, s, [("whoosh", 0.1, {"d": 0.6, "up": False}), ("sad_ding", 0.9)], self.ns())

    @move("reaction", "faints and falls flat with dizzy stars")
    def react_faint(self, p="fl_ko", caption="*faints*", dur=1.2):
        def s(c, t):
            push(c, t, dur, 1.06, 1.0, 540, 1300); ground(c, FLOOR); c.save()
            if 0.2 < t < 0.4: shake(c, t, 14)
            big(c, p, 540, FLOOR - 560, 560, t, "fk"); c.restore(); dizzy_stars(c, 330, FLOOR - 480, t)
            hand(c, caption, 600, 120, seed=7, t=t)
        self.add(dur, s, [("thud", 0.2), ("wahwah", 0.3, {"n_syll": 3, "pitch": 0.8})], self.ns())

    @move("reaction", "two characters break down side by side (sweat, shaking)")
    def react_breakdown(self, left="jk_headgrab", right="jk_knees", dur=1.2):
        def s(c, t):
            push(c, t, dur, 1.0, 1.05, 540, 1200); c.save()
            if t < 0.2: shake(c, t, 10)
            self.two(c, t, "bd", left, right); c.restore(); sweat(c, 290, 860, t, 3)
        self.add(dur, s, [("boing", 0.0), ("sad_ding", 0.4)], self.ns())

    @move("reaction", "dramatic 3-step punch-in zoom on a face (DUN DUN DUN)")
    def react_dramatic_zoom(self, p, dur=1.2):
        x, hy = head_point(p, 540, FLOOR, fit(p, 1350, 900))
        def s(c, t):
            step = 0 if t < 0.3 else 1 if t < 0.6 else 2; z = (1.0, 1.6, 2.6)[step]
            c.save(); zoom_on(c, x, hy + 60 * step, z); ground(c, FLOOR); self.solo(c, t, p, "dz"); c.restore()
            if step: flash(c, t - (0.3 if step == 1 else 0.6), 0.06)
        self.add(dur, s, [("thud", 0.0, {}), ("thud", 0.3), ("thud", 0.6)], self.ns())

    @move("reaction", "close-up face reaction (heart eyes, scream, eye roll...)")
    def react_face(self, f, dur=1.0, hearts_fx=False):
        z = self.rpush()
        def s(c, t):
            c.save(); push(c, t, dur, *z, 540, 900); face_auto(c, f, t, "rf"); c.restore()
            if hearts_fx: hearts(c, 540, 1000, t, 8, 360)
        self.add(dur, s, [("pop", 0.0, {"pitch": 1.2})] + ([("sparkle", 0.05)] if hearts_fx else []), self.ns())

    # ============================================================ INTERACTIONS
    @move("interaction", "girl runs over and hugs him, hearts burst")
    def int_hug(self, him="jacked_stand", dur=1.5):
        def s(c, t):
            push(c, t, dur, 1.0, 1.06, 540, 1100); ground(c, FLOOR)
            if t < 0.55:
                x = -150 + 520 * ease_out(t / 0.55); self.solo(c, t, walk_frame("ex", t, 14), "hgL", x=x, h=1000)
                self.solo(c, t, him, "hgR", x=690, h=1200)
            else:
                sq = 1 + 0.07 * max(0, 1 - abs(t - 0.6) / 0.12); big(c, "fl_hug", 560, FLOOR - 1280 * sq, 1280 * sq, t, "hg")
                hearts(c, 560, 900, t - 0.55, 9, 380)
        self.add(dur, s, [("whoosh", 0.0, {"d": 0.3}), ("pop", 0.55, {"pitch": 1.4}), ("sparkle", 0.6, {"seed": 4})], self.ns())

    @move("interaction", "offers flowers, she crosses her arms and turns away")
    def int_flowers_reject(self, dur=1.8):
        def s(c, t):
            push(c, t, dur, 1.0, 1.05, 540, 1200)
            her = "ex_crossed" if t < 0.6 else "ex_turn"
            self.two(c, t, "fr", her, "fl_offer", flipl=False)
            if 0.15 < t < 0.6: speech(c, ["for you"], 760, 600, t - 0.15, tail=1, size=76)
            if t > 0.65: word(c, "NO.", 290, 640, 140, t - 0.65, rot=0.08)
        self.add(dur, s, [("mumble", 0.15, {"n_syll": 2, "pitch": 0.8}), ("buzz", 0.65, {"d": 0.25})], self.ns())

    @move("interaction", "he says something, she keeps texting and ignores him")
    def int_ignored(self, him="skinny_blank", line="hey", dur=1.6):
        def s(c, t):
            push(c, t, dur, 1.0, 1.05, 540, 1200); self.two(c, t, "ig", "ex_text", him)
            if t > 0.15: speech(c, [line], 790, 560, t - 0.15, tail=1, size=84)
            if t > 0.8: word(c, "...", 290, 560, 120, t - 0.8)
        self.add(dur, s, [("mumble", 0.15, {"n_syll": 2, "pitch": 1.1}), ("click", 0.8), ("click", 1.0, {"seed": 1})], self.ns())

    @move("interaction", "talking with a speech bubble")
    def int_say(self, p, lines, dur=1.4, other=None):
        def s(c, t):
            push(c, t, dur, 1.0, 1.04, 540, 1200)
            if other: self.two(c, t, "sy", other, p); speech(c, lines, 760, 540, t - 0.1, tail=1, size=74)
            else: ground(c, FLOOR); self.solo(c, t, p, "sy"); speech(c, lines, 540, 440, t - 0.1, tail=0, size=80)
        self.add(dur, s, [("mumble", 0.1, {"n_syll": 2 + len(" ".join(lines)) // 6})], self.ns())

    @move("interaction", "thinking: a thought cloud shows what he imagines")
    def int_think(self, p, dream, dur=1.8):
        def s(c, t):
            ground(c, FLOOR); self.solo(c, t, p, "th", x=700, h=1050)
            if t > 0.2:
                thought(c, 470, 700, 640, 520, t - 0.2, (700, 900))
                if t > 0.45: c.save(); c.rectangle(170, 450, 600, 500); c.clip(); place(c, dream, t, "thd", 440, feet=930, x=470); c.restore()
        self.add(dur, s, [("pop", 0.2, {"pitch": 1.3}), ("sparkle", 0.5)], self.ns())

    # ============================================================ COMEDY BEATS
    @move("comedy", "falls off the treadmill (tread0-3) and sees stars")
    def com_treadmill_fall(self, label=None, dur=1.2):
        def s(c, t):
            fr = 0 if t < 0.3 else 1 if t < 0.5 else 2 if t < 0.7 else 3; c.save()
            if 0.7 < t < 0.9: shake(c, t, 16)
            push(c, t, dur, 1.0, 1.08, 540, 1300); place(c, f"tread{fr}", t, "fall", 1200, feet=1820); c.restore()
            if t > 0.75: dizzy_stars(c, 380, 1150, t)
            if label: hand(c, label, 290, 150, seed=5, t=t)
        self.add(dur, s, [("whoosh", 0.45, {"d": 0.3}), ("thud", 0.7), ("boing", 0.8)], self.ns())

    @move("comedy", "alarm rings, he smashes snooze (RING RING)")
    def com_alarm(self, label=None, dur=1.5):
        def s(c, t):
            push(c, t, dur, 1.0, 1.06, 540, 1300); c.save()
            if t < 0.6: shake(c, t, 6)
            place(c, "skinny_alarm*" if t > 0.6 else "skinny_alarm0", t, "al", 1200, feet=1820); c.restore()
            if t < 0.6: word(c, "RING RING", 540, 560, 120, t, rot=random.Random(int(t * 15)).uniform(-.1, .1))
            elif t > 0.9: word(c, "5 more min...", 540, 560, 90, t - 0.9)
            if label: hand(c, label, 290, 150, seed=5, t=t)
        self.add(dur, s, [("alarm", 0.0, {"d": 0.6}), ("thud", 0.62), ("snore", 0.95)], self.ns())

    @move("comedy", "snacking on the couch / desk, crunch crunch")
    def com_snack(self, label=None, dur=1.3):
        def s(c, t):
            push(c, t, dur, 1.0, 1.05, 540, 1300); bob = 1 + 0.02 * math.sin(t * 22)
            place(c, "skinny_chips", t, "sn", 1200, feet=1820)
            if t > 0.2: word(c, "*crunch*", 760, 700, 90, t - 0.2, rot=0.1)
            if label: hand(c, label, 290, 150, seed=5, t=t)
        self.add(dur, s, [("crunch", 0.2), ("crunch", 0.5, {"seed": 1}), ("crunch", 0.8, {"seed": 2})], self.ns())

    @move("comedy", "doom-scrolling on the couch, then a '5 HOURS LATER' gag")
    def com_scroll(self, label="5 HOURS LATER", dur=1.6):
        def s(c, t):
            push(c, t, dur, 1.0, 1.06, 540, 1300); place(c, "skinny_couch", t, "sc", 1200, feet=1820)
            if t > 0.8: hand(c, label, 300, 120, seed=8, t=t)
        self.add(dur, s, [("click", 0.1), ("click", 0.3, {"seed": 1}), ("click", 0.5, {"seed": 2}), ("boing", 0.8)], self.ns())

    @move("comedy", "crying at the desk (loop)")
    def com_cry(self, label=None, dur=1.3):
        def s(c, t):
            push(c, t, dur, 1.0, 1.06, 540, 1300); place(c, "skinny_cry*", t, "cr", 1250, feet=1820)
            if label: hand(c, label, 290, 150, seed=5, t=t)
        self.add(dur, s, [("wail", 0.1, {"d": 0.8})], self.ns())

    @move("comedy", "struggling with a dumbbell, shaking and sweating")
    def com_struggle(self, label=None, dur=1.2, p="skinny_dumbbell"):
        def s(c, t):
            c.save(); shake(c, t, 4); push(c, t, dur, 1.0, 1.05, 540, 1300); place(c, p, t, "st", 1300, feet=1820); c.restore()
            sweat(c, 540, 700, t, 3)
            if label: hand(c, label, 290, 150, seed=5, t=t)
        self.add(dur, s, [("mumble", 0.1, {"n_syll": 3, "pitch": 0.6})], self.ns())

    @move("comedy", "freeze frame with record scratch: 'yep, that's me'")
    def com_freeze(self, p, caption=("yep.", "that's me."), dur=1.8):
        def s(c, t):
            ground(c, FLOOR); self.solo(c, min(t, 0.25), p, "fz")
            if t > 0.25:
                c.set_source_rgba(0.95, 0.88, 0.70, 0.35); c.paint()       # sepia wash
                for i, l in enumerate(caption): hand(c, l, 300 + i * 130, 120, seed=11 + i, t=0)
        self.add(dur, s, [("whoosh", 0.2, {"d": 0.15, "up": False}), ("buzz", 0.25, {"d": 0.08})], self.ns())

    # ============================================================ TEXT / STRUCTURE
    @move("text", "title words slam in one by one")
    def txt_title(self, lines, act=None):
        """title words slam in at the top while the skeleton guy is already moving below (no static first frame)"""
        import rig
        act = act or self.rng.choice(["shrug", "facepalm", "point", "laugh", "hips"])
        face = {"laugh": "laugh", "point": "smug", "facepalm": "sad", "hips": "smug"}.get(act, "neutral")
        dur = 0.32 * len(lines) + 0.7; rots = [self.rng.uniform(-0.06, 0.06) for _ in lines]
        ys = [330 + i * 210 for i in range(len(lines))]
        def s(c, t):
            pose = rig.lerp_pose({}, rig.POSES.get(act, {}), rig.ease(t / 0.25))
            if act == "laugh": pose["bob"] -= abs(math.sin(t * 15)) * 14
            if act == "point": pose["r_sh"] += math.sin(min(1, t * 3) * math.pi) * 6
            rig.draw_real(c, 540, 1840, 1050, pose, face, t, talk=(act == "laugh"))
            for i, (w_, y) in enumerate(zip(lines, ys)):
                if t >= i * 0.32:
                    c.save()
                    if t - i * 0.32 < 0.12: shake(c, t, 12)
                    word(c, w_, W / 2, y, 170, t - i * 0.32, rot=rots[i]); c.restore()
        self.add(dur, s, [("thud", i * 0.32) for i in range(len(lines))], self.ns())

    @move("text", "white flash card with big text (DAY 365, ONE YEAR LATER...)")
    def txt_card(self, text, dur=0.5, bg=(1, 1, 1)):
        def s(c, t):
            c.set_source_rgb(*bg); c.paint(); sc = pop(t, 0.22); c.save(); c.translate(W / 2, 960); c.scale(sc, sc); c.translate(-W / 2, -960)
            hand(c, text, 1010, 150, seed=6, t=t); c.restore()
        self.add(dur, s, [("whoosh", 0.0, {"d": 0.35})], self.ns())

    @move("text", "time-skip card in the cartoon narrator style ('3 HOURS LATER')")
    def txt_time_skip(self, text, dur=1.0):
        def s(c, t):
            g = cairo.RadialGradient(540, 960, 50, 540, 960, 1200); g.add_color_stop_rgb(0, 0.98, 0.85, 0.35); g.add_color_stop_rgb(1, 0.92, 0.45, 0.25)
            c.set_source(g); c.paint()
            for i in range(24):
                a = i / 24 * 6.283 + t * 0.4; c.move_to(540, 960); c.line_to(540 + math.cos(a) * 2000, 960 + math.sin(a) * 2000)
                c.line_to(540 + math.cos(a + 0.12) * 2000, 960 + math.sin(a + 0.12) * 2000); c.close_path(); c.set_source_rgba(1, 1, 1, 0.12); c.fill()
            word(c, text, 540, 960, 130, t, rot=-0.05)
        self.add(dur, s, [("boing", 0.0)], self.ns())

    @move("text", "montage clip with a day counter")
    def txt_montage(self, p, label, dur=0.6, first=False):
        def s(c, t):
            if first: push(c, t, dur, 1.0, 1.12, 540, 900)
            else: push(c, t, dur, 1.06, 1.0)
            place(c, p, t, "mt" + p, 1350 if not first else 1500, feet=1820 if not first else 1920)
            if p == "skinny_struggle": sweat(c, 540, 700, t)
            sc = pop(t + 0.05, 0.2); c.save(); c.translate(W / 2, 250); c.scale(sc, sc); c.translate(-W / 2, -250)
            hand(c, label, 290, 150, seed=5, t=t); c.restore()
            if not first: flash(c, t, 0.08)
        snd = [("click", x * 0.13, {"seed": x % 4}) for x in range(8)] if first else [("whoosh", 0.0, {"d": 0.2})]
        self.add(dur, s, snd, self.ns())

    @move("text", "split screen: two sides with labels (2 TYPES / EXPECTATION vs REALITY)")
    def txt_split(self, left, right, llabel, rlabel, dur=1.6, lsub=None, rsub=None):
        """TOP / BOTTOM split (fits a tall phone screen): the top half shows first, the bottom half lands 0.35 s later"""
        def cap(c, text, y, size, font_hand=True):
            c.save()
            if font_hand: c.select_font_face(FONT_HAND, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
            else: c.select_font_face(FONT_BADGE)
            c.set_font_size(size); e = c.text_extents(text); k = min(1, (W - 80) / e.x_advance)
            c.translate(W / 2, y); c.scale(k, k); c.move_to(-e.x_advance / 2, 0); c.text_path(text)
            c.set_source_rgb(1, 1, 1); c.set_line_width(size * 0.16); c.set_line_join(cairo.LINE_JOIN_ROUND); c.stroke_preserve(); c.set_source_rgb(*INK); c.fill(); c.restore()
        def s(c, t):
            for side, p, lab, sub in ((0, left, llabel, lsub), (1, right, rlabel, rsub)):
                y0 = side * H / 2; ts = t - (0.35 if side else 0.0)
                c.save(); c.rectangle(0, y0, W, H / 2); c.clip()
                c.set_source_rgb(*((0.93, 0.84, 0.82) if side == 0 else (0.86, 0.92, 0.84))); c.paint()
                if ts >= 0:
                    sl = (1 - ease(min(1, ts / 0.22))) * (W if side else 0)          # bottom half slides in from the right
                    c.translate(sl, 0); ground(c, y0 + 820)
                    hh = fit(p, 640, 900); c.save(); boil(c, t, f"sp{side}{p}"); draw_pose(c, loopname(p, t), 540, y0 + 820, hh); c.restore()
                    cap(c, lab, y0 + 110, 86, font_hand=False)
                    if sub: cap(c, sub, y0 + 905, 88)
                c.restore()
            c.set_source_rgb(*INK); c.set_line_width(10); c.move_to(0, H / 2); c.line_to(W, H / 2); c.stroke()
        self.add(dur, s, [("whoosh", 0.0, {"d": 0.25}), ("pop", 0.35)], self.ns())

    @move("text", "manga burst power-up with flash (reveal / glow-up)")
    def txt_burst(self, p, dur=1.6, steps=None):
        bx = 540 + self.rng.uniform(-50, 50)
        def s(c, t):
            burst_bg(c, t, bx, 760); c.save()
            if t < 0.25: shake(c, t, 20)
            push(c, t, dur, 1.12, 1.0, 540, 900); big(c, loopname(p, t), 540, 450, 1650, t, "bu"); c.restore()
            sparkles(c, t, 540, 800, 420, 10, 64); flash(c, t, 0.15)
        self.add(dur, s, [("boing", 0.0), ("sparkle", 0.0)], steps if steps is not None else self.ns())

    @move("text", "rank badge pops in over the character (Bronze Slacker ... Legend of the Grid)")
    def txt_rank(self, p, tier, dur=1.3):
        def s(c, t):
            if tier == "legend": burst_bg(c, t, 540, 900)
            ground(c, FLOOR); self.solo(c, t, p, "rk", h=1200)
            badge(c, tier, t - 0.2, cy=430 if tier != "legend" else 520)
            if tier in ("gold", "diamond", "legend"): sparkles(c, t, 540, 900, 380, 7, 50)
        self.add(dur, s, [("ding", 0.2, {"pitch": {"bronze": 0.8, "silver": 1.0, "gold": 1.1, "diamond": 1.25, "legend": 1.4}.get(tier, 1.0)})], self.ns())

    # ============================================================ ENDINGS
    @move("ending", "Orbiont end card with a line and a pose")
    def end_card(self, lines=("HE JUST", "HAD A PLAN"), p="sk_point"):
        self.r["end"] = {"lines": list(lines), "pose": p}; self.end()

    # ============================================================ output
    def render(self, out, stills=None):
        total = sum(d for _, d in self.shots)
        if stills: gen.render(self.shots, out, stills=stills); return total
        silent = out[:-4] + "_silent.mp4"; gen.render(self.shots, silent)
        tr = Track(total)
        for name, at, kw in self.sfx: tr.add(name, at, gain=0.8, **kw)
        tr.mux(silent, out); os.remove(silent)
        if os.path.exists(out + ".wav"): os.remove(out + ".wav")
        return total

# ================================================================ FORMATS
HABITS_BAD = [("NO PLAN", None)]
DAY_POSES = ["skinny_dumbbell", "tread*", "sk_run", "skinny_desk_night", "skinny_struggle", "skinny_lockin*"]
NICHE_ENDS = {"gym": [["SKIP LEG DAY?", "NOT WITH A PLAN."], ["NO TALENT.", "JUST A PLAN."], ["HE JUST", "HAD A PLAN"], ["SAME GYM.", "DIFFERENT PLAN."],
                      ["LEG DAY", "SENDS ITS REGARDS."], ["TAG YOUR", "GYM BRO"], ["THE MIRROR", "IS WAITING."]],
              "winterarc": [["WINTER ARC.", "NO DAYS OFF."], ["LOCK IN.", "SEE YOU IN SPRING."], ["YOUR WINTER ARC", "STARTS NOW."], ["90 DAYS.", "ONE PLAN."],
                      ["SEE YOU", "IN SPRING."], ["SUMMER BODIES ARE", "BUILT IN DECEMBER."], ["TAG WHO NEEDS", "A WINTER ARC"]]}
def ends(rng): return rng.choice(NICHE_ENDS.get(NICHE, ENDS))
ENDS = [["HE JUST", "HAD A PLAN"], ["SAME GUY.", "DIFFERENT PLAN."], ["START TODAY.", "NOT MONDAY."], ["NO TALENT.", "JUST A PLAN."],
        ["PLAN IT.", "DO IT."], ["YOUR TURN."], ["THE COUCH", "WILL MISS YOU."], ["MONDAY IS", "NOT A PLAN."], ["EXCUSES: 0", "PLAN: 1"],
        ["TAG THE FRIEND", "WHO SNOOZES 9X"]]

def glowup(r, girl=True):
    """shared payoff: day card, he walks in jacked, double take, burst, hug or face, breakdown"""
    r.txt_card(r.rng.choice(["DAY 90", "END OF WINTER ARC", "SPRING"] if NICHE == "winterarc" else ["DAY 365", "ONE YEAR LATER", "6 MONTHS LATER", "DAY 180"]))
    r.enter_walk("jacked", "jacked_stand", dur=1.2)
    if girl: r.react_double_take("ex_crossed", "ex_shocked", "jacked_stand")
    r.txt_burst(r.rng.choice(["jacked_flex", "jk_backflex", "jk_lowcross"]))
    if girl:
        r.rng.choice([lambda: r.int_hug(), lambda: r.react_face("gf_love", hearts_fx=True)])()
    else: r.react_face("jkf_scream")

def montage(r, n=3):
    days = sorted(r.rng.sample(range(3, 300), n)); r.txt_montage("skinny_lockin*", "DAY 1", 1.1, first=True)
    if r.rng.random() < 0.7: r.com_treadmill_fall("DAY 2")
    for p, d in zip(r.rng.sample(DAY_POSES[:-1], n), days): r.txt_montage(p, f"DAY {d}")

def fmt_two_types(seed):
    r = Reel({}, seed); rng = r.rng
    when = rng.choice({"gym": ["AT THE GYM", "ON LEG DAY", "AT 6 AM", "AFTER CHRISTMAS"],
                       "winterarc": ["IN THEIR WINTER ARC", "ON WINTER ARC DAY 1", "IN DECEMBER", "AT 5 AM IN WINTER"]}.get(NICHE,
                      ["ON MONDAY", "AT 6 AM", "IN JANUARY", "BEFORE EXAMS", "AFTER A BREAKUP", "ON A SUNDAY"]))
    r.txt_title(["2 TYPES", "OF PEOPLE", when])
    # funnier, relatable lines; each pair picks one of several captions so repeats feel fresh
    pairs = [("skinny_alarm*", "skinny_lockin*", ["\"5 more min\" (x7)", "snoozed 9 alarms", "alarm? never met her"], ["up before the alarm", "already lifted", "6am. dressed. scary."]),
             ("skinny_couch", "skinny_dumbbell", ["watching gym reels", "\"researching\"", "couch: 1, him: 0"], ["actually training", "no reels. reps.", "phone in locker"]),
             ("skinny_chips", "sk_run", ["\"diet starts monday\"", "it's been 3 mondays", "one more chip (lie)"], ["meal prepped", "ran past the bakery", "chose violence (cardio)"]),
             ("skinny_cry*", "skinny_desk_night", ["panic at 2am", "crying in 4K", "\"how is it friday\""], ["done by 9", "made a plan. slept.", "boring. winning."]),
             ("sk_facepalm", "sk_hips", ["\"i'll start tomorrow\"", "says \"new me\" weekly", "vibes only"], ["started yesterday", "has a plan", "receipts only"]),
             ("skinny_bed", "skinny_proud", ["horizontal since 2pm", "\"just resting my eyes\"", "bed rotting"], ["done by 9", "touched grass", "main character energy"])]
    chosen = rng.sample(pairs, 3); gags = [lambda: r.com_alarm(), lambda: r.com_scroll(), lambda: r.com_snack(), lambda: r.com_cry(), lambda: r.com_treadmill_fall()]
    rng.shuffle(gags)
    for i, (a, b, sa, sb) in enumerate(chosen):
        r.txt_split(a, b, "NO PLAN", "HAS A PLAN", lsub=rng.choice(sa) if isinstance(sa, list) else sa, rsub=rng.choice(sb) if isinstance(sb, list) else sb)
        if i < 2: gags[i]()
    if rng.random() < 0.5: r.rig_act(rng.choice(["facepalm", "shrug", "sad"]), label=rng.choice(["ME, EVERY MONDAY:", "ME AT 6 AM:", "MY MOTIVATION:"]))
    r.react_face("skf_lockin"); r.txt_montage("skinny_lockin*", "DAY 1", 1.0, first=True); r.txt_montage(rng.choice(DAY_POSES[:-1]), f"DAY {rng.randint(40, 200)}")
    r.enter_walk("jacked", "jacked_stand", dur=1.2)
    r.react_laugh_point("jk_laughpoint", "skinny_blank", "sk_facepalm") if rng.random() < 0.5 else r.com_freeze("skinny_couch")
    r.txt_split("skinny_couch", "jacked_flex", "NO PLAN", "HAS A PLAN", lsub="still the same", rsub="1 year later", dur=1.8)
    r.react_breakdown("jk_headgrab", "skinny_shocked") if rng.random() < 0.5 else r.react_dramatic_zoom("skinny_shocked")
    r.end_card(ends(rng), rng.choice(["sk_point", "sk_hips", "sk_jump"])); return r

def fmt_pov_story(seed):
    r = Reel({}, seed); rng = r.rng
    r.txt_title({"gym": ["POV:", "YOU FINALLY", "HIT THE GYM"], "winterarc": ["POV:", "YOUR WINTER ARC", "STARTS TODAY"]}.get(NICHE, ["POV:", "YOU FINALLY", "MADE A PLAN"]))
    rng.choice([lambda: r.com_alarm(), lambda: r.com_scroll()])()
    r.com_freeze(rng.choice(["skinny_couch", "skinny_bed", "skinny_chips"]), caption=("yep.", "that was me."))
    rng.choice([lambda: r.int_ignored("skinny_blank", rng.choice(["hey", "hi :)", "wanna hang?"])), lambda: r.int_flowers_reject()])()
    r.react_dramatic_zoom(rng.choice(["skinny_shocked", "skinny_horror"]))
    r.int_think("skinny_blank", "jacked_flex")
    r.react_face("skf_lockin")
    montage(r, 3); glowup(r)
    if rng.random() < 0.6: r.react_breakdown("jk_headgrab", "jk_knees")
    r.end_card(ends(rng), rng.choice(["sk_point", "sk_hips"])); return r

def fmt_expectation_reality(seed):
    r = Reel({}, seed); rng = r.rng
    topic = rng.choice({"gym": ["FIRST DAY AT THE GYM", "NEW YEAR GYM PLAN", "LEG DAY"], "winterarc": ["WINTER ARC DAY 1", "5 AM WINTER ARC", "WINTER ARC GYM"]}.get(NICHE,
                       ["NEW YEAR'S RESOLUTION", "FIRST DAY AT THE GYM", "STUDYING ALL NIGHT", "MONDAY MOTIVATION"]))
    r.txt_title(["EXPECTATION", "vs REALITY:", topic])
    pairs = [("jacked_flex", "skinny_struggle", "beast mode", "beast mode?"), ("jk_run", "tread3", "10 km run", "10 seconds"),
             ("skinny_lockin*", "skinny_bed", "6 am grind", "6 pm wake up"), ("skinny_proud", "skinny_cry*", "easy", "not easy"),
             ("jacked_curl", "skinny_dumbbell", "50 kg", "2 kg")]
    for a, b, sa, sb in rng.sample(pairs, 3): r.txt_split(a, b, "EXPECTATION", "REALITY", lsub=sa, rsub=sb)
    r.com_treadmill_fall() if rng.random() < 0.6 else r.com_struggle()
    r.int_say("sk_facepalm", ["ok... I need", "a real plan"])
    r.react_face("skf_lockin"); montage(r, 2)
    r.txt_split("skinny_struggle", "jacked_flex", "BEFORE", "WITH A PLAN", lsub="day 1", rsub="day 300", dur=1.8)
    r.txt_rank("jacked_flex", "legend")
    r.end_card(ends(rng), "sk_jump"); return r

def fmt_vs_rating(seed):
    recipe = gen.random_recipe(seed, NICHE); r = Reel(recipe, seed); r.build(); return r

def fmt_rank_up(seed):
    r = Reel({}, seed); rng = r.rng
    r.txt_title({"gym": ["GYM", "RANK UP"], "winterarc": ["WINTER ARC", "RANK UP"]}.get(NICHE, ["RANKING UP", "IN REAL LIFE"]))
    for p, tier in [("skinny_couch", "bronze"), ("skinny_dumbbell", "iron"), ("sk_run", "silver"), ("skinny_lockin*", "gold"),
                    ("skinny_proud", "platinum"), ("jacked_stand", "diamond")]:
        if rng.random() < 0.25 and tier in ("iron", "silver"): r.com_treadmill_fall() if tier == "iron" else r.com_struggle()
        r.txt_rank(p, tier, dur=0.9)
    r.react_double_take("ex_crossed", "ex_shocked", "jacked_stand")
    r.txt_rank("jacked_flex", "legend", dur=1.6)
    r.end_card(["RANK UP", "YOUR REAL LIFE"] if NICHE == "main" else ends(rng), "sk_hips"); return r

WHEN = {"main": [("when someone says \"start monday\"", "facepalm"), ("when the plan actually works", "cheer"), ("when your friend is still \"resting\"", "laugh"),
                 ("when the alarm rings", "sad"), ("done by 9am. again.", "hips"), ("when they ask your secret", "shrug"), ("when you see your old self", "point")],
        "gym": [("when the gym crush walks in", "wave"), ("when it's leg day", "sad"), ("when you hit a new PR", "flex"), ("when your gym bro skips", "laugh"),
                ("when the mirror finally agrees", "hips"), ("someone curling in the squat rack", "facepalm"), ("rest day? never met her", "shrug")],
        "winterarc": [("5am. -10 degrees. day 1.", "sad"), ("winter arc day 1", "flex"), ("\"it's just a phase\"", "laugh"), ("friends go out. you lock in.", "shrug"),
                      ("winter arc day 90", "cheer"), ("\"new year new me\" people", "facepalm"), ("when spring comes", "hips")]}

STORY = {"main": (["POV: YOU SAID", "\"START MONDAY\"", "AGAIN"], "skinny_proud", ["SAME GUY.", "DIFFERENT PLAN."]),
         "gym": (["HE SKIPPED", "LEG DAY", "FOR 2 YEARS"], "jacked_flex", ["LEG DAY", "SENDS ITS REGARDS."]),
         "winterarc": (["HIS WINTER ARC", "STARTED AT", "5 AM"], "jacked_shades", ["SEE YOU", "IN SPRING."])}

def fmt_story(seed):
    """mini story with a real arc: problem -> struggle -> rock bottom -> one decision -> progress -> payoff -> loop line"""
    r = Reel({}, seed); rng = r.rng; title, payoff, end = STORY.get(NICHE, STORY["main"])
    r.txt_title(title, act="facepalm")                                          # hook: action from frame 0
    r.com_alarm(rng.choice(["6:00 AM", "5:30 AM", "7:00 AM"]))                  # problem
    if rng.random() < 0.5: r.com_scroll("5 HOURS LATER")
    else: r.com_snack()
    r.rig_act("sad", label=rng.choice(["ROCK BOTTOM:", "11 PM. NOTHING DONE.", "ANOTHER WASTED DAY."]))  # low point
    r.rig_act("point", label=rng.choice(["OKAY. ONE PLAN.", "ONE SMALL MOVE A DAY.", "NO MORE MONDAYS."]))  # decision
    r.txt_montage("skinny_lockin*", "DAY 1", 0.7, first=True)                    # progress
    r.txt_montage(rng.choice(["skinny_dumbbell", "skinny_desk_night", "sk_run"]), "DAY 30", 0.6)
    r.txt_montage(rng.choice(["jacked_curl", "jacked_bar", "jk_run"]), "DAY 90", 0.6)
    r.txt_burst(payoff, 1.5)                                                    # payoff
    r.rig_act("cheer", dur=1.0)
    _orig_end(r, end, "sk_hips"); return r

def fmt_when_rig(seed):
    """full-screen reaction compilation, the skeleton guy is the star: caption on top, he acts it out"""
    r = Reel({}, seed); rng = r.rng
    r.txt_title({"gym": ["GYM LIFE", "BE LIKE"], "winterarc": ["WINTER ARC", "BE LIKE"]}.get(NICHE, ["HAVING A PLAN", "BE LIKE"]))
    picks = rng.sample(WHEN.get(NICHE, WHEN["main"]), 5)
    for i, (txt, act) in enumerate(picks): r.rig_act(act, label=txt.upper(), enter=(i == 0), dur=1.5)
    _orig_end(r, ends(rng), "sk_hips"); return r

FORMATS = {"story": fmt_story, "when_rig": fmt_when_rig, "vs_rating": fmt_vs_rating, "two_types": fmt_two_types, "pov_story": fmt_pov_story,
           "expectation_reality": fmt_expectation_reality, "rank_up": fmt_rank_up}

_orig_end = Reel.end_card
def _end_with_rig(self, *a, **k):
    """sometimes the skeleton guy celebrates right before the end card (variety + real movement)"""
    if self.rng.random() < 0.35: self.rig_act(self.rng.choice(["cheer", "point", "hips", "wave"]), enter=self.rng.random() < 0.4, dur=1.2)
    return _orig_end(self, *a, **k)
Reel.end_card = _end_with_rig

HOOK = None   # set by --hook: replaces the first title card with the Hook Lab hook
_orig_title = Reel.txt_title
def _hook_title(self, lines, act=None):
    if HOOK and not getattr(self, "_hooked", False):
        self._hooked = True; w = HOOK.upper().split(); k = max(1, -(-len(w) // 3))
        lines = [" ".join(w[i:i + k]) for i in range(0, len(w), k)][:3]
    return _orig_title(self, lines, act=act)
Reel.txt_title = _hook_title

MAX_SECONDS = 26   # Shorts/Reels keep viewers best at ~15-25 s

def make_random(seed, fmt=None, niche="main"):
    global NICHE
    NICHE = niche; rng = random.Random(seed); fmt = fmt or rng.choice(sorted(FORMATS))
    gen.TEMPO_OVERRIDE = None; r = FORMATS[fmt](seed); tot = sum(d for _, d in r.shots)
    if tot > MAX_SECONDS:   # too long for Shorts: same video, cut faster (never faster than the original 1.0 pace)
        gen.TEMPO_OVERRIDE = max(1.0, r.tempo * MAX_SECONDS / tot); r = FORMATS[fmt](seed); gen.TEMPO_OVERRIDE = None
    return fmt, r

def preview(out):
    """one labelled clip per move, for checking the library"""
    r = Reel({}, 5); calls = [
        ("enter_slide", lambda: r.enter_slide("jacked_shades")), ("enter_walk", lambda: r.enter_walk("skinny", "skinny_proud")),
        ("enter_drop", lambda: r.enter_drop("skinny_proud")), ("enter_peek", lambda: r.enter_peek("skinny_shocked")),
        ("enter_run", lambda: r.enter_run("jk_run")), ("enter_car", lambda: r.enter_car()),
        ("react_double_take", lambda: r.react_double_take("ex_crossed", "ex_shocked", "jacked_stand")),
        ("react_laugh_point", lambda: r.react_laugh_point()), ("react_walk_off", lambda: r.react_walk_off()),
        ("react_faint", lambda: r.react_faint()), ("react_breakdown", lambda: r.react_breakdown()),
        ("react_dramatic_zoom", lambda: r.react_dramatic_zoom("skinny_shocked")), ("react_face", lambda: r.react_face("gf_love", hearts_fx=True)),
        ("int_hug", lambda: r.int_hug()), ("int_flowers_reject", lambda: r.int_flowers_reject()), ("int_ignored", lambda: r.int_ignored()),
        ("int_say", lambda: r.int_say("sk_point", ["I made", "a plan"])), ("int_think", lambda: r.int_think("skinny_blank", "jacked_flex")),
        ("com_treadmill_fall", lambda: r.com_treadmill_fall()), ("com_alarm", lambda: r.com_alarm()), ("com_snack", lambda: r.com_snack()),
        ("com_scroll", lambda: r.com_scroll()), ("com_cry", lambda: r.com_cry()), ("com_struggle", lambda: r.com_struggle()),
        ("com_freeze", lambda: r.com_freeze("skinny_couch")), ("txt_title", lambda: r.txt_title(["MOVE", "LIBRARY"])),
        ("txt_card", lambda: r.txt_card("DAY 365")), ("txt_time_skip", lambda: r.txt_time_skip("3 HOURS LATER")),
        ("txt_montage", lambda: r.txt_montage("sk_run", "DAY 54")),
        ("txt_split", lambda: r.txt_split("skinny_couch", "skinny_dumbbell", "NO PLAN", "HAS A PLAN", lsub="scrolling", rsub="training")),
        ("txt_burst", lambda: r.txt_burst("jacked_flex")), ("txt_rank", lambda: r.txt_rank("skinny_proud", "gold")),
        ("end_card", lambda: r.end_card())]
    for name, fn in calls:
        n0 = len(r.shots); fn()
        for i in range(n0, len(r.shots)):                                    # stamp the move name on each clip
            f0, d0 = r.shots[i]
            def lab(c, t, f0=f0, name=name):
                f0(c, t); c.save(); c.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD); c.set_font_size(40)
                e = c.text_extents(name); c.set_source_rgba(0, 0, 0, 0.75); rrect(c, 20, H - 100, e.x_advance + 40, 70, 14); c.fill()
                c.set_source_rgb(1, 1, 1); c.move_to(40, H - 52); c.show_text(name); c.restore()
            r.shots[i] = (lab, d0)
    return r.render(out), len(calls)

if __name__ == "__main__":
    a = sys.argv[1:]; seed = None; fmt = None
    if "--seed" in a: i = a.index("--seed"); seed = int(a[i + 1]); del a[i:i + 2]
    if "--format" in a: i = a.index("--format"); fmt = a[i + 1]; del a[i:i + 2]
    niche = "main"
    if "--hook" in a: i = a.index("--hook"); HOOK = a[i + 1]; gen.HOOK_LINE = HOOK.upper(); del a[i:i + 2]
    if "--niche" in a: i = a.index("--niche"); niche = a[i + 1]; del a[i:i + 2]
    if a[0] == "preview": print(preview(a[1]))
    elif a[0] == "list":
        for k, (cat, d) in sorted(MOVES.items(), key=lambda x: x[1][0]): print(f"{cat:12s} {k:22s} {d}")
    else:
        seed = seed if seed is not None else random.randrange(1, 10**6)
        f, r = make_random(seed, fmt, niche); stills = [float(x) for x in a[2:]]
        tot = r.render(a[1], stills or None); print(f"{a[1]}: {f}, seed {seed}, {tot:.1f}s, {len(r.shots)} shots")
