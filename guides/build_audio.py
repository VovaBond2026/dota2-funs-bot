"""Voice + generated music + SFX, synced to guides/heroes/<hero>/guide.json.

  python guides/build_audio.py bex
Every "at"/"from" in guide.json is in raw voice time; "pauses" insert silence at the
quietest point nearby. Writes guides/remotion/src/guide.gen.json (times shifted to
video time) and out/guides/<hero>/mix.wav. Music and effects are synthesized here.
"""
import json
import sys
from pathlib import Path

import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, sosfilt

ROOT = Path(__file__).resolve().parent.parent
SR = 48000
rng = np.random.default_rng(7)


def env(n, a, d):
    t = np.arange(n) / SR
    return np.minimum(t / a, 1) * np.exp(-np.maximum(t - a, 0) / d)


def band(x, lo, hi):
    return sosfilt(butter(2, [lo, hi], "band", fs=SR, output="sos"), x)


def low(x, hz):
    return sosfilt(butter(2, hz, "low", fs=SR, output="sos"), x)


def whoosh(dur=0.5):
    n = int(dur * SR)
    t = np.linspace(0, 1, n)
    noise = rng.standard_normal(n)
    return (band(noise, 300, 1400) * (1 - t) + band(noise, 1200, 6000) * t) * np.sin(np.pi * t) ** 2 * 0.5


def pop(f=520):
    n = int(0.22 * SR)
    t = np.arange(n) / SR
    return np.sin(2 * np.pi * (f * t + 60 * (1 - np.exp(-t * 40)) / 40)) * env(n, 0.002, 0.05) * 0.6


def coin():
    n = int(0.5 * SR)
    t = np.arange(n) / SR
    second = np.where(t > 0.07, np.exp(-np.maximum(t - 0.07, 0) / 0.12), 0)
    return (np.sin(2 * np.pi * 1318 * t) * env(n, 0.001, 0.05) + np.sin(2 * np.pi * 1976 * t) * second) * 0.22


def boom():
    n = int(1.1 * SR)
    t = np.arange(n) / SR
    sweep = np.cumsum(42 + 90 * np.exp(-t * 18)) / SR
    return np.sin(2 * np.pi * sweep) * env(n, 0.003, 0.32) + low(rng.standard_normal(n), 500) * env(n, 0.001, 0.05)


def tick(f=900):
    n = int(0.06 * SR)
    t = np.arange(n) / SR
    return np.sin(2 * np.pi * f * t) * env(n, 0.001, 0.015) * 0.35


def riser(dur):
    n = int(dur * SR)
    t = np.linspace(0, 1, n)
    f = np.cumsum(120 + 500 * t ** 2) / SR
    return (np.sin(2 * np.pi * f) * 0.3 + band(rng.standard_normal(n), 800, 4000) * 0.25) * t ** 2


def music(total):
    """Dark 100-BPM bed: drone, pulsing bass, plucks, soft drums. D minor."""
    n = int(total * SR)
    t = np.arange(n) / SR
    out = np.zeros(n)
    beat = 0.6
    roots = [36.71, 36.71, 29.14, 32.70]  # D Bb C
    bar = beat * 4
    for i in range(int(total / bar) + 1):
        a, b = int(i * bar * SR), min(int((i + 1) * bar * SR), n)
        if a >= n:
            break
        tt = t[a:b] - t[a]
        r = roots[(i // 2) % 4]
        edge = np.minimum(1, np.minimum(tt / 0.15, (tt[-1] - tt) / 0.15 + 1e-6))
        pad = sum(np.sin(2 * np.pi * r * m * (1 + d) * t[a:b]) / m for m in (2, 3, 4, 6) for d in (-0.002, 0.002))
        out[a:b] += 0.06 * pad * edge
        gate = np.exp(-((tt % (beat / 2)) / 0.11))
        out[a:b] += 0.17 * np.tanh(2 * np.sin(2 * np.pi * r * 2 * tt)) * gate * edge

    def add(x, at, g):
        a = int(at * SR)
        m = min(len(x), n - a)
        if m > 0:
            out[a:a + m] += x[:m] * g

    scale = [293.7, 349.2, 440.0, 523.3, 587.3, 440.0, 349.2, 329.6]
    k = 0
    while k * beat / 2 < total:
        at = k * beat / 2
        if k % 2 == 0 and at > 7:
            add(boom()[: int(0.3 * SR)], at, 0.22 if k % 8 in (0, 4) else 0)
        if k % 2 == 1 and at > 7:
            add(band(rng.standard_normal(2400), 6000, 14000) * env(2400, 0.001, 0.012), at, 0.10)
        if k % 8 == 4 and at > 7:
            add(band(rng.standard_normal(9600), 900, 5000) * env(9600, 0.001, 0.05), at, 0.16)
        if (k * 5) % 8 < 3:
            m = int(0.5 * SR)
            f = scale[(k * 3) % 8]
            add(np.sin(2 * np.pi * f * np.arange(m) / SR) * env(m, 0.004, 0.13), at, 0.05)
        k += 1
    return out


def main(short):
    g = json.loads((ROOT / "guides/heroes" / short / "guide.json").read_text(encoding="utf-8"))
    _, v = wavfile.read(ROOT / "out/guides" / short / "voice.wav")
    v = v.astype(np.float64) / 32768

    # snap each pause to the quietest 40 ms within +-0.22 s
    cuts = []
    for at, dur in g["pauses"]:
        best = min(np.arange(at - 0.22, at + 0.22, 0.01),
                   key=lambda s: np.mean(v[int((s - 0.02) * SR):int((s + 0.02) * SR)] ** 2))
        cuts.append((float(best), dur))
        print(f"pause {at} -> {best:.2f} (+{dur}s)")
    parts, prev = [], 0
    for c, dur in cuts:
        parts += [v[prev:int(c * SR)], np.zeros(int(dur * SR))]
        prev = int(c * SR)
    voice = np.concatenate([*parts, v[prev:], np.zeros(int(g["tail"] * SR))])
    total = len(voice) / SR

    def shift(x):
        return round(x + sum(d for c, d in cuts if x >= c - 0.25), 3)

    timed = {"at", "from", "nameAt", "fillFrom", "fullAt", "chipsAt", "totalAt", "shieldAt", "pickAt",
             "flashLeftAt", "goodAt", "rightAt"}

    def walk(o):
        if isinstance(o, dict):
            return {k: shift(x) if k in timed else
                    {a: shift(b) for a, b in x.items()} if k == "cues" else
                    [shift(b) for b in x] if k == "orderAt" else walk(x) for k, x in o.items()}
        return [walk(x) for x in o] if isinstance(o, list) else o

    out = walk(g)
    for c, (at, dur) in zip(cuts, g["pauses"]):  # a scene cut sits inside its pause, not after it
        for s in out["scenes"]:
            if abs(s["from"] - shift(at)) < 0.01:
                s["from"] = round(s["from"] - dur * 0.35, 3)
    out["duration"] = round(total, 3)
    (ROOT / "guides/remotion/src/guide.gen.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

    n = len(voice)
    fx = np.zeros(n)

    def put(x, at, gain=1.0):
        a = max(0, int(at * SR))
        m = min(len(x), n - a)
        if m > 0:
            fx[a:a + m] += x[:m] * gain

    put(boom(), 0.0, 0.8)
    for i, s in enumerate(out["scenes"]):
        if i:
            put(whoosh(0.55), s["from"] - 0.3, 0.55)
        T = s["type"]
        if T == "hook":
            put(boom(), s["nameAt"], 0.7)
            put(pop(), s["share"]["at"], 0.5)
            for k in range(7):
                put(tick(700 + 90 * k), s["trend"]["at"] + 0.13 * k, 0.8)
        if T == "gauge":
            put(riser(s["fullAt"] - s["fillFrom"]), s["fillFrom"], 0.35)
            put(boom(), s["fullAt"], 0.9)
        if T == "combo":
            for k, st in enumerate(s["steps"]):
                put(pop(420 + 120 * k), st["at"], 0.8)
            put(boom(), s["totalAt"], 0.8)
        if T == "ult":
            put(riser(1.4), s["shieldAt"], 0.3)
            put(boom(), s["second"]["at"], 0.8)
        if T == "skills":
            for lv, at in s["cues"].items():
                put(pop(380 + 35 * int(lv)), at, 0.55)
        if T == "talents":
            for k, tr in enumerate(s["tiers"]):
                put(whoosh(0.4), tr["at"] - 0.1, 0.35)
                put(coin(), tr.get("pickAt", tr["at"] + 0.9), 0.8)
            put(boom(), s["final"]["at"], 0.6)
        if T == "roles":
            for k in range(5):
                put(tick(600 + 80 * k), s["from"] + 0.25 + 0.1 * k, 0.9)
        if T == "build":
            for it in s["items"]:
                put(boom(), it["at"], 0.35)
                put(coin(), it["at"] + 0.04, 1.0)
        if T == "counters":
            for c in s["bad"]:
                put(boom(), c["at"], 0.5)
            for c in s["good"]:
                put(coin(), c["at"], 0.9)
        if T == "cta":
            for l in s["lines"]:
                put(pop(620), l["at"], 0.8)

    mus = music(total)
    level = np.sqrt(low(voice ** 2, 4).clip(0))  # duck music under speech
    duck = 1 / (1 + 7 * level)
    fade = np.minimum(1, np.minimum(np.arange(n) / (0.2 * SR), (n - np.arange(n)) / (1.4 * SR)))
    mix = voice * 1.0 + fx * 0.30 + mus * 0.42 * duck * fade
    mix = np.tanh(mix * 1.05)
    mix *= 0.89 / np.abs(mix).max()
    wavfile.write(ROOT / "out/guides" / short / "mix.wav", SR, (mix * 32767).astype(np.int16))
    print("total", round(total, 2), "s")


if __name__ == "__main__":
    main(sys.argv[1])
