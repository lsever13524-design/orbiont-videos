"""Cartoony sound effects, synthesised (no downloads needed), plus a tiny mixer.

    from sfx import Track
    tr = Track(duration)
    tr.add("ding", 1.2); tr.add("pop", 3.0, gain=0.8)
    tr.mux("video.mp4", "video_with_sound.mp4")
"""
import math, random, subprocess, wave
import numpy as np

SR = 44100

def _t(d): return np.arange(int(SR * d)) / SR
def _env(n, a=0.005, r=0.1):
    e = np.ones(n); na, nr = int(SR * a), int(SR * r)
    if na: e[:na] = np.linspace(0, 1, na)
    if nr: e[-nr:] *= np.linspace(1, 0, nr)
    return e
def _noise(d, seed=0): return np.random.default_rng(seed).uniform(-1, 1, int(SR * d))
def _lowpass(x, k):
    if k <= 1: return x
    return np.convolve(x, np.ones(k) / k, mode="same")
def _sweep(f0, f1, d, shape=np.sin):
    t = _t(d); f = np.linspace(f0, f1, len(t)); return shape(2 * np.pi * np.cumsum(f) / SR)

def ding(pitch=1.0):
    out = []
    for f, d in ((1318 * pitch, 0.12), (1760 * pitch, 0.35)):
        t = _t(d); x = np.sin(2 * np.pi * f * t) * np.exp(-t * 9) + 0.3 * np.sin(2 * np.pi * 2 * f * t) * np.exp(-t * 14)
        out.append(x)
    return np.concatenate(out) * 0.55

def sad_ding():
    out = []
    for f, d in ((880, 0.14), (622, 0.4)):
        t = _t(d); out.append(np.sin(2 * np.pi * f * t) * np.exp(-t * 6))
    return np.concatenate(out) * 0.5

def buzz(d=0.35):
    t = _t(d); x = np.sign(np.sin(2 * np.pi * 150 * t)) * (np.sin(2 * np.pi * 14 * t) > 0)
    return _lowpass(x, 8) * 0.25 * _env(len(t), 0.01, 0.05)

def pop(pitch=1.0):
    t = _t(0.12); return _sweep(900 * pitch, 250 * pitch, 0.12) * np.exp(-t * 30) * 0.8

def boing():
    t = _t(0.45); f = 220 + 120 * np.sin(2 * np.pi * 9 * t) * np.exp(-t * 4)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 5) * 0.7

def whoosh(d=0.3, up=True):
    n = _noise(d, 3); t = _t(d)
    k = np.linspace(30, 4, len(t)).astype(int) if up else np.linspace(4, 30, len(t)).astype(int)
    out = np.array([n[max(0, i - kk):i + 1].mean() for i, kk in enumerate(k)])
    return out * np.sin(np.pi * t / d) * 1.6

def thud():
    t = _t(0.35); x = np.sin(2 * np.pi * np.cumsum(np.linspace(120, 45, len(t))) / SR) * np.exp(-t * 12)
    return (x + _lowpass(_noise(0.35, 5), 6) * np.exp(-t * 30) * 0.6) * 0.95

def alarm(d=1.1):
    t = _t(d); x = np.sign(np.sin(2 * np.pi * 1900 * t)) * (np.sin(2 * np.pi * 8 * t) > 0)
    return _lowpass(x, 3) * 0.18

def click(seed=0):
    t = _t(0.03); return _noise(0.03, seed) * np.exp(-t * 220) * 0.55

def crunch(seed=0):
    t = _t(0.18); g = _noise(0.18, seed) * (np.random.default_rng(seed + 9).uniform(0, 1, len(t)) > 0.9)
    return _lowpass(g, 2) * np.exp(-t * 14) * 0.9

def sparkle(seed=0):
    rng = random.Random(seed); out = np.zeros(int(SR * 0.7))
    for i in range(6):
        f = rng.choice([2093, 2349, 2637, 3136, 3520]); st = int(SR * i * 0.07); t = _t(0.25)
        s = np.sin(2 * np.pi * f * t) * np.exp(-t * 18) * 0.25
        out[st:st + len(s)] += s[:len(out) - st]
    return out

def coin():
    a = np.sin(2 * np.pi * 988 * _t(0.07)); t = _t(0.3); b = np.sin(2 * np.pi * 1319 * t) * np.exp(-t * 8)
    return np.concatenate([a, b]) * 0.4

def snore():
    t = _t(0.8); x = _lowpass(_noise(0.8, 11), 25) * np.sin(np.pi * t / 0.8) * (1 + 0.5 * np.sin(2 * np.pi * 30 * t))
    return x * 2.2

def error():
    t = _t(0.35); return np.sign(np.sin(2 * np.pi * 180 * t)) * _env(len(t), 0.005, 0.05) * 0.22

def mumble(n_syll, pitch=1.0, seed=0):
    """Animal-Crossing style talking blips."""
    rng = random.Random(seed); out = []
    for i in range(n_syll):
        f = 330 * pitch * rng.uniform(0.85, 1.35); d = rng.uniform(0.06, 0.09); t = _t(d)
        s = (np.sign(np.sin(2 * np.pi * f * t)) * 0.4 + np.sin(2 * np.pi * f * t) * 0.6) * _env(len(t), 0.005, 0.02) * 0.32
        out.append(s); out.append(np.zeros(int(SR * 0.018)))
    return np.concatenate(out)


# ---------------------------------------------------------------- voices
def _biquad_bp(x, f, q):
    from scipy.signal import lfilter
    w = 2 * np.pi * f / SR; al = np.sin(w) / (2 * q)
    b = [al, 0, -al]; a = [1 + al, -2 * np.cos(w), 1 - al]
    return lfilter(b, a, x)

def _glottal(f0_curve):
    ph = np.cumsum(f0_curve) / SR
    return (ph % 1.0) * 2 - 1            # sawtooth = buzzy vocal source

VOWELS = {"a": (800, 1200, 2500), "e": (400, 2000, 2600), "i": (300, 2300, 3000), "o": (500, 900, 2400), "u": (350, 700, 2300)}

def _vowel(src, v, mix=(1.0, 0.55, 0.25)):
    return sum(_biquad_bp(src, f, 6) * g for f, g in zip(VOWELS[v], mix))

def gibberish(n_syll, pitch=1.0, seed=0):
    """Sims-style nonsense talking: buzzy voice through vowel formants, little consonant clicks."""
    rng = random.Random(seed); out = []
    base = 210 * pitch
    for i in range(n_syll):
        d = rng.uniform(0.09, 0.15); t = _t(d)
        f0 = base * rng.uniform(0.9, 1.25) * (1 + 0.08 * np.sin(np.linspace(0, np.pi, len(t))))
        if i == n_syll - 1: f0 = f0 * np.linspace(1.0, 0.82 if rng.random() < .6 else 1.2, len(t))   # phrase-end inflection
        v = _vowel(_glottal(f0), rng.choice("aeiou"))
        v = v * _env(len(t), 0.012, 0.03)
        cons = _lowpass(_noise(0.018, seed * 31 + i), 2) * 0.25 * np.linspace(1, 0, int(SR * 0.018))
        out += [cons, v, np.zeros(int(SR * rng.uniform(0.01, 0.04)))]
    x = np.concatenate(out); return x / (np.max(np.abs(x)) or 1) * 0.5

def wahwah(n_syll, pitch=1.0, seed=0):
    """Muted-trombone 'wah wah' adult talk: brass buzz whose brightness opens and closes each syllable."""
    rng = random.Random(seed); out = []
    for i in range(n_syll):
        d = rng.uniform(0.13, 0.22); t = _t(d); n = len(t)
        f0 = 150 * pitch * rng.uniform(0.85, 1.2) * np.linspace(1.0, rng.uniform(0.92, 1.06), n)
        src = _glottal(f0) * 0.7 + np.sign(np.sin(2 * np.pi * np.cumsum(f0) / SR)) * 0.3
        open_ = np.sin(np.linspace(0, np.pi, n)) ** 0.7               # mute opens then closes: "wah"
        dark = _biquad_bp(src, 500, 3); bright = _biquad_bp(src, 1300, 3)
        v = (dark * (1 - open_) * 0.7 + bright * open_) * _env(n, 0.015, 0.04)
        out += [v, np.zeros(int(SR * rng.uniform(0.015, 0.05)))]
    x = np.concatenate(out); return x / (np.max(np.abs(x)) or 1) * 0.5

def wail(d=0.8, pitch=1.0, seed=0):
    """cartoon 'waaaah' cry: vowel a->u, falling pitch, wobbly vibrato, plus a sniff."""
    t = _t(d); n = len(t)
    f0 = 420 * pitch * np.linspace(1.15, 0.75, n) * (1 + 0.05 * np.sin(2 * np.pi * 7 * t))
    src = _glottal(f0)
    a = _vowel(src, "a"); u = _vowel(src, "u"); k = np.linspace(0, 1, n)
    v = (a * (1 - k) + u * k) * _env(n, 0.04, 0.15)
    sniff = _biquad_bp(_noise(0.12, seed), 2500, 2) * np.sin(np.linspace(0, np.pi, int(SR * 0.12))) * 0.6
    x = np.concatenate([v / (np.max(np.abs(v)) or 1) * 0.55, np.zeros(int(SR * 0.05)), sniff])
    return x

SOUNDS = {"ding": ding, "sad_ding": sad_ding, "buzz": buzz, "pop": pop, "boing": boing, "whoosh": whoosh, "thud": thud,
          "alarm": alarm, "click": click, "crunch": crunch, "sparkle": sparkle, "coin": coin, "snore": snore,
          "error": error, "mumble": mumble,
          "gibberish": gibberish, "wahwah": wahwah, "wail": wail}

class Track:
    def __init__(self, duration):
        self.buf = np.zeros(int(SR * (duration + 1)))
        self.duration = duration
    def add(self, name, at, gain=1.0, **kw):
        s = SOUNDS[name](**kw) * gain
        i = int(at * SR); j = min(len(self.buf), i + len(s))
        if i < len(self.buf): self.buf[i:j] += s[:j - i]
    def write(self, path):
        x = self.buf[:int(SR * self.duration)]
        peak = np.max(np.abs(x)) or 1; x = np.tanh(x / peak * 1.4) * 0.85      # gentle limiter
        pcm = (x * 32767).astype(np.int16)
        with wave.open(path, "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())
    def mux(self, video, out):
        wav = out + ".wav"; self.write(wav)
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", video, "-i", wav, "-map", "0:v", "-map", "1:a", "-c:v", "copy",
                        "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", out], check=True)
        return out
