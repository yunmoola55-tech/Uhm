#!/usr/bin/env python3
"""
make_audio.py - synthesizes every sound in the game (no samples used, all generated):

  SFX : inhale, exhale, cough_1..3, lighter_flick, flame, crackle, gulp, paper, notify, blink, screw
  MUSIC: music_chill.wav   (indica-style: slow, warm, hazy)
         music_geeked.wav  (sativa/hybrid-style: fast trap, dark bells, rolling hats)
The game fades these in with how high you are on weed.

Usage: python3 tools/make_audio.py <assets-folder>      (needs numpy + scipy)
"""
import sys, os
import numpy as np
from scipy import signal
from scipy.io import wavfile

SR = 22050
rng = np.random.default_rng(7)


# ----------------------------------------------------------------------------- basics
def t_arr(sec): return np.arange(int(SR * sec)) / SR
def noise(sec): return rng.standard_normal(int(SR * sec))
def env_ad(n, a, d, curve=3.0):
    t = np.arange(n) / SR; e = np.minimum(t / max(a, 1e-4), 1.0) * np.exp(-np.maximum(t - a, 0) * curve / max(d, 1e-4)); return e
def bp(x, lo, hi, order=2):
    lo = max(lo, 20); hi = min(hi, SR / 2 - 100); sos = signal.butter(order, [lo, hi], btype="band", fs=SR, output="sos"); return signal.sosfilt(sos, x)
def lp(x, fc, order=2): sos = signal.butter(order, min(fc, SR / 2 - 100), btype="low", fs=SR, output="sos"); return signal.sosfilt(sos, x)
def hp(x, fc, order=2): sos = signal.butter(order, max(fc, 20), btype="high", fs=SR, output="sos"); return signal.sosfilt(sos, x)
def norm(x, peak=0.9): m = np.max(np.abs(x)) + 1e-9; return x / m * peak
def save(path, x):
    x = np.clip(x, -1, 1); wavfile.write(path, SR, (x * 32767).astype(np.int16))
def fade_edges(x, ms=8):
    n = int(SR * ms / 1000); x = x.copy(); x[:n] *= np.linspace(0, 1, n); x[-n:] *= np.linspace(1, 0, n); return x
def midi(m): return 440.0 * 2 ** ((np.asarray(m, float) - 69) / 12)
def add(buf, start, sig, gain=1.0):
    s = int(start); e = min(len(buf), s + len(sig))
    if s < len(buf) and e > s: buf[s:e] += sig[: e - s] * gain


def reverb(x, sec=0.9, wet=0.3, loopable=True):
    n = int(SR * sec); ir = rng.standard_normal(n) * np.exp(-np.arange(n) / SR * 5.0 / sec); ir = lp(ir, 5000)
    ir /= np.sqrt(np.sum(ir ** 2))
    if loopable:                                           # render two copies, keep the second: the tail wraps around the loop point
        y = signal.fftconvolve(np.concatenate([x, x]), ir)[: 2 * len(x)][len(x):]
    else:
        y = signal.fftconvolve(x, ir)[: len(x)]
    return x * (1 - wet * 0.5) + y * wet


def delay(x, secs, fb=0.35, wet=0.3):
    d = int(SR * secs); y = np.zeros(len(x) * 2); y[: len(x)] = x
    out = np.zeros_like(y); out[:] = y
    for k in range(1, 6): out[k * d:] += y[: len(y) - k * d] * (fb ** k)
    out = out[: len(x)] + out[len(x): 2 * len(x)]          # wrap the echo tail
    return x * (1 - wet * 0.3) + out * wet


# ----------------------------------------------------------------------------- SFX
def inhale():
    sec = 7.0; n = int(SR * sec); t = np.arange(n) / SR
    x = noise(sec)
    sweep = 900 + 1500 * (1 - np.exp(-t / 1.1))                          # airflow narrows as you draw
    out = np.zeros(n); blk = 1024
    for i in range(0, n, blk):                                           # time-varying band-pass, block by block
        seg = x[i:i + blk]; f = sweep[min(i, n - 1)]
        out[i:i + blk] = bp(np.concatenate([np.zeros(64), seg]), f * 0.6, f * 1.5)[64:64 + len(seg)] if len(seg) > 8 else 0
    swell = np.minimum(t / 0.25, 1.0) * (0.75 + 0.25 * np.sin(t * 1.3))
    bubble = lp(noise(sec), 300) * (rng.random(n) < 0.0006).astype(float).cumsum() * 0                # placeholder (none)
    crackle = np.zeros(n)
    for p in rng.random(int(sec * 9)) * n:                                # e-liquid sizzle: tiny pops
        k = int(p); L = 120
        if k + L < n: crackle[k:k + L] += np.exp(-np.arange(L) / 18.0) * rng.standard_normal(L) * 0.5
    y = out * swell * 0.9 + hp(crackle, 1500) * 0.25 * swell
    return fade_edges(norm(y, 0.8), 20)


def exhale():
    sec = 2.4; n = int(SR * sec); t = np.arange(n) / SR
    y = lp(noise(sec), 1800) * np.exp(-t * 1.5) * np.minimum(t / 0.12, 1.0)
    y += bp(noise(sec), 2500, 5500) * np.exp(-t * 3.2) * 0.25
    return fade_edges(norm(y, 0.55), 20)


def cough(k):
    sec = 0.55; n = int(SR * sec); t = np.arange(n) / SR
    f0 = [150, 175, 130][k % 3]; glot = np.zeros(n)
    for h in range(1, 14): glot += np.sin(2 * np.pi * f0 * (1 - 0.25 * t) * h * t) / h               # glottal buzz, pitch falling
    voiced = bp(glot, 350, 1400) * env_ad(n, 0.01, 0.18, 4.0)
    burst = bp(noise(sec), 500, 3500) * env_ad(n, 0.004, 0.09, 5.0)
    breath = lp(noise(sec), 2000) * np.exp(-np.maximum(t - 0.12, 0) * 9.0) * np.minimum(t / 0.1, 1.0) * 0.35
    return fade_edges(norm(voiced * 0.9 + burst * 1.3 + breath, 0.85), 5)


def lighter_flick():
    sec = 0.22; n = int(SR * sec); t = np.arange(n) / SR
    scrape = bp(noise(sec), 2500, 8000) * env_ad(n, 0.002, 0.05, 4.0) * 0.6
    click = np.zeros(n); click[int(0.055 * SR)] = 1.0
    click = signal.sosfilt(signal.butter(2, [2600, 3400], btype="band", fs=SR, output="sos"), click) * 6
    ring = np.sin(2 * np.pi * 3100 * t) * np.exp(-np.maximum(t - 0.055, 0) * 60) * (t > 0.055) * 0.5
    return fade_edges(norm(scrape + click + ring, 0.8), 3)


def flame():
    sec = 1.5; n = int(SR * sec); t = np.arange(n) / SR
    y = bp(noise(sec), 150, 1500) * (0.7 + 0.3 * np.sin(2 * np.pi * 11 * t)) + hp(noise(sec), 3500) * 0.08
    y *= np.minimum(t / 0.06, 1.0)
    y = np.concatenate([y[: n // 2], y[n // 2:]]); xf = int(SR * 0.05)
    y[:xf] = y[:xf] * np.linspace(0, 1, xf) + y[-xf:] * np.linspace(1, 0, xf)                         # loop-friendly
    return norm(y, 0.5)


def crackle():
    sec = 3.0; n = int(SR * sec); y = np.zeros(n)
    for p in rng.random(int(sec * 14)) * n:                                    # a joint's little pops
        k = int(p); L = int(rng.integers(80, 260)); amp = rng.random() ** 2
        if k + L < n: y[k:k + L] += np.exp(-np.arange(L) / rng.uniform(10, 40)) * rng.standard_normal(L) * amp
    y = hp(y, 800); y += lp(noise(sec), 900) * 0.02
    return fade_edges(norm(y, 0.6), 30)


def gulp():
    sec = 1.5; n = int(SR * sec); y = np.zeros(n)
    for i, st in enumerate((0.1, 0.55, 1.0)):
        L = int(SR * 0.28); t = np.arange(L) / SR
        f = 190 - 70 * t / 0.28; tone = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 9)
        wet = bp(noise(0.28), 300, 1400) * np.exp(-t * 11) * 0.8
        add(y, st * SR, tone * 0.8 + wet, 1.0)
    for p in rng.random(10) * n * 0.8:                                          # bubbles
        L = int(SR * 0.05); t = np.arange(L) / SR; f = rng.uniform(500, 1100) * (1 + 3 * t)
        add(y, p, np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 60), 0.15)
    return fade_edges(norm(y, 0.8), 10)


def paper():
    sec = 0.7; n = int(SR * sec); y = np.zeros(n)
    for st in (0.0, 0.18, 0.4):
        L = int(SR * 0.16); y_ = bp(noise(0.16), 2500, 7500) * env_ad(L, 0.01, 0.1, 3.0); add(y, st * SR, y_, 0.8)
    return fade_edges(norm(y, 0.5), 5)


def notify():
    sec = 0.9; n = int(SR * sec); t = np.arange(n) / SR; y = np.zeros(n)
    for st, f in ((0.0, 659.3), (0.14, 987.8)):
        L = int(SR * 0.7); tt = np.arange(L) / SR
        add(y, st * SR, (np.sin(2 * np.pi * f * tt) + 0.3 * np.sin(2 * np.pi * 2 * f * tt)) * np.exp(-tt * 5.0), 1.0)
    return fade_edges(norm(y, 0.55), 5)


def blink():
    y = np.zeros(int(SR * 0.9))
    for st in (0.0, 0.25, 0.5):
        L = int(SR * 0.1); t = np.arange(L) / SR; add(y, st * SR, np.sin(2 * np.pi * 1800 * t) * np.exp(-t * 30), 1.0)
    return fade_edges(norm(y, 0.45), 3)


def screw():
    sec = 1.1; y = np.zeros(int(SR * sec))
    for i in range(9):
        L = int(SR * 0.04); t = np.arange(L) / SR; f = 900 + 90 * i
        add(y, (0.05 + i * 0.1) * SR, (np.sin(2 * np.pi * f * t) * 0.5 + bp(noise(0.04), 1500, 5000) * 0.6) * np.exp(-t * 90), 1.0)
    return fade_edges(norm(y, 0.5), 3)


# ----------------------------------------------------------------------------- music
def kick(L=0.32):
    n = int(SR * L); t = np.arange(n) / SR; f = 45 + 110 * np.exp(-t * 28)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 9) * 1.0


def clap():
    y = np.zeros(int(SR * 0.3))
    for st in (0.0, 0.012, 0.024, 0.036):
        L = int(SR * 0.1); n_ = bp(noise(0.1), 1200, 4500) * np.exp(-np.arange(L) / SR * 45); add(y, st * SR, n_, 0.7)
    return y


def hat(L=0.05, open_=False):
    L = 0.22 if open_ else L; n = int(SR * L); return hp(noise(L), 6000) * np.exp(-np.arange(n) / SR * (14 if open_ else 70))


def s808(f, L=0.9):
    n = int(SR * L); t = np.arange(n) / SR; fr = f * (1 + 0.6 * np.exp(-t * 30))
    return np.tanh(2.2 * np.sin(2 * np.pi * np.cumsum(fr) / SR)) * np.exp(-t * 3.2) * np.minimum(t / 0.004, 1.0)


def bell(f, L=1.4):
    n = int(SR * L); t = np.arange(n) / SR
    mod = np.sin(2 * np.pi * f * 3.5 * t) * 3.0 * np.exp(-t * 4)
    return np.sin(2 * np.pi * f * t + mod) * np.exp(-t * 3.2) * np.minimum(t / 0.003, 1.0)


def pad(freqs, L):
    n = int(SR * L); t = np.arange(n) / SR; y = np.zeros(n)
    for f in freqs:
        for det in (-0.006, 0.0, 0.006):
            y += signal.sawtooth(2 * np.pi * f * (1 + det) * t) * 0.15
    y = lp(y, 1400); a = np.minimum(t / (L * 0.25), 1.0) * np.minimum((L - t) / (L * 0.3), 1.0); return y * a


def epiano(f, L=1.6):
    n = int(SR * L); t = np.arange(n) / SR
    y = np.sin(2 * np.pi * f * t + 1.6 * np.exp(-t * 6) * np.sin(2 * np.pi * f * t)) * np.exp(-t * 2.4)
    y += 0.3 * np.sin(2 * np.pi * f * 2.0 * t) * np.exp(-t * 4.5)
    return y * np.minimum(t / 0.004, 1.0) * (0.85 + 0.15 * np.sin(2 * np.pi * 5.0 * t))


def music_geeked():
    bpm = 140; beat = 60 / bpm; step = beat / 4; bars = 16; N = int(SR * beat * 4 * bars); out = np.zeros(N)
    roots = [41, 41, 37, 37, 44, 44, 39, 39] * 2                       # F2 Db2 Ab2 Eb2 (as 808s, one octave down)
    roots = [r - 12 + 12 for r in roots]
    scale = [65, 68, 72, 75, 77, 80, 84]                               # F minor pentatonic-ish bells
    for bar in range(bars):
        b0 = bar * 16
        for s_ in (0, 7, 10):                                           # kick
            add(out, (b0 + s_) * step * SR, kick(), 0.8)
        add(out, (b0 + 8) * step * SR, clap(), 0.8)                    # half-time clap
        for s_ in range(16):                                            # hats with rolls
            vel = 0.5 if s_ % 2 else 0.75
            if s_ in (14, 15) and bar % 2 == 1:                          # fast roll
                for k in range(3): add(out, (b0 + s_) * step * SR + k * step * SR / 3, hat(), vel * 0.5)
            else:
                add(out, (b0 + s_) * step * SR, hat(open_=(s_ == 6 and bar % 4 == 3)), vel * 0.7)
        r = roots[bar]
        for s_, ln in ((0, 0.9), (3, 0.3), (6, 0.5), (11, 0.7)):        # 808 line
            add(out, (b0 + s_) * step * SR, s808(midi(r), ln), 0.5)
        # bell arpeggio: random walk on the scale, with a motif that repeats every 2 bars
        rr = np.random.default_rng(100 + bar % 2)
        for s_ in range(0, 16, 2):
            if rr.random() < 0.75:
                add(out, (b0 + s_) * step * SR, bell(midi(scale[rr.integers(0, len(scale))] + (12 if rr.random() < 0.2 else 0)), 1.0), 0.5)
        if bar % 4 == 3:                                                # reverse-ish riser into the next phrase
            n = int(SR * beat * 2); t = np.arange(n) / SR; ris = hp(noise(beat * 2), 2000) * (t / t[-1]) ** 2 * 0.25; add(out, (b0 + 8) * step * SR, ris, 1.0)
    out = delay(out, step * 3 / 1.0, fb=0.4, wet=0.35)
    out = reverb(out, 1.1, 0.22)
    out = np.tanh(out * 0.55)
    return norm(out, 0.62)


def music_chill():
    bpm = 78; beat = 60 / bpm; bars = 16; N = int(SR * beat * 4 * bars); out = np.zeros(N)
    chords = [[57, 60, 64, 67, 71], [53, 57, 60, 64, 67], [48, 55, 59, 64, 67], [55, 59, 62, 66, 69]]   # Am9  Fmaj9  Cmaj7  G6
    roots = [33, 29, 36, 31]
    for bar in range(bars):
        b0 = bar * 4 * beat * SR; ch = chords[bar % 4]
        add(out, b0, pad([midi(m - 12) for m in ch[:4]], beat * 4.2), 0.55)
        for i, m in enumerate(ch):                                          # slow rolled e-piano chord
            add(out, b0 + (i * 0.035) * SR, epiano(midi(m)), 0.16)
        for beat_i in (0, 2):                                                # soft kick
            add(out, b0 + beat_i * beat * SR, kick(0.4), 0.55)
        for beat_i in (1, 3):                                                # rim / snare
            add(out, b0 + beat_i * beat * SR, bp(noise(0.12), 1500, 4500) * np.exp(-np.arange(int(SR * 0.12)) / SR * 40), 0.4)
        for e in range(8):                                                   # swung hats
            sw = beat * 0.5 * (1.0 + (0.18 if e % 2 else 0.0)) * (e // 2 * 2 + (e % 2)) / max(e, 1) if False else e * beat * 0.5 + (0.06 * beat if e % 2 else 0)
            add(out, b0 + sw * SR, hat(), 0.18 if e % 2 else 0.28)
        add(out, b0, s808(midi(roots[bar % 4]), 2.2), 0.55)
        rr = np.random.default_rng(bar)
        for e in range(8):                                                   # sparse lofi melody
            if rr.random() < 0.38:
                add(out, b0 + (e * 0.5 + 0.03 * rr.random()) * beat * SR, epiano(midi(ch[rr.integers(1, 5)] + 12), 1.2), 0.11)
    # vinyl dust
    for p in rng.random(int(len(out) / SR * 5)) * N:
        k = int(p); L = 60
        if k + L < N: out[k:k + L] += np.exp(-np.arange(L) / 10.0) * rng.standard_normal(L) * 0.012
    out = reverb(lp(out, 7000), 1.6, 0.35)
    out = np.tanh(out * 0.9)
    return norm(out, 0.65)


if __name__ == "__main__":
    out_dir = sys.argv[1] if len(sys.argv) > 1 else "assets"
    d = os.path.join(out_dir, "audio"); os.makedirs(d, exist_ok=True)
    sfx = {"inhale": inhale(), "exhale": exhale(), "cough_1": cough(0), "cough_2": cough(1), "cough_3": cough(2),
           "lighter_flick": lighter_flick(), "flame": flame(), "crackle": crackle(), "gulp": gulp(), "paper": paper(),
           "notify": notify(), "blink": blink(), "screw": screw()}
    for k, v in sfx.items(): save(os.path.join(d, k + ".wav"), v)
    save(os.path.join(d, "music_chill.wav"), music_chill())
    save(os.path.join(d, "music_geeked.wav"), music_geeked())
    print("wrote", len(sfx) + 2, "wav files to", d)
