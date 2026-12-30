"""주사위 3D 영상 재료 만들기 (맥에서 한 번만): assets/dice/<굴림>_<나><수빈이>.mp4 + throws.json
python deploy/make_dice.py [굴림 번호 …]"""
import json, os, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
import numpy as np, wave
import fx, fx_bac as X
W, H, FPS, SR = 960, 600, 30, 44100
OUT = os.path.join(ROOT, "assets", "dice"); os.makedirs(OUT, exist_ok=True)


def load(n):
    with wave.open(os.path.join(ROOT, "assets", "sfx", n + ".wav")) as w:
        return np.frombuffer(w.readframes(w.getnframes()), np.int16) / 32768


def sound(j, res, path):
    a, rng = np.zeros(int((j["end"] + .6) * SR)), np.random.default_rng(4)
    def put(t, s):
        i = int(t * SR); s = s[:max(0, len(a) - i)]; a[i:i + len(s)] += s
    for t, v in j["hits"]:  # 부딪힐 때마다 딱딱한 소리 (빠를수록 크게)
        k = min(1, v / 14) ** .7; x = np.arange(int(.16 * SR)) / SR; f = rng.uniform(1500, 2300)
        s = np.sin(2 * np.pi * f * x) * np.exp(-x * 95) * .5 + np.sin(2 * np.pi * f * 1.83 * x) * np.exp(-x * 140) * .3
        s += rng.normal(0, 1, len(x)) * np.exp(-x * 260) * .35 + np.sin(2 * np.pi * 135 * x) * np.exp(-x * 34) * .6
        put(t, s * k * .75)
    if res > 0: put(j["win"], load("win") * .7); put(j["win"] + .2, load("coins") * .6)
    elif res < 0: put(j["win"], load("lose") * .45)
    with wave.open(path, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((np.clip(a, -1, 1) * 32000).astype(np.int16).tobytes())


info = {}
with tempfile.TemporaryDirectory() as td:
    exe = os.path.join(td, "dice"); subprocess.run(["swiftc", "-O", os.path.join(ROOT, "fx3d", "dice.swift"), "-o", exe], check=True)
    for s in map(int, sys.argv[1:] or ("2", "3")):
        for a in range(1, 7):
            subprocess.run([exe], input=json.dumps({"seed": s, "combos": [[a, b] for b in range(1, 7)], "w": W, "h": H, "fps": FPS, "dir": td}).encode(), check=True)
            j = json.load(open(os.path.join(td, "hits.json"))); info[str(s)] = {"win": round(j["win"], 3), "end": round(j["end"], 3)}
            for b in range(1, 7):
                raw, wav = os.path.join(td, f"{a}{b}.raw"), os.path.join(td, "a.wav"); sound(j, (a > b) - (a < b), wav)
                subprocess.run([fx.FFMPEG, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr0", "-s", f"{W}x{H}", "-r", str(FPS), "-i", raw, "-i", wav,
                                "-c:v", "libx264", "-preset", "veryslow", "-crf", "22", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "96k", os.path.join(OUT, f"{s}_{a}{b}.mp4")], check=True)
                os.unlink(raw)
            print(s, a, flush=True)
json.dump(info, open(os.path.join(OUT, "throws.json"), "w"))
