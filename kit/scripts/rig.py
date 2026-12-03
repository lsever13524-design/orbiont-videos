"""Skeleton characters drawn in code, same look as the kit (white fill, thick black outline, round head, few hairs).
Every joint moves on its own, so characters can walk, wave, point, laugh, blink.

  pose = dict of joint angles in degrees (0 = straight down for limbs), see REST
  rig.draw(c, x, feet_y, h, pose, face, t)   x = hip centre, feet_y = floor, h = character height in px
  rig.lerp_pose(a, b, u)  /  rig.ease(u)  /  WALK(t)  /  POSES[...]  /  FACES[...]
"""
import math, cairo

INK = (0.08, 0.08, 0.08); WHITE = (1, 1, 1)

# angles in degrees, measured from straight down. + = OUTWARD (away from the body) for both sides,
# so 90 = arm straight out to the side, 170 = arm straight up. Elbow/knee are relative to the upper part.
REST = {"torso": 0, "head": 0, "l_sh": 10, "l_el": -8, "r_sh": 10, "r_el": -8, "l_hip": 4, "l_kn": 0, "r_hip": 4, "r_kn": 0,
        "l_lift": 0, "r_lift": 0, "bob": 0, "squash": 1.0}
POSES = {
    "stand": {},
    "wave":  {"r_sh": 125, "r_el": -55},
    "point": {"r_sh": 90, "r_el": 0, "torso": 4},
    "hips":  {"l_sh": 40, "l_el": -110, "r_sh": 40, "r_el": -110},
    "cheer": {"l_sh": 160, "l_el": 10, "r_sh": 160, "r_el": 10},
    "flex":  {"l_sh": 90, "l_el": 100, "r_sh": 90, "r_el": 100},
    "facepalm": {"r_sh": 30, "r_el": -165, "head": 10, "torso": 5},
    "laugh": {"l_sh": 25, "l_el": -100, "r_sh": 25, "r_el": -100, "head": -10},
    "shrug": {"l_sh": 50, "l_el": 75, "r_sh": 50, "r_el": 75, "head": 6},
    "sad":   {"l_sh": 3, "l_el": 0, "r_sh": 3, "r_el": 0, "torso": 6, "head": 20, "bob": 12},
    "crouch": {"l_hip": 35, "l_lift": 0.6, "r_hip": 35, "r_lift": 0.6, "bob": 140},
}
FACES = {   # eyes: dot|closed|happy|wide|angry ; mouth: line|smile|open|o|grit|frown ; brows: none|angry|worried|up
    "neutral": ("dot", "line", "none"), "happy": ("happy", "smile", "none"), "laugh": ("closed", "open", "up"),
    "shock": ("wide", "o", "up"), "angry": ("angry", "grit", "angry"), "sad": ("dot", "frown", "worried"),
    "smug": ("dot", "smile", "angry"), "lockin": ("angry", "line", "angry"),
}

def ease(u): u = max(0.0, min(1.0, u)); return u * u * (3 - 2 * u)
def lerp(a, b, u): return a + (b - a) * u
def full(p): d = dict(REST); d.update(p); return d
def lerp_pose(a, b, u):
    a, b = full(a), full(b); return {k: lerp(a[k], b[k], u) for k in REST}

def WALK(t, speed=1.0):
    """front-view cartoon walk: knees lift in turn, body sways and bobs, arms swing"""
    ph = t * 2 * math.pi * 1.7 * speed; s = math.sin(ph)
    return {"l_lift": max(0, s) * 0.55, "r_lift": max(0, -s) * 0.55, "l_hip": 6, "r_hip": 6,
            "l_sh": 14 + 16 * max(0, -s), "r_sh": 14 + 16 * max(0, s), "l_el": -20, "r_el": -20,
            "torso": 4 * s, "head": -2 * s, "bob": -14 * abs(math.cos(ph))}

def _pt(x, y, ang, length):
    a = math.radians(ang); return x + math.sin(a) * length, y + math.cos(a) * length

def _limb(c, pts, w):
    """one limb as a smooth polyline: ink pass then white pass, so the elbow/knee has no seam"""
    for col, lw in ((INK, w + 2 * OUT), (WHITE, w)):
        c.set_source_rgb(*col); c.set_line_width(lw); c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_line_join(cairo.LINE_JOIN_ROUND)
        c.move_to(*pts[0])
        for q in pts[1:]: c.line_to(*q)
        c.stroke()

def _seg(c, x, y, ang, length, w):
    ex, ey = _pt(x, y, ang, length); _limb(c, [(x, y), (ex, ey)], w); return ex, ey

def _blob(c, x, y, rx, ry, rot=0.0):
    c.save(); c.translate(x, y); c.rotate(rot); c.scale(rx, ry); c.arc(0, 0, 1, 0, 2 * math.pi); c.restore()
    c.set_source_rgb(*WHITE); c.fill_preserve(); c.set_source_rgb(*INK); c.set_line_width(OUT); c.stroke()

OUT = 9.0
def draw(c, x, feet_y, h, pose, face="neutral", t=0.0, flip=False, blink=True, hair=4, talk=False):
    """draw the character. h = full height (feet to top of head)."""
    global OUT
    P = full(pose); k = h / 1000.0; OUT = 9.0 * k * 1.6
    c.save(); c.translate(x, feet_y); c.scale(-1 if flip else 1, 1); c.scale(k, k)
    breath = math.sin(t * 2 * math.pi / 1.8) * 4
    sq = P["squash"]; c.scale(1 / math.sqrt(sq), sq)
    thigh, shin, upper, fore, limb_w = 210, 200, 170, 160, 46
    hip_y = -(thigh + shin) + P["bob"]
    # legs (behind torso)
    for side, dx in (("l", -38), ("r", 38)):
        sg = -1 if side == "l" else 1; lift = P[side + "_lift"]
        hip_a = sg * P[side + "_hip"]
        # knee lift (front view): the thigh shortens on screen (it points at the camera), shin folds back down
        kx, ky = _pt(dx, hip_y, hip_a, thigh * (1 - 0.75 * lift))
        fx, fy = _pt(kx, ky, hip_a + sg * P[side + "_kn"], shin * (1 - 0.35 * lift))
        _limb(c, [(dx, hip_y), (kx, ky), (fx, fy)], limb_w)
        _blob(c, fx + sg * 14, fy + 6, 44, 22)
    # torso: rounded body + shorts
    c.save(); c.translate(0, hip_y); c.rotate(math.radians(P["torso"]))
    tw, th = 175, 330 + breath
    c.new_path(); r_ = 70
    c.move_to(-tw / 2 + r_, -th); c.line_to(tw / 2 - r_, -th); c.curve_to(tw / 2, -th, tw / 2, -th + r_, tw / 2, -th + r_)
    c.line_to(tw / 2 + 6, 10); c.line_to(-tw / 2 - 6, 10); c.line_to(-tw / 2, -th + r_); c.curve_to(-tw / 2, -th, -tw / 2 + r_, -th, -tw / 2 + r_, -th); c.close_path()
    c.set_source_rgb(*WHITE); c.fill_preserve(); c.set_source_rgb(*INK); c.set_line_width(OUT); c.stroke()
    c.move_to(-tw / 2 - 4, -70); c.line_to(tw / 2 + 4, -70); c.set_line_width(OUT * 0.8); c.stroke()      # shorts waistband
    c.move_to(0, -40); c.line_to(0, 10); c.stroke()                                                      # shorts split
    sh_y = -th + 40
    # arms
    for side, dx in (("l", -tw / 2 + 12), ("r", tw / 2 - 12)):
        sg = -1 if side == "l" else 1
        ex, ey = _pt(dx, sh_y, sg * P[side + "_sh"], upper)
        hx, hy = _pt(ex, ey, sg * (P[side + "_sh"] + P[side + "_el"]), fore)
        _limb(c, [(dx, sh_y), (ex, ey), (hx, hy)], limb_w * 0.82)
        _blob(c, hx, hy, 30, 30)
    # neck + head
    c.save(); c.translate(0, -th); c.rotate(math.radians(P["head"]))
    _seg(c, 0, 10, 180, 40, 40)
    hr = 150; hy = -40 - hr
    _blob(c, 0, hy, hr * 0.95, hr)
    c.set_source_rgb(*INK); c.set_line_width(OUT * 0.9); c.set_line_cap(cairo.LINE_CAP_ROUND)
    for i in range(hair):   # hair strands
        a = -0.5 + i * (1.0 / max(1, hair - 1)); bx = math.sin(a) * hr * 0.55; by = hy - math.cos(a) * hr * 0.97
        c.move_to(bx, by); c.curve_to(bx + 10, by - 40, bx + 35 + 10 * i, by - 60, bx + 50 + 6 * i, by - 75 + 8 * i); c.stroke()
    _face(c, 0, hy + 10, hr, FACES.get(face, FACES["neutral"]), t, blink, talk)
    c.restore(); c.restore(); c.restore()

def _face(c, x, y, r, f, t, blink, talk):
    eyes, mouth, brows = f
    if blink and (t % 3.1) < 0.12 and eyes in ("dot", "angry", "wide"): eyes = "closed"
    c.set_source_rgb(*INK); lw = OUT * 0.9; c.set_line_width(lw); c.set_line_cap(cairo.LINE_CAP_ROUND)
    ex = r * 0.36; ey = y - r * 0.12
    for s in (-1, 1):
        px = x + s * ex
        if eyes == "dot": c.arc(px, ey, r * 0.07, 0, 7); c.fill()
        elif eyes == "wide": c.arc(px, ey, r * 0.15, 0, 7); c.set_source_rgb(*WHITE); c.fill_preserve(); c.set_source_rgb(*INK); c.stroke(); c.arc(px, ey, r * 0.06, 0, 7); c.fill()
        elif eyes == "closed": c.move_to(px - r * 0.1, ey); c.line_to(px + r * 0.1, ey); c.stroke()
        elif eyes == "happy": c.arc_negative(px, ey + r * 0.05, r * 0.1, -0.2, math.pi + 0.2); c.stroke()
        elif eyes == "angry": c.arc(px, ey + r * 0.02, r * 0.07, 0, 7); c.fill()
        if brows == "angry": c.move_to(px - s * r * 0.14, ey - r * 0.22); c.line_to(px + s * r * 0.12, ey - r * 0.13); c.stroke()
        elif brows == "worried": c.move_to(px - s * r * 0.14, ey - r * 0.14); c.line_to(px + s * r * 0.12, ey - r * 0.23); c.stroke()
        elif brows == "up": c.arc(px, ey - r * 0.12, r * 0.13, math.pi * 1.15, math.pi * 1.85); c.stroke()
    my = y + r * 0.38; mw = r * 0.32
    if talk and int(t * 9) % 2: mouth = "open"
    if mouth == "line": c.move_to(x - mw * 0.6, my); c.line_to(x + mw * 0.6, my); c.stroke()
    elif mouth == "smile": c.arc_negative(x, my - r * 0.18, mw, math.pi * 0.85, math.pi * 0.15); c.stroke()
    elif mouth == "frown": c.arc(x, my + r * 0.2, mw * 0.8, math.pi * 1.2, math.pi * 1.8); c.stroke()
    elif mouth in ("open", "o", "grit"):
        if mouth == "open": c.move_to(x - mw, my - r * 0.05); c.curve_to(x - mw, my + r * 0.35, x + mw, my + r * 0.35, x + mw, my - r * 0.05); c.close_path()
        elif mouth == "o": c.arc(x, my, r * 0.11, 0, 7)
        else: c.rectangle(x - mw * 0.8, my - r * 0.07, mw * 1.6, r * 0.14)
        c.set_source_rgb(*WHITE if mouth == "grit" else INK); c.fill_preserve(); c.set_source_rgb(*INK); c.stroke()
        if mouth == "grit":
            for i in range(1, 4): gx = x - mw * 0.8 + i * mw * 0.4; c.move_to(gx, my - r * 0.07); c.line_to(gx, my + r * 0.07); c.stroke()


# ---------------------------------------------------------------- the REAL skinny guy on the skeleton
# Head = the original drawing (face removed, faces drawn in the same style); body = code drawn to the original's
# proportions and line weight. All numbers are in the original pose's pixels (309 x 709), scaled to height h.
import os
_HERE = os.path.dirname(os.path.abspath(__file__)); _ASSETS = os.path.join(_HERE, "..", "assets")
_SPR = {}
def _sprite(name):
    if name not in _SPR: _SPR[name] = cairo.ImageSurface.create_from_png(os.path.join(_ASSETS, name))
    return _SPR[name]

LW = 11.0   # outline width of the original drawing (px at 709 tall)

def _cap(c, pts, w):
    for col, lw in ((INK, w + 2 * LW), (WHITE, w)):
        c.set_source_rgb(*col); c.set_line_width(lw); c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_line_join(cairo.LINE_JOIN_ROUND)
        c.move_to(*pts[0])
        for q in pts[1:]: c.line_to(*q)
        c.stroke()

def _oval(c, x, y, rx, ry, rot=0.0):
    c.save(); c.translate(x, y); c.rotate(rot); c.scale(rx, ry); c.arc(0, 0, 1, 0, 2 * math.pi); c.restore()
    c.set_source_rgb(*WHITE); c.fill_preserve(); c.set_source_rgb(*INK); c.set_line_width(LW); c.stroke()

def _face2(c, f, t, blink, talk):
    """faces in the original's style (head sprite pixels): round dot eyes, thick bar brows, short mouth"""
    eyes, mouth, brows = f
    if blink and (t % 3.3) < 0.12 and eyes in ("dot", "angry", "wide"): eyes = "closed"
    if talk and int(t * 9) % 2: mouth = "open"
    c.set_source_rgb(*INK); c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_line_width(12)
    for s, ex in ((-1, 118), (1, 220)):
        ey = 165
        if eyes == "dot": c.arc(ex, ey, 10, 0, 7); c.fill()
        elif eyes == "angry": c.arc(ex, ey + 3, 10, 0, 7); c.fill()
        elif eyes == "wide":
            c.arc(ex, ey, 22, 0, 7); c.set_source_rgb(*WHITE); c.fill_preserve(); c.set_source_rgb(*INK); c.set_line_width(8); c.stroke(); c.arc(ex, ey, 9, 0, 7); c.fill(); c.set_line_width(12)
        elif eyes == "closed": c.move_to(ex - 16, ey); c.line_to(ex + 16, ey); c.stroke()
        elif eyes == "happy": c.arc_negative(ex, ey + 8, 16, -0.15, math.pi + 0.15); c.stroke()
        by = 131; inner = ex - s * 28; outer = ex + s * 30
        if brows == "none": c.move_to(ex - 28, by); c.line_to(ex + 28, by); c.stroke()
        elif brows == "angry": c.move_to(outer, by - 8); c.line_to(inner, by + 10); c.stroke()
        elif brows == "worried": c.move_to(outer, by + 8); c.line_to(inner, by - 10); c.stroke()
        elif brows == "up": c.move_to(ex - 28, by - 14); c.line_to(ex + 28, by - 14); c.stroke()
    mx, my = 172, 232
    if mouth == "line": c.move_to(mx - 24, my); c.line_to(mx + 24, my); c.stroke()
    elif mouth == "smile": c.arc_negative(mx, my - 26, 34, math.pi * 0.8, math.pi * 0.2); c.stroke()
    elif mouth == "frown": c.arc(mx, my + 26, 28, math.pi * 1.2, math.pi * 1.8); c.stroke()
    elif mouth in ("open", "o", "grit"):
        c.set_line_width(9)
        if mouth == "open": c.move_to(mx - 36, my - 10); c.curve_to(mx - 34, my + 44, mx + 34, my + 44, mx + 36, my - 10); c.close_path()
        elif mouth == "o": c.arc(mx, my + 4, 16, 0, 7)
        else: c.rectangle(mx - 30, my - 12, 60, 24)
        c.set_source_rgb(*(WHITE if mouth == "grit" else INK)); c.fill_preserve(); c.set_source_rgb(*INK); c.stroke()
        if mouth == "grit":
            for gx in (mx - 10, mx + 10): c.move_to(gx, my - 12); c.line_to(gx, my + 12); c.stroke()

def draw_real(c, x, feet_y, h, pose, face="neutral", t=0.0, flip=False, blink=True, talk=False):
    """the original skinny guy, moved by the skeleton. x = body centre, feet_y = floor, h = full height."""
    P = full(pose); k = h / 709.0; cx = 155
    c.save(); c.translate(x, feet_y); c.scale(k * (-1 if flip else 1), k); c.translate(-cx, -709 + P["bob"] * 0.7)
    breath = math.sin(t * 2 * math.pi / 1.8) * 3
    # legs
    for side, hx in (("l", 120), ("r", 190)):
        sg = -1 if side == "l" else 1; lift = P[side + "_lift"]; ha = sg * P[side + "_hip"]
        kx, ky = _pt(hx, 520, ha, 92 * (1 - 0.7 * lift)); fx, fy = _pt(kx, ky, ha + sg * P[side + "_kn"], 88 * (1 - 0.3 * lift))
        _cap(c, [(hx, 520), (kx, ky), (fx, fy)], 44)
        _oval(c, fx + sg * 16, fy + 6, 40, 20)
    # torso (bean like the original), rotates around the hips
    c.save(); c.translate(cx, 530); c.rotate(math.radians(P["torso"])); c.translate(-cx, -530)
    c.new_path(); top = 305 - breath
    c.move_to(cx, top); c.curve_to(cx + 80, top, cx + 112, 370, cx + 112, 440); c.curve_to(cx + 112, 520, cx + 70, 545, cx, 545)
    c.curve_to(cx - 70, 545, cx - 112, 520, cx - 112, 440); c.curve_to(cx - 112, 370, cx - 80, top, cx, top); c.close_path()
    c.set_source_rgb(*WHITE); c.fill_preserve(); c.set_source_rgb(*INK); c.set_line_width(LW); c.stroke()
    # arms (thin, from the body edge, in front of the torso like the drawing)
    for side, sx in (("l", cx - 78), ("r", cx + 78)):
        sg = -1 if side == "l" else 1
        ex, ey = _pt(sx, 350, sg * P[side + "_sh"], 98); hx, hy = _pt(ex, ey, sg * (P[side + "_sh"] + P[side + "_el"]), 92)
        _cap(c, [(sx, 350), (ex, ey), (hx, hy)], 32)
    # head: the original drawing, blank face + code face, turns around the neck
    c.translate(cx, 318); c.rotate(math.radians(P["head"])); c.translate(-159.8, -318)
    c.set_source_surface(_sprite("rig_head_skinny_blank.png"), 0, 0); c.get_source().set_filter(cairo.FILTER_BEST); c.paint()
    _face2(c, FACES.get(face, FACES["neutral"]), t, blink, talk)
    c.restore(); c.restore()
