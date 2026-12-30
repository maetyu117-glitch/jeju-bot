"""항구(요트·크루즈·항공모함) · 격납고(전용기·헬기·전투기) 영상. 가진 대수만큼 한 화면에 모두 들어옴."""
import math
import os
import random

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter, ImageOps

import fx
from fx_park import BASE, CREAM, FPS, GOLD, H, W, _add, _glow, encode

_cut = {}
MOST = {"요트": 3, "크루즈": 2, "항공모함": 1, "비행기": 2, "헬기": 3, "전투기": 2}  # 화면에 세우는 수
# 배: 혼자일 때 너비, 물보라가 이는 뱃머리(가로 비율), 밑선 기울기, 밝기, 선실 불빛
SHIP = {"요트": (760, .99, .11, 1.0, ((.24, .60, .30), (.45, .50, .34), (.66, .64, .26))),
        "크루즈": (800, .89, .10, .74, ((.18, .42, .30), (.42, .45, .34), (.66, .36, .30), (.84, .30, .20))),
        "항공모함": (900, .97, .0, 1.12, ((.20, .30, .13), (.36, .62, .12), (.52, .62, .12), (.68, .62, .12), (.84, .62, .12)))}
# 비행기: 혼자일 때 너비, 등불 (가로, 세로, 크기, 색)
WHITE, RED, GREEN = (255, 246, 224), (255, 70, 60), (90, 255, 140)
AIR = {"비행기": (850, ((.775, .60, .20, WHITE), (.012, .30, .05, RED), (.985, .47, .05, GREEN))),
       "헬기": (680, ((.93, .93, .16, WHITE), (.03, .05, .06, RED))),
       "전투기": (640, ((.72, .93, .14, WHITE), (.01, .60, .06, RED), (.99, .42, .06, GREEN)))}


def _units(fleet, kinds):
    """[(이름, 대수)] → 뒷줄부터 [(이름, 화면에 세울 수)]"""
    have = dict(fleet)
    return [(k, min(MOST[k], have[k])) for k in kinds if have.get(k)]


def _spread(n):
    return {1: (.5,), 2: (.25, .75), 3: (.17, .5, .83)}[n]


def _obj(name):
    if name not in _cut:
        im = Image.open(os.path.join(BASE, "cut", f"{name}.png")).convert("RGBA")
        im = im.crop(im.getchannel("A").point(lambda v: 255 if v > 60 else 0).getbbox())
        if name == "요트":  # 돛대 옆에 남은 어두운 배경 지우기
            a = np.asarray(im).copy()
            top = a[:int(im.height * .30)]
            top[..., 3] = np.where(top[..., :3].max(-1) < 105, 0, top[..., 3])
            im = Image.fromarray(a)
        if name == "항공모함":  # 바다 빛이 밴 파란색을 회색 철판으로, 하얗게 튄 가장자리는 눌러 줌
            g = np.asarray(im.convert("L")).astype(np.float32)
            g = 255 * np.minimum(.48, (g / 255) ** .95 * 1.25)[..., None] * np.array([.93, .98, 1.06])
            im = Image.merge("RGBA", (*Image.fromarray(g.clip(0, 255).astype(np.uint8)).split(), im.getchannel("A").point(lambda v: max(0, min(255, (v - 60) * 3))).filter(ImageFilter.MinFilter(3))))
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


def harbor(fleet, title, foot) -> bytes:
    rows = _units(fleet, ("항공모함", "크루즈", "요트"))
    city = ImageOps.fit(Image.open(os.path.join(BASE, "펜트하우스.jpg")).convert("RGB"), (W, 420), centering=(.5, .4))
    lum = np.asarray(city.convert("L")).astype(float)
    sky = city.crop((0, 0, W, SEA)).filter(ImageFilter.GaussianBlur(1.3))
    sky = ImageEnhance.Brightness(sky).enhance(.82)
    # 바다 = 도시를 뒤집어 세로로 늘리고 어둡게
    sea = ImageOps.flip(sky).resize((W, H - SEA)).filter(ImageFilter.GaussianBlur(5))
    q = np.linspace(.62, .22, H - SEA)[:, None, None]
    sea = (np.asarray(sea) * q + np.array([5, 13, 25])[None, None] * (1.1 - q)).clip(0, 255).astype(np.uint8)
    # 뒷줄부터: 줄마다 밑선 y 와 크기, 같은 배가 여럿이면 나란히
    line, size = {1: ((520,), (1,)), 2: ((392, 526), (.72, .64)), 3: ((326, 424, 532), (.93, .60, .56))}[len(rows)]
    if rows == [("항공모함", 1)]:
        line = (478,)
    boats, side = [], (.66, .34) if len(rows) == 2 else (.36, .70, .29)
    for i, (k, m) in enumerate(rows):
        w = int(SHIP[k][0] * size[i] * (1 if m == 1 else (.62, .43)[m - 2] / (size[i] ** .55)))
        for j, u in enumerate(_spread(m)):
            cx = W * (u if m > 1 or len(rows) == 1 else side[i])
            boats.append((k, w, cx, line[i] + (8 if m == 3 and j == 1 else 0) + (-10 if m == 2 and len(rows) == 1 and j else 0)))
    order = sorted(range(len(boats)), key=lambda i: (boats[i][3] > 450, -boats[i][2]))   # 뒷줄·오른쪽 먼저 들어옴
    gap = min(.8, 2.6 / max(1, len(boats) - 1))
    made = []
    for i, (k, w, cx, by) in enumerate(boats):
        src = _obj(k)
        im = src.resize((w, int(src.height * w / src.width)), Image.LANCZOS)
        if SHIP[k][3] != 1:
            im = Image.merge("RGBA", (*ImageEnhance.Brightness(im.convert("RGB")).enhance(SHIP[k][3]).split(), im.getchannel("A")))
        made.append((k, im, np.asarray(_mirror(im)), w, cx, by, .25 + order.index(i) * gap))
    drive = 3.0
    t_on = max(m[-1] for m in made) + drive + .1
    total = t_on + 2.2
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
            for k, im, mir, w, cx, by, st in made:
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
                        px = x + w * (SHIP[k][1] - .8 * u)
                        py = by + bob - w * .012 - u * w * SHIP[k][2] + rnd.gauss(0, 4) + 3
                        r = rnd.uniform(1, 4.5) * w / 700
                        sd.ellipse((px - r * 2.4, py - r * .7, px + r * 2.4, py + r * .7), fill=int(210 * sp))
                    fr.paste((205, 222, 235), (0, 0), s.filter(ImageFilter.GaussianBlur(1.5)))
                if on > 0:  # 선실 불빛
                    for fx_, fy, z in SHIP[k][4]:
                        _add(fr, _glow(int(w * z), (255, 205, 130), .42 * on), x + w * fx_, y + im.height * fy)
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


def _rotor(fr, x, y, w, spin, ang):
    """헬기 프로펠러: 빨리 돌면 원반처럼 흐릿, 서면 날개 다섯."""
    S = 2
    pw, ph = int(w * 1.24), max(8, int(w * .15))
    lay = Image.new("L", (pw * S, ph * S), 0)
    d = ImageDraw.Draw(lay)
    cx, cy = pw * S / 2, ph * S / 2
    if spin > .15:
        d.ellipse((2, 2, pw * S - 2, ph * S - 2), fill=int(70 * min(1, spin)))
        for j in range(5):
            q = ang + j * 72
            d.pieslice((2, 2, pw * S - 2, ph * S - 2), q, q + 20 * spin, fill=int(120 * spin))
    if spin < .7:
        for j in range(5):
            q = math.radians(ang + j * 72)
            d.line((cx, cy, cx + math.cos(q) * cx * .97, cy + math.sin(q) * cy * .94), fill=int(255 * (1 - spin)), width=max(4, int(w * .017)))
    lay = lay.resize((pw, ph), Image.LANCZOS)
    dr = ImageDraw.Draw(fr)
    dr.rectangle((x - w * .012, y, x + w * .012, y + w * .035), fill=(24, 25, 30))
    fr.paste((26, 28, 34), (int(x - pw / 2), int(y - ph / 2)), lay)
    dr.ellipse((x - w * .03, y - w * .014, x + w * .03, y + w * .014), fill=(34, 36, 42))


def _legs(name, im):
    """공중에서 찍힌 사진이라 없는 바퀴를 달아 줌."""
    if name == "비행기":
        return im
    w, h = im.size
    up = int(w * (.045 if name == "헬기" else .085))
    out = Image.new("RGBA", (w, h + up), (0, 0, 0, 0))
    d = ImageDraw.Draw(out)
    r = w * (.022 if name == "헬기" else .020)
    for u, v in ((.50, 1.0), (.62, .985), (.86, 1.0)) if name == "헬기" else ((.47, .80), (.60, .82), (.70, 1.0)):
        x, y = w * u, h * v + up
        d.line((x, y - up * 2.2, x, y - r), fill=(120, 122, 128, 255), width=max(3, int(w * .009)))
        d.ellipse((x - r * .8, y - 2 * r, x + r * .8, y), fill=(18, 18, 21, 255))
        d.ellipse((x - r * .32, y - 1.4 * r, x + r * .32, y - .6 * r), fill=(130, 132, 138, 255))
    out.alpha_composite(im)
    return out


def hangar(fleet, title, foot) -> bytes:
    rows = _units(fleet, ("헬기", "전투기", "비행기"))
    dark, lit, out = _hangar(False), _hangar(True), _outside()
    dw, dh = DX1 - DX0, FLOOR - DY0
    door = Image.new("RGB", (dw, dh))
    d = ImageDraw.Draw(door)
    for y in range(dh):
        q = (y % 34) / 34
        v = int(92 - 34 * q) if q > .06 else 26
        d.line((0, y, dw, y), fill=(v, v + 1, v + 6))
    d.rectangle((0, dh - 9, dw, dh), fill=(186, 146, 60))
    # 뒷줄부터: 바퀴 y 와 크기, 같은 것이 여럿이면 나란히
    line, size = {1: ((548,), (1,)), 2: ((436, 562), (.66, .70)), 3: ((412, 494, 570), (.52, .52, .60))}[len(rows)]
    side = (.66, .38) if len(rows) == 2 else (.72, .34, .64)
    jobs = []
    for i, (k, m) in enumerate(rows):
        w = AIR[k][0] * size[i] * (1 if m == 1 else (.64, .46)[m - 2] / (size[i] ** .55))
        for j, u in enumerate((.335, .665) if len(rows) == 3 and i == 1 and m == 2 else _spread(m)):   # 가운뎃줄은 앞뒤 사이로
            cx = W * (u if m > 1 or len(rows) == 1 else side[i])
            jobs.append([k, w, cx, line[i] + (10 if m == 3 and j == 1 else 0) - (14 if m == 2 and j else 0)])
    order = sorted(range(len(jobs)), key=lambda i: (jobs[i][3], -jobs[i][2]))
    gap = min(1.5, 4.4 / max(1, len(jobs) - 1))
    for n_, i in enumerate(order):
        jobs[i].append(.7 + n_ * gap)
    pics = {k: _legs(k, _obj(k)) for k, _ in rows}
    fly, roll = 1.2, 2.0
    t_shut = max(j[-1] for j in jobs) + fly + roll * .75
    t_on = t_shut + .75
    total = t_on + 2.2

    def put(fr, name, w, cx, by, br, rot=0.0, air=0.0, clip=False, lamp=0.0, spin=0.0, ang=0.0):
        w, src = int(w), pics[name]
        up = w * .16 * spin if name == "헬기" and not clip else 0   # 헬기는 떠서 들어와 내려앉음
        by -= up
        air = max(air, min(.7, up / 60))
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
        lay.paste((4, 4, 8), (x - 40 - ox, int(by + (up or air * 60)) - 36 - int(w * .018) - oy), sh.filter(ImageFilter.GaussianBlur(max(3, w // 90))))
        lay.paste(ImageEnhance.Brightness(im.convert("RGB")).enhance(br), (x - ox, y - oy), im.getchannel("A"))
        if name == "헬기":
            _rotor(lay, x - ox + w * .542, y - oy - w * .012, w, spin, ang)
        if clip:
            fr.paste(lay, (DX0, DY0))
        if lamp > 0:
            for u, v, k, col in AIR[name][1]:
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
            for name, w, cx, by, st in jobs:
                a, p = fx.prog(t, st, fly), fx.prog(t, st + fly, roll)
                if a <= 0:
                    continue
                w0, y0 = min(w * .5, AIR[name][0] * .29), FLOOR - 16
                x0, x1 = DX0 - w0 * .55, DX0 + w0 * .95
                blink = .55 + .45 * (int(t * 4) % 2)
                if p <= 0:  # 하늘에서 내려앉기
                    e = a
                    air = (1 - e) ** 1.6
                    put(fr, name, w0, x0 + (x1 - x0) * e, y0 - 165 * air, .85, 5 * (1 - e) - 1, air, True, blink, 1.0, t * 1500 % 360)
                else:
                    e = 1 - (1 - p) ** 2.2
                    spin = max(0, 1 - max(0, t - st - fly) / 2.6)   # 프로펠러가 서서히 멈춤
                    inside.append((name, w0 + (w - w0) * e, x1 + (cx - x1) * e, y0 + (by - y0) * e, .85 - .1 * e + .33 * on, blink * (1 - .7 * on), spin, 12 + 900 * spin * spin))
                k = fx.prog(t, st + fly, .7)
                if 0 < k < 1 and name != "헬기":  # 바퀴 닿을 때 연기
                    for i in range(4):
                        _add(fr, _glow(int(24 + 60 * k + i * 6), (150, 140, 140), .5 * (1 - k)), x1 - 10 - i * 20 * k - 20, y0 - 3 - 12 * k)
            if y < dh:
                fr.paste(ImageEnhance.Brightness(door.crop((0, y, dw, dh))).enhance(.6 + .55 * on), (DX0, DY0))
            for name, w, cx, by, br, lamp, spin, ang in sorted(inside, key=lambda v: v[3]):
                put(fr, name, w, cx, by, br, lamp=lamp, spin=spin, ang=ang)
            _titles(fr, title, foot, fx.ease_out(fx.prog(t, t_on + .4, .45)))
            yield fr
    return encode(frames())
