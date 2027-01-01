"""제주 일터 영상: 물질(바닷속) · 귤따기(귤밭) · 고사리(오름). 결과는 부르는 쪽에서 정해져 들어오고 여기서는 그리기만 함."""
import functools
import json
import math
import os
import random

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter

import fx
from fx_misc import BLUE, GOLD, WHITE, _creature, _rays, _tag, _w
from fx_park import FPS, H, W, encode, spread
from fx_power import _stamp

INK = (22, 16, 34)
OPEN, REVEAL = 2.5, 3.1  # 물건이 튀어나오는 때 · 이름이 뜨는 때
LOSE = {"물질": "숨이 차서 빈손으로…", "귤따기": "벌레 먹은 귤이었다…", "고사리": "으악! 뱀이다!"}
CITRUS = {"파치귤": ((236, 150, 40), 1.0, 0), "감귤": ((255, 150, 24), 1.0, 0), "레드향": ((244, 92, 30), 1.12, 0), "천혜향": ((255, 172, 40), 1.12, 0),
          "한라봉": ((255, 158, 30), 1.16, 1), "황금 한라봉": ((255, 208, 50), 1.22, 1), "꽝": ((206, 146, 60), 1.0, 0)}


PHOTOS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "work")


@functools.lru_cache(1)
def credits():
    try:
        with open(os.path.join(PHOTOS, "credits.json"), encoding="utf-8") as f:
            return json.load(f)
    except OSError:
        return {}


@functools.lru_cache(40)
def photo(name):
    """실제 사진 오림 520×360 (흰 테두리 + 그림자). 없으면 None"""
    c = credits().get(name)
    if not c:
        return None
    im = Image.open(os.path.join(PHOTOS, c["file"] + ".webp")).convert("RGBA")
    k = min(480 / im.width, 316 / im.height)
    im = im.resize((max(1, int(im.width * k)), max(1, int(im.height * k))), Image.LANCZOS)
    q = Image.new("RGBA", (520, 360))
    q.paste(im, ((520 - im.width) // 2, (360 - im.height) // 2))
    a = q.getchannel("A").point(lambda v: 255 if v > 110 else 0)
    edge = a.filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.GaussianBlur(1.2))
    out = Image.new("RGBA", q.size)
    sh = ImageChops.offset(edge.filter(ImageFilter.GaussianBlur(7)), 5, 9).point(lambda v: v * 5 // 10)
    out.paste((0, 0, 0, 255), (0, 0), sh)
    out.alpha_composite(Image.merge("RGBA", (*Image.new("RGB", q.size, (255, 255, 255)).split(), edge)))
    out.alpha_composite(q)
    return out


def _grad(a, b, h=H):
    v = np.linspace(0, 1, h, dtype=np.float32)[:, None, None]
    return Image.fromarray(np.broadcast_to(np.array(a) * (1 - v) + np.array(b) * v, (h, W, 3)).astype(np.uint8))


def _blob(d, cx, cy, rx, ry, col, w=13, ink=INK):
    d.ellipse((cx - rx, cy - ry, cx + rx, cy + ry), fill=col, outline=ink, width=w)


def _tube(d, pts, r0, r1, col, w=12):
    """끝으로 갈수록 가늘어지는 굵은 선 (테두리 → 색)."""
    n = len(pts)
    for g, c in ((w, INK), (0, col)):
        for i, (x, y) in enumerate(pts):
            r = r0 + (r1 - r0) * i / max(1, n - 1) + g
            d.ellipse((x - r, y - r, x + r, y + r), fill=c)


def _leaf(d, x, y, L, ang, col=(64, 158, 62), fat=.3, w=9):
    c, s = math.cos(ang), math.sin(ang)
    up = [(u * L, -math.sin(u * math.pi) * L * fat) for u in np.linspace(0, 1, 16)]
    p = [(x + a * c - b * s, y + a * s + b * c) for a, b in up + [(a, -b) for a, b in up[::-1]]]
    d.polygon(p, fill=col)
    d.line(p + [p[0]], fill=INK, width=w, joint="curve")
    d.line((x, y, x + L * .8 * c, y + L * .8 * s), fill=tuple(int(v * .7) for v in col), width=max(3, w // 2))


def _citrus(d, cx, cy, r, col, bump=0, w=13):
    dark, lite = tuple(int(v * .80) for v in col), tuple(min(255, int(v * 1.0 + 44)) for v in col)
    if bump:
        _blob(d, cx, cy - r * .92, r * .36, r * .36, col, w)
    _blob(d, cx, cy, r, r * .92, dark, w)
    d.ellipse((cx - r * .90, cy - r * .84, cx + r * .74, cy + r * .66), fill=col)
    if bump:
        d.ellipse((cx - r * .28, cy - r * 1.16, cx + r * .24, cy - r * .6), fill=col)
    d.ellipse((cx - r * .62, cy - r * .62, cx - r * .16, cy - r * .30), fill=lite)
    rr = random.Random(4)
    for _ in range(int(r / 6)):
        a, q = rr.uniform(0, 6.28), rr.uniform(.2, .8) * r
        x, y = cx + q * math.cos(a), cy + q * math.sin(a) * .9
        d.ellipse((x - r * .02, y - r * .02, x + r * .02, y + r * .02), fill=dark)
    ty = cy - r * (1.24 if bump else .88)
    d.line((cx, ty + r * .06, cx + r * .05, ty - r * .16), fill=(92, 66, 34), width=max(5, int(r * .10)))
    _leaf(d, cx + r * .04, ty - r * .08, r * .8, -.35, w=max(4, int(w * .7)))


def _mush(d, cx, cy, s, cap, stem, dots=None):
    d.polygon([(cx - 50 * s, cy), (cx + 50 * s, cy), (cx + 66 * s, cy + 210 * s), (cx - 66 * s, cy + 210 * s)], fill=stem)
    d.line([(cx - 50 * s, cy), (cx - 66 * s, cy + 210 * s), (cx + 66 * s, cy + 210 * s), (cx + 50 * s, cy)], fill=INK, width=int(13 * s), joint="curve")
    d.pieslice((cx - 230 * s, cy - 190 * s, cx + 230 * s, cy + 190 * s), 180, 360, fill=cap, outline=INK, width=int(14 * s))
    d.rounded_rectangle((cx - 234 * s, cy - 18 * s, cx + 234 * s, cy + 34 * s), int(24 * s), fill=tuple(int(v * .75) for v in cap), outline=INK, width=int(12 * s))
    if dots:
        for x, y, r in ((-120, -60, 26), (-30, -120, 32), (80, -80, 28), (150, -36, 18), (-60, -46, 18), (20, -46, 20)):
            d.polygon([(cx + (x + r * math.cos(a) * (1.3 if k % 2 else .7)) * s, cy + (y + r * math.sin(a) * (1.3 if k % 2 else .7)) * s) for k, a in enumerate(np.linspace(0, 6.28, 9)[:-1])], fill=dots)


@functools.lru_cache(32)
def item(job, name):
    """물건 그림 520×360 RGBA. 실제 사진이 있으면 사진으로."""
    p = photo({("귤따기", "꽝"): "파치귤", ("고사리", "꽝"): "뱀"}.get((job, name), name))
    if p:
        if name == "꽝" and job == "귤따기":  # 벌레만 그려 넣음
            q = Image.new("RGBA", (1040, 720))
            d = ImageDraw.Draw(q)
            _blob(d, 610, 330, 50, 40, (54, 36, 22), 8)
            _tube(d, [(612 + 90 * u, 326 - 130 * math.sin(u * 2.4)) for u in np.linspace(0, 1, 22)], 30, 34, (150, 214, 84), 8)
            _blob(d, 706, 228, 42, 40, (166, 228, 96), 8)
            for x in (690, 724):
                _blob(d, x, 218, 11, 13, (255, 255, 255), 4)
            p = p.copy()
            p.alpha_composite(q.resize((520, 360), Image.LANCZOS))
        return p
    if name == "돌문어":
        return _creature(name)
    q = Image.new("RGBA", (1040, 720))
    d = ImageDraw.Draw(q)
    if name == "귤 한 상자":
        for x, y in ((330, 250), (460, 210), (590, 230), (710, 256), (400, 300), (530, 290), (650, 306)):
            _citrus(d, x, y, 82, CITRUS["감귤"][0], w=11)
        d.polygon([(200, 320), (840, 320), (800, 650), (240, 650)], fill=(206, 150, 86))
        d.line([(200, 320), (840, 320), (800, 650), (240, 650), (200, 320)], fill=INK, width=15, joint="curve")
        d.line([(214, 430), (826, 430)], fill=(150, 100, 50), width=9)
        d.line([(228, 540), (812, 540)], fill=(150, 100, 50), width=9)
        d.text((520, 486), "제주 감귤", font=fx.ko(84), fill=(224, 84, 20), anchor="mm", stroke_width=8, stroke_fill=(255, 246, 224))
    elif job == "귤따기":
        col, s, bump = CITRUS[name]
        r = 230 * s
        cy, r = (446, 218) if bump else (390, min(r, 250))
        _citrus(d, 520, cy, r, col, bump)
        if name in ("파치귤", "꽝"):
            for x, y, t in ((-90, 60, 34), (60, 100, 26), (110, -20, 30), (-20, 130, 20)):
                d.ellipse((520 + x - t, cy + y - t * .7, 520 + x + t, cy + y + t * .7), fill=(150, 98, 44))
        if name == "꽝":
            _blob(d, 610, 330, 54, 48, (74, 44, 26), 10)
            _tube(d, [(612 + 90 * u, 326 - 130 * math.sin(u * 2.4)) for u in np.linspace(0, 1, 22)], 34, 38, (150, 214, 84), 10)
            _blob(d, 706, 228, 46, 44, (166, 228, 96), 10)
            for x in (690, 724):
                _blob(d, x, 218, 11, 13, (255, 255, 255), 4)
    elif name == "미역":
        for k, x in enumerate((360, 450, 540, 630, 710)):
            p = [(x + 44 * math.sin(u * 8 + k), 650 - (540 - 50 * abs(k - 2)) * u) for u in np.linspace(0, 1, 40)]
            _tube(d, p, 40, 14, ((36, 108, 66), (54, 134, 78))[k % 2])
            d.line(p, fill=(104, 176, 110), width=9, joint="curve")
    elif name == "소라":
        for k, (x, y, r) in enumerate(((640, 420, 200), (500, 330, 152), (390, 250, 108), (310, 186, 70), (258, 142, 40))):
            c = (188 - 8 * k, 134 - 4 * k, 86)
            if k < 4:
                a = -2.0
                for b in (a - .5, a + .5, a + 1.3):
                    px, py = x + r * 1.28 * math.cos(b), y + r * 1.28 * math.sin(b)
                    d.polygon([(px, py), (x + r * .95 * math.cos(b - .28), y + r * .95 * math.sin(b - .28)), (x + r * .95 * math.cos(b + .28), y + r * .95 * math.sin(b + .28))], fill=c, outline=INK, width=10)
            _blob(d, x, y, r, r * .9, c, 14)
            d.arc((x - r * .75, y - r * .68, x + r * .75, y + r * .68), 200, 320, fill=(240, 206, 160), width=max(6, int(r * .1)))
        _blob(d, 706, 470, 116, 104, (246, 196, 170), 12)
        _blob(d, 716, 476, 74, 66, (196, 214, 190), 10)
        d.arc((676, 440, 756, 512), 0, 300, fill=(110, 130, 110), width=9)
    elif name == "성게":
        rr = random.Random(2)
        for k in range(54):
            a, L = k * 6.283 / 54, rr.uniform(280, 330)
            x, y = 520 + L * math.cos(a), 366 + L * math.sin(a)
            for w, c in ((24, INK), (11, (96, 60, 136))):
                d.line((520, 366, x, y), fill=c, width=w)
        _blob(d, 520, 366, 196, 184, (70, 40, 104), 13)
        for k in range(46):
            a, L = rr.uniform(0, 6.28), rr.uniform(10, 160)
            x, y = 520 + L * math.cos(a), 366 + L * math.sin(a)
            d.line((x, y, x + 34 * math.cos(a), y + 34 * math.sin(a)), fill=(150, 104, 196), width=9)
    elif name == "해삼":
        p = [(220 + 600 * u, 400 + 60 * math.sin(u * 5)) for u in np.linspace(0, 1, 50)]
        _tube(d, p, 106, 96, (122, 74, 48), 14)
        rr = random.Random(3)
        for i, (x, y) in enumerate(p):
            for dy in (-70, 0, 60):
                if rr.random() < .42:
                    _blob(d, x + rr.uniform(-9, 9), y + dy, 17, 17, (176, 120, 78), 6)
        d.line([(x, y - 78) for x, y in p[4:26]], fill=(196, 144, 104), width=14, joint="curve")
    elif name in ("전복", "왕전복"):
        c = (140, 96, 70) if name == "전복" else (196, 140, 50)
        _blob(d, 520, 370, 370, 260, c, 15)
        for k, col in enumerate(((190, 226, 220), (226, 206, 236), (196, 232, 206), (240, 226, 206))):
            d.ellipse((190 + k * 34, 146 + k * 24, 850 - k * 34, 594 - k * 24), fill=col)
        _blob(d, 540, 390, 232, 150, (238, 206, 150), 12)
        d.ellipse((370, 282, 640, 380), fill=(250, 230, 188))
        d.arc((330, 262, 750, 520), 20, 160, fill=(176, 132, 84), width=12)
        for k in range(6):
            a = 3.5 + k * .24
            _blob(d, 520 + 336 * math.cos(a), 370 + 230 * math.sin(a), 15, 15, (60, 40, 40), 5)
    elif name == "진주":
        d.pieslice((190, 60, 850, 640), 180, 360, fill=(226, 170, 190), outline=INK, width=15)
        for k in range(7):
            a = math.pi + (k + .5) * math.pi / 7
            d.line((520, 350, 520 + 320 * math.cos(a), 350 + 282 * math.sin(a)), fill=(196, 130, 156), width=10)
        d.pieslice((180, 210, 860, 640), 0, 180, fill=(240, 190, 206), outline=INK, width=15)
        d.ellipse((190, 350, 850, 500), fill=(255, 236, 236), outline=INK, width=13)
        _blob(d, 520, 366, 118, 118, (246, 244, 250), 12)
        d.ellipse((430, 280, 590, 440), fill=(255, 255, 255))
        d.ellipse((556, 390, 610, 440), fill=(222, 210, 240))
    elif name == "고사리":
        for k, (x, h, s) in enumerate(((330, 380, 1), (520, 500, 1), (700, 420, -1))):
            top = 660 - h
            p = [(x + 16 * math.sin(u * 3), 670 - (h - 70) * u) for u in np.linspace(0, 1, 36)]
            cx, cy = p[-1][0] + 62 * s, top + 70
            p += [(cx - s * (64 - 50 * u) * math.cos(u * 10.5), cy - (64 - 50 * u) * math.sin(u * 10.5)) for u in np.linspace(0, 1, 60)]
            _tube(d, p, 24, 12, ((96, 146, 62), (120, 168, 72))[k % 2], 11)
            for u in (12, 20, 28):
                _leaf(d, *p[u], 74, -.5 if k % 2 else -2.6, (128, 184, 80), .24, 7)
    elif name == "달래":
        for k, x in enumerate((400, 520, 640)):
            for j in (-1, 0, 1):
                _tube(d, [(x + j * 90 * u ** 1.6, 540 - (420 + 30 * (k == 1)) * u) for u in np.linspace(0, 1, 36)], 11, 6, (84, 170, 78), 9)
            _blob(d, x, 566, 54, 58, (250, 246, 236), 12)
            for j in (-1, 0, 1):
                d.line((x + j * 14, 622, x + j * 30, 684), fill=INK, width=7)
        d.rounded_rectangle((330, 400, 710, 452), 22, fill=(214, 60, 56), outline=INK, width=11)
    elif name == "두릅":
        for x, a in ((400, -.25), (640, .25), (520, 0)):
            d.polygon([(x - 48, 640), (x + 48, 640), (x + 34, 430), (x - 34, 430)], fill=(150, 104, 96), outline=INK, width=12)
            for j in (-1.0, -.6, .6, 1.0, -.25, .25, 0):
                _leaf(d, x, 450, 330 - 80 * abs(j), -math.pi / 2 + a + j * .75, (110, 182, 70) if j else (146, 208, 92), .2)
    elif name == "표고버섯":
        _mush(d, 660, 410, .8, (150, 96, 58), (244, 230, 204), (236, 210, 170))
        _mush(d, 420, 340, 1.25, (134, 80, 46), (250, 238, 214), (240, 216, 178))
    elif name == "영지버섯":
        d.polygon([(480, 380), (570, 380), (560, 670), (490, 670)], fill=(110, 40, 26), outline=INK, width=12)
        for k, c in enumerate(((140, 36, 24), (188, 58, 30), (222, 104, 44), (246, 176, 84), (255, 232, 176))[::-1]):
            q0 = 1 - .17 * k
            _blob(d, 520, 290 - 6 * k, 350 * q0, 196 * q0, c, 14 if not k else 1, INK if not k else c)
        d.arc((300, 130, 740, 420), 200, 290, fill=(236, 150, 120), width=14)
    elif name in ("더덕", "산삼"):
        c = (226, 196, 146) if name == "더덕" else (246, 216, 150)
        root = [(520 + 14 * math.sin(u * 5), 320 + 270 * u) for u in np.linspace(0, 1, 30)]
        for x, u, L in ((-1, .55, 210), (1, .5, 220), (-1, .85, 150), (1, .85, 160)):
            sx, sy = root[int(29 * u)]
            _tube(d, [(sx + x * L * v, sy + 110 * v + 40 * math.sin(v * 3)) for v in np.linspace(0, 1, 24)], 24, 5, c, 10)
        _tube(d, root, 88 if name == "더덕" else 66, 16, c, 13)
        for y in range(340, 530, 38):
            d.arc((450, y - 20, 590, y + 26), 20, 160, fill=(178, 136, 86), width=8)
        d.line((520, 280, 520, 190), fill=INK, width=30)
        d.line((520, 280, 520, 190), fill=(86, 150, 70), width=14)
        for a in (-2.75, -2.15, -1.57, -1.0, -.4):
            _leaf(d, 520, 210, 200 if a != -1.57 else 130, a, (78, 170, 72), .26)
        if name == "산삼":
            for x, y in ((490, 166), (520, 140), (552, 166), (505, 192), (540, 192)):
                _blob(d, x, y, 20, 20, (232, 40, 44), 7)
    elif name == "꽝" and job == "고사리":
        p = [(300 + 420 * u + 0 * u, 520 - 60 * math.sin(u * 14)) for u in np.linspace(0, 1, 70)]
        p += [(720 + 60 * math.sin(u * 3), 500 - 250 * u) for u in np.linspace(0, 1, 30)]
        _tube(d, p, 14, 50, (112, 156, 60), 13)
        for i in range(8, 96, 9):
            _blob(d, *p[i], 15, 15, (70, 104, 40), 1, (70, 104, 40))
        _blob(d, 724, 232, 92, 70, (128, 176, 70), 13)
        for x in (690, 756):
            _blob(d, x, 210, 24, 26, (255, 240, 120), 8)
            d.ellipse((x - 6, 196, x + 6, 226), fill=INK)
        d.line([(650, 262), (586, 276), (556, 256)], fill=(230, 40, 60), width=11)
        d.line([(586, 276), (556, 298)], fill=(230, 40, 60), width=11)
    return q.resize((520, 360), Image.LANCZOS)


# ---------------------------------------------------------------- 장소
@functools.lru_cache(4)
def _diver(kick):
    """아래로 헤엄치는 해녀 (검은 고무옷, 동그란 물안경, 주황 테왁 끈)."""
    q = Image.new("RGBA", (900, 520))
    d = ImageDraw.Draw(q)
    suit, lite, skin = (40, 46, 66), (74, 84, 116), (250, 206, 170)
    for s in (-1, 1):  # 다리·오리발 (왼쪽이 뒤)
        y = 260 + s * (24 + 34 * s * kick)
        _tube(d, [(420 - 230 * u, 260 + (y - 260) * u * 1.6) for u in np.linspace(0, 1, 26)], 40, 24, suit, 10)
        fy = 260 + (y - 260) * 1.6
        d.polygon([(200, fy - 22), (200, fy + 22), (50, fy + 58 + 20 * kick * s), (40, fy - 40 + 20 * kick * s)], fill=(250, 150, 40), outline=INK, width=10)
    _tube(d, [(400 + 190 * u, 260 - 8 * u) for u in np.linspace(0, 1, 26)], 66, 60, suit, 11)
    d.rounded_rectangle((430, 194, 462, 328), 10, fill=(250, 150, 40), outline=INK, width=7)
    d.line((400, 220, 570, 206), fill=lite, width=12)
    _tube(d, [(580 + 200 * u, 300 + 40 * u) for u in np.linspace(0, 1, 24)], 28, 20, suit, 10)  # 앞으로 뻗은 팔
    _blob(d, 792, 342, 26, 24, skin, 9)
    d.line((806, 350, 872, 384), fill=INK, width=20)  # 빗창
    d.line((806, 350, 868, 382), fill=(206, 214, 226), width=9)
    _blob(d, 668, 236, 84, 80, suit, 11)
    d.ellipse((640, 176, 748, 298), fill=skin, outline=INK, width=9)
    d.rounded_rectangle((664, 190, 752, 256), 26, fill=(150, 226, 246), outline=INK, width=11)
    d.line((682, 238, 704, 204), fill=(255, 255, 255), width=9)
    d.arc((690, 254, 734, 286), 20, 150, fill=(190, 70, 70), width=7)
    return q.resize((450, 260), Image.LANCZOS)


@functools.lru_cache(1)
def _sea():
    """세로로 긴 바닷속 그림 (위 = 수면, 아래 = 바닥)."""
    hh = H * 2
    im = _grad((66, 190, 220), (8, 44, 92), hh)
    a = np.asarray(im).astype(np.float32)
    y, x = np.mgrid[0:hh, 0:W].astype(np.float32)
    ray = np.clip(np.sin((x + y * .35) / 58) + np.sin((x + y * .35) / 23) * .4, 0, 1) * np.clip(1 - y / (hh * .72), 0, 1) * 58
    im = Image.fromarray(np.clip(a + ray[..., None], 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(im)
    rr = random.Random(8)
    d.polygon([(0, hh)] + [(i, hh - 150 - 26 * math.sin(i / 90) - 14 * math.sin(i / 31)) for i in range(0, W + 20, 20)] + [(W, hh)], fill=(26, 70, 104))
    for cx, r in ((60, 120), (230, 74), (880, 140), (720, 84)):
        d.ellipse((cx - r, hh - 90 - r, cx + r, hh + 60), fill=(44, 50, 74), outline=INK, width=8)
        d.arc((cx - r + 22, hh - 72 - r, cx + r - 30, hh + 30), 200, 280, fill=(92, 104, 140), width=9)
    for x0, c in ((330, (236, 96, 110)), (620, (250, 160, 70)), (820, (220, 110, 190))):
        for j in range(-3, 4):
            _tube(d, [(x0 + j * 26 * u, hh - 60 - (110 - 9 * abs(j)) * u) for u in np.linspace(0, 1, 14)], 11, 8, c, 5)
    for k in range(16):
        x0, y0 = rr.uniform(60, W - 60), rr.uniform(200, hh - 330)
        s, c = rr.uniform(9, 17), rr.choice(((255, 210, 80), (120, 226, 250), (255, 130, 110)))
        d.polygon([(x0 - s * 1.4, y0), (x0 - s * 2.5, y0 - s * .8), (x0 - s * 2.5, y0 + s * .8)], fill=c)
        d.ellipse((x0 - s * 1.6, y0 - s * .8, x0 + s * 1.6, y0 + s * .8), fill=c)
        d.ellipse((x0 + s * .8, y0 - s * .3, x0 + s * 1.1, y0), fill=INK)
    return im


def _dive(t):
    k = fx.ease_in_out(fx.prog(t, .1, 2.0))
    fr = _sea().crop((0, int(H * k), W, int(H * k) + H))
    d = ImageDraw.Draw(fr)
    for j in range(5):  # 흔들리는 해초
        x0 = (150, 420, 520, 660, 790)[j]
        yb = H * 2 - 40 - H * k
        if yb < H + 260:
            _tube(d, [(x0 + 26 * u * math.sin(t * 2.4 + u * 4 + j), yb - 190 * u) for u in np.linspace(0, 1, 18)], 13, 5, (46, 140, 92), 5)
    x, y = 300 + 210 * k, 200 + 170 * k + 8 * math.sin(t * 5)
    for q in range(12):
        p = (t * .55 + q / 12) % 1
        bx, by, r = x + 100 + 26 * math.sin(q * 5 + t * 3), y - 20 - 330 * p, 4 + 11 * p
        d.ellipse((bx - r, by - r, bx + r, by + r), outline=(220, 246, 255), width=3)
    _stamp(fr, _diver(round(math.sin(t * 9) * 2) / 2).rotate(-24 - 10 * k, Image.BICUBIC, expand=True), x, y)
    return fr


@functools.lru_cache(1)
def _grove():
    im = _grad((104, 190, 244), (226, 244, 236))
    d = ImageDraw.Draw(im)
    d.polygon([(120, 420), (360, 270), (450, 236), (540, 240), (800, 380), (960, 420)], fill=(118, 166, 170), outline=(70, 110, 120))  # 한라산
    d.polygon([(405, 254), (450, 236), (540, 240), (572, 258), (520, 268), (480, 256), (450, 272)], fill=(250, 252, 255))
    for x, y, s in ((170, 110, 1), (800, 90, 1.2)):
        for dx, dy, r in ((-50, 8, 30), (-15, -8, 40), (30, 0, 34), (62, 12, 22)):
            d.ellipse((x + dx * s - r * s, y + dy * s - r * s * .8, x + dx * s + r * s, y + dy * s + r * s * .8), fill=(255, 255, 255))
    rr = random.Random(5)
    for row, (y, r) in enumerate(((410, 38), (450, 56))):
        for x in range(-20, W + 60, int(r * 1.7)):
            c = (60 + 14 * row, 134 + 10 * row, 66)
            d.ellipse((x - r, y - r, x + r, y + r), fill=c, outline=(30, 80, 46), width=4)
            for _ in range(5 + row * 2):
                a, q = rr.uniform(0, 6.28), rr.uniform(0, r * .7)
                d.ellipse((x + q * math.cos(a) - 6, y + q * math.sin(a) - 6, x + q * math.cos(a) + 6, y + q * math.sin(a) + 6), fill=(255, 154, 34))
    d.rectangle((0, 478, W, H), fill=(126, 178, 78))
    for k in range(0, W, 46):  # 돌담
        for j in range(2):
            x, y = k + 23 * j, 486 - 26 * j
            d.rounded_rectangle((x - 25, y - 15, x + 23, y + 14), 11, fill=((86, 88, 98), (104, 106, 116), (74, 76, 86))[(k // 46 + j) % 3], outline=(36, 36, 46), width=4)
    d.polygon([(0, H), (0, 560), (W, 530), (W, H)], fill=(146, 194, 86))
    return im


@functools.lru_cache(1)
def _tree():
    q = Image.new("RGBA", (1120, 1000))
    d = ImageDraw.Draw(q)
    d.polygon([(500, 980), (640, 980), (610, 600), (520, 600)], fill=(124, 84, 50), outline=INK, width=14)
    bl = ((300, 420, 220), (820, 420, 220), (420, 260, 220), (700, 260, 220), (560, 470, 250), (560, 210, 190))
    for g, c in ((13, INK), (0, (58, 142, 62))):
        for x, y, r in bl:
            d.ellipse((x - r - g, y - r * .86 - g, x + r + g, y + r * .86 + g), fill=c)
    for x, y, r in bl:
        d.ellipse((x - r * .8, y - r * .78, x + r * .3, y + r * .1), fill=(84, 172, 78))
    rr = random.Random(3)
    for _ in range(60):
        x, y, a = rr.uniform(160, 940), rr.uniform(90, 600), rr.uniform(-3, 0)
        if any(math.hypot(x - bx, (y - by) / .86) < br - 62 for bx, by, br in bl):
            _leaf(d, x, y, 56, a, (104, 190, 86), .3, 4)
    for x, y in ((230, 380), (360, 520), (330, 260), (470, 150), (520, 360), (640, 520), (660, 180), (760, 330), (880, 440), (800, 540), (460, 560), (610, 290)):
        _citrus(d, x, y, 50, CITRUS["감귤"][0], w=8)
    return q.resize((560, 500), Image.LANCZOS)


@functools.lru_cache(1)
def _fruit():
    q = Image.new("RGBA", (240, 240))
    _citrus(ImageDraw.Draw(q), 120, 134, 90, CITRUS["감귤"][0], w=11)
    return q.resize((62, 62), Image.LANCZOS)


def _pick(t):
    fr = _grove().copy()
    shake = math.sin(t * 34) * (7 if .5 < t < 1.9 else 0)
    tr = _tree().rotate(shake * .35, Image.BICUBIC, center=(285, 480))
    fr.paste(tr, (int(200 + shake), 34), tr)
    d = ImageDraw.Draw(fr)
    n = 0
    for k in range(9):  # 떨어지는 귤
        a = t - .6 - k * .16
        x0, y0 = 300 + (k * 137) % 360, 190 + (k * 61) % 130
        if a <= 0:
            continue
        T = .62
        if a < T:
            u = a / T
            _stamp(fr, _fruit().rotate(u * 260, Image.BICUBIC), x0 + (480 - x0 + (k % 3 - 1) * 50) * u, y0 + (520 - y0) * u * u)
        else:
            n += 1
    d = ImageDraw.Draw(fr)
    for k in range(n):
        _stamp(fr, _fruit(), 396 + (k % 5) * 42 + (k // 5) * 20, 520 - (k // 5) * 24)
    d = ImageDraw.Draw(fr)
    p = [(350, 522), (610, 522), (578, 622), (382, 622)]
    d.polygon(p, fill=(206, 152, 84))
    for j in range(1, 4):
        d.line((354 + 8 * j, 522 + 25 * j, 606 - 8 * j, 522 + 25 * j), fill=(150, 100, 50), width=5)
    for j in range(1, 8):
        d.line((350 + 32 * j, 522, 382 + 24 * j, 622), fill=(170, 118, 62), width=4)
    d.line(p + [p[0]], fill=INK, width=8, joint="curve")
    return fr


@functools.lru_cache(1)
def _oreum():
    im = _grad((250, 206, 160), (206, 234, 226))
    d = ImageDraw.Draw(im)
    d.ellipse((700, 60, 810, 170), fill=(255, 244, 200))
    for pts, c in (([(0, 400), (130, 300), (260, 250), (350, 262), (520, 380), (960, 420), (960, 640), (0, 640)], (138, 178, 160)),
                   ([(360, 440), (560, 300), (640, 268), (690, 288), (760, 266), (960, 390), (960, 640), (360, 640)], (108, 162, 112)),
                   ([(0, 420), (200, 400), (480, 450), (960, 430), (960, 640), (0, 640)], (120, 176, 88))):
        d.polygon(pts, fill=c)
    rr = random.Random(6)
    for x, y, s in ((120, 420, 1), (190, 436, .8), (840, 430, .9)):  # 말
        c = rr.choice(((120, 74, 46), (90, 56, 40)))
        d.ellipse((x - 30 * s, y - 14 * s, x + 30 * s, y + 14 * s), fill=c)
        d.polygon([(x + 20 * s, y - 6 * s), (x + 40 * s, y - 36 * s), (x + 58 * s, y - 28 * s), (x + 36 * s, y + 4 * s)], fill=c)
        for j in (-22, -12, 12, 22):
            d.line((x + j * s, y + 6 * s, x + j * s, y + 34 * s), fill=c, width=max(3, int(6 * s)))
    im = im.filter(ImageFilter.GaussianBlur(1.2))
    d = ImageDraw.Draw(im)
    d.polygon([(0, 520), (300, 490), (640, 500), (960, 480), (960, 640), (0, 640)], fill=(98, 156, 66))
    return im


def _grass(d, t, y0, seed, col, hgt, n=70):
    rr = random.Random(seed)
    for _ in range(n):
        x, h = rr.uniform(-10, W + 10), hgt * rr.uniform(.6, 1.1)
        s = 8 * math.sin(t * 2.6 + x / 60)
        c = tuple(int(v * rr.uniform(.85, 1.12)) for v in col)
        d.polygon([(x - 7, y0), (x + 7, y0), (x + s + rr.uniform(-14, 14), y0 - h)], fill=c)


@functools.lru_cache(2)
def _picker():
    """밀짚모자 쓰고 허리 숙인 사람."""
    q = Image.new("RGBA", (640, 640))
    d = ImageDraw.Draw(q)
    skin = (250, 206, 170)
    for x in (210, 280):
        _tube(d, [(x, 400 + 170 * u) for u in np.linspace(0, 1, 18)], 40, 32, (74, 92, 140), 10)
        d.rounded_rectangle((x - 40, 560, x + 60, 622), 24, fill=(60, 60, 70), outline=INK, width=10)
    _tube(d, [(240 + 160 * u, 380 - 110 * math.sin(u * 2.0)) for u in np.linspace(0, 1, 26)], 78, 64, (236, 104, 124), 11)
    for x, y in ((250, 320), (310, 290), (370, 300), (290, 370)):
        d.ellipse((x - 13, y - 13, x + 13, y + 13), fill=(255, 226, 120))
    _blob(d, 452, 250, 72, 72, skin, 10)
    d.pieslice((372, 140, 532, 300), 170, 360, fill=(246, 214, 130), outline=INK, width=10)
    _blob(d, 456, 218, 136, 30, (246, 214, 130), 10)
    d.line((376, 204, 530, 204), fill=(214, 60, 56), width=16)
    for x in (464, 500):
        d.arc((x - 13, 254, x + 13, 280), 190, 350, fill=INK, width=8)
    d.arc((466, 270, 506, 304), 20, 160, fill=(190, 70, 70), width=7)
    _tube(d, [(380 + 60 * u, 330 + 170 * u) for u in np.linspace(0, 1, 20)], 30, 24, (236, 104, 124), 10)
    _blob(d, 446, 516, 28, 26, skin, 9)
    d.pieslice((96, 250, 256, 440), 0, 180, fill=(196, 142, 78), outline=INK, width=10)
    d.arc((110, 240, 240, 440), 180, 360, fill=(150, 100, 50), width=12)
    return q.resize((340, 340), Image.LANCZOS)


def _hunt(t):
    fr = _oreum().copy()
    d = ImageDraw.Draw(fr)
    _grass(d, t, 560, 1, (112, 172, 74), 90)
    k = fx.ease_in_out(fx.prog(t, .1, 1.7))
    x = 180 + 240 * k
    y = 430 + (9 * abs(math.sin(t * 9)) if k < 1 else 10 * abs(math.sin(t * 16)))
    _stamp(fr, _picker(), x, y)
    d = ImageDraw.Draw(fr)
    for j, (gx, a) in enumerate(((560, .8), (640, 1.3), (520, 1.7))):  # 반짝이는 자리
        p = fx.prog(t, a - .3, .7)
        if 0 < p < 1:
            r = 24 * math.sin(p * math.pi)
            d.polygon([(gx, 500 - r), (gx + r * .25, 500 - r * .25), (gx + r, 500), (gx + r * .25, 500 + r * .25), (gx, 500 + r), (gx - r * .25, 500 + r * .25), (gx - r, 500), (gx - r * .25, 500 - r * .25)], fill=(255, 250, 190))
    _grass(d, t, 660, 2, (72, 134, 52), 130, 90)
    return fr


SCENE = {"물질": (_dive, (600, 470)), "귤따기": (_pick, (480, 480)), "고사리": (_hunt, (560, 500))}


def video(job, title, name, foot, jack=False, g=0) -> bytes:
    """foot 이 비면 꽝. g = 장비 단계"""
    import fx_gear
    scene, (sx, sy) = SCENE[job]
    pay = bool(foot)
    im = None if (job == "물질" and name == "꽝") else item(job, name)
    lab = _w((f"전설의 {name}!!" if jack else name) if pay else LOSE[job], 92 if jack or not pay else 100, GOLD if pay else BLUE)
    sub = _w(foot if pay else "다음엔 꼭!", 64, WHITE)
    parts = fx.confetti(110, W, H, 5)
    drops = [(random.Random(k).uniform(-1, 1), random.Random(k + 90).uniform(.4, 1), random.Random(k + 9).uniform(5, 13)) for k in range(40)]
    dc = {"물질": (214, 242, 252), "귤따기": (96, 184, 80), "고사리": (134, 98, 58)}[job]

    def frames(idx):
        for i in idx:
            t = i / FPS
            a = t - OPEN
            fr = scene(min(t, OPEN + .3))
            if t < OPEN and t > OPEN - .55:
                _stamp(fr, _w("어?!", 96, GOLD), sx + 90, sy - 190 + 6 * math.sin(t * 40), 1 + .05 * math.sin(t * 40))
            if a > 0:
                k = fx.prog(t, OPEN + .1, .3)
                fr = Image.blend(fr, Image.new("RGB", (W, H), (10, 16, 42)), .55 * k)
                fr = ImageChops.screen(fr, _rays(W / 2, H * .42, t, (255, 196, 70) if pay else (110, 150, 210), (1.0 if jack else .6 if pay else .4) * k))
                d = ImageDraw.Draw(fr)
                for u, s, r in drops:
                    x, y = sx + u * 380 * a * 1.4, sy - s * 700 * a + 900 * a * a
                    if y < H:
                        d.ellipse((x - r, y - r, x + r, y + r), fill=dc, outline=INK, width=2)
                if im:
                    p = min(1, a / .6)
                    e = fx.ease_out(p)
                    x, y = sx + (W / 2 - sx) * e, sy + (H * .40 - sy) * e - 110 * math.sin(p * math.pi)
                    s = .3 + .85 * e + (.10 * math.sin(min(1, max(0, a - .5) / .3) * math.pi))
                    _stamp(fr, im.rotate(-40 * (1 - e) + 4 * math.sin(t * 5), Image.BICUBIC, expand=True), x, y + 6 * math.sin(t * 3), s)
                if jack:
                    fx.draw_confetti(fr, parts, a, H)
                p = t - REVEAL
                if p > 0:
                    e = min(1, p / .15)
                    _stamp(fr, lab, W / 2, H * (.755 if im else .43), 1.8 - .8 * e, e)
                    if p > .25:
                        _stamp(fr, sub, W / 2, H * (.90 if im else .60), 1, min(1, (p - .25) / .2))
            fx_gear.badge(fr, g, job, 1 - fx.prog(t, REVEAL - .3, .3))
            _tag(fr, title)
            yield fr
    return encode(spread(frames, int(5.2 * FPS) + 1))
