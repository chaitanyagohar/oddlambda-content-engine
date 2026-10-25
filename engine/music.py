"""Original, royalty-free music generated from code and arranged to the storyboard.

Every track is composed fresh from (preset, seed, key, bpm) and the storyboard's cut times:
  * the bar grid is shifted so the drop scene lands on a downbeat
  * scenes marked "energy": "low" thin the drums out (a breakdown) with a riser back in
  * every cut gets a whoosh/hit matched to its transition; montage scenes get beat hits
  * the outro / "impact" scene gets a boom and a held final chord
Output: 48 kHz stereo WAV, loudness-normalised to -14 LUFS (Instagram/Facebook friendly).
"""
from __future__ import annotations

import subprocess
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from scipy import signal
from scipy.io import wavfile

from .util import FFMPEG

SR = 48000
NOTE = {"C": 0, "C#": 1, "Db": 1, "D": 2, "D#": 3, "Eb": 3, "E": 4, "F": 5, "F#": 6, "Gb": 6, "G": 7, "G#": 8, "Ab": 8, "A": 9, "A#": 10, "Bb": 10, "B": 11}

# progressions as scale degrees (0-based) in the chosen mode
PROGS = {
    "minor": [[0, 5, 2, 6], [0, 3, 5, 4], [0, 6, 5, 6], [5, 6, 0, 0], [0, 2, 6, 3], [0, 5, 3, 4]],
    "major": [[0, 4, 5, 3], [5, 3, 0, 4], [0, 3, 4, 3], [0, 5, 3, 4], [3, 4, 0, 5]],
}
SCALE = {"minor": [0, 2, 3, 5, 7, 8, 10], "major": [0, 2, 4, 5, 7, 9, 11], "dorian": [0, 2, 3, 5, 7, 9, 10]}

PRESETS = {
    # name: default bpm, mode, description
    "drive":     {"bpm": 120, "mode": "minor", "desc": "Driving four-on-the-floor, offbeat bass, 16th plucks. Sporty, confident."},
    "house":     {"bpm": 124, "mode": "minor", "desc": "Deep-house groove: open hats, chord stabs, syncopated sub. Stylish, premium."},
    "cinematic": {"bpm": 100, "mode": "minor", "desc": "Toms, booms, string-like pads and a pulsing ostinato. Big reveals, launches."},
    "minimal":   {"bpm": 118, "mode": "dorian", "desc": "Tight clicks, sub bass, pentatonic bleeps, glitch stutters. Tech, SaaS, dev tools."},
    "lofi":      {"bpm": 86, "mode": "major", "desc": "Swung dusty drums, electric-piano chords, vinyl crackle. Warm, human, behind-the-scenes."},
    "future":    {"bpm": 140, "mode": "minor", "desc": "Half-time 808s, hat rolls, supersaw chords. Bold, youthful, fashion/sport."},
}


@dataclass
class Plan:
    duration: float
    cuts: list[float]
    drop: float
    impact: float
    lows: list[tuple[float, float]] = field(default_factory=list)
    transitions: list[str] = field(default_factory=list)
    montage: list[tuple[float, float, float]] = field(default_factory=list)  # (start, end, step)


def plan_from(info: dict, sb: dict) -> Plan:
    T, D = info["times"], info["durs"]
    scenes = sb["scenes"]
    drop = next((T[i] for i, s in enumerate(scenes) if s.get("drop")), T[min(3, len(T) - 1)] if len(T) > 3 else 0.0)
    impact = next((T[i] for i, s in enumerate(scenes) if s.get("impact")), T[-1])
    lows = [(T[i], T[i] + D[i]) for i, s in enumerate(scenes) if s.get("energy") == "low"]
    beat = 60 / sb.get("bpm", 120)
    montage = [(T[i], T[i] + D[i], beat * s.get("beatsEach", 1)) for i, s in enumerate(scenes) if s["type"] == "montage"]
    return Plan(info["total"], T[1:], drop, impact, lows, [s.get("in", "cut") for s in scenes[1:]], montage)


# ---------------- synthesis kit ----------------
class Kit:
    def __init__(self, seed: int):
        self.rng = np.random.default_rng(seed)

    @staticmethod
    def t(n):
        return np.arange(n) / SR

    @staticmethod
    def hz(m):
        return 440 * 2 ** ((m - 69) / 12)

    @staticmethod
    def lp(x, f, o=2):
        return signal.sosfilt(signal.butter(o, min(f, SR / 2 - 100), "low", fs=SR, output="sos"), x)

    @staticmethod
    def hp(x, f, o=2):
        return signal.sosfilt(signal.butter(o, f, "high", fs=SR, output="sos"), x)

    @staticmethod
    def bp(x, a, b):
        return signal.sosfilt(signal.butter(2, [a, min(b, SR / 2 - 100)], "band", fs=SR, output="sos"), x)

    def env(self, n, a, d):
        e = np.ones(n); na = max(1, int(a * SR)); na = min(na, n)
        e[:na] = np.linspace(0, 1, na); e[na:] = np.exp(-np.arange(n - na) / (d * SR)); return e

    def saw(self, f, n, ph=None):
        ph = self.rng.random() if ph is None else ph
        return 2 * ((self.t(n) * f + ph) % 1) - 1

    def noise(self, n):
        return self.rng.standard_normal(n)

    def kick(self, punch=1.0, length=0.45, low=45, high=150):
        n = int(length * SR); tt = self.t(n); f = low + (high - low) * np.exp(-tt * 28)
        return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt * 7.5) + 0.25 * punch * np.exp(-tt * 300) * self.noise(n)

    def k808(self, m, length=0.9, glide_from=None):
        n = int(length * SR); tt = self.t(n); f0 = self.hz(m)
        f = f0 if glide_from is None else f0 + (self.hz(glide_from) - f0) * np.exp(-tt * 12)
        f = f + 60 * np.exp(-tt * 40)
        x = np.sin(2 * np.pi * np.cumsum(np.broadcast_to(f, (n,))) / SR)
        return np.tanh(1.8 * x) * self.env(n, 0.002, length * 0.45)

    def clap(self, tone=(900, 5000), dec=0.09):
        n = int(0.3 * SR); x = self.bp(self.noise(n), *tone) * self.env(n, 0.001, dec)
        out = x.copy(); s = int(0.011 * SR); out[s:] += 0.5 * x[:-s]; out[2 * s:] += 0.35 * x[:-2 * s]; return out

    def snare(self, dec=0.12):
        n = int(0.35 * SR); tt = self.t(n)
        return 0.6 * self.bp(self.noise(n), 1500, 9000) * self.env(n, 0.001, dec) + 0.5 * np.sin(2 * np.pi * 190 * tt) * np.exp(-tt * 30)

    def hat(self, dec=0.018, f=7000):
        n = int(max(0.06, dec * 6) * SR); return self.hp(self.noise(n), f) * self.env(n, 0.001, dec)

    def tom(self, m=45, dec=0.35):
        n = int(0.9 * SR); tt = self.t(n); f = self.hz(m) * (1 + 0.6 * np.exp(-tt * 15))
        return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt / dec) + 0.15 * self.lp(self.noise(n), 2000) * np.exp(-tt * 20)

    def click(self):
        n = int(0.03 * SR); return self.hp(self.noise(n), 3000) * self.env(n, 0.0005, 0.004)

    def pluck(self, m, length=0.25, cutoff=2600, dec=0.07):
        n = int(length * SR); f = self.hz(m)
        x = 0.5 * (self.saw(f, n) + self.saw(f * 1.005, n)); return self.lp(x, cutoff) * self.env(n, 0.002, dec)

    def bleep(self, m, length=0.18):
        n = int(length * SR); return np.sin(2 * np.pi * self.hz(m) * self.t(n)) * self.env(n, 0.001, 0.05)

    def epiano(self, ms, length):
        n = int(length * SR); tt = self.t(n); x = np.zeros(n)
        for m in ms:
            f = self.hz(m); x += (np.sin(2 * np.pi * f * tt) + 0.3 * np.sin(4 * np.pi * f * tt) * np.exp(-tt * 3) + 0.12 * np.sin(6 * np.pi * f * tt) * np.exp(-tt * 6))
        trem = 1 + 0.12 * np.sin(2 * np.pi * 4.5 * tt)
        return x / max(1, len(ms)) * trem * self.env(n, 0.005, length * 0.6)

    def pad(self, ms, length, cutoff=1800, attack=0.25, voices=3, det=0.12):
        n = int(length * SR); x = np.zeros(n)
        for m in ms:
            for k in range(voices):
                d = (k - (voices - 1) / 2) * det
                x += self.saw(self.hz(m) * 2 ** (d / 12), n)
        e = np.ones(n); a = min(n, int(attack * SR)); e[:a] = np.linspace(0, 1, a); r = min(n, int(0.3 * SR)); e[-r:] *= np.linspace(1, 0, r)
        return self.lp(x / (len(ms) * voices), cutoff) * e

    def stab(self, ms, length=0.18, cutoff=2400):
        return self.pad(ms, length, cutoff=cutoff, attack=0.003, voices=2) * self.env(int(length * SR), 0.002, 0.07)

    def bass(self, m, length=0.22, cutoff=420, dec=0.12):
        n = int(length * SR); f = self.hz(m)
        return self.lp(0.6 * self.saw(f, n) + 0.6 * np.sin(2 * np.pi * f * self.t(n)), cutoff) * self.env(n, 0.004, dec)

    def sub(self, m, length):
        n = int(length * SR); return np.sin(2 * np.pi * self.hz(m) * self.t(n)) * self.env(n, 0.01, length * 0.5)

    def riser(self, dur, amp=0.5):
        if dur < 0.1: return np.zeros(1)
        n = int(dur * SR); x = self.noise(n); p = self.t(n) / dur; out = np.zeros(n)
        for k, (a, b) in enumerate([(300, 900), (900, 2500), (2500, 6000), (6000, 14000)]):
            out += self.bp(x, a, b) * np.clip(1 - abs(p * 3 - k), 0, 1)
        return out * amp * p ** 2

    def whoosh(self, dur=0.45, amp=0.16, lo=1500, hi=8000):
        n = int(dur * SR); tt = self.t(n); return self.bp(self.noise(n), lo, hi) * np.sin(np.pi * tt / dur) ** 2 * amp

    def boom(self, amp=1.0):
        n = int(2.5 * SR); tt = self.t(n); f = 30 + 80 * np.exp(-tt * 6)
        return (np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt * 1.4) + 0.5 * self.lp(self.noise(n), 3000) * np.exp(-tt * 5)) * amp

    def crackle(self, n):
        x = np.zeros(n); idx = self.rng.integers(0, n, n // 2000); x[idx] = self.rng.standard_normal(len(idx)) * 0.6
        return self.hp(x + 0.004 * self.noise(n), 1000)


class Track:
    def __init__(self, dur):
        self.N = int(dur * SR) + SR
        self.bus = {}

    def add(self, bus, x, t, gain=1.0):
        b = self.bus.setdefault(bus, np.zeros(self.N)); i = int(round(t * SR))
        if i >= self.N or i + len(x) <= 0: return
        s = max(0, -i); x = x[s:]; i = max(i, 0); e = min(self.N, i + len(x)); b[i:e] += x[: e - i] * gain

    def get(self, bus):
        return self.bus.get(bus, np.zeros(self.N))


def compose(plan: Plan, preset="drive", seed=7, key="A", mode=None, bpm=None, out: Path | str = "music.wav") -> Path:
    P = PRESETS.get(preset, PRESETS["drive"])
    bpm = bpm or P["bpm"]; mode = mode or P["mode"]
    k = Kit(seed); rng = k.rng
    beat = 60 / bpm; bar = 4 * beat
    dur = plan.duration
    tr = Track(dur + 1)
    off = plan.drop % bar                       # shift grid so the drop is a downbeat
    bars = int((dur - off) / bar) + 2
    root = 45 + NOTE.get(key, 9)                # around A2
    if root > 50: root -= 12
    scale = SCALE.get(mode, SCALE["minor"])
    prog = PROGS["major" if mode == "major" else "minor"][int(rng.integers(0, len(PROGS["major" if mode == "major" else "minor"])))]

    def chord(deg, octave=0, size=4):
        ms = []
        for j in range(size):
            d = deg + 2 * j; ms.append(root + 12 + 12 * octave + scale[d % 7] + 12 * (d // 7))
        return ms

    def bar_t(b): return off + b * bar
    low = lambda t: any(a <= t < b for a, b in plan.lows)
    def drums(t): return plan.drop <= t < plan.impact - (0 if preset == "cinematic" else 3.5 * beat) and not low(t)
    intro_k = lambda t: plan.drop - 4 * beat * 2 <= t < plan.drop - 2 * beat

    side = np.ones(tr.N)
    def duck(t, depth=0.75, rel=0.09):
        i = int(t * SR); n = int(0.32 * SR); seg = 1 - depth * np.exp(-np.arange(n) / (rel * SR)); e = min(tr.N, i + n)
        if i < tr.N: side[i:e] = np.minimum(side[i:e], seg[: e - i])

    KICK = k.kick(); CL = k.clap(); HAT = k.hat(); OH = k.hat(0.08, 6000); SH = k.hat(0.01, 9000); SN = k.snare()
    swing = 0.58 if preset == "lofi" else 0.5

    for b in range(-1, bars):
        t0 = bar_t(b); deg = prog[b % 4]; ch = chord(deg); bassn = root - 12 + scale[deg % 7]
        for q16 in range(16):
            q = q16 / 4
            sw = (swing - 0.5) * 2 * beat / 2 if (q16 % 2 == 1) else 0
            t = t0 + q * beat + sw
            if t < 0 or t >= dur: continue
            D = drums(t)
            if preset in ("drive", "house"):
                if q16 % 4 == 0 and (D or intro_k(t)): tr.add("kick", KICK, t, 0.75 if intro_k(t) else 1); duck(t)
                if q16 in (4, 12) and D: tr.add("clap", CL, t)
                if q16 % 4 == 2 and (D or (t > plan.drop - 8 * beat and t < plan.drop)): tr.add("hat", OH if preset == "house" else HAT, t, 0.9 if preset == "house" else 0.8)
                if D and preset == "drive": tr.add("hat", SH, t, 0.5 if q16 % 2 else 0.25)
                if D and preset == "house" and q16 % 2 == 1: tr.add("hat", SH, t, 0.35)
            elif preset == "future":
                if q16 in (0, 10) and D: tr.add("kick", k.k808(bassn, 0.8, glide_from=bassn + (7 if q16 == 10 else 0)), t, 0.9); duck(t, 0.5)
                if q16 == 8 and D: tr.add("clap", SN, t, 1.0); tr.add("clap", CL, t, 0.5)
                if D: tr.add("hat", HAT, t, 0.5)
                if D and q16 in (13, 14, 15) and b % 2 == 1:
                    for r in range(3): tr.add("hat", HAT, t + r * beat / 12, 0.35)
            elif preset == "cinematic":
                if q16 in (0, 6, 10) and (D or t < plan.drop): tr.add("kick", k.tom(root - 12 + (0 if q16 == 0 else 7), 0.4), t, 0.9 if D else 0.5); duck(t, 0.4)
                if q16 == 8 and D: tr.add("clap", k.snare(0.2), t, 0.8)
                if D and q16 % 2 == 0: tr.add("hat", k.click(), t, 0.4)
            elif preset == "minimal":
                if q16 % 4 == 0 and (D or intro_k(t)): tr.add("kick", k.kick(0.5, 0.3, 50, 120), t, 0.9); duck(t, 0.6)
                if D and q16 in (3, 6, 11, 14): tr.add("clap", k.click(), t, 0.9)
                if D and q16 % 2 == 1: tr.add("hat", SH, t, 0.4)
            elif preset == "lofi":
                if q16 in (0, 7, 10) and (D or t >= plan.drop - bar): tr.add("kick", k.lp(KICK, 1800), t, 0.9); duck(t, 0.45)
                if q16 in (4, 12) and D: tr.add("clap", k.lp(SN, 4000), t, 0.8)
                if q16 % 2 == 0 and t >= bar_t(0): tr.add("hat", k.lp(HAT, 9000), t, 0.35)
        # harmony & bass per bar
        if bar_t(b) < plan.impact:
            if preset in ("drive", "future"):
                tr.add("pad", k.pad(ch, bar + 0.3, 1800 if preset == "drive" else 2600, voices=3 if preset == "drive" else 5, det=0.12 if preset == "drive" else 0.25), max(t0, 0))
            elif preset == "house":
                tr.add("pad", k.pad(ch, bar + 0.3, 900), max(t0, 0), 0.6)
                for q in (0.5, 1.5, 2.75, 3.5):
                    if t0 + q * beat >= plan.drop - bar: tr.add("pluck", k.stab(chord(deg, 1, 3)), t0 + q * beat, 0.9)
            elif preset == "cinematic":
                tr.add("pad", k.pad(ch + [ch[0] - 12], bar + 0.6, 1400, attack=0.6, voices=4, det=0.18), max(t0, 0))
            elif preset == "minimal":
                tr.add("pad", k.pad(ch[:3], bar + 0.3, 700), max(t0, 0), 0.5)
            elif preset == "lofi":
                tr.add("pluck", k.epiano([m + 12 for m in ch], bar * 0.95), max(t0, 0), 1.4)
            # bass
            for q in range(8):
                t = t0 + q * beat / 2
                if t < plan.drop or t >= plan.impact or low(t): continue
                if preset == "drive" and q % 2 == 1: tr.add("bass", k.bass(bassn), t)
                if preset == "house" and q in (0, 3, 5, 6): tr.add("bass", k.bass(bassn, 0.18, 300), t)
                if preset == "cinematic" and True: tr.add("bass", k.bass(bassn, 0.2, 500, 0.1), t, 0.8)
                if preset == "minimal" and q in (0, 3, 6): tr.add("bass", k.sub(bassn, 0.25), t, 1.1)
                if preset == "lofi" and q in (0, 3, 4): tr.add("bass", k.sub(bassn, 0.4), t, 0.9)
            # top line
            if preset == "drive":
                pat = [0, 2, 1, 3, 2, 1, 3, 2, 0, 2, 1, 3, 2, 3, 1, 2]
                for s16 in range(16):
                    t = t0 + s16 * beat / 4
                    if 0 <= t < plan.impact: tr.add("pluck", k.pluck(ch[pat[s16]] + 12, cutoff=2600 if t >= plan.drop else 1200), t, 0.55 + 0.45 * (s16 % 4 == 0))
            if preset == "minimal" and t0 >= plan.drop - bar:
                pent = [0, 2, 4, 7, 9]
                for s16 in range(16):
                    if rng.random() < 0.32:
                        t = t0 + s16 * beat / 4
                        if t < plan.impact: tr.add("pluck", k.bleep(root + 24 + pent[int(rng.integers(0, 5))] + 12 * int(rng.integers(0, 2))), t, 0.6)
            if preset == "cinematic" and t0 >= plan.drop - 2 * bar:
                for s8 in range(8):
                    t = t0 + s8 * beat / 2
                    if t < plan.impact: tr.add("pluck", k.pluck(ch[0] + (12 if s8 % 2 else 0), 0.2, 1500, 0.06), t, 0.7)
            if preset == "future" and t0 >= plan.drop:
                for q in (0, 1.5, 3):
                    if t0 + q * beat < plan.impact: tr.add("pluck", k.stab(chord(deg, 1, 3), 0.25, 3500), t0 + q * beat, 0.8)

    # intro filter sweep on musical buses
    tt = np.arange(tr.N) / SR; w = np.clip(tt / max(0.1, plan.drop), 0, 1) ** 1.5
    for bus in ("pluck", "pad"):
        x = tr.get(bus); tr.bus[bus] = k.lp(x, 450) * (1 - w) + x * w

    # final chord + sub at impact
    fin = chord(prog[0], 0, 4) + [root]
    tr.add("pad", k.pad(fin + [fin[0] + 12], dur - plan.impact + 1, 2200, attack=0.01, voices=3), plan.impact, 1.4)
    tr.add("bass", k.sub(root - 12, min(4.5, dur - plan.impact + 0.5)) * 1.2, plan.impact)

    # fx: risers, whooshes, booms
    tr.add("fx", k.riser(min(4.0, plan.drop), 0.55), plan.drop - min(4.0, plan.drop))
    for a, b in plan.lows: tr.add("fx", k.riser(min(2.0, b - a), 0.4), b - min(2.0, b - a))
    if plan.impact > plan.drop: tr.add("fx", k.riser(min(3.5, plan.impact - plan.drop), 0.5), plan.impact - min(3.5, plan.impact - plan.drop))
    for t, kind in zip(plan.cuts, plan.transitions):
        if abs(t - plan.drop) < 0.01 or abs(t - plan.impact) < 0.01: continue
        if kind == "cut": tr.add("fx", k.hp(k.noise(int(0.08 * SR)), 3000) * k.env(int(0.08 * SR), 0.001, 0.02), t, 0.4)
        elif kind in ("whip", "push", "pushUp"): tr.add("fx", k.whoosh(0.35, 0.2, 800, 6000), t - 0.28)
        elif kind in ("blinds", "slab"): tr.add("fx", k.whoosh(0.5, 0.18, 400, 4000), t - 0.4)
        else: tr.add("fx", k.whoosh(), t - 0.3)
    for a, b2, step in plan.montage:
        t = a + step
        while t < b2 - 0.01:
            tr.add("fx", k.hp(k.noise(int(0.08 * SR)), 3000) * k.env(int(0.08 * SR), 0.001, 0.02), t, 0.35); t += step
    tr.add("fx", k.boom(0.9), plan.drop); tr.add("fx", k.boom(1.0), plan.impact)
    if plan.drop > 0.5: tr.add("fx", k.boom(0.45), 0.0)

    # mix
    N = tr.N
    pad, bass, pluck = tr.get("pad") * side, tr.get("bass") * side, tr.get("pluck") * (0.6 + 0.4 * side)
    dry = 1.0 * tr.get("kick") + 0.4 * tr.get("clap") + 0.16 * tr.get("hat") + 0.65 * bass + 0.3 * pluck + 0.2 * pad + 0.5 * tr.get("fx")
    if preset == "lofi": dry = k.lp(dry, 7000) + 0.1 * k.crackle(N)
    send = 0.5 * tr.get("clap") + 0.35 * pluck + 0.25 * pad
    def ir():
        n = int(1.8 * SR); x = k.noise(n) * np.exp(-np.arange(n) / SR * 3.2); x = k.lp(x, 6000); return x / np.sqrt((x ** 2).sum())
    L = dry + signal.fftconvolve(send, ir())[:N] * 0.35 + 0.06 * np.roll(pluck, int(0.012 * SR))
    Rr = dry + signal.fftconvolve(send, ir())[:N] * 0.35 - 0.06 * np.roll(pluck, int(0.012 * SR))
    mix = np.stack([L, Rr], 1)[: int(dur * SR)]
    fo = int(min(2.0, dur * 0.1) * SR); mix[-fo:] *= np.linspace(1, 0, fo)[:, None]
    fi = int(0.03 * SR); mix[:fi] *= np.linspace(0, 1, fi)[:, None]
    mix = k.hp(mix.T, 30).T
    mix /= np.abs(mix).max() + 1e-9; mix = np.tanh(mix * 1.6) / np.tanh(1.6) * 0.89
    out = Path(out); out.parent.mkdir(parents=True, exist_ok=True)
    raw = out.with_suffix(".raw.wav")
    wavfile.write(raw, SR, (mix * 32767).astype(np.int16))
    subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-i", str(raw), "-af", "loudnorm=I=-14:TP=-2.0:LRA=9", "-ar", str(SR), "-ac", "2", str(out)], check=True)
    raw.unlink(missing_ok=True)
    return out


def loudness(path: Path) -> dict:
    r = subprocess.run([FFMPEG, "-hide_banner", "-nostats", "-i", str(path), "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True)
    txt = r.stderr; out = {}
    import re
    m = re.search(r"I:\s+(-?[\d.]+) LUFS", txt.split("Summary:")[-1]); out["lufs"] = float(m.group(1)) if m else None
    m = re.search(r"Peak:\s+(-?[\d.]+) dBFS", txt.split("Summary:")[-1]); out["true_peak"] = float(m.group(1)) if m else None
    return out
