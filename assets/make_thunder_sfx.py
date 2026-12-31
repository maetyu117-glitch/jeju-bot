"""번개신전 효과음 만들기 (직접 합성, 한 번만 실행). 결과: assets/sfx/z_*.wav"""
import wave
from pathlib import Path

import numpy as np

SR, OUT = 44100, Path(__file__).parent / "sfx"
R = np.random.default_rng(12)


def save(name, x, drive=1.0):
    x = np.tanh(x / (np.abs(x).max() + 1e-9) * drive)
    x = x / np.abs(x).max() * .9
    n = min(400, len(x) // 4)
    x[-n:] *= np.linspace(1, 0, n)
    with wave.open(str(OUT / f"{name}.wav"), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((x * 32767).astype(np.int16).tobytes())


def T(s): return np.arange(int(SR * s)) / SR


def band(s, lo, hi):
    n = int(SR * s)
    f = np.fft.rfft(R.standard_normal(n)); q = np.fft.rfftfreq(n, 1 / SR)
    f *= 1 / (1 + (lo / np.maximum(q, 1)) ** 4) / (1 + (q / hi) ** 4)
    x = np.fft.irfft(f, n)
    return x / np.abs(x).max()


def sweep(t, a, b): return np.sin(2 * np.pi * np.cumsum(a * (b / a) ** (t / t[-1])) / SR)


def echo(x, *taps):
    y = np.concatenate([x, np.zeros(int(SR * .5))])
    for d, g in taps:
        k = int(SR * d); y[k:k + len(x)] += x[:len(y) - k] * g
    return y


def crack(s, k): t = T(s); return band(s, 900, 9000) * np.exp(-t * k) * (1 + .8 * (R.random(len(t)) > .985))


def bell(f, s): t = T(s); return sum(a * np.sin(2 * np.pi * f * m * t) * np.exp(-t * d) for m, a, d in ((1, 1, 3), (2.01, .5, 5), (3.02, .25, 8), (5.4, .12, 12)))


def brass(f, s):
    t = T(s); e = np.minimum(t / .04, 1) * np.exp(-t * 1.1)
    return sum(np.sin(2 * np.pi * f * k * t * (1 + .0015 * np.sin(2 * np.pi * 5.5 * t))) / k ** 1.1 for k in range(1, 9)) * e


t = T(.45); save("z_zap", crack(.45, 14) * .8 + sweep(t, 1800, 120) * np.exp(-t * 9) * .6 + np.sin(2 * np.pi * 70 * t) * np.exp(-t * 10), 1.6)
t = T(1.5); x = band(1.5, 30, 260) * np.exp(-t * 2.4) * 1.1 + sweep(t, 110, 34) * np.exp(-t * 3) * .9; c = crack(.5, 9); x[:len(c)] += c * 1.1; save("z_thunder", echo(x, (.16, .3)), 2.2)
t = T(2.6); x = band(2.6, 24, 300) * np.exp(-t * 1.25) * 1.3 + sweep(t, 130, 26) * np.exp(-t * 1.7) * 1.2
for at, k, g in ((0, 6, 1.4), (.13, 9, .9), (.34, 8, .7), (.7, 7, .4)): c = crack(.7, k) * g; i = int(at * SR); x[i:i + len(c)] += c
for f in (73.4, 110, 146.8, 220): b = brass(f, 1.8) * .16; x[:len(b)] += b
save("z_mega", echo(x, (.21, .35), (.43, .2)), 3.0)
t = T(1.1); e = (t / 1.1) ** 2.2; save("z_rise", sweep(t, 90, 900) * e * .5 + sweep(t, 135, 1350) * e * .3 + band(1.1, 500, 7000) * e * .8 + np.sin(2 * np.pi * 55 * t) * e * (.5 + .5 * np.sin(2 * np.pi * (6 + 16 * t) * t)), 1.4)
t = T(.85); th = lambda at, g: np.where(t >= at, np.sin(2 * np.pi * (58 - 20 * np.clip(t - at, 0, .1) / .1) * (t - at)) * np.exp(-np.clip(t - at, 0, None) * 17) * g, 0); save("z_heart", th(0, 1) + th(.24, .75), 1.5)
x = np.zeros(int(SR * 1.3))
for i, f in enumerate((587.3, 740, 880, 1174.7)): b = bell(f, 1.0) * .7; k = int(i * .055 * SR); x[k:k + len(b)] += b
t = T(.5); x[:len(t)] += sweep(t, 160, 45) * np.exp(-t * 8) * 1.6; save("z_hit", x, 1.3)
x = np.zeros(int(SR * 2.8))
for at, ch, s in ((0, (293.7, 370, 440), .3), (.17, (293.7, 370, 440), .3), (.34, (392, 493.9, 587.3), .5), (.68, (293.7, 440, 587.3, 740, 880), 2.0)):
    k = int(at * SR)
    for f in ch: b = brass(f, s); x[k:k + len(b)] += b * .3
c = crack(1.6, 2.6) * .5; k = int(.68 * SR); x[k:k + len(c)] += c
t = T(1.4); x[k:k + len(t)] += sweep(t, 120, 40) * np.exp(-t * 3) * 1.1; save("z_fan", x, 1.8)
t = T(6); e = np.minimum(np.minimum(t / 1.5, (6 - t) / 1.5), 1); save("z_pad", (sum(np.sin(2 * np.pi * f * t + i) for i, f in enumerate((36.7, 55.2, 73.4, 73.9, 110.3))) + band(6, 60, 240) * .8) * e * (.8 + .2 * np.sin(2 * np.pi * .5 * t)))
