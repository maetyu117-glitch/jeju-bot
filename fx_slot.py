"""고급 슬롯 영상: 전구 간판, 원통 릴(모션 블러), 차례로 멈추는 릴, 당첨 연출, 효과음. 한 번만 재생."""
import math
import os
import random
import subprocess
import tempfile

from PIL import Image, ImageDraw, ImageFilter

import cards as C
import fx
import fx_bac as X
from fx import GOLD, GOLD_D, SANS, SERIF, back_out, ease_in_out, ease_out, font, ko, prog

FPS = 12 if fx.SLOW else 20
W, TH = 960, 720
H = TH + fx.FOOT_H
SYMS = ["🍒", "🍋", "🍊", "🍉", "⭐", "💎", "7️⃣"]
CELL = 128
EMO = 104
REEL_W, REEL_H = 214, 360
REEL_Y = 352
REEL_X = [480 - 236, 480, 480 + 236]
_static = {}


def _sym(ch, blur=0):
    key = ("sym", ch, blur)
    if key not in _static:
        im = C.emoji("7" if ch.startswith("7") else ch, EMO)
        if blur:  # 위아래로만 번지는 움직임 흐림
            pad = Image.new("RGBA", (EMO, EMO + blur * 4), (0, 0, 0, 0))
            pad.paste(im, (0, blur * 2), im)
            small = pad.resize((EMO, max(4, pad.height // blur)), Image.BILINEAR)
            im = small.resize(pad.size, Image.BILINEAR)
        _static[key] = im
    return _static[key]


def _bg():
    if "bg" in _static:
        return _static["bg"]
    bg = fx.radial_bg(W, TH, (70, 18, 60), (8, 2, 14), cy=TH * 0.42, seed=11).convert("RGBA")
    rng = random.Random(4)
    bok = Image.new("RGBA", (W, TH), (0, 0, 0, 0))
    bd = ImageDraw.Draw(bok)
    for _ in range(40):  # 뒤쪽 흐린 불빛
        x, y, r = rng.uniform(0, W), rng.uniform(0, TH), rng.uniform(10, 40)
        col = rng.choice([(255, 200, 80), (255, 80, 160), (120, 160, 255)])
        bd.ellipse((x - r, y - r, x + r, y + r), fill=col + (rng.randint(25, 60),))
    bg.paste(bok.filter(ImageFilter.GaussianBlur(14)), (0, 0), bok.filter(ImageFilter.GaussianBlur(14)))
    # 기계 몸통
    body = fx.gradient_box(800, 560, (150, 20, 40), (60, 6, 16), radius=46, outline=GOLD, width=6)
    sh, pad = fx.shadow(body, 22, (0, 18), 200)
    bg.paste(sh, (80 - pad, 120 - pad), sh)
    d = ImageDraw.Draw(bg)
    d.rounded_rectangle((96, 136, 864, 664), 36, outline=GOLD_D, width=2)
    # 간판
    sign = fx.gradient_box(560, 96, (40, 10, 50), (15, 3, 20), radius=40, outline=GOLD, width=5)
    sd = ImageDraw.Draw(sign)
    fx.glow_text(sign, (280, 50), "JEJU SLOT", font(SERIF, 54), (255, 220, 120), glow=(255, 120, 0), radius=10)
    sh, pad = fx.shadow(sign, 14, (0, 10), 200)
    bg.paste(sh, (200 - pad, 36 - pad), sh)
    # 릴 창 테두리
    for x in REEL_X:
        d.rounded_rectangle((x - REEL_W / 2 - 10, REEL_Y - REEL_H / 2 - 10, x + REEL_W / 2 + 10, REEL_Y + REEL_H / 2 + 10),
                            22, fill=(20, 4, 8), outline=GOLD, width=4)
    # 배당표
    d.text((480, 610), "7·7·7 x50   다이아 3개 x20   별 3개 x10   같은 3개 x5   2개 x1.5",
           font=ko(19), fill=(255, 225, 160), anchor="mm")
    _static["bg"] = bg
    return bg


def _reel_bg():
    if "reel" not in _static:
        r = Image.new("RGBA", (REEL_W, REEL_H))
        d = ImageDraw.Draw(r)
        for y in range(REEL_H):  # 원통처럼 가운데 밝고 위아래 어둡게
            k = math.cos((y / REEL_H - 0.5) * math.pi * 0.95)
            c = int(130 + 125 * k)
            d.line((0, y, REEL_W, y), fill=(c, c, int(c * 0.96), 255))
        _static["reel"] = r
        shade = Image.new("RGBA", (REEL_W, REEL_H), (0, 0, 0, 0))
        sd = ImageDraw.Draw(shade)
        for y in range(REEL_H):
            a = int(200 * (abs(y / REEL_H - 0.5) * 2) ** 2.2)
            sd.line((0, y, REEL_W, y), fill=(0, 0, 0, a))
        _static["shade"] = shade
        mask = Image.new("L", (REEL_W, REEL_H), 0)
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, REEL_W - 1, REEL_H - 1), 16, fill=255)
        _static["mask"] = mask
    return _static["reel"], _static["shade"], _static["mask"]


def _bulbs(fr, now, fast):
    d = ImageDraw.Draw(fr)
    pts = []
    x0, y0, x1, y1 = 92, 132, 868, 668
    n_top = 16
    for i in range(n_top + 1):
        pts.append((x0 + (x1 - x0) * i / n_top, y0))
    for i in range(1, 12):
        pts.append((x1, y0 + (y1 - y0) * i / 12))
    for i in range(n_top, -1, -1):
        pts.append((x0 + (x1 - x0) * i / n_top, y1))
    for i in range(11, 0, -1):
        pts.append((x0, y0 + (y1 - y0) * i / 12))
    speed = 22 if fast else 9
    head = int(now * speed)
    for i, (x, y) in enumerate(pts):
        on = (i - head) % 4 == 0 if not fast else (i + head) % 2 == 0
        col = (255, 240, 170) if on else (110, 70, 30)
        if on:
            d.ellipse((x - 11, y - 11, x + 11, y + 11), fill=(255, 200, 80, 90))
        d.ellipse((x - 6, y - 6, x + 6, y + 6), fill=col)


def slot_video(result, mult, footer_top, footer_res) -> bytes:
    """result: 기호 3개, mult: 배당."""
    rng = random.Random()
    stops = [1.25, 1.85, 2.55]
    if result[0] == result[1] and mult >= 5:  # 두 개가 맞으면 마지막 릴은 뜸을 더 들임
        stops[2] = 3.35
    travel = [22, 30, 40 + (10 if stops[2] > 3 else 0)]
    strips = []
    for i in range(3):
        s = [rng.choice(SYMS) for _ in range(travel[i] + 3)]
        s[travel[i]] = result[i]
        strips.append(s)
    t_res = stops[2] + 0.35
    win = mult > 1
    big = mult >= 10
    t_end = t_res + (2.6 if win else 1.6)
    reel_bg, shade, mask = _reel_bg()
    if mult >= 50:
        title, sub, cols = "JACKPOT!!", f"잭팟 x{mult:g}", ((255, 200, 40), (150, 70, 0))
    elif mult >= 10:
        title, sub, cols = "BIG WIN!", f"빅윈 x{mult:g}", ((255, 120, 40), (140, 30, 0))
    elif mult >= 5:
        title, sub, cols = "TRIPLE!", f"트리플 x{mult:g}", ((60, 190, 110), (10, 80, 40))
    elif mult > 1:
        title, sub, cols = "WIN", f"더블 x{mult:g}", ((70, 140, 240), (20, 50, 140))
    else:
        title, sub, cols = "NO LUCK", "꽝 · 다음 기회에", ((90, 90, 100), (40, 40, 50))
    banner = fx.gradient_box(520, 120, cols[0], cols[1], radius=30, outline=GOLD, width=4)
    bd = ImageDraw.Draw(banner)
    bd.text((260, 46), title, font=font(SERIF, 46), fill=(255, 248, 230), anchor="mm")
    bd.text((260, 92), sub, font=ko(26), fill=(255, 255, 255), anchor="mm")
    banner, _ = fx.shadow(banner, 14, (0, 12), 200)
    coins = []
    if win:
        for _ in range(60 if big else 28):
            coins.append((rng.uniform(150, 810), rng.uniform(-500, -20), rng.uniform(380, 640), rng.uniform(0, 6.28)))
    win_idx = set()
    if result[0] == result[1] == result[2]:
        win_idx = {0, 1, 2}
    elif mult > 1:
        for a, b in ((0, 1), (1, 2), (0, 2)):
            if result[a] == result[b]:
                win_idx = {a, b}

    def pos(i, now):
        """릴이 지나간 칸 수 (소수). 출발 가속 → 일정 속도 → 감속하며 살짝 튕기고 멈춤."""
        T = stops[i]
        if now >= T + 0.25:
            return float(travel[i])
        if now >= T:
            u = (now - T) / 0.25
            return travel[i] + math.sin(u * math.pi) * 0.12 * (1 - u)
        u = now / T
        return travel[i] * (1 - (1 - u) ** 2.2) if u > 0 else 0.0

    foot_pre = Image.new("RGBA", (W, fx.FOOT_H))
    fx.draw_footer(foot_pre, footer_top)
    foot_cache = {}

    def frames():
        prev = [0.0, 0.0, 0.0]
        for f in range(int(t_end * FPS)):
            now = f / FPS
            fr = _bg().copy()
            _bulbs(fr, now, now >= t_res and win)
            for i, x in enumerate(REEL_X):
                p = pos(i, now)
                vel = abs(p - prev[i]) * FPS
                prev[i] = p
                blur = 0 if vel < 6 else (2 if vel < 14 else 4)
                reel = reel_bg.copy()
                base = int(math.floor(p))
                for k in range(base - 2, base + 3):
                    if 0 <= k < len(strips[i]):
                        cy = REEL_H / 2 + (p - k) * CELL
                        img = _sym(strips[i][k], blur)
                        if now >= t_res and k == travel[i] and i in win_idx:  # 당첨 기호 두근두근
                            sc = 1 + 0.12 * abs(math.sin((now - t_res) * 7))
                            img = img.resize((int(img.width * sc), int(img.height * sc)), Image.BICUBIC)
                        reel.paste(img, (int(REEL_W / 2 - img.width / 2), int(cy - img.height / 2)), img)
                reel.paste(shade, (0, 0), shade)
                fr.paste(reel, (int(x - REEL_W / 2), int(REEL_Y - REEL_H / 2)), mask)
                if now >= t_res and i in win_idx:
                    gl = Image.new("RGBA", (REEL_W + 60, REEL_H + 60), (0, 0, 0, 0))
                    k2 = 0.6 + 0.4 * math.sin((now - t_res) * 8)
                    ImageDraw.Draw(gl).rounded_rectangle((22, 22, REEL_W + 38, REEL_H + 38), 22,
                                                         outline=(255, 220, 90, int(255 * k2)), width=9)
                    gl = gl.filter(ImageFilter.GaussianBlur(6))
                    fr.paste(gl, (int(x - REEL_W / 2 - 30), int(REEL_Y - REEL_H / 2 - 30)), gl)
            # 가운데 당첨선
            d = ImageDraw.Draw(fr)
            for side in (-1, 1):
                ax = 480 + side * 372
                d.polygon([(ax, REEL_Y), (ax - side * 22, REEL_Y - 16), (ax - side * 22, REEL_Y + 16)], fill=(255, 60, 70))
            d.line((118, REEL_Y, 842, REEL_Y), fill=(255, 60, 70, 140), width=2)
            if now >= t_res:
                k = prog(now, t_res, 0.45)
                if not win:
                    dim = Image.new("RGBA", (W, TH), (0, 0, 0, int(70 * k)))
                    fr.paste(dim, (0, 0), dim)
                fx.paste_center(fr, banner, 480, 610 if not win else 600, scale=max(0.05, back_out(k)))
                for cx, cy, vy, ph in coins:
                    tt = now - t_res
                    y = cy + vy * tt + 260 * tt * tt
                    if -40 < y < TH:
                        x = cx + math.sin(ph + tt * 3) * 18
                        wv = abs(math.cos(ph + tt * 9))
                        d.ellipse((x - 16 * wv - 1, y - 16, x + 16 * wv + 1, y + 16), fill=(255, 205, 60),
                                  outline=(170, 110, 10), width=2)
            out = Image.new("RGB", (W, H))
            out.paste(fr.convert("RGB"), (0, 0))
            if now < t_res:
                out.paste(foot_pre, (0, TH), foot_pre)
            else:
                kq = round(prog(now, t_res, 0.5) * 12) / 12
                if kq not in foot_cache:
                    fimg = Image.new("RGBA", (W, fx.FOOT_H))
                    fx.draw_footer(fimg, footer_top, footer_res, kq)
                    foot_cache[kq] = fimg
                out.paste(foot_cache[kq], (0, TH))
            yield out

    snd = [(0.0, "spin", 0.5), (0.95, "spin", 0.45), (1.9, "spin", 0.4)]
    if stops[2] > 3:
        snd.append((2.85, "spin", 0.4))
    snd += [(s, "reel_stop", 0.9) for s in stops]
    if win:
        snd += [(t_res, "win", 0.7), (t_res + 0.2, "coins", 0.8 if big else 0.5)]
        if big:
            snd.append((t_res + 1.0, "coins", 0.7))
    else:
        snd.append((t_res, "lose", 0.45))
    with tempfile.TemporaryDirectory() as td:
        wav, mp4 = os.path.join(td, "a.wav"), os.path.join(td, "v.mp4")
        X._mix(snd, t_end, wav)
        cmd = [fx.FFMPEG, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
               "-r", str(FPS), "-i", "-", "-i", wav, "-c:v", "libx264", "-preset", "veryfast", "-crf", "27",
               "-pix_fmt", "yuv420p", "-vf", f"scale=540:-2:flags=bilinear,tpad=stop_mode=clone:stop_duration={fx.HOLD},fps={fx.OUT_FPS}", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", mp4]
        p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        for fr in frames():
            p.stdin.write(fr.tobytes())
        p.stdin.close()
        p.wait(timeout=120)
        with open(mp4, "rb") as f:
            out = X.Video(f.read())
    out.reveal = t_res
    return out
