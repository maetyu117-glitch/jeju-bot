"""한라산 분화 영상: 땅울림 → 폭발 → 용암과 금화. 직접 그린 그림만 씀."""
import functools
import math
import random

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter

import fx
from fx_misc import GOLD, RED, WHITE, _coins, _tag, _w, _xx, _yy
from fx_park import FPS, H, W, _add, _glow, encode, spread
from fx_power import _bolt, _stamp

CX, TOP, BASE_Y = W * .5, 262, 556
BOOM, END = 1.9, 7.4
rng = np.random.RandomState(7)


@functools.lru_cache(1)
def _ridge():
    """x 마다 산의 높이(y). 넓게 퍼진 한라산 + 백록담처럼 파인 꼭대기."""
    x = np.arange(W + 80) - 40
    d = np.abs(x - CX)
    h = 1 / (1 + (d / 190) ** 1.75)
    n = sum(np.interp(x, np.arange(-60, W + 120, s), rng.uniform(-1, 1, len(np.arange(-60, W + 120, s)))) * a for s, a in ((90, 9), (34, 5), (12, 2.4)))
    y = BASE_Y - (BASE_Y - TOP) * h * 1.06 + n * np.clip(d / 60, .15, 1)
    dip = d < 46
    y[dip] = np.maximum(y[dip], TOP + 14 * (1 - (d[dip] / 46) ** 2) + 4)
    return y


@functools.lru_cache(1)
def _scene():
    """(하늘, 산+바다 앞 그림, 앞 그림의 마스크)"""
    v = np.clip(_yy / BASE_Y, 0, 1)[..., None]
    sky = np.array([10, 10, 34]) * (1 - v) + np.array([96, 40, 58]) * v
    sky = Image.fromarray(sky.astype(np.uint8))
    d, r = ImageDraw.Draw(sky), random.Random(2)
    for _ in range(170):
        x, y, b = r.uniform(0, W), r.uniform(0, 330), r.randint(90, 230)
        d.ellipse((x, y, x + r.choice((1, 1, 2)), y + 1), fill=(b, b, min(255, b + 20)))
    y0 = _ridge()[40:40 + W][None, :]
    m = np.clip((_yy - y0) + .5, 0, 1)
    dep = np.clip((_yy - y0) / 260, 0, 1)
    tex = sum(np.asarray(Image.fromarray((rng.rand(H // s + 2, W // s + 2) * 255).astype(np.uint8)).resize((W, H), Image.BICUBIC), np.float32) / 255 * a
              for s, a in ((40, .5), (14, .3), (4, .2)))
    rock = np.array([48, 38, 50]) * (.55 + .8 * tex[..., None]) * (1 - .45 * dep[..., None])
    snow = np.clip(1.25 - dep * 4.6 - (tex - .5) * 2.6, 0, 1) * np.clip(1 - (_yy - TOP - 40) / 90, 0, 1)
    rock = rock * (1 - snow[..., None]) + np.array([206, 214, 236]) * snow[..., None] * .8
    sea = _yy > BASE_Y
    wave = .8 + .2 * np.sin(_yy * .9 + np.sin(_xx * .03) * 2 + tex * 7)
    rock = np.where(sea[..., None], np.array([14, 22, 52]) * wave[..., None], rock)
    fg = Image.fromarray(np.clip(rock, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(fg)
    for _ in range(240):  # 바닷가 불빛
        x = r.gauss(CX, 330)
        y = BASE_Y - abs(r.gauss(0, 11)) - 2
        d.point((x, y), fill=r.choice(((255, 214, 130), (255, 240, 200), (255, 170, 90))))
        if r.random() < .3:
            d.line((x, BASE_Y + 3, x, BASE_Y + 3 + r.uniform(4, 22)), fill=(92, 74, 66))
    return sky, fg, Image.fromarray((np.maximum(m, sea) * 255).astype(np.uint8))


@functools.lru_cache(1)
def _streams():
    """산 비탈을 타고 내려오는 용암 줄기 (점들)."""
    r, y, out = random.Random(11), _ridge(), []
    for a, depth, w in ((-1, 6, 9), (1, 8, 10), (-.55, 34, 8), (.62, 40, 8), (-.15, 60, 11), (.22, 74, 9), (-1.5, 12, 6), (1.45, 16, 6)):
        pts, k = [], 0.0
        wob = r.uniform(0, 6)
        while k < 1:
            x = CX + a * (12 + 165 * k ** 1.15) + math.sin(k * 11 + wob) * 7 * k
            top = y[int(min(max(x + 40, 0), W + 79))]
            pts.append((x, min(BASE_Y - 1, top + depth * k + (BASE_Y - top) * (k ** 1.5) * (.25 + depth / 130)), w * (1.1 - .55 * k)))
            k += .02
        out.append((pts, r.uniform(0, .5)))
    return out


@functools.lru_cache(12)
def _puff(k):
    s = 220
    g = np.random.RandomState(k)
    n = np.asarray(Image.fromarray((g.rand(9, 9) * 255).astype(np.uint8)).resize((s, s), Image.BICUBIC), np.float32) / 255
    yy, xx = np.mgrid[0:s, 0:s] / (s / 2) - 1
    a = np.clip((1 - np.hypot(xx, yy)) * 1.9 - n * .55, 0, 1)
    lit = 34 + 34 * n + 26 * np.clip(-yy, 0, 1)
    return Image.merge("RGBA", [Image.fromarray(np.clip(lit * c, 0, 255).astype(np.uint8)) for c in (1.05, .92, 1.0)] + [Image.fromarray((a * 235).astype(np.uint8))])


def video(label, first=10) -> bytes:
    sky, fg, mask = _scene()
    cs, r = _coins(), random.Random(5)
    hot = [_glow(s, c) for s, c in ((26, (255, 120, 30)), (40, (255, 86, 16)), (60, (255, 60, 10)))]
    core = _glow(14, (255, 240, 190))
    parts = [(r.uniform(0, .9), r.gauss(0, 105), -r.uniform(330, 760), r.randrange(3)) for _ in range(230)]
    rocks = [(r.uniform(0, 3.4), r.gauss(0, 250), -r.uniform(420, 760), r.randrange(3)) for _ in range(26)]
    gold = [(r.uniform(.5, 4.2), r.gauss(0, 260), -r.uniform(380, 700), r.randrange(8), r.uniform(.45, .95)) for _ in range(95)]
    puffs = [(r.uniform(0, 3.8), r.gauss(0, 60), r.uniform(95, 165), r.uniform(-40, 40), r.randrange(8), r.uniform(.8, 1.6)) for _ in range(46)]
    bolts = [(BOOM + .55, 0), (BOOM + 1.5, 1), (BOOM + 2.7, 2), (BOOM + 3.9, 3)]
    bimg = [ImageChops.screen(Image.new("RGB", (W, H)), _bolt(40 + k, CX + (k % 2 * 2 - 1) * 60, 20, CX + (k % 2 * 2 - 1) * (170 + 20 * k), 230, 5).convert("RGB")) for _, k in bolts]
    t1, t2, t3 = _w("한라산 분화!", 128, GOLD), _w(f"{'상품' if label.endswith('원') or '쿠폰' in label else '상금'} {label}", 76, RED), _w(f"먼저 줍는 {first}명이 가져가요", 42, WHITE)

    def frames(idx):
        for i in idx:
            t = i / FPS if i else 5.2  # 첫 장면 = 표지
            b = t - BOOM
            rumble = min(1, t / BOOM) ** 2 if b < 0 else 1
            hit = math.exp(-b * 3.2) if b >= 0 else 0
            fr = sky.copy()
            pulse = .5 + .5 * math.sin(t * 9)
            _add(fr, _glow(int(300 + 620 * (b > 0)), (255, 84, 24), (.25 + .55 * rumble + .1 * pulse) if b < 0 else .85), CX, TOP - (0 if b < 0 else 50))
            if b > 0:  # 화산재 기둥
                for st, dx, v, drift, k, s in puffs:
                    p = b - st
                    if p > 0:
                        g = min(1, .25 + p * .55) * s
                        im = _puff(k)
                        sz = max(8, int(220 * g))
                        _stamp(fr, im.resize((sz, sz)), CX + dx * min(1.6, .4 + p) + drift * p, TOP - 40 - v * p ** .8 + 0, 1, min(1, p * 3) * max(.0, 1 - p / 5.5))
                _add(fr, _glow(520, (255, 90, 26), .55 + .12 * pulse), CX, TOP - 30)
                for (bt, _), im in zip(bolts, bimg):
                    q = t - bt
                    if 0 <= q < .28 and int(q * 20) % 3 != 1:
                        fr = ImageChops.screen(fr, im)
            fr.paste(fg, (0, 0), mask)
            if b > 0:  # 비탈의 용암
                lava = Image.new("RGB", (W, H))
                d = ImageDraw.Draw(lava)
                for pts, st in _streams():
                    n = int(len(pts) * min(1, max(0, b - .2 - st) / 3.0))
                    for (x, y, w), (x2, y2, _) in zip(pts[:n], pts[1:n + 1]):
                        d.line((x, y, x2, y2), fill=(255, 92, 18), width=int(w))
                    for j, ((x, y, w), (x2, y2, _)) in enumerate(zip(pts[:n], pts[1:n + 1])):
                        if (j - int(b * 14)) % 7 < 4:
                            d.line((x, y, x2, y2), fill=(255, 214, 110), width=max(1, int(w * .45)))
                fr = ImageChops.screen(ImageChops.screen(fr, lava.filter(ImageFilter.GaussianBlur(13))), lava.filter(ImageFilter.GaussianBlur(1)))
                _add(fr, _glow(900, (255, 70, 20), .20), CX, BASE_Y - 40)
                for st, vx, vy, k in parts:  # 용암 분수 (계속 되풀이)
                    p = (b - st) % 1.5 if b > st else -1
                    if p >= 0:
                        x, y = CX + vx * p, TOP + 8 + vy * p + 330 * p * p
                        if y < BASE_Y:
                            _add(fr, hot[k], x, y)
                            _add(fr, core, x, y)
                for st, vx, vy, k in rocks:  # 불덩이
                    p = b - st
                    if 0 < p < 2.4:
                        for z in range(4):
                            q = p - z * .05
                            if q > 0:
                                _add(fr, hot[2 - min(2, z)], CX + vx * q * 1.3, TOP + vy * q + 260 * q * q)
                for st, vx, vy, f, s in gold:  # 금화
                    p = b - st
                    if p > 0:
                        x, y = CX + vx * p * 1.25, TOP + vy * p + 270 * p * p
                        if -60 < x < W + 60 and y < H + 40:
                            c = cs[(i // 2 + f) % 8]
                            c = c.resize((int(66 * s), int(66 * s)))
                            fr.paste(c, (int(x - c.width / 2), int(y - c.height / 2)), c)
            if hit > .02:
                fr = ImageEnhance.Brightness(fr).enhance(1 + 1.5 * hit)
                fr = Image.blend(fr, Image.new("RGB", (W, H), (255, 236, 200)), min(.9, hit * 1.1) if b < .25 else 0)
            amp = 9 * rumble ** 2 if b < 0 else 20 * math.exp(-b * 1.6) + 2
            fr = ImageChops.offset(fr, int(math.sin(t * 71) * amp), int(math.cos(t * 83) * amp * .7))
            if b < 0 and i:
                _stamp(fr, _w("우르르르…", 56, WHITE), W / 2 + math.sin(t * 50) * 4 * rumble, H * .16, 1, fx.prog(t, .3, .3))
            for im, y, at in ((t1, .17, .7), (t2, .355, 1.5), (t3, .935, 2.2)):
                k = fx.prog(b, at, .22)
                if k:
                    _stamp(fr, im, W / 2, H * y, 1.9 - .9 * fx.ease_out(k), k)
            _tag(fr, "")
            yield fr
    return encode(spread(frames, int(END * FPS) + 1))
