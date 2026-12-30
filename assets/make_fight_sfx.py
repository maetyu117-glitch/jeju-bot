"""격투 효과음 만들기 (한 번만 실행, 전부 직접 합성). 결과: assets/sfx/f_*.wav"""
import wave
from pathlib import Path

import numpy as np

SR, OUT = 44100, Path(__file__).parent / "sfx"
rng = np.random.default_rng(11)
T = lambda s: np.arange(int(SR * s)) / SR


def band(x, lo, hi):
    f = np.fft.rfft(x)
    q = np.fft.rfftfreq(len(x), 1 / SR)
    f *= 1 / (1 + (q / hi) ** 4) * (1 - 1 / (1 + (q / max(1, lo)) ** 4))
    return np.fft.irfft(f, len(x))


def save(name, x, k=.9):
    x = np.clip(x / (np.abs(x).max() + 1e-9) * k, -1, 1)
    with wave.open(str(OUT / f"f_{name}.wav"), "wb") as w:
        w.setnchannels(1), w.setsampwidth(2), w.setframerate(SR)
        w.writeframes((x * 32767).astype(np.int16).tobytes())


noise = lambda t: rng.standard_normal(len(t))
t = T(.24); save("hit", np.sin(2 * np.pi * (150 * t - 210 * t ** 2)) * np.exp(-t * 24) + .9 * band(noise(t), 500, 4200) * np.exp(-t * 60))
t = T(.42); save("heavy", np.sin(2 * np.pi * (110 * t - 95 * t ** 2)) * np.exp(-t * 11) + .8 * band(noise(t), 200, 2600) * np.exp(-t * 26))
t = T(.14); save("block", band(noise(t), 300, 1500) * np.exp(-t * 48))
t = T(.34); save("whoosh", band(noise(t), 500, 2600) * np.sin(np.pi * t / t[-1]) ** 3)
t = T(1.9); save("ko", np.sin(2 * np.pi * (78 * t - 14 * t ** 2)) * np.exp(-t * 2.6) + .7 * band(noise(t), 60, 1400) * np.exp(-t * 5) + .25 * band(noise(t), 1500, 7000) * np.exp(-t * 14))
t = T(1.6); save("bell", sum(a * np.sin(2 * np.pi * f * t) * np.exp(-t * d) for f, a, d in ((830, 1, 3), (1660, .6, 4), (2241, .5, 6), (3310, .3, 9))))
t = T(1.1); save("charge", np.sin(2 * np.pi * np.cumsum(90 + 620 * (t / t[-1]) ** 2) / SR) * (t / t[-1]) ** 2 + .5 * band(noise(t), 800, 5000) * (t / t[-1]) ** 3)
t = T(.5); save("slam", np.sin(2 * np.pi * (95 * t - 60 * t ** 2)) * np.exp(-t * 13) + .3 * band(noise(t), 900, 6000) * np.exp(-t * 30))
t = T(14); w = band(noise(t), 250, 1700) * (1 + .35 * band(noise(t), .2, 3) / .02 * .02); save("crowd", w * np.minimum(1, t / .4), .5)
t = T(3.6); save("roar", band(noise(t), 320, 2400) * np.minimum(1, t / .35) * np.exp(-np.maximum(0, t - 1.4) * .9) * (1 + .25 * np.sin(2 * np.pi * 5.3 * t)))
