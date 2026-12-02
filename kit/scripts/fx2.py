"""shared drawing helpers for the doodle remakes (speech bubbles, thought bubbles, booms, stars...)."""
import math, random
import cairo
from kit import *

def rrect(c, x, y, w, h, r):
    c.new_path(); c.arc(x + r, y + r, r, math.pi, 1.5 * math.pi); c.arc(x + w - r, y + r, r, 1.5 * math.pi, 0)
    c.arc(x + w - r, y + h - r, r, 0, .5 * math.pi); c.arc(x + r, y + h - r, r, .5 * math.pi, math.pi); c.close_path()

def loop(prefix, t, fps, frames=(0, 1, 2, 3)):
    return f"{prefix}{frames[int(t * fps) % len(frames)]}"

def speech(c, lines, x, y, t, tail=-1, size=54, fade=1.0):
    if t < 0: return
    s = pop(t)
    c.save(); c.translate(x, y); c.scale(s, s)
    c.select_font_face(FONT_HAND); c.set_font_size(size)
    lh = size * 1.3
    w = max(c.text_extents(l).x_advance for l in lines) + 70; h = lh * len(lines) + 40
    c.push_group()
    tx = tail * 60
    c.move_to(tx - 26, h / 2 - 3); c.line_to(tx + tail * 40, h / 2 + 70); c.line_to(tx + 26, h / 2 - 3); c.close_path()
    c.set_source_rgb(1, 1, 1); c.fill_preserve(); c.set_source_rgb(*INK); c.set_line_width(6); c.stroke()
    rrect(c, -w / 2, -h / 2, w, h, 34); c.set_source_rgb(1, 1, 1); c.fill_preserve(); c.set_source_rgb(*INK); c.stroke()
    c.set_source_rgb(1, 1, 1); c.rectangle(tx - 22, h / 2 - 12, 44, 12); c.fill()
    c.set_source_rgb(*INK)
    for k, l in enumerate(lines):
        e = c.text_extents(l); c.move_to(-e.x_advance / 2, -h / 2 + 20 + lh * (k + 0.78)); c.show_text(l)
    c.pop_group_to_source(); c.paint_with_alpha(fade)
    c.restore()

def thought(c, x, y, w, h, t, tail_to):
    """hand-drawn thought cloud that pops in; returns scale so callers can draw inside."""
    s = pop(t, 0.3)
    c.save(); c.translate(x, y); c.scale(s, s)
    # trailing dots toward the thinker
    tx, ty = tail_to[0] - x, tail_to[1] - y
    for k, r in ((0.55, 26), (0.78, 17), (0.95, 10)):
        c.new_path(); c.arc(tx * k, ty * k + h * 0.1, r, 0, 6.29); c.set_source_rgb(1, 1, 1); c.fill_preserve(); c.set_source_rgb(*INK); c.set_line_width(6); c.stroke()
    c.new_path(); rrect(c, -w / 2, -h / 2, w, h, 60)
    c.set_source_rgb(1, 1, 1); c.fill_preserve(); c.set_source_rgb(*INK); c.set_line_width(7); c.stroke()
    c.restore()
    return s

def boom(c, x, y, r, t, dur=0.7, colors=((1, 0.55, 0.15), (0.95, 0.25, 0.18), (1, 0.85, 0.3))):
    """cartoon explosion: spiky bursts + smoke puffs that grow and fade."""
    if t < 0 or t > dur: return
    u = t / dur; a = 1 - max(0, (u - 0.6) / 0.4)
    for li, col in enumerate(colors):
        rr = r * (0.45 + 0.9 * ease_out(u * 1.6)) * (1 - li * 0.25)
        c.save(); c.translate(x, y); c.rotate(li * 0.4 + u * 0.3); c.new_path()
        n = 14
        for i in range(n * 2):
            ang = i * math.pi / n; q = rr if i % 2 == 0 else rr * 0.62
            jitter = random.Random(i * 13 + li).uniform(0.85, 1.15)
            c.line_to(q * jitter * math.cos(ang), q * jitter * math.sin(ang))
        c.close_path(); c.set_source_rgba(*col, a); c.fill_preserve()
        if li == 0: c.set_source_rgba(*INK, a); c.set_line_width(6); c.stroke()
        else: c.new_path()
        c.restore()
    for i in range(7):
        rnd = random.Random(i * 7); ang = rnd.uniform(0, 6.28); dist = r * (0.6 + 0.8 * u)
        c.new_path(); c.arc(x + math.cos(ang) * dist, y + math.sin(ang) * dist, r * 0.22 * (0.5 + u), 0, 6.29)
        c.set_source_rgba(0.55, 0.55, 0.55, 0.7 * a); c.fill()

def dizzy_stars(c, x, y, t, rx=90, ry=26):
    for i in range(4):
        ang = t * 5 + i * math.pi / 2; px, py = x + math.cos(ang) * rx, y + math.sin(ang) * ry
        c.save(); c.translate(px, py); c.rotate(t * 4); c.new_path()
        for k in range(10):
            q = 22 if k % 2 == 0 else 9; aa = k * math.pi / 5 - math.pi / 2
            c.line_to(q * math.cos(aa), q * math.sin(aa))
        c.close_path(); c.set_source_rgb(1, 0.85, 0.25); c.fill_preserve(); c.set_source_rgb(*INK); c.set_line_width(3.5); c.stroke(); c.restore()

def hearts(c, x, y, t, n=5, spread=160):
    for i in range(n):
        ph = (t * 0.9 + i / n) % 1; r = random.Random(i)
        px = x + r.uniform(-spread, spread) + math.sin(ph * 6 + i) * 14; py = y - ph * 260
        s = 26 * (0.6 + 0.4 * math.sin(ph * math.pi)); a = 1 - ph
        c.save(); c.translate(px, py); c.new_path()
        c.move_to(0, s * 0.9); c.curve_to(-s * 1.4, -s * 0.2, -s * 0.7, -s * 1.3, 0, -s * 0.5)
        c.curve_to(s * 0.7, -s * 1.3, s * 1.4, -s * 0.2, 0, s * 0.9); c.close_path()
        c.set_source_rgba(0.93, 0.25, 0.35, a); c.fill_preserve(); c.set_source_rgba(*INK, a); c.set_line_width(4); c.stroke(); c.restore()

def zoom_on(c, cx, cy, z):
    c.translate(W / 2, H / 2); c.scale(z, z); c.translate(-cx, -cy)

def burst_bg(c, t, cx=540, cy=1000):
    """black/white manga impact frame."""
    c.set_source_rgb(1, 1, 1); c.paint()
    c.set_source_rgb(*INK)
    for i in range(60):
        r = random.Random(i + int(t * 20) * 100); ang = i / 60 * 6.283 + r.uniform(-.03, .03); wdt = r.uniform(0.02, 0.05)
        r0 = r.uniform(180, 380)
        c.move_to(cx + math.cos(ang) * r0, cy + math.sin(ang) * r0)
        c.line_to(cx + math.cos(ang - wdt) * 2400, cy + math.sin(ang - wdt) * 2400)
        c.line_to(cx + math.cos(ang + wdt) * 2400, cy + math.sin(ang + wdt) * 2400); c.close_path(); c.fill()

def end_card(c, t, lines, pose_name="jacked_crossed"):
    ground(c, 1560)
    sx, sy = breathe(t); draw_pose(c, pose_name, 540, 1560, 820, sx=sx, sy=sy)
    a = pop(t - 0.15)
    c.save(); c.translate(540, 640); c.scale(a, a)
    c.set_source_rgb(0.80, 0.93, 0.62); c.rectangle(-270, -80, 540, 160); c.fill_preserve()
    c.set_source_rgb(*INK); c.set_line_width(7); c.stroke()
    icon(c, -245, -60, 120)
    c.select_font_face(FONT_BADGE); c.set_font_size(88); c.set_source_rgb(*INK); c.move_to(-105, 32); c.show_text("Orbiont")
    c.restore()
    caption(c, lines, t=t, cy=330, size=70)
