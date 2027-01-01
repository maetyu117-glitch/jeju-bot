"""골 영상 (직접 그림): 공이 날아와 그물을 흔들고 점수판이 바뀜. 구단 로고는 쓰지 않고 색과 이름만."""
import functools
import math
import random

from PIL import Image, ImageChops, ImageDraw

import fx
from fx_misc import GOLD, WHITE, _rays, _tag, _w
from fx_park import FPS, H, W, encode, spread
from fx_power import _stamp
from fx_earn import INK, _v

HIT = 1.5
GX0, GX1, GY0, GY1 = 190, 770, 130, 420  # 골대


@functools.lru_cache(1)
def _ball():
    q = 400
    im = Image.new("RGBA", (q, q))
    d = ImageDraw.Draw(im)
    d.ellipse((6, 6, q - 6, q - 6), fill=(250, 250, 252), outline=INK, width=12)
    pent = lambda x, y, r, a: [(x + r * math.cos(a + k * 1.2566), y + r * math.sin(a + k * 1.2566)) for k in range(5)]
    c = pent(200, 200, 62, -1.57)
    for k in range(5):
        a = -1.57 + k * 1.2566
        o = (200 + 142 * math.cos(a), 200 + 142 * math.sin(a))
        d.line((c[k], o), fill=INK, width=9)
        d.polygon(pent(200 + 172 * math.cos(a), 200 + 172 * math.sin(a), 44, a + math.pi), fill=(40, 38, 54))
    d.polygon(c, fill=(40, 38, 54))
    m = Image.new("L", (q, q))
    ImageDraw.Draw(m).ellipse((6, 6, q - 6, q - 6), fill=255)
    im.putalpha(ImageChops.multiply(im.getchannel("A"), m))
    ImageDraw.Draw(im).ellipse((6, 6, q - 6, q - 6), outline=INK, width=12)
    return im


@functools.lru_cache(1)
def _field():
    im = _v((18, 26, 64), (40, 60, 120))
    d, r = ImageDraw.Draw(im), random.Random(5)
    for y in range(60, 400, 15):  # 관중
        for x in range(-6, W, 17):
            c = r.choice(((230, 80, 80), (240, 200, 90), (90, 150, 230), (230, 230, 240), (70, 76, 120), (70, 76, 120), (50, 56, 96)))
            d.ellipse((x + y % 2 * 8, y, x + y % 2 * 8 + 11, y + 11), fill=c)
    im = Image.blend(im, Image.new("RGB", (W, H), (14, 18, 48)), .45)
    d = ImageDraw.Draw(im)
    for x in (90, W - 90):
        for k in range(8):
            d.ellipse((x - 62 + k % 4 * 34, 58 + k // 4 * 28, x - 38 + k % 4 * 34, 82 + k // 4 * 28), fill=(255, 255, 236))
    d.rectangle((0, 396, W, H), fill=(52, 150, 74))
    for k in range(0, 6, 2):
        d.rectangle((0, 396 + k * 42, W, 396 + k * 42 + 42), fill=(62, 168, 84))
    d.line((0, 424, W, 424), fill=(240, 250, 240), width=6)
    return im


def _rgb(s, other):
    try:
        c = tuple(int(s[i:i + 2], 16) for i in (0, 2, 4))
    except (ValueError, IndexError):
        return other
    return tuple(max(40, v) for v in c)


def _net(d, hit, px, py):
    """그물. hit 0~1 = 공이 민 정도"""
    def at(u, v):
        x, y = GX0 + (GX1 - GX0) * u, GY0 + (GY1 - GY0) * v
        q = math.exp(-((x - px) ** 2 + (y - py) ** 2) / 9000) * hit
        return x + (x - px) * q * .5, y + (y - py) * q * .5 - 14 * q
    for k in range(25):
        d.line([at(k / 24, j / 10) for j in range(11)], fill=(206, 214, 232), width=2)
    for k in range(13):
        d.line([at(j / 20, k / 12) for j in range(21)], fill=(206, 214, 232), width=2)


def video(league, home, away, hs, aws, side, who, clock, col="") -> bytes:
    a, b = (col.split(",") + ["", ""])[:2]
    ch, ca = _rgb(a, (220, 60, 60)), _rgb(b, (60, 110, 220))
    field, ball, parts = _field(), _ball(), fx.confetti(120, W, H, 6)
    lab = _w("골!!!", 190, GOLD)
    nm = _w(who or (away if side else home), 64 if len(who or home) < 18 else 48, WHITE)
    px, py = (620, 210) if side else (330, 210)
    white = Image.new("RGB", (W, H), (255, 255, 255))

    def bar(fr, t):
        d = ImageDraw.Draw(fr)
        k = t >= HIT + .5
        s = (hs, aws) if k else (hs - (not side), aws - side)
        y = H - 132
        d.rectangle((0, y, W, H), fill=(16, 14, 32))
        for x0, x1, c, n in ((0, 372, ch, home), (588, W, ca, away)):
            d.rectangle((x0, y, x1, H), fill=c)
            f = fx.ko(44)
            while d.textlength(n, font=f) > 336:
                f = fx.ko(f.size - 2)
            d.text(((x0 + x1) / 2, y + 66), n, font=f, fill=(255, 255, 255), anchor="mm", stroke_width=4, stroke_fill=INK)
        d.rectangle((0, y, W, y + 5), fill=(255, 220, 120))
        d.text((W / 2, y + 30), f"{league} {clock}", font=fx.ko(22), fill=(255, 226, 140), anchor="mm")
        for j, x in ((0, 424), (1, 536)):
            e = k and j == side
            z = 1 + .5 * max(0, 1 - (t - HIT - .5) / .35) if e else 1
            d.text((x, y + 82), str(s[j]), font=fx.ko(int(68 * z)), fill=(255, 226, 90) if e else (255, 255, 255), anchor="mm")
        d.text((W / 2, y + 78), ":", font=fx.ko(54), fill=(255, 255, 255), anchor="mm")

    def frames(idx):
        for i in idx:
            t = i / FPS
            a = t - HIT
            fr = field.copy()
            d = ImageDraw.Draw(fr)
            _net(d, 0 if a < 0 else math.exp(-a * 2.2) * abs(math.cos(a * 9)) * 1.1, px, py)
            for w, c in ((20, INK), (12, (250, 250, 255))):
                d.line(((GX0, GY1 + 4), (GX0, GY0), (GX1, GY0), (GX1, GY1 + 4)), fill=c, width=w, joint="curve")
            if a < 0:
                p = max(0, min(1, (t - .35) / (HIT - .35)))
                e = 1 - (1 - p) ** 1.7
                x = W / 2 + (px - W / 2) * e + 90 * math.sin(math.pi * e) * (-1 if side else 1)
                y = 470 + (py - 470) * e - 90 * math.sin(math.pi * e)
                s = .62 - .46 * e
            else:
                x, y, s = px, min(392, py + 420 * max(0, a - .15) ** 2), .16
            sz = max(12, int(400 * s))
            o = ball.resize((sz, sz), Image.BILINEAR).rotate(-t * 620 if a < .6 else 0, Image.BILINEAR)
            fr.paste(o, (int(x - sz / 2), int(y - sz / 2)), o)
            if 0 <= a < .16:
                fr = Image.blend(fr, white, .7 * (1 - a / .16))
            if a > .1:
                k = min(1, (a - .1) / .2)
                fr = ImageChops.screen(fr, _rays(W / 2, 230, t, (255, 190, 70), .5 * k))
                fx.draw_confetti(fr, parts, a, H)
                _stamp(fr, lab, W / 2, 215 + 5 * math.sin(t * 8), (2.2 - 1.2 * k) * (1 + .03 * math.sin(t * 11)), k)
                if a > .5:
                    _stamp(fr, nm, W / 2, 390, 1, min(1, (a - .5) / .2))
            bar(fr, t)
            _tag(fr, "실시간 골 소식")
            yield fr
    return encode(spread(frames, int(4.6 * FPS)))
