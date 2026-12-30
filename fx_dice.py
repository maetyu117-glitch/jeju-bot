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


def _pick(kind):
    """→ (굴림 이름, 결과가 나오는 시각) · kind '' = 나 vs 수빈이, 's' = 홀짝·대결"""
    global _throws
    if _throws is None:
        with open(os.path.join(DIR, "throws.json")) as f:
            _throws = json.load(f)
    s = random.choice([k for k in _throws if k.startswith("s") == (kind == "s")])
    return s, _throws[s]["win"]


def _solid(*ims):
    for im in ims:  # 아래 띠는 비치지 않게
        a = im.getchannel("A")
        a.paste(255, (0, H, W, H + fx.FOOT_H))
        im.putalpha(a)


def _ff(args, out):
    p = subprocess.run([fx.FFMPEG, "-y", "-loglevel", "error", *args, "-c:v", "libx264", "-preset", "veryfast", "-crf", "25", "-g", "300",
                        "-pix_fmt", "yuv420p", "-movflags", "+faststart", out], capture_output=True, timeout=60)
    if p.returncode:
        raise RuntimeError(p.stderr.decode()[-300:])


def _over(clip, before, after, win, lose=False) -> bytes:
    """장면 위에 before 를 얹고, win 초에 after 가 나타남."""
    with tempfile.TemporaryDirectory() as td:
        a, b, out = (os.path.join(td, n) for n in ("a.png", "b.png", "o.mp4"))
        before.save(a, compress_level=1)
        after.save(b, compress_level=1)
        flt = (f"[0:v]pad={W}:{H + fx.FOOT_H}:0:0,fps=30[v];[2:v]format=rgba,fade=in:st={win}:d=0.25:alpha=1[r];"
               f"[v][1:v]overlay[x];[x][r]overlay=enable='gte(t,{win})':shortest=1,scale=720:-2,tpad=stop_mode=clone:stop_duration={fx.HOLD}[o]")
        snd = []
        if lose:
            flt += f";[3:a]volume=0.45,adelay={int(win * 1000)}[l];[0:a][l]amix=inputs=2:duration=first:normalize=0[s]"
            snd = ["-i", str(X.SFX / "lose.wav")]
        _ff(["-i", os.path.join(DIR, clip + ".mp4"), "-i", a, "-loop", "1", "-framerate", "30", "-i", b, *snd, "-filter_complex", flt,
             "-map", "[o]", "-map", "[s]" if lose else "0:a", *(("-c:a", "aac", "-b:a", "96k") if lose else ("-c:a", "copy"))], out)
        with open(out, "rb") as f:
            v = X.Video(f.read())
    v.reveal = win + .2
    return v


def dice_video(me, bot, name, top, res) -> bytes:
    """나 vs 수빈이. res = (글, 색, 이김여부)"""
    s, win = _pick("")
    before, after = Image.new("RGBA", (W, H + fx.FOOT_H)), Image.new("RGBA", (W, H + fx.FOOT_H))
    fx.draw_footer(before, top)
    fx.draw_footer(after, top, res, 1)
    _solid(before, after)
    for (x, col), who, v, won in zip(SPOTS, (name, "수빈이"), (me, bot), (me > bot, bot > me)):
        _tag(before, x, H - 48, who)
        fx.glow_text(after, (x, H - 134), str(v), fx.ko(104), (255, 214, 96) if won else col, glow=(150, 90, 0) if won else (0, 0, 0), radius=16 if won else 8)
    return _over(f"{s}_{me}{bot}", before, after, win)


def oddeven_video(d1, d2, odd, hit, top, res) -> bytes:
    """홀짝: 주사위 두 개의 합."""
    s, win = _pick("s")
    before, after = Image.new("RGBA", (W, H + fx.FOOT_H)), Image.new("RGBA", (W, H + fx.FOOT_H))
    fx.draw_footer(before, top)
    fx.draw_footer(after, top, res, 1)
    _solid(before, after)
    a, b = sorted((d1, d2))
    _tag(before, W / 2, H - 40, "홀일까, 짝일까?")
    _tag(after, W / 2, H - 40, "홀일까, 짝일까?")
    fx.glow_text(after, (W / 2 - 80, H - 134), f"{a} + {b} = {a + b}", fx.ko(76), (255, 246, 228), glow=(0, 0, 0), radius=9)
    fx.glow_text(after, (W / 2 + 200, H - 138), "홀" if odd else "짝", fx.ko(124), (120, 178, 255) if odd else (255, 104, 104), glow=(0, 0, 0), radius=12)
    return _over(f"{s}_{a}{b}{int(hit)}", before, after, win, lose=not hit)


def duel_video(a, b, ra, rb, won, label) -> bytes:
    """1:1 대결: 왼쪽 사람이 두 개 굴리고 → 오른쪽 사람이 굴리고 → 나란히 놓고 승부."""
    (s1, w1), (s2, w2) = _pick("s"), _pick("s")
    ends, HF = (w1 + .75, w2 + .75), H + fx.FOOT_H
    clips = [os.path.join(DIR, "{}_{}{}0.mp4".format(s, *sorted(r))) for s, r in ((s1, ra), (s2, rb))]
    with tempfile.TemporaryDirectory() as td:
        p = lambda n: os.path.join(td, n)
        pics = []
        for i, (who, r, c) in enumerate(((a, ra, clips[0]), (b, rb, clips[1]))):
            lay, tot = Image.new("RGBA", (W, HF)), Image.new("RGBA", (W, HF))
            fx.draw_footer(lay, f"1:1 주사위 대결 · 각자 {label}")
            _solid(lay)
            _tag(lay, W / 2, H - 40, f"{who} 님 차례")
            fx.glow_text(tot, (W / 2, H - 138), "{} + {} = {}".format(*sorted(r), sum(r)), fx.ko(92), (255, 214, 96), glow=(0, 0, 0), radius=12)
            lay.save(p(f"l{i}.png"), compress_level=1)
            tot.save(p(f"t{i}.png"), compress_level=1)
            subprocess.run([fx.FFMPEG, "-y", "-loglevel", "error", "-ss", "3", "-i", c, "-frames:v", "1", p(f"f{i}.png")], check=True, timeout=20)
            pics.append(Image.open(p(f"f{i}.png")).convert("RGB").crop((130, 40, 830, 480)).resize((458, 288), Image.LANCZOS))
        end = Image.new("RGBA", (W, HF), (10, 9, 13, 255))
        d = ImageDraw.Draw(end)
        for i, (im, who, r) in enumerate(zip(pics, (a, b), (ra, rb))):
            me, x = (i == 0) == won, 14 + i * 474
            end.paste(im if me else im.point(lambda v: int(v * .38)), (x, 96))
            d.rounded_rectangle((x - 3, 93, x + 460, 386), 8, outline=(255, 206, 84) if me else (70, 66, 74), width=6 if me else 3)
            _tag(end, x + 229, 48, who)
            fx.glow_text(end, (x + 229, 466), str(sum(r)), fx.ko(132), (255, 214, 96) if me else (150, 146, 154), glow=(150, 90, 0) if me else (0, 0, 0), radius=18 if me else 6)
            if me:
                fx.glow_text(end, (x + 229, 562), "승리!", fx.ko(50), (255, 240, 200), glow=(150, 90, 0), radius=10)
        fx.draw_footer(end, f"1:1 주사위 대결 · 각자 {label}", (f"{a if won else b} 승리  +{label}", (255, 215, 90), True), 1)
        _solid(end)
        end.convert("RGB").save(p("end.png"), compress_level=1)
        flt = ""
        for i, (w, e) in enumerate(zip((w1, w2), ends)):
            flt += (f"[{i}:v]trim=0:{e},setpts=PTS-STARTPTS,pad={W}:{HF}:0:0,fps=30[v{i}];[{4 + i}:v]format=rgba,fade=in:st={w}:d=0.2:alpha=1[t{i}];"
                    f"[v{i}][{2 + i}:v]overlay[x{i}];[x{i}][t{i}]overlay=enable='gte(t,{w})':shortest=1,setsar=1,format=yuv420p[c{i}];[{i}:a]atrim=0:{e},asetpts=PTS-STARTPTS[a{i}];")
        flt += ("[6:v]fps=30,setsar=1,format=yuv420p,fade=in:st=0:d=0.3:color=white[c2];[7:a]volume=0.7,apad,atrim=0:2.5[a2];"
                f"[c0][c1][c2]concat=n=3:v=1,scale=720:-2,tpad=stop_mode=clone:stop_duration={fx.HOLD}[o];[a0][a1][a2]concat=n=3:v=0:a=1[s]")
        still = lambda n, t=None: ["-loop", "1", "-framerate", "30", *(["-t", str(t)] if t else []), "-i", p(n)]
        _ff(["-i", clips[0], "-i", clips[1], "-i", p("l0.png"), "-i", p("l1.png"), *still("t0.png"), *still("t1.png"), *still("end.png", 2.5), "-i", str(X.SFX / "win.wav"),
             "-filter_complex", flt, "-map", "[o]", "-map", "[s]", "-c:a", "aac", "-b:a", "96k"], p("o.mp4"))
        with open(p("o.mp4"), "rb") as f:
            v = X.Video(f.read())
    v.reveal = sum(ends) + .2
    return v
