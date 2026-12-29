"""바카라 효과음·딜러 음성 만들기 (한 번만 실행). 결과: assets/sfx/*.wav"""
import subprocess
import wave
from pathlib import Path

import numpy as np

SR = 44100
OUT = Path(__file__).parent / "sfx"
OUT.mkdir(exist_ok=True)
rng = np.random.default_rng(7)
FFMPEG = os.path.expanduser("~/.local/bin/ffmpeg")


def save(name, x):
    x = np.clip(x / (np.abs(x).max() + 1e-9) * 0.9, -1, 1)
    with wave.open(str(OUT / f"{name}.wav"), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((x * 32767).astype(np.int16).tobytes())


def t(sec):
    return np.arange(int(SR * sec)) / SR


def lowpass(x, a):
    y = np.zeros_like(x)
    acc = 0.0
    for i, v in enumerate(x):
        acc += a * (v - acc)
        y[i] = acc
    return y


def bandnoise(sec, lo_a, hi_a):
    n = rng.standard_normal(int(SR * sec))
    return lowpass(n, hi_a) - lowpass(n, lo_a)


# 카드가 테이블 위로 미끄러지는 소리
tt = t(0.22)
deal = bandnoise(0.22, 0.02, 0.35) * np.exp(-((tt - 0.06) ** 2) / 0.004)
save("deal", deal)

# 카드 뒤집는 소리 (짧고 또렷한 '탁')
tt = t(0.12)
flip = bandnoise(0.12, 0.05, 0.6) * np.exp(-tt * 45) + 0.4 * np.sin(2 * np.pi * 180 * tt) * np.exp(-tt * 60)
save("flip", flip)

# 쪼기: 종이 비비는 소리
tt = t(1.3)
sq = bandnoise(1.3, 0.03, 0.25) * (0.35 + 0.65 * np.abs(np.sin(2 * np.pi * 2.2 * tt))) * np.minimum(1, tt * 6)
save("squeeze", sq * np.exp(-np.maximum(0, tt - 1.0) * 10))

# 칩 소리 (세라믹 칩이 부딪히는 짤랑)
def clink(f0):
    tt = t(0.18)
    s = sum(np.sin(2 * np.pi * f0 * k * tt) / k for k in (1, 2.76, 5.4))
    return s * np.exp(-tt * 38)


chips = np.zeros(int(SR * 0.55))
for i, (off, f) in enumerate(((0.0, 2400), (0.07, 2900), (0.15, 2200), (0.24, 3100), (0.33, 2600))):
    c = clink(f) * (1 - i * 0.12)
    s = int(off * SR)
    chips[s:s + len(c)] += c
save("chips", chips)

# 이겼을 때 팡파르 (밝은 화음 아르페지오)
win = np.zeros(int(SR * 1.6))
for i, f in enumerate((523.25, 659.25, 783.99, 1046.5)):
    tt = t(1.6 - i * 0.09)
    tone = (np.sin(2 * np.pi * f * tt) + 0.35 * np.sin(2 * np.pi * f * 2 * tt) + 0.15 * np.sin(2 * np.pi * f * 3 * tt))
    tone *= np.exp(-tt * 2.2) * np.minimum(1, tt * 60)
    s = int(i * 0.09 * SR)
    win[s:s + len(tone)] += tone
save("win", win)

# 졌을 때 (낮게 떨어지는 소리)
tt = t(0.8)
f = 300 * np.exp(-tt * 1.1)
lose = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt * 3) * np.minimum(1, tt * 40)
save("lose", lose)

# 결과 '쿵' (배너 등장)
tt = t(0.5)
boom = np.sin(2 * np.pi * 70 * tt) * np.exp(-tt * 9) + 0.3 * bandnoise(0.5, 0.01, 0.1) * np.exp(-tt * 14)
save("boom", boom)

# 딜러 음성 (macOS 내장 음성)
for name, voice, text in (("v_player", "Samantha", "Player wins."), ("v_banker", "Samantha", "Banker wins."),
                          ("v_tie", "Samantha", "It's a tie."), ("v_nomore", "Samantha", "No more bets.")):
    aiff = OUT / f"{name}.aiff"
    subprocess.run(["say", "-v", voice, "-r", "165", "-o", str(aiff), text], check=True)
    subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-i", str(aiff), "-ar", str(SR), "-ac", "1",
                    str(OUT / f"{name}.wav")], check=True)
    aiff.unlink()
print("ok", sorted(p.name for p in OUT.glob("*.wav")))
