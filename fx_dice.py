"""주사위 3D 영상: 미리 그려 둔 장면(assets/dice, deploy/make_dice.py)에 이름·눈·결과 글만 얹음 → 금방 만들어짐."""
import json
import os
import random
import subprocess
import tempfile

from PIL import Image, ImageDraw

import fx
import fx_bac as X

DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "dice")
W, H = 960, 600
SPOTS = ((286, (255, 92, 92)), (W - 286, (245, 232, 205)))  # 주사위 아래 자리 (나 · 수빈이)
_throws = None


def _tag(im, x, y, text):
    d = ImageDraw.Draw(im)
    f = fx._fit(d, text, 28, 250)
    w = d.textlength(text, font=f) + 44
    d.rounded_rectangle((x - w / 2, y - 24, x + w / 2, y + 24), 24, fill=(8, 10, 12, 190), outline=(226, 178, 84, 230), width=2)
    d.text((x, y), text, font=f, fill=(250, 246, 236), anchor="mm")


def dice_video(me, bot, name, top, res) -> bytes:
    """res = (글, 색, 이김여부)"""
    global _throws
    if _throws is None:
        with open(os.path.join(DIR, "throws.json")) as f:
            _throws = json.load(f)
    s = random.choice(list(_throws))
    win = _throws[s]["win"]
    before, after = Image.new("RGBA", (W, H + fx.FOOT_H)), Image.new("RGBA", (W, H + fx.FOOT_H))
    fx.draw_footer(before, top)
    fx.draw_footer(after, top, res, 1)
    for im in (before, after):  # 아래 띠는 비치지 않게
        a = im.getchannel("A")
        a.paste(255, (0, H, W, H + fx.FOOT_H))
        im.putalpha(a)
    for (x, col), who, v, won in zip(SPOTS, (name, "수빈이"), (me, bot), (me > bot, bot > me)):
        _tag(before, x, H - 48, who)
        fx.glow_text(after, (x, H - 134), str(v), fx.ko(104), (255, 214, 96) if won else col, glow=(150, 90, 0) if won else (0, 0, 0), radius=16 if won else 8)
    with tempfile.TemporaryDirectory() as td:
        a, b, out = (os.path.join(td, n) for n in ("a.png", "b.png", "o.mp4"))
        before.save(a, compress_level=1)
        after.save(b, compress_level=1)
        flt = (f"[0:v]pad={W}:{H + fx.FOOT_H}:0:0,fps=30[v];[2:v]format=rgba,fade=in:st={win}:d=0.25:alpha=1[r];"
               f"[v][1:v]overlay[x];[x][r]overlay=enable='gte(t,{win})':shortest=1,scale=720:-2,tpad=stop_mode=clone:stop_duration={fx.HOLD}[o]")
        p = subprocess.run([fx.FFMPEG, "-y", "-loglevel", "error", "-i", os.path.join(DIR, f"{s}_{me}{bot}.mp4"), "-i", a, "-loop", "1", "-framerate", "30", "-i", b,
                            "-filter_complex", flt, "-map", "[o]", "-map", "0:a", "-c:v", "libx264", "-preset", "veryfast", "-crf", "25", "-g", "300",
                            "-pix_fmt", "yuv420p", "-c:a", "copy", "-movflags", "+faststart", out], capture_output=True, timeout=60)
        if p.returncode:
            raise RuntimeError(p.stderr.decode()[-300:])
        with open(out, "rb") as f:
            v = X.Video(f.read())
    v.reveal = win + .2
    return v
