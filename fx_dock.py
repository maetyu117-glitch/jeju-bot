"""요트 정박 · 비행기 격납고 영상."""
import math
import os
import random

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter, ImageOps

import fx
from fx_park import BASE, CREAM, FPS, GOLD, H, W, _add, _glow, encode

_cut = {}


def _obj(name):
    if name not in _cut:
        im = Image.open(os.path.join(BASE, "cut", f"{name}.png")).convert("RGBA")
        im = im.crop(im.getchannel("A").point(lambda v: 255 if v > 60 else 0).getbbox())
        if name == "요트":  # 돛대 옆에 남은 어두운 배경 지우기
            a = np.asarray(im).copy()
            top = a[:int(im.height * .30)]
            top[..., 3] = np.where(top[..., :3].max(-1) < 105, 0, top[..., 3])
            im = Image.fromarray(a)
        im.putalpha(im.getchannel("A").filter(ImageFilter.MinFilter(3)))  # 가장자리 하늘빛 제거
        _cut[name] = im
    return _cut[name]


def _titles(fr, title, foot, q):
    d = ImageDraw.Draw(fr)
    d.text((34, 40), title, font=fx.ko(27), fill=CREAM, anchor="lm", stroke_width=2, stroke_fill=(12, 10, 14))
    d.text((W - 34, 40), "제주유흥도감", font=fx.ko(19), fill=(200, 188, 168), anchor="rm", stroke_width=2, stroke_fill=(12, 10, 14))
    if q > 0:
        box = Image.new("RGBA", (W, 62), (10, 8, 12, int(205 * q)))
        b = ImageDraw.Draw(box)
        b.line((0, 0, W, 0), fill=GOLD + (int(255 * q),), width=2)
        b.text((W / 2, 32), foot, font=fx.ko(27), fill=GOLD + (int(255 * q),), anchor="mm")
        fr.paste(box, (0, H - 62), box)


# ---------------------------------------------------------------- 요트
SEA = 300  # 수평선


def _mirror(im):
    """배 밑선을 따라 뒤집은 물그림자 (열마다 밑선이 달라도 맞음)."""
    a = np.asarray(im)
    h, w = a.shape[:2]
    solid = a[..., 3] > 90
    bottom = np.where(solid.any(0), h - 1 - np.argmax(solid[::-1], axis=0), 0)
    rh = int(h * .75)
    yy = bottom[None, :] - np.arange(rh)[:, None]
    out = a[np.clip(yy, 0, h - 1), np.arange(w)[None, :]].copy()
    out[..., 3] = np.where(yy >= 0, out[..., 3] * (np.linspace(.62, 0, rh)[:, None]), 0).astype(np.uint8)
    canvas = np.zeros((h + rh, w, 4), np.uint8)
    ys = bottom[None, :] + np.arange(rh)[:, None]
    canvas[ys, np.arange(w)[None, :]] = out
    return Image.fromarray(canvas)


def _ripple(arr, t, amp, y0):
    """줄마다 좌우로 흔들어 물결처럼."""
    n = arr.shape[0]
    y = np.arange(n) + y0
    k = 1 + (np.arange(n) / 60)
    s = (amp * k * np.sin(y * .33 / np.sqrt(k) + t * 3.1) * .6 + amp * np.sin(y * .11 - t * 1.9) * .5).astype(int)
    x = (np.arange(arr.shape[1])[None, :] + s[:, None]) % arr.shape[1]
    return arr[np.arange(n)[:, None], x]


def yacht(n, title, foot) -> bytes:
    n = max(1, min(2, n))
    src = _obj("요트")
    city = ImageOps.fit(Image.open(os.path.join(BASE, "펜트하우스.jpg")).convert("RGB"), (W, 420), centering=(.5, .4))
    lum = np.asarray(city.convert("L")).astype(float)
    sky = city.crop((0, 0, W, SEA)).filter(ImageFilter.GaussianBlur(1.3))
    sky = ImageEnhance.Brightness(sky).enhance(.82)
    # 바다 = 도시를 뒤집어 세로로 늘리고 어둡게
    sea = ImageOps.flip(sky).resize((W, H - SEA)).filter(ImageFilter.GaussianBlur(5))
    q = np.linspace(.62, .22, H - SEA)[:, None, None]
    sea = (np.asarray(sea) * q + np.array([5, 13, 25])[None, None] * (1.1 - q)).clip(0, 255).astype(np.uint8)
    # (너비, 최종 가운데 x, 밑선 y, 출발 시각) 뒤쪽 배가 먼저
    boats = [(760, 470, 520, .3)] if n == 1 else [(430, 660, 362, .2), (700, 410, 530, 1.1)]
    made = []
    for w, cx, by, st in boats:
        im = src.resize((w, int(src.height * w / src.width)), Image.LANCZOS)
        made.append((im, np.asarray(_mirror(im)), w, cx, by, st))
    drive = 3.0
    t_on = boats[-1][3] + drive + .1
    total = t_on + 2.0
    # 부두: 앞쪽 나무 데크 + 등
    dock = Image.new("RGBA", (W, 150), (0, 0, 0, 0))
    d = ImageDraw.Draw(dock)
    for y in range(22, 150):
        v = (y - 22) / 128
        d.line((0, y, W, y), fill=(int(38 + 26 * v), int(27 + 17 * v), int(20 + 11 * v), 255))
    for i in range(-16, 17):
        d.line((W / 2 + i * 48, 22, W / 2 + i * 100, 150), fill=(14, 10, 8, 255), width=2)
    d.line((0, 22, W, 22), fill=(120, 92, 60, 255), width=3)
    posts = [70, 275, 480, 685, 890]
    for x in posts:
        d.rounded_rectangle((x - 6, 0, x + 6, 32), 3, fill=(26, 22, 22, 255), outline=(110, 88, 56, 255))

    def frames():
        for f in range(int(total * FPS) + 1):
            t = f / FPS
            on = fx.ease_out(fx.prog(t, t_on, .7))
            fr = Image.new("RGB", (W, H))
            fr.paste(sky, (0, 0))
            fr.paste(Image.fromarray(_ripple(sea, t, 3.0, 0)), (0, SEA))
            for im, mir, w, cx, by, st in made:
                p = fx.prog(t, st, drive)
                if p <= 0:
                    continue
                e = 1 - (1 - p) ** 2.4
                x = int(-w + (cx - w / 2 + w) * e)
                bob = 2.2 * math.sin(t * 2.1 + w)
                y = int(by - im.height + bob)
                rp = Image.fromarray(_ripple(mir, t, 2.2, 7)).filter(ImageFilter.GaussianBlur(1.6))
                rp = Image.merge("RGBA", (*ImageEnhance.Brightness(rp.convert("RGB")).enhance(.55 + .2 * on).split(), rp.getchannel("A")))
                fr.paste(rp, (x, y), rp)
                fr.paste(ImageEnhance.Brightness(im.convert("RGB")).enhance(.72 + .33 * on), (x, y), im.getchannel("A"))
                sp = (1 - p) ** 1.4
                if sp > .02:  # 뱃머리 물보라
                    rnd = random.Random(f * 7 + w)
                    s = Image.new("L", (W, H), 0)
                    sd = ImageDraw.Draw(s)
                    for _ in range(int(150 * sp)):
                        u = rnd.random() ** 2
                        px = x + w * (.99 - .8 * u)
                        py = by + bob - w * .012 - u * w * .11 + rnd.gauss(0, 4) + 3
                        r = rnd.uniform(1, 4.5) * w / 700
                        sd.ellipse((px - r * 2.4, py - r * .7, px + r * 2.4, py + r * .7), fill=int(210 * sp))
                    fr.paste((205, 222, 235), (0, 0), s.filter(ImageFilter.GaussianBlur(1.5)))
                if on > 0:  # 선실 불빛
                    for fx_, fy, k in ((.24, .60, .30), (.45, .50, .34), (.66, .64, .26)):
                        _add(fr, _glow(int(w * k), (255, 205, 130), .42 * on), x + w * fx_, y + im.height * fy)
            fr.paste(dock, (0, H - 150), dock)
            for i, x in enumerate(posts):  # 부두 등이 차례로 켜짐
                k = fx.prog(t, t_on + i * .1, .25)
                _add(fr, _glow(150, (255, 200, 120), .25 + .65 * k), x, H - 150)
                _add(fr, _glow(26, (255, 244, 220), .4 + .6 * k), x, H - 150)
            _titles(fr, title, foot, fx.ease_out(fx.prog(t, t_on + .5, .45)))
            yield fr
    return encode(frames())


# ---------------------------------------------------------------- 비행기
FLOOR = 392
DX0, DX1, DY0 = 70, 890, 118


def _hangar(lit):
    S, k = 2, 1.0 if lit else .5
    im = Image.new("RGB", (W * S, H * S))
    d = ImageDraw.Draw(im)

    def c(r, g, b):
        return int(r * k), int(g * k), int(b * k)
    for y in range(H * S):
        v = y / S
        q = max(0, (v - FLOOR) / (H - FLOOR))
        d.line((0, y, W * S, y), fill=c(50 - v * .05, 52 - v * .05, 60 - v * .05) if v < FLOOR else c(58 + 44 * q, 60 + 43 * q, 68 + 42 * q))
    for i in range(-9, 10):  # 천장 트러스
        d.line(((W / 2 + i * 50) * S, 92 * S, (W / 2 + i * 130) * S, 0), fill=c(84, 86, 96), width=5)
    for y, h in ((20, 5), (52, 4), (78, 3)):
        d.line((0, y * S, W * S, y * S), fill=c(96, 98, 108), width=h * 2)
    for i in range(-10, 11):  # 바닥 이음매
        d.line(((W / 2 + i * 66) * S, FLOOR * S, (W / 2 + i * 190) * S, H * S), fill=c(44, 46, 52), width=2)
    for q in (.10, .27, .54):
        y = (FLOOR + (H - FLOOR) * q) * S
        d.line((0, y, W * S, y), fill=c(44, 46, 52), width=2)
    y = FLOOR + 96  # 노란 유도선
    d.line((0, (y - 26) * S, W * S, (y + 26) * S), fill=c(214, 170, 50), width=9)
    d.rectangle(((DX0 - 12) * S, (DY0 - 12) * S, (DX1 + 12) * S, FLOOR * S), fill=c(30, 31, 36), outline=c(196, 158, 92), width=4)
    im = im.resize((W, H), Image.LANCZOS)
    if lit:
        L = Image.new("RGB", (W, H))
        g = ImageDraw.Draw(L)
        for x in (110, 295, 480, 665, 850):
            g.ellipse((x - 34, 50, x + 34, 66), fill=(255, 246, 226))
        for x in (30, 250, 480, 710, 930):
            g.ellipse((x - 46, 8, x + 46, 28), fill=(255, 246, 226))
        soft = L.filter(ImageFilter.GaussianBlur(24))
        im = ImageChops.screen(ImageChops.screen(im, ImageEnhance.Brightness(soft).enhance(1.6)), L)
        fl = ImageOps.flip(soft.crop((0, 0, W, 100))).resize((W, H - FLOOR)).filter(ImageFilter.GaussianBlur(12))
        im.paste(ImageChops.screen(im.crop((0, FLOOR, W, H)), fl), (0, FLOOR))
    return im


def _outside():
    """해 질 녘 하늘과 활주로."""
    w, h = DX1 - DX0, FLOOR - DY0
    im = Image.new("RGB", (w, h))
    d = ImageDraw.Draw(im)
    hz = h - 58
    ph = Image.open(os.path.join(BASE, "펜션.jpg")).convert("RGB")  # 실제 노을 사진의 하늘
    ph = ph.crop((int(ph.width * .16), 0, int(ph.width * .84), int(ph.height * .56)))
    im.paste(ImageOps.fit(ph, (w, hz), Image.LANCZOS, centering=(.5, 1)).filter(ImageFilter.GaussianBlur(1)), (0, 0))
    pts = [(0, hz)] + [(x, hz - 9 - 9 * math.sin(x * .009) - 6 * math.sin(x * .027 + 1)) for x in range(0, w + 1, 8)] + [(w, hz)]
    d.polygon(pts, fill=(44, 34, 58))
    d.rectangle((0, hz, w, h), fill=(38, 36, 46))
    for i in range(12):
        d.line((i * 76, h - 26, i * 76 + 40, h - 26), fill=(214, 206, 196), width=3)
    for i in range(28):
        x = i * 31 + 6
        d.ellipse((x - 2, hz + 5, x + 2, hz + 9), fill=(255, 226, 150))
    return im


def plane(n, title, foot) -> bytes:
    n = max(1, min(2, n))
    src = _obj("비행기")
    dark, lit, out = _hangar(False), _hangar(True), _outside()
    dw, dh = DX1 - DX0, FLOOR - DY0
    door = Image.new("RGB", (dw, dh))
    d = ImageDraw.Draw(door)
    for y in range(dh):
        q = (y % 34) / 34
        v = int(92 - 34 * q) if q > .06 else 26
        d.line((0, y, dw, y), fill=(v, v + 1, v + 6))
    d.rectangle((0, dh - 9, dw, dh), fill=(186, 146, 60))
    # (최종 너비, 가운데 x, 바퀴 y, 출발)
    jobs = [(850, 480, 548, .7)] if n == 1 else [(500, 640, 438, .7), (760, 420, 556, 3.0)]
    fly, roll = 1.2, 2.0
    t_shut = jobs[-1][3] + fly + roll * .75
    t_on = t_shut + .75
    total = t_on + 2.0

    def put(fr, w, cx, by, br, rot=0.0, air=0.0, clip=False, lamp=0.0):
        w = int(w)
        im = src.resize((w, int(src.height * w / src.width)), Image.BILINEAR)
        if rot:
            im = im.rotate(rot, Image.BICUBIC, expand=False)
        x, y = int(cx - w / 2), int(by - im.height)
        lay = fr.crop((DX0, DY0, DX1, FLOOR)) if clip else fr
        ox, oy = (DX0, DY0) if clip else (0, 0)
        sh = Image.new("L", (w + 80, 90), 0)
        s = ImageDraw.Draw(sh)
        s.ellipse((40 + w * .04, 36, 40 + w * .98, 36 + max(6, w * .032)), fill=int(120 * (1 - air)))
        s.ellipse((40 + w * .42, 36, 40 + w * .86, 36 + max(5, w * .028)), fill=int(200 * (1 - air)))
        lay.paste((4, 4, 8), (x - 40 - ox, int(by + air * 60) - 36 - int(w * .018) - oy), sh.filter(ImageFilter.GaussianBlur(max(3, w // 90))))
        lay.paste(ImageEnhance.Brightness(im.convert("RGB")).enhance(br), (x - ox, y - oy), im.getchannel("A"))
        if clip:
            fr.paste(lay, (DX0, DY0))
        if lamp > 0:
            for u, v, k, col in ((.775, .60, .20, (255, 246, 224)), (.012, .30, .05, (255, 70, 60)), (.985, .47, .05, (90, 255, 140))):
                _add(fr, _glow(max(8, int(w * k)), col, lamp), x + w * u, y + im.height * v)

    def frames():
        for f in range(int(total * FPS) + 1):
            t = f / FPS
            on = fx.prog(t, t_on, .5)
            if 0 < on < .45:
                on = .75 if on < .2 else .15
            fr = Image.blend(dark, lit, on)
            o = fx.ease_in_out(fx.prog(t, .1, .7)) - fx.ease_in_out(fx.prog(t, t_shut, .7))
            y = int(dh * o)
            if y > 0:
                fr.paste(out, (DX0, DY0))
                if on == 0:  # 노을이 바닥에 비침
                    g = _glow(1100, (150, 84, 60), .5 * o).resize((1100, 260))
                    _add(fr, g, W / 2, FLOOR + 30)
            inside = []
            for w, cx, by, st in jobs:
                a, p = fx.prog(t, st, fly), fx.prog(t, st + fly, roll)
                if a <= 0:
                    continue
                w0, y0 = w * .30 if n == 1 else 235, FLOOR - 16
                x0, x1 = DX0 - w0 * .55, DX0 + w0 * .95
                blink = .55 + .45 * (int(t * 4) % 2)
                if p <= 0:  # 하늘에서 내려앉기
                    e = a
                    air = (1 - e) ** 1.6
                    put(fr, w0, x0 + (x1 - x0) * e, y0 - 165 * air, .85, 5 * (1 - e) - 1, air, True, blink)
                else:
                    e = 1 - (1 - p) ** 2.2
                    inside.append((w0 + (w - w0) * e, x1 + (cx - x1) * e, y0 + (by - y0) * e, .85 - .1 * e + .33 * on, blink * (1 - .7 * on)))
                k = fx.prog(t, st + fly, .7)
                if 0 < k < 1:  # 바퀴 닿을 때 연기
                    for i in range(4):
                        _add(fr, _glow(int(24 + 60 * k + i * 6), (150, 140, 140), .5 * (1 - k)), x1 - 10 - i * 20 * k - 20, y0 - 3 - 12 * k)
            if y < dh:
                fr.paste(ImageEnhance.Brightness(door.crop((0, y, dw, dh))).enhance(.6 + .55 * on), (DX0, DY0))
            for w, cx, by, br, lamp in sorted(inside, key=lambda v: v[2]):
                put(fr, w, cx, by, br, lamp=lamp)
            _titles(fr, title, foot, fx.ease_out(fx.prog(t, t_on + .4, .45)))
            yield fr
    return encode(frames())
