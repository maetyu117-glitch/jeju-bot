"""공룡시대: 등장 영상, 1인칭 탑승, 1인칭으로 쫓기다 잡아먹히는 포효. 공룡 그림은 위키미디어(TotalDino), 배경은 직접 그림."""
import functools
import math
import os
import random

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter

import fx
from fx_dock import _titles
from fx_park import BASE, FPS, H, W, encode, spread
from fx_power import _stamp, _word

Blur = ImageFilter.GaussianBlur
# 다리: (발 가로 위치, 흔드는 때) · hip: 다리가 시작되는 높이 · size: 화면에서 몸 길이(픽셀) · head: 머리 위치 (그림 안 비율)
DINOS = {
    "벨로시랩터": dict(legs=((.567, 0), (.70, .5)), hip=.70, size=600, head=(.95, .14), tone="dawn", step=2.6),
    "프테라노돈": dict(fly=1, size=760, head=(.80, .80), tone="sky", step=1.1),
    "스테고사우루스": dict(legs=((.467, 0), (.573, .5), (.664, .25), (.73, .75)), hip=.72, size=760, head=(.95, .50), tone="dawn", step=1.2),
    "트리케라톱스": dict(legs=((.264, 0), (.435, .5), (.546, .25), (.642, .75)), hip=.70, size=780, head=(.84, .45), tone="dawn", step=1.3),
    "모사사우루스": dict(swim=1, size=900, head=(.94, .30), tone="sea", step=.9),
    "스피노사우루스": dict(legs=((.526, 0), (.645, .5)), hip=.72, size=860, head=(.95, .18), tone="fire", step=1.5),
    "아르젠티노사우루스": dict(legs=((.487, 0), (.528, .5), (.618, .25), (.66, .75)), hip=.77, size=1080, head=(.98, .03), tone="dawn", step=.8),
    "티라노사우루스": dict(legs=((.533, 0), (.673, .5)), hip=.61, size=900, head=(.93, .14), tone="fire", step=1.5),
}
TONE = {  # 하늘 위·가운데·지평선, 안개, 땅 밝은·어두운, 풀
    "dawn": ((58, 104, 142), (150, 190, 186), (255, 226, 164), (196, 214, 180), (112, 116, 58), (50, 62, 30), (38, 70, 36)),
    "fire": ((26, 14, 40), (126, 42, 46), (255, 150, 70), (176, 82, 56), (96, 62, 44), (34, 22, 22), (30, 34, 26)),
    "sky": ((36, 104, 190), (110, 178, 230), (250, 232, 200), (214, 232, 240), (60, 130, 160), (20, 70, 110), (40, 80, 50)),
    "sea": ((16, 40, 84), (90, 130, 170), (255, 214, 160), (120, 170, 190), (26, 92, 120), (6, 34, 62), (10, 40, 50)),
}


def noise(w, h, cell, seed=0, octaves=4):
    """0~1 부드러운 얼룩."""
    r, out, amp, tot = np.random.default_rng(seed), np.zeros((h, w), np.float32), 1.0, 0
    for _ in range(octaves):
        g = r.random((max(2, int(h / cell) + 2), max(2, int(w / cell) + 2)))
        out += amp * np.asarray(Image.fromarray((g * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC), np.float32) / 255
        tot, amp, cell = tot + amp, amp * .5, max(2, cell / 2)
    return out / tot


def _mix(a, b, k):
    return tuple(int(x + (y - x) * k) for x, y in zip(a, b))


def _img(a):
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


# ---------------------------------------------------------------- 나무 · 하늘 · 땅
@functools.lru_cache(64)
def palm(h, seed, tone):
    """야자·나무고사리 한 그루 (투명 배경)."""
    r, s = random.Random(seed), 2
    w = int(h * 1.0)
    im = Image.new("RGBA", (w * s, h * s))
    d = ImageDraw.Draw(im)
    leaf, dark = TONE[tone][6], _mix(TONE[tone][6], (6, 10, 8), .55)
    lit = _mix(leaf, TONE[tone][2], .42)
    lean, top = r.uniform(-.10, .10) * w * s, h * s * .30
    pts = [(w * s / 2 + lean * (k / 20) ** 1.6, h * s - (h * s - top) * k / 20) for k in range(21)]
    for k, ((x0, y0), (x1, y1)) in enumerate(zip(pts, pts[1:])):
        q = h * s * (.030 - .012 * k / 20)
        d.polygon([(x0 - q, y0), (x0 + q, y0), (x1 + q * .96, y1), (x1 - q * .96, y1)], fill=(*_mix((74, 56, 40), dark, .45), 255))
        d.polygon([(x0 - q, y0), (x0 - q * .3, y0), (x1 - q * .3, y1), (x1 - q * .96, y1)], fill=(*_mix((150, 116, 80), leaf, .3), 255))
        d.line((x0 - q, y0, x0 + q, y0 + q * .3), fill=(*dark, 255), width=max(1, int(q * .18)))
    cx, cy = pts[-1]
    fr = [(r.uniform(-200, 20), r.uniform(.72, 1.05)) for _ in range(17)]
    for j, (a, q) in enumerate(sorted(fr, key=lambda v: r.random())):
        L, a = h * s * .46 * q, math.radians(a)
        col = _mix(dark, leaf, j / 16) if j < 11 else _mix(leaf, lit, (j - 10) / 6)
        px, py = cx, cy
        for k in range(1, 27):
            p = k / 26
            x, y = cx + math.cos(a) * L * p, cy + math.sin(a) * L * p * .8 + L * .62 * p * p
            if k > 2:
                n = math.atan2(y - py, x - px)
                lf = L * .22 * math.sin(min(1, p * 1.05) * math.pi) ** .6
                for sg in (-1, 1):
                    m = n + sg * 1.05 + .25
                    d.polygon([(px, py), (x, y), (x + math.cos(m) * lf, y + math.sin(m) * lf + lf * .25)], fill=(*(col if sg < 0 else _mix(col, dark, .35)), 255))
            d.line((px, py, x, y), fill=(*_mix(col, lit, .25), 255), width=max(1, int(3 * s * (1 - p))))
            px, py = x, y
    return im.resize((w, h), Image.LANCZOS)


@functools.lru_cache(64)
def fern(h, seed, tone):
    r, s = random.Random(seed), 2
    w = int(h * 2.2)
    im = Image.new("RGBA", (w * s, h * s))
    d = ImageDraw.Draw(im)
    leaf, dark = TONE[tone][6], _mix(TONE[tone][6], (6, 10, 8), .5)
    lit = _mix(leaf, TONE[tone][2], .30)
    for j in range(16):
        a, L = math.radians(r.uniform(-168, -12)), h * s * r.uniform(.8, 1.15)
        col = _mix(dark, leaf, j / 10) if j < 11 else _mix(leaf, lit, (j - 10) / 5)
        px, py = w * s / 2 + r.uniform(-.06, .06) * w * s, h * s
        ox, oy = px, py
        for k in range(1, 19):
            p = k / 18
            x, y = ox + math.cos(a) * L * p, oy + math.sin(a) * L * p + L * .45 * p * p
            n, lf = math.atan2(y - py, x - px), L * .17 * (1 - p) ** .7
            for sg in (-1, 1):
                m = n + sg * 1.15
                d.polygon([(px, py), (x, y), (x + math.cos(m) * lf, y + math.sin(m) * lf)], fill=(*(col if sg < 0 else _mix(col, dark, .3)), 255))
            px, py = x, y
    return im.resize((w, h), Image.LANCZOS)


def _fog(im, col, k):
    """멀수록 안개색으로."""
    out = Image.blend(im.convert("RGB"), Image.new("RGB", im.size, col), k).convert("RGBA")
    out.putalpha(im.getchannel("A"))
    return out


@functools.lru_cache(12)
def sky(w, h, hz, tone, volcano=True):
    """하늘 + 화산 (hz = 지평선 높이)."""
    a, b, c, fog, *_ = (np.array(v, np.float32) for v in TONE[tone])
    y = np.clip(np.arange(h, dtype=np.float32) / hz, 0, 1)[:, None, None]
    im = np.where(y < .55, a + (b - a) * (y / .55), b + (c - b) * ((y - .55) / .45)) * np.ones((1, w, 1), np.float32)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    sx, sy = w * .74, hz * .74
    im += (np.exp(-np.hypot(xx - sx, yy - sy) / (h * .20)) * 120)[..., None] * np.array((1, .82, .5), np.float32)
    n = noise(w // 3, h, h * .20, 5, 6)  # 옆으로 길게 늘인 구름
    n = np.asarray(Image.fromarray(n).resize((w, h), Image.BICUBIC), np.float32)
    n2 = np.clip((np.roll(n, int(h * .02), 0) - n) * 9, -1, 1)
    n2[:int(h * .02) + 1] = n2[int(h * .02) + 1]
    cl = np.clip((n - .50) * 5, 0, 1)[..., None] * np.clip(1.1 - y, 0, 1)
    im = im * (1 - .55 * cl) + (c * .92 + n2[..., None] * 46) * .55 * cl
    if volcano:
        cx, pk, bw = w * .30, hz * .30, w * .34
        r = noise(w, 4, w * .06, 11, 4)[0]
        dx = np.abs(xx[0] - cx) / bw
        top = pk + (hz - pk) * np.clip(dx, 0, 2) ** .72 + (r - .5) * h * .07
        top = np.where(np.abs(xx[0] - cx) < w * .032, np.maximum(top, pk + h * .055), top)
        m = np.clip((yy - top) / 2, 0, 1) * (yy < hz + 4)
        tex = noise(w, h, h * .06, 8, 4)
        side = np.clip((xx - cx) / bw * 1.6 + (tex - .5) * 2.4, -1, 1)
        rock = np.array((74, 58, 62), np.float32) + side[..., None] * np.array((52, 34, 20), np.float32)
        k = np.clip((yy - pk) / (hz - pk), 0, 1)[..., None]
        rock = rock * (1 - .62 * k) + fog * .62 * k
        im = im * (1 - m[..., None]) + rock * m[..., None]
        lava = Image.new("L", (w, h))
        d, rr = ImageDraw.Draw(lava), random.Random(4)
        for sg, L in ((-.25, .62), (.05, .80), (.32, .50), (.5, .34)):
            x, yv = cx + sg * w * .05, pk + h * .05
            for q in range(26):
                x2, y2 = x + sg * w * .011 + rr.uniform(-1, 1) * w * .005, yv + (hz - pk) * L / 26
                d.line((x, yv, x2, y2), fill=255, width=max(1, int(h * .008 * (1.2 - q / 26))))
                x, yv = x2, y2
        d.ellipse((cx - w * .03, pk + h * .035, cx + w * .03, pk + h * .062), fill=255)
        for rad, col in ((h * .05, (255, 60, 10)), (h * .015, (255, 110, 20)), (1, (255, 214, 120))):
            g = np.asarray(lava.filter(Blur(rad)), np.float32) / 255
            im += g[..., None] * np.array(col, np.float32) * (1.0 if rad > 1 else .8)
        pn = noise(w, h, h * .12, 21, 5)  # 연기 기둥
        up = np.clip((pk + h * .05 - yy) / (pk + h * .05), 0, 1)
        wid = w * (.022 + .15 * up)
        pl = np.clip(1.25 - np.abs(xx - cx - up * w * .10 - (pn - .5) * w * .10) / wid, 0, 1) * (yy < pk + h * .05) * np.clip((pn - .30) * 4, 0, 1)
        df = np.roll(pn, 5, 0) - pn
        df[:6] = df[6]
        sm = np.array((74, 62, 70), np.float32) + ((1 - up) ** 3)[..., None] * np.array((190, 80, 20), np.float32) + (df * 420)[..., None]
        im = im * (1 - .82 * pl[..., None]) + sm * .82 * pl[..., None]
    q = np.clip(1 - np.abs(yy - hz) / (h * .10), 0, 1)[..., None] * .75
    return _img(im * (1 - q) + fog * q)


@functools.lru_cache(8)
def _tex(tone):
    """땅 무늬 (이어 붙여도 표 안 남). 먼 곳용 흐린 것까지 두 장."""
    hi, lo, leaf = (np.array(TONE[tone][k], np.float32) for k in (4, 5, 6))
    n = 1024

    def tile(cell, seed, oc=4):
        g = noise(n + 256, n + 256, cell, seed, oc)
        k = np.linspace(0, 1, 256, dtype=np.float32)
        g[:, :256] = g[:, :256] * k + g[:, n:] * (1 - k)
        g[:256] = g[:256] * k[:, None] + g[n:] * (1 - k[:, None])
        return g[:n, :n]
    a, b, c = tile(170, 3), tile(26, 9), tile(6, 12, 2)
    k = np.clip((a - .5) * 2.6 + (b - .5) * 1.6 + .5, 0, 1)[..., None]
    im = lo * 1.1 + (hi * 1.18 - lo) * k + ((c - .5) * 90)[..., None]
    g = np.clip((tile(90, 31) - .52) * 9, 0, 1)[..., None] * .75  # 풀이 난 자리
    im = im * (1 - g) + (leaf * 1.25 + ((c - .5) * 120)[..., None]) * g
    im = np.clip(im, 0, 255)
    return im, np.asarray(_img(im).filter(Blur(6)), np.float32)


@functools.lru_cache(8)
def _grid(w, h):
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    z = 1 / ((y + 2) / h)
    return (x - w / 2) / h * z, z


def floor(w, h, tone, cx=0.0, cz=0.0, roll=0.0):
    """원근이 있는 땅. cx·cz = 카메라 위치 (땅 단위, 1 = 화면 높이쯤)"""
    u, z = _grid(w, h)
    near, far = _tex(tone)
    i = (((z * 1.0 + cz) * 300).astype(np.int32) % 1024) * 1024 + ((u + cx) * 300).astype(np.int32) % 1024
    q = np.clip((z - 2.2) / 3, 0, 1)[..., None]
    im = near.reshape(-1, 3)[i] * (1 - q) + far.reshape(-1, 3)[i] * q
    f = np.clip(1 - 5.5 / (z + 3.2), 0, .92)[..., None]
    return im * (1 - f) + np.array(TONE[tone][3], np.float32) * f


@functools.lru_cache(12)
def woods(w, h, tone, seed, n, big, fog):
    """나무 줄 (가로로 이어 붙일 수 있음). 아래쪽이 땅."""
    r, im = random.Random(seed), Image.new("RGBA", (w, h))
    for k in range(n):
        q = int(big * r.uniform(.62, 1.0))
        t = _fog(palm(q, seed * 100 + k % 5, tone), TONE[tone][3], fog) if big > 60 else Image.new('RGBA', (1, 1))
        x = int((k + r.uniform(.1, .9)) / n * w) - t.width // 2
        for ox in (x, x - w, x + w):
            im.alpha_composite(t, (max(0, ox), h - t.height), (max(0, -ox), 0)) if -t.width < ox < w else None
    for k in range(int(n * 2.4)):
        q = int(big * r.uniform(.16, .28)) if big > 60 else int(h * r.uniform(.55, .95))
        t = _fog(fern(q, seed * 100 + k % 5, tone), TONE[tone][3], fog)
        x = int(r.uniform(0, w)) - t.width // 2
        for ox in (x, x - w, x + w):
            im.alpha_composite(t, (max(0, ox), h - t.height), (max(0, -ox), 0)) if -t.width < ox < w else None
    return im


def _scroll(fr, im, x, y):
    x = int(x) % im.width
    for ox in (-x, im.width - x):
        if ox < fr.width:
            fr.paste(im, (ox, int(y)), im if im.mode == "RGBA" else None)


# ---------------------------------------------------------------- 살아 움직이는 공룡 (그림을 휘게 함)
@functools.lru_cache(12)
def _sprite(name, w):
    im = Image.open(os.path.join(BASE, "dino", f"{name}.webp")).convert("RGBA")
    im = im.resize((w, round(im.height * w / im.width)), Image.LANCZOS)
    pad = int(w * .06)
    c = Image.new("RGBA", (w + 2 * pad, im.height + 2 * pad))
    c.paste(im, (pad, pad))
    a = np.asarray(c, np.float32).copy()
    a[..., :3] *= a[..., 3:] / 255
    return a, pad


def warp(a, dx, dy):
    """각 점에서 (dx,dy)만큼 떨어진 곳의 색을 가져옴."""
    h, w = a.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    x, y = np.clip(xx + dx, 0, w - 1.01), np.clip(yy + dy, 0, h - 1.01)
    x0, y0 = x.astype(np.int32), y.astype(np.int32)
    fx_, fy = (x - x0)[..., None], (y - y0)[..., None]
    f = a.reshape(-1, 4)
    i = y0 * w + x0
    return (f[i] * (1 - fx_) + f[i + 1] * fx_) * (1 - fy) + (f[i + w] * (1 - fx_) + f[i + w + 1] * fx_) * fy


def beast(name, w, ph, roar=0.0, run=1.0):
    """ph = 걸음 시각(0~1 반복), roar = 고개를 들고 포효하는 정도 → 미리 곱한 RGBA"""
    o = DINOS[name]
    a, pad = _sprite(name, w)
    h, ww = a.shape[:2]
    bh = h - 2 * pad
    u = ((np.arange(ww, dtype=np.float32) - pad) / w)[None, :]
    v = ((np.arange(h, dtype=np.float32) - pad) / bh)[:, None]
    tw = 2 * math.pi
    dx, dy = np.zeros((h, ww), np.float32), np.zeros((h, ww), np.float32)
    if o.get("fly"):
        far = np.clip((.58 - u) / .58, 0, 1) * np.clip((.70 - v) / .5, 0, 1)
        dy += far * bh * (.42 * math.sin(ph * tw) + .10)
        dy += np.clip(u - .6, 0, 1) * bh * .10 * math.sin(ph * tw + 1.2)
    elif o.get("swim"):
        t = np.clip(1 - u, 0, 1)
        dy += t ** 1.5 * bh * .34 * np.sin(ph * tw + u * 5.2) + bh * .02 * math.sin(ph * tw)
    else:
        low = np.clip((v - o["hip"]) / (1 - o["hip"]), 0, 1.1)
        n = len(o["legs"])
        sig = .050 if n == 2 else .030
        for x, p in o["legs"]:
            g = np.exp(-((u - x) / sig) ** 2 / 2)
            s = math.sin((ph + p) * tw)
            dx -= g * low ** 1.2 * w * (.050 if n == 2 else .030) * s * run
            dy += g * low * bh * .075 * max(0, math.cos((ph + p) * tw)) * run
        tail = np.clip((.38 - u) / .38, 0, 1) ** 1.6
        dy += tail * bh * .13 * np.sin(ph * tw * .5 + u * 3)
    hx = np.clip((u - (.72 if not o.get("swim") else .8)) / .25, 0, 1) ** 1.3 * (v < o.get("hip", 1.0) + .1)
    dy += hx * bh * (.02 * math.sin(ph * tw * 2) + (.07 * roar + .012 * roar * math.sin(ph * 90)))
    return warp(a, dx, dy)


def _paste(fr, a, x, y, light=(1, 1, 1), flip=False):
    """미리 곱한 그림을 (x,y) 왼쪽 위에. fr = float 배열"""
    if flip:
        a = a[:, ::-1]
    H_, W_ = fr.shape[:2]
    x, y = int(x), int(y)
    x0, y0, x1, y1 = max(0, x), max(0, y), min(W_, x + a.shape[1]), min(H_, y + a.shape[0])
    if x1 <= x0 or y1 <= y0:
        return
    s = a[y0 - y:y1 - y, x0 - x:x1 - x]
    fr[y0:y1, x0:x1] = fr[y0:y1, x0:x1] * (1 - s[..., 3:] / 255) + s[..., :3] * np.array(light, np.float32)


def _shadow(fr, cx, y, rx, ry, k=.55):
    H_, W_ = fr.shape[:2]
    y0, y1, x0, x1 = max(0, int(y - ry)), min(H_, int(y + ry)), max(0, int(cx - rx)), min(W_, int(cx + rx))
    if y1 > y0 and x1 > x0:
        yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
        d = np.clip(1 - ((xx - cx) / rx) ** 2 - ((yy - y) / ry) ** 2, 0, 1)
        fr[y0:y1, x0:x1] *= (1 - k * d)[..., None]


@functools.lru_cache(4)
def _rays(n=3):
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    return np.arctan2(y - H * .4, x - W * .6), np.hypot(x - W * .6, y - H * .4)


def scene(name, roar_at=.60):
    """등장: 옆에서 걸어 들어와 가까이 다가가면 포효. f(t: 0~1) → 화면"""
    o = DINOS[name]
    tone = o["tone"]
    if o.get("fly"):
        return _scene_sky(name)
    if o.get("swim"):
        return _scene_sea(name)
    hz = int(H * .62)
    bg = sky(W + 120, H + 40, hz + 20, tone)
    far, mid = woods(1500, 260, tone, 3, 11, 210, .62), woods(1700, 400, tone, 5, 8, 380, .30)
    bush = woods(1900, 120, tone, 9, 26, 5, .34)
    fg = [_fog(fern(q, k, tone), (6, 10, 8), .5) for q, k in ((230, 71), (170, 72), (250, 73))]
    light = (1.0, 1.0, .96) if tone == "dawn" else (1.0, .84, .76)
    size, big = o["size"], name in ("아르젠티노사우루스",)
    sec = 4.6

    def f(t):
        s = t * sec
        r = fx.ease_in_out(fx.prog(t, roar_at, .10)) * (1 - fx.ease_in_out(fx.prog(t, .93, .07)))
        go = fx.ease_out(min(1, t / roar_at))
        ph = s * o["step"] * (1 if t < roar_at else 0) + (roar_at * sec * o["step"] if t >= roar_at else 0)
        cam = 520 * go + 24 * t
        thump = max(0, math.cos(ph * 4 * math.pi)) ** 6 * (t < roar_at) * go
        shake = 5 * thump * (size / 900) + 9 * r * (1 if size > 700 else .4)
        sx, sy = shake * math.sin(s * 97), shake * math.cos(s * 113)
        fr = Image.new("RGB", (W, H))
        fr.paste(bg, (int(-60 - cam * .04 + sx * .3), int(-20 + sy * .3)))
        _scroll(fr, far, cam * .22, hz - 238 + sy * .5)
        _scroll(fr, mid, cam * .50, hz - 352 + sy * .7)
        a = np.asarray(fr, np.float32).copy()
        g0 = max(0, int(hz + 4 + sy))
        a[g0:] = floor(W, H - g0, tone, cam / 560, 1.0)
        fr = _img(a)
        _scroll(fr, bush, cam * .60, hz - 104 + sy)
        a = np.asarray(fr, np.float32).copy()
        z = (.80 + .20 * go + .16 * r) * (1.0 if not big else 1.05)
        w = int(size * z) // 4 * 4
        spr = beast(name, w, ph + (s * .15 if t >= roar_at else 0), r, 1 if t < roar_at else .25)
        pad = int(w * .06)
        bh = spr.shape[0] - 2 * pad
        foot = H * (.905 + .02 * go) + sy
        x = -w * 1.12 + (W * .5 + w * (1.12 - .5 - .06) + (0 if w < 820 else (820 - w) * .42)) * go - 60 * r * (w / 900) + sx
        y = foot - bh - abs(math.sin(ph * 2 * math.pi)) * w * .008
        if o.get("legs"):
            c = x + pad + w * sum(l[0] for l in o["legs"]) / len(o["legs"])
            _shadow(a, c, foot - 4, w * .34, 26 * z)
        _paste(a, spr, x - 0, y - pad, light)
        fr = _img(a)
        hx, hy = x + pad + w * o["head"][0], y + bh * o["head"][1]
        for im, px in zip(fg, (.02, .42, .86)):
            fr.paste(im, (int((px * 1700 - cam * 1.5) % 1700 - 500), int(H - im.height * .50)), im)
        if tone == "fire":  # 불티
            d = ImageDraw.Draw(fr)
            for k in range(46):
                p = (k * .618 + s * (.10 + .05 * (k % 5))) % 1
                ex, ey, q = (k * 137.5 + 40 * math.sin(s * 2 + k) - cam * .3) % W, H * (1.02 - 1.05 * p), 1 + k % 3
                d.ellipse((ex - q, ey - q, ex + q, ey + q), fill=(255, 150 + k % 60, 60))
        if r > .02:
            fr = _roar(fr, r, s, hx, hy)
        return fr
    return f


def _roar(fr, r, s, hx, hy):
    """입에서 퍼지는 소리 물결 + 집중선."""
    lay = Image.new("L", (W // 2, H // 2))
    d = ImageDraw.Draw(lay)
    for k in range(5):
        p = (s * 1.7 + k / 5) % 1
        q = 30 + 520 * p
        d.arc((hx / 2 - q, hy / 2 - q * .8, hx / 2 + q, hy / 2 + q * .8), -58, 52, fill=int(170 * r * (1 - p)), width=max(1, int(9 * (1 - p))))
    fr.paste((255, 250, 235), (0, 0), lay.filter(Blur(2)).resize((W, H), Image.BILINEAR))
    ang, rad = _rays()
    m = ((np.sin(ang * 44 + int(s * 20) * 1.9) > .80) * np.clip((rad - 330) / 240, 0, 1) * 130 * r).astype(np.uint8)
    fr.paste((255, 255, 255), (0, 0), Image.fromarray(m))
    return ImageEnhance.Contrast(fr).enhance(1 + .12 * r)


@functools.lru_cache(4)
def _clouds(w, h, seed):
    n = noise(w, h, h * .55, seed, 5)
    y = np.linspace(-1, 1, h, dtype=np.float32)[:, None]
    a = np.clip((n - .36 - .34 * np.abs(y) ** 1.6) * 5, 0, 1)
    ed = np.clip(np.minimum(np.arange(w), np.arange(w)[::-1]) / (w * .2), 0, 1)[None, :]
    sh = np.clip(235 + (np.roll(n, 6, 0) - n) * 500, 150, 255)
    return Image.merge("RGBA", (*(Image.fromarray((sh * k).clip(0, 255).astype(np.uint8)) for k in (1, .98, .97)), Image.fromarray((a * ed * 235).astype(np.uint8))))


def _water(w, h, t, tone, hz=0):
    """원근이 있는 바다 표면."""
    hi, lo = np.array(TONE[tone][4], np.float32), np.array(TONE[tone][5], np.float32)
    y = np.linspace(0, 1, h, dtype=np.float32)[:, None] + .02
    x = np.linspace(-1, 1, w, dtype=np.float32)[None, :]
    z = 1 / y
    v = np.sin(x * z * 9 + t * 1.3) * np.sin(z * 11 + t * 3.1 + x * z * 2) + .6 * np.sin(x * z * 23 - t * 2 + z * 5) + .5 * np.sin(z * 31 + t * 5 + x * z * 6)
    k = np.clip(.42 - .30 * y + .16 * v * np.clip(y * 3, .15, 1), 0, 1)[..., None]
    sp = (np.clip(v - 1.35, 0, 1) * 2.0 * np.exp(-((x - .42) * 2.2) ** 2))[..., None]
    return lo + (hi - lo) * k * 1.5 + sp * np.array((255, 220, 170), np.float32)


def _scene_sky(name):
    o = DINOS[name]
    hz = int(H * .70)
    bg = sky(W + 160, H, hz, "sky")
    cl = [(_clouds(900, 260, 3), .5, .10), (_clouds(1100, 330, 4), .9, .34), (_clouds(1300, 420, 6), 1.9, .66)]

    def f(t):
        s = t * 4.6
        e = fx.ease_out(min(1, t / .5))
        a = np.asarray(bg.crop((int(40 + 60 * t), 0, int(40 + 60 * t) + W, H)), np.float32).copy()
        a[hz:] = _water(W, H - hz, s, "sky")
        fr = _img(a)
        for im, sp, yy in cl[:2]:
            fr.paste(im, (int(W - (s * 150 * sp + 300 * sp) % (W + im.width)), int(H * yy)), im)
        w = int(o["size"] * (.45 + .60 * e)) // 4 * 4
        spr = beast(name, w, s * o["step"])
        a = np.asarray(fr, np.float32).copy()
        x = -w + (W * .5 + w * .5) * e + 14 * math.sin(s * 1.4)
        _paste(a, spr, x, H * .40 - spr.shape[0] / 2 + 46 * math.sin(s * 1.9) + 90 * (1 - e) - 16 * math.sin(s * o["step"] * 2 * math.pi), (1.04, 1.02, 1))
        fr = _img(a)
        im, sp, yy = cl[2]
        fr.paste(im, (int(W - (s * 260 * sp) % (W + im.width)), int(H * yy)), im)
        return fr
    return f


def _scene_sea(name):
    o = DINOS[name]
    hz = int(H * .56)
    bg = sky(W + 40, H, hz, "sea")
    r = random.Random(3)
    dr = [(r.gauss(0, .45), r.uniform(.15, 1), r.uniform(2, 11), r.random()) for _ in range(420)]

    def f(t):
        s = t * 4.6
        a = np.asarray(bg.crop((20, 0, 20 + W, H)), np.float32).copy()
        a[hz:] = _water(W, H - hz, s, "sea")
        p = fx.prog(t, .06, .56) if t < .66 else .46 * fx.ease_out(fx.prog(t, .66, .34))  # 물 밖으로 솟구침 (두 번째는 꼭대기에서 멈춤)
        w = o["size"] // 4 * 4
        x = -w * .55 + (W * 1.02) * p
        up = math.sin(min(1, p) * math.pi)
        y = H * .96 - 470 * up
        ang = 46 * math.cos(p * math.pi)
        surf = int(H * .80)
        if 0 < p < 1:
            spr = beast(name, w, s * o["step"], .6)
            u8 = Image.fromarray(np.clip(spr, 0, 255).astype(np.uint8), "RGBA").rotate(ang, Image.BICUBIC, expand=True)
            q = np.asarray(u8, np.float32)
            cx, cy = x + w * .5, y + 120
            top = int(cy - q.shape[0] / 2)
            cut = q[:max(0, surf - top)].copy()
            if len(cut):
                k = min(60, len(cut))
                if k < len(q) - 1 and len(cut) < len(q):
                    cut[-k:] *= np.linspace(1, 0, k, dtype=np.float32)[:, None, None]
                _paste(a, cut, cx - q.shape[1] / 2, top, (1.02, .98, .95))
        fr = _img(a)
        lay = Image.new("L", (W, H))
        d = ImageDraw.Draw(lay)
        for t0, sx in ((.08, .16), (.50, .84), (.68, .16)):  # 물보라
            for u, v, q, z in dr:
                k = (t - t0 - z * .05) / .22
                if 0 < k < 1:
                    px, py = W * sx + u * 330 * k * (.4 + v), surf - v * 460 * k + 480 * k * k
                    e = q * (1.6 - k) * 1.5
                    d.ellipse((px - e, py - e, px + e, py + e), fill=int(225 * (1 - k) ** .7))
            k = (t - t0) / .30
            if 0 < k < 1:
                q = 60 + 380 * k
                d.ellipse((W * sx - q, surf - q * .10, W * sx + q, surf + q * .13), outline=int(200 * (1 - k)), width=int(16 * (1 - k)) + 1)
        fr.paste((236, 248, 255), (0, 0), lay.filter(Blur(2)))
        return fr
    return f


def still(name, w=1200, h=800):
    """상점 진열 사진."""
    t = {"프테라노돈": .62, "모사사우루스": .26}.get(name, .56)
    f = scene(name)
    im = f(t)
    if name == "벨로시랩터":  # 작아서 당겨 찍음
        im = im.crop((150, 200, 810, 640))
    return ImageEnhance.Sharpness(im.resize((w, round(H * w / W)), Image.LANCZOS)).enhance(1.4)


# ---------------------------------------------------------------- 1인칭
@functools.lru_cache(4)
def _world(tone, seed=2, n=64, depth=34.0):
    """앞으로 달릴 때 다가오는 나무들: (가로, 깊이, 종류)"""
    r = random.Random(seed)
    out = []
    for k in range(n):
        sd = r.choice((-1, 1))
        out.append((sd * r.uniform(1.0, 7.5), depth * (k + r.random()) / n, r.choice(("palm", "palm", "fern")), r.randrange(4), r.uniform(.8, 1.2)))
    for k in range(40):
        out.append((r.choice((-1, 1)) * r.uniform(.8, 3.0), depth * (k + r.random()) / 40, "fern", r.randrange(4), r.uniform(.5, 1)))
    return out


@functools.lru_cache(400)
def _tree(kind, sd, tone, q, fog):
    return _fog((palm if kind == "palm" else fern)(520 if kind == "palm" else 220, 500 + sd, tone), TONE[tone][3], fog / 10).resize((max(1, int(q * (1.0 if kind == "palm" else 2.2))), q), Image.BILINEAR)


def forward(tone, cz, hz, cx=0.0, back=False):
    """숲 속을 앞으로 달리는 화면 (float 배열)."""
    bg = sky(W + 240, H + 160, int(H * .55) + 80, tone, not back)
    fr = bg.crop((120 + int(cx * 26), int(H * .55) + 80 - int(hz), 120 + int(cx * 26) + W, int(H * .55) + 80 - int(hz) + H))
    _w = woods(1500, 260, tone, 3, 11, 210, .62)
    _scroll(fr, _w, 300 + cx * 60 + (700 if back else 0), hz - 238)
    a = np.asarray(fr, np.float32).copy()
    g0 = max(0, int(hz))
    a[g0:] = floor(W, H - g0, tone, cx, cz)
    fr = _img(a)
    D, cam = 34.0, H - hz
    for x, z, kind, sd, q in sorted(_world(tone), key=lambda v: -((v[1] - cz) % D)):
        z = (z - cz) % D
        if z < .75:
            continue
        size = int((2.9 if kind == "palm" else .62) * q * cam / z)
        size = max(6, size // 6 * 6 if size < 300 else size // 24 * 24)
        if size > 1700:
            continue
        sx, sy = W / 2 + (x - cx) * cam / z, hz + cam / z
        t = _tree(kind, sd, tone, size, min(8, int(8.5 * (1 - math.exp(-z / 11)))))
        if -t.width < sx - t.width / 2 < W:
            fr.paste(t, (int(sx - t.width / 2), int(sy - size * .985)), t)
    return fr


@functools.lru_cache(8)
def _hide(name):
    """등 위에서 본 가죽: 그림에서 등줄기부터 옆구리까지 펴낸 띠. [옆으로 간 정도, 앞뒤]"""
    a = np.asarray(Image.open(os.path.join(BASE, "dino", f"{name}.webp")).convert("RGBA"), np.float32)
    h, w = a.shape[:2]
    x0, x1 = {"프테라노돈": (.60, .70), "스피노사우루스": (.27, .40), "스테고사우루스": (.40, .60), "모사사우루스": (.35, .75), "아르젠티노사우루스": (.50, .76)}.get(name, (.38, .74))
    cols, deep = range(int(w * x0), int(w * x1)), {"스테고사우루스": 190, "모사사우루스": 150, "벨로시랩터": 90, "프테라노돈": 70}.get(name, 130)
    out = np.zeros((deep, len(cols), 3), np.float32)
    for i, c in enumerate(cols):
        al = a[:, c, 3] > 250
        top = int(np.argmax(al)) + 5
        if name == "스테고사우루스":  # 골판 아래 붉은 등부터
            top = int(h * .29 + abs(c / w - .5) * h * .3)
        end = top + int(np.argmin(np.append(al[top:], False))) - 6  # 몸 바깥(투명)은 쓰지 않음
        out[:, i] = a[np.minimum(np.arange(top, top + deep), max(top, end)), c, :3]
    return np.concatenate([out, out[:, ::-1]], 1)


def _tube(w, h, prof, hide, v0=.0, v1=1.0, rep=1.0, feather=1.0):
    """위에서 내려다본 둥근 몸통. prof(0=아래 ~ 1=위 끝) → (가운데 가로, 반너비). 미리 곱한 RGBA"""
    k = 1 - (np.arange(h, dtype=np.float32) + .5) / h
    c, hw = prof(k)
    x = np.arange(w, dtype=np.float32)[None, :]
    s = (x - c[:, None]) / np.maximum(hw[:, None], 1)
    al = np.clip((1 - np.abs(s)) * hw[:, None] / 1.6, 0, 1) * np.clip((1 - k[:, None]) * h / feather, 0, 1) ** .8
    q = np.clip(np.abs(s), 0, 1)
    nz = np.sqrt(1 - q * q * .985)
    dep, ln = hide.shape[:2]
    row = np.clip((v0 + (v1 - v0) * (np.arcsin(q) / 1.571)) * (dep - 1), 0, dep - 1).astype(np.int32)
    per = np.cumsum(1 / np.maximum(hw[::-1], 8))[::-1] * 60  # 좁을수록 멀다 → 무늬도 촘촘
    col = (np.broadcast_to(per[:, None] * rep, s.shape) + s * 6).astype(np.int32) % ln
    im = hide[row, col]
    lum = .34 + .78 * nz + .16 * np.clip(-s, 0, 1) * nz
    spec = np.exp(-((s + .28) / .22) ** 2) * .10
    im = im * lum[..., None] + spec[..., None] * 255
    grad = np.gradient(hw)  # 앞으로 숙여지는 면은 어둡게
    im *= np.clip(1.0 + grad * .10, .62, 1.12)[:, None, None]
    return np.dstack([np.clip(im, 0, 255) * al[..., None], al * 255])


def _smooth(k, pts):
    x, y = zip(*pts)
    v = np.interp(k, x, y)
    n = 15
    p = np.pad(v, n, mode="edge")
    return np.convolve(p, np.ones(2 * n + 1) / (2 * n + 1), "valid").astype(np.float32)


def _over_a(a, b, x=0, y=0):
    """미리 곱한 것끼리 겹치기: a 위에 b"""
    x, y = int(x), int(y)
    H_, W_ = a.shape[:2]
    x0, y0, x1, y1 = max(0, x), max(0, y), min(W_, x + b.shape[1]), min(H_, y + b.shape[0])
    s = b[y0 - y:y1 - y, x0 - x:x1 - x]
    a[y0:y1, x0:x1] = a[y0:y1, x0:x1] * (1 - s[..., 3:] / 255) + s
    return a


def _layer(w, h, draw, s=2):
    im = Image.new("RGBA", (w * s, h * s))
    draw(ImageDraw.Draw(im), s)
    im = im.resize((w, h), Image.LANCZOS)
    a = np.asarray(im, np.float32).copy()
    a[..., :3] *= a[..., 3:] / 255
    return a


RIDE = {  # 목(아래→위 반너비), 목 높이, 머리 크기(반너비, 높이)
    "벨로시랩터": dict(neck=(150, 62, 40), nh=330, head=(58, 128), speed=9.5, bob=20, hz=.44),
    "스테고사우루스": dict(neck=(330, 170, 74), nh=250, head=(62, 104), speed=4.2, bob=12, hz=.40),
    "트리케라톱스": dict(neck=(330, 235, 190), nh=210, head=(150, 150), speed=5.6, bob=14, hz=.40),
    "스피노사우루스": dict(neck=(235, 105, 74), nh=330, head=(84, 190), speed=6.4, bob=18, hz=.42),
    "아르젠티노사우루스": dict(neck=(330, 95, 34), nh=430, head=(40, 62), speed=3.0, bob=9, hz=.52),
    "티라노사우루스": dict(neck=(265, 165, 128), nh=300, head=(150, 212), speed=7.2, bob=22, hz=.42),
    "프테라노돈": dict(neck=(105, 46, 34), nh=250, head=(46, 170), speed=0, bob=10, hz=.46),
    "모사사우루스": dict(neck=(330, 230, 120), nh=260, head=(118, 210), speed=0, bob=10, hz=.36),
}


PLATE = [(20, 208), (4, 120), (18, 60), (60, 6), (84, 4), (128, 50), (160, 120), (150, 206)]


@functools.lru_cache(8)
def _mount(name):
    """타고 앉아 앞을 볼 때 보이는 목과 뒤통수 (W×H, 머리는 따로)."""
    o, hide = RIDE[name], _hide(name)
    n0, n1, n2 = o["neck"]
    nh = o["nh"]
    neck = np.zeros((H, W, 4), np.float32)
    t = _tube(W, nh, lambda k: (np.full_like(k, W / 2), _smooth(k, ((0, n0), (.35, (n0 + n1 * 1.4) / 2.4), (.7, n1), (1, n2)))), hide, 0, .95, 1.0, 46)
    _over_a(neck, t, 0, H - nh)
    hw, hh = o["head"]
    pad = 210
    hd = np.zeros((hh + 2 * pad, 2 * (hw + pad), 4), np.float32)
    cx = hw + pad
    prof = {"티라노사우루스": ((0, .80), (.22, 1.0), (.50, .92), (.62, .66), (.88, .58), (1, .30)), "스피노사우루스": ((0, .85), (.25, 1.0), (.45, .62), (.85, .42), (1, .22)),
            "모사사우루스": ((0, 1.0), (.3, .95), (.7, .55), (1, .16)), "프테라노돈": ((0, .8), (.25, 1.0), (.42, .55), (1, .08)),
            "벨로시랩터": ((0, .75), (.3, 1.0), (.55, .70), (1, .30))}.get(name, ((0, .8), (.35, 1.0), (.7, .85), (1, .45)))
    ivory, tip = (232, 216, 178), (120, 96, 70)

    def spike(d, s, x, y, ang, L, q, base=ivory, end=tip):
        for k in range(26):
            p = k / 25
            px, py = x + math.cos(ang + p * .25 * (1 if math.cos(ang) > 0 else -1)) * L * p, y + math.sin(ang) * L * p
            e = q * (1 - p) ** .8 + .6
            d.ellipse(((px - e) * s, (py - e) * s, (px + e) * s, (py + e) * s), fill=(*_mix(base, end, p ** 2), 255))
            e *= .45
            d.ellipse(((px - e * 1.6) * s, (py - e * 1.4) * s, (px + e * .2) * s, (py + e * .4) * s), fill=(*_mix(_mix(base, (255, 255, 255), .5), end, p ** 2), 255))
    top = pad
    if name == "트리케라톱스":  # 뿔 → 프릴
        _over_a(hd, _layer(hd.shape[1], hd.shape[0], lambda d, s: [spike(d, s, cx + sg * 62, top + 62, math.radians(-90 + sg * 17), 190, 23) for sg in (-1, 1)]))
        fw, fh = int(hw * 1.36), int(hh * 1.18)
        yy, xx = np.mgrid[0:hd.shape[0], 0:hd.shape[1]].astype(np.float32)
        u, v = (xx - cx) / fw, (yy - (top + 118)) / fh
        d2 = u * u + v * v
        bump = 1 + .035 * np.cos(np.arctan2(v, u) * 22)
        m = np.clip((bump - np.sqrt(d2)) * fw / 2, 0, 1) * (v < .55)
        a = np.asarray(Image.open(os.path.join(BASE, "dino", f"{name}.webp")).convert("RGBA").crop((1082, 60, 1150, 170)).resize((180, 220), Image.LANCZOS), np.float32)[..., :3]
        tx = a[(np.abs(v) * 219).astype(np.int32) % 220, (np.abs(u) * 179).astype(np.int32) % 180]
        tx = tx * (.66 + .5 * np.clip(-v + .3, 0, 1))[..., None] * (1 - .35 * np.abs(np.sin(np.arctan2(v, u) * 7)) * np.clip(1 - np.sqrt(d2), 0, 1))[..., None]
        _over_a(hd, np.dstack([np.clip(tx, 0, 255) * m[..., None], m * 255]))

        def rim(d, s):
            for k in range(17):
                an = math.radians(-196 + k * 13.25)
                x, y, q = cx + math.cos(an) * fw * .99, top + 118 + math.sin(an) * fh * .99, 12
                d.ellipse(((x - q) * s, (y - q) * s, (x + q) * s, (y + q) * s), fill=(150, 130, 96, 255))
                d.ellipse(((x - q * .8 - 1) * s, (y - q * .8 - 2) * s, (x + q * .6) * s, (y + q * .5) * s), fill=(*ivory, 255))
        _over_a(hd, _layer(hd.shape[1], hd.shape[0], rim))
    else:
        if name == "프테라노돈":  # 뒤로 솟은 볏
            def crest(d, s):
                for k in range(40):
                    p = k / 39
                    q = 15 * (1 - p) ** .7 + 1
                    x, y = cx + 5 * math.sin(p * 3), top + 128 - 205 * p
                    d.ellipse(((x - q) * s, (y - q * 1.3) * s, (x + q) * s, (y + q * 1.3) * s), fill=(*_mix((240, 150, 40), (196, 60, 90), p), 255))
                    d.ellipse(((x - q * .7) * s, (y - q) * s, (x - q * .1) * s, (y + q) * s), fill=(*_mix((255, 200, 90), (236, 110, 130), p), 255))
        t = _tube(hd.shape[1], hh, lambda k: (np.full_like(k, cx), _smooth(k, tuple((x, y * hw) for x, y in prof))), hide, 0, .75, 1.6)
        cap = np.sqrt(np.clip(1 - np.clip((np.arange(hh) - hh + 26) / 26, 0, 1) ** 2, 0, 1)).astype(np.float32)
        t *= cap[:, None, None]
        _over_a(hd, t, 0, top)

        def face(d, s):
            if name in ("티라노사우루스", "스피노사우루스", "벨로시랩터", "모사사우루스", "아르젠티노사우루스", "스테고사우루스"):
                q = hw * .15
                for sg in (-1, 1):  # 눈두덩: 양옆으로 튀어나온 혹 + 살짝 보이는 눈
                    x, y = cx + sg * hw * .76, top + hh * (.60 if hh > 120 else .5)
                    d.ellipse(((x - q * 1.15) * s, (y - q) * s, (x + q * 1.15) * s, (y + q * 1.1) * s), fill=(24, 20, 14, 200))
                    c = tuple(int(v) for v in hide[4:20].mean((0, 1)))
                    d.ellipse(((x - q * 1.1) * s, (y - q * 1.15) * s, (x + q * 1.05) * s, (y + q * .7) * s), fill=(*_mix(c, (255, 240, 200), .16), 255))
                    d.ellipse(((x + sg * q * .75 - q * .24) * s, (y - q * .35) * s, (x + sg * q * .75 + q * .24) * s, (y + q * .25) * s), fill=(255, 190, 40, 255))
            if name in ("티라노사우루스", "스피노사우루스", "모사사우루스"):
                for sg in (-1, 1):  # 콧구멍
                    x, y = cx + sg * hw * .17, top + hh * .10
                    d.ellipse(((x - 6) * s, (y - 4) * s, (x + 6) * s, (y + 5) * s), fill=(26, 18, 14, 220))
        _over_a(hd, _layer(hd.shape[1], hd.shape[0], face))
        if name == "프테라노돈":
            _over_a(hd, _layer(hd.shape[1], hd.shape[0], crest))
    if name == "스테고사우루스":  # 목을 따라 선 골판
        src = Image.open(os.path.join(BASE, "dino", f"{name}.webp")).convert("RGBA")
        x0, y0, x1, y1 = 700, 0, 870, 212  # 그림 속 제일 큰 골판 한 장
        pl = src.crop((x0, y0, x1, y1))
        m = Image.new("L", (680, 848))
        ImageDraw.Draw(m).polygon([(v * 4, w * 4) for v, w in PLATE], fill=255)
        m = m.resize(pl.size, Image.LANCZOS).filter(Blur(1))
        pl.putalpha(Image.fromarray(np.minimum(np.asarray(m), np.asarray(pl.getchannel("A")))))
        lay = Image.new("RGBA", (W, H))
        for k in range(9):
            p = 1 - k / 8
            q, sg = .22 + .72 * (1 - p) ** 1.2, 1 if k % 2 else -1
            t = pl.resize((int(pl.width * q * .72), int(pl.height * q)), Image.LANCZOS)
            t = t if sg > 0 else t.transpose(Image.FLIP_LEFT_RIGHT)
            t = t.rotate(-sg * 13, Image.BICUBIC, expand=True)
            lay.alpha_composite(t, (int(W / 2 + sg * 74 * q - t.width / 2), int(H - 14 - 214 * p - t.height)))
        a = np.asarray(lay, np.float32).copy()
        a[..., :3] *= a[..., 3:] / 255
        neck = _over_a(neck, a)
    return neck, hd, (cx, top + hh)


@functools.lru_cache(1)
def _hands():
    """고삐를 쥔 두 주먹 (장갑)."""
    def draw(d, s):
        for sg in (-1, 1):
            x, y = W / 2 + sg * 150, H - 34
            d.polygon([(v * s, w * s) for v, w in ((x + sg * 24 - 44, y + 14), (x + sg * 24 + 44, y + 14), (x + sg * 120 + 70, H + 60), (x + sg * 120 - 50, H + 60))], fill=(58, 44, 34, 255))
            d.ellipse(((x - 56) * s, (y - 44) * s, (x + 56) * s, (y + 46) * s), fill=(66, 42, 26, 255))
            for k in range(4):
                fx0 = x - sg * 40 + sg * k * 25
                d.rounded_rectangle(((fx0 - 14) * s, (y - 52 + abs(k - 1.5) * 5) * s, (fx0 + 14) * s, (y + 12) * s), 13 * s, fill=(44, 26, 16, 255))
                d.rounded_rectangle(((fx0 - 12) * s, (y - 50 + abs(k - 1.5) * 5) * s, (fx0 + 9) * s, (y + 6) * s), 11 * s, fill=(134, 88, 52, 255))
                d.rounded_rectangle(((fx0 - 9) * s, (y - 47 + abs(k - 1.5) * 5) * s, (fx0 + 1) * s, (y - 18) * s), 5 * s, fill=(176, 126, 80, 255))
    return _layer(W, H, draw)


def _under(t, cz):
    """바닷속."""
    y = np.linspace(0, 1, H, dtype=np.float32)[:, None, None]
    a = np.array((70, 190, 214), np.float32) * (1 - y) ** 1.5 + np.array((6, 46, 84), np.float32) * (1 - (1 - y) ** 1.5) * np.ones((1, W, 1), np.float32)
    ang, rad = _polar()
    rays = np.clip(np.sin(ang * 26 + t * .7) + np.sin(ang * 41 - t * .5) - .7, 0, 1) * np.clip(1.1 - rad / 760, 0, 1)
    a = a + rays[..., None] * np.array((120, 150, 130), np.float32) * .55
    g0 = int(H * .62)
    fl = floor(W, H - g0, "sea", 0, cz)
    c = np.clip(np.sin(_grid(W, H - g0)[0] * 9 + t * 2) * np.sin(_grid(W, H - g0)[1] * 9 + cz * 9 + t) - .35, 0, 1)[..., None]
    k = np.clip((np.arange(H - g0) / 130), 0, 1)[:, None, None]
    a[g0:] = a[g0:] * (1 - k * .8) + (fl * np.array((.9, 1.25, 1.2), np.float32) + c * 90) * .8 * k
    fr = _img(a)
    d = ImageDraw.Draw(fr)
    r = random.Random(5)
    for k in range(9):  # 물고기 떼
        px, py, q, v = r.uniform(0, W), r.uniform(.12, .55) * H, r.uniform(8, 22), r.uniform(30, 90) * r.choice((-1, 1))
        for j in range(5):
            x, y_ = (px + v * t + j * q * 2.6 * (1 if v < 0 else -1)) % (W + 200) - 100, py + (j % 3) * q * 1.2 + 6 * math.sin(t * 3 + j)
            sg = 1 if v > 0 else -1
            col = _mix((40, 110, 140), (180, 220, 220), .3 + .1 * j)
            d.ellipse((x - q, y_ - q * .36, x + q, y_ + q * .36), fill=col)
            d.polygon([(x - sg * q * .8, y_), (x - sg * q * 1.6, y_ - q * .5), (x - sg * q * 1.6, y_ + q * .5)], fill=col)
    for k in range(60):  # 스쳐 가는 물방울
        z = (r.uniform(0, 6) - cz * 1.2) % 6 + .25
        x, y_, q = W / 2 + r.uniform(-2, 2) * 200 / z, H * .45 + r.uniform(-1.6, 1.6) * 190 / z, 5 / z
        d.ellipse((x - q, y_ - q, x + q, y_ + q), outline=(210, 240, 250), width=max(1, int(q / 4)))
    return fr


@functools.lru_cache(2)
def _polar():
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    return np.arctan2(y + 160, x - W * .5), np.hypot(x - W * .5, y + 160)


def _wings(t):
    """프테라노돈의 두 날개 (1인칭)."""
    f = math.sin(t * 5.2)

    def draw(d, s):
        for sg in (-1, 1):
            rx, ry = W / 2 + sg * 86, H - 92
            tipx, tipy = W / 2 + sg * 560, H - 210 - 190 * f
            ex, ey = W / 2 + sg * 300, H - 210 - 90 * f
            low = [(rx, H + 30), (W / 2 + sg * 330, H + 10 - 60 * f), (tipx, tipy)]
            d.polygon([(v * s, w * s) for v, w in ((rx, ry), (ex, ey), (tipx, tipy), low[1], low[0])], fill=(196, 190, 150, 255))
            for k in range(9):
                p = k / 8
                d.line(((rx + (ex - rx) * p) * s, (ry + (ey - ry) * p) * s, (low[0][0] + (low[1][0] - low[0][0]) * p) * s, (low[0][1] + (low[1][1] - low[0][1]) * p) * s), fill=(160, 150, 110, 255), width=2 * s)
                d.line(((ex + (tipx - ex) * p) * s, (ey + (tipy - ey) * p) * s, (low[1][0] + (tipx - low[1][0]) * p) * s, (low[1][1] + (tipy - low[1][1]) * p) * s), fill=(160, 150, 110, 255), width=2 * s)
            for q, c in ((17, (104, 92, 58)), (10, (168, 152, 104))):
                d.line([(v * s, w * s) for v, w in ((rx, ry), (ex, ey), (tipx, tipy))], fill=(*c, 255), width=q * s, joint="curve")
                d.ellipse(((ex - q * .7) * s, (ey - q * .7) * s, (ex + q * .7) * s, (ey + q * .7) * s), fill=(*c, 255))
    return _layer(W, H, draw, 1)


def ride_frame(name, t, sec=5.6):
    """등에 타고 달리는 1인칭."""
    o, tone = RIDE[name], DINOS[name]["tone"]
    st = DINOS[name]["step"] * 1.15
    go = .35 + .65 * fx.ease_in_out(min(1, t / 1.2))
    ph = t * st
    bob = o["bob"] * abs(math.sin(ph * math.pi)) * go
    sway = 8 * math.sin(ph * math.pi) * go
    lean = 1.1 * math.sin(t * .9)
    roar = fx.ease_in_out(fx.prog(t, 3.0, .35)) * (1 - fx.ease_in_out(fx.prog(t, 4.3, .4)))
    hz = H * o["hz"] + bob * .8 + 26 * roar
    quake = 7 * roar
    qx, qy = quake * math.sin(t * 103), quake * math.cos(t * 127)
    if DINOS[name].get("swim"):
        fr = _under(t, t * 1.5)
    elif DINOS[name].get("fly"):
        hz = H * (.50 + .07 * math.sin(t * .9))
        bg = sky(W + 240, H + 160, int(H * .55) + 80, "sky")
        y0 = int(H * .55) + 80 - int(hz)
        a = np.asarray(bg.crop((120 + int(lean * 60), y0, 120 + int(lean * 60) + W, y0 + H)), np.float32).copy()
        a[int(hz):] = _water(W, H - int(hz), t * 2.4, "sky")
        fr = _img(a)
        for k in range(9):  # 구름 뚫기
            z = (k * .73 + 5 - t * 1.5) % 6.2 + .28
            c = _clouds(700, 260, 3 + k % 3)
            q = int(620 / z)
            if q < 3200:
                m = c.resize((q, int(q * .42)), Image.BILINEAR)
                if z < 1:
                    m.putalpha(m.getchannel("A").point(lambda v, f=max(0, (z - .28) / .72): int(v * f)))
                fr.paste(m, (int(W / 2 + (k * 1.7 % 3 - 1.4 - lean * .3) * 420 / z - q / 2), int(hz - (90 - 70 * (k % 2)) / z - m.height / 2)), m)
    else:
        fr = forward(tone, t * o["speed"] * .55 * go, hz + qy * .5, lean * .35)
        roll = 1.2 * math.sin(ph * math.pi) * go
        fr = fr.resize((W + 40, int((W + 40) * H / W)), Image.BILINEAR).rotate(roll, Image.BILINEAR).crop((20, 13, 20 + W, 13 + H))
    a = np.asarray(fr, np.float32).copy()
    neck, hd, (cx, base) = _mount(name)
    light = {"fire": (1.05, .82, .72), "sea": (.62, .92, 1.0)}.get(tone, (1.0, .99, .94))
    if name == "프테라노돈":
        _paste(a, _wings(t), 0, 10 * math.sin(t * 5.2), light)
    ny = bob * .55 + 6
    turn = 20 * math.sin(ph * math.pi) * go + 26 * lean
    top = H - o["nh"] + ny
    kx = np.clip((H - np.arange(H, dtype=np.float32)) / o["nh"], 0, 1) ** 1.6 * turn  # 목이 좌우로 휘어짐
    n = neck.copy()
    if abs(turn) > .5:
        for y in range(int(H - o["nh"] - 130), H):
            n[y] = np.roll(neck[y], int(kx[y]), 0)
    up = 34 * roar
    _paste(a, hd, W / 2 - cx + turn * 1.12 + qx, top - base + 54 - up + 5 * math.sin(ph * 2 * math.pi), light)
    _paste(a, n, qx * .5, ny + qy, light)
    fr = _img(a)
    d = ImageDraw.Draw(fr)
    hw = o["head"][0]
    for sg in (-1, 1):  # 고삐
        x1, y1, x0, y0 = W / 2 + turn * 1.1 + sg * min(hw, 120) * .80, top + 36 - up, W / 2 + sg * 150 + sway * .4, H - 60 + bob * .3
        pts = [(x0 + (x1 - x0) * k / 12, y0 + (y1 - y0) * k / 12 + 26 * math.sin(k / 12 * math.pi)) for k in range(13)]
        for q, c in ((11, (40, 24, 14)), (7, (120, 76, 42)), (2, (186, 134, 86))):
            d.line(pts, fill=c, width=q, joint="curve")
    a = np.asarray(fr, np.float32).copy()
    _paste(a, _hands(), sway * .4, bob * .3 + 8, light)
    fr = _img(a)
    if roar > .02 and not DINOS[name].get("swim"):
        fr = _roar(fr, roar, t, W / 2 + turn, top - o["head"][1] * .6)
    if go > .9 and o["speed"] > 5:  # 속도선
        ang, rad = _rays()
        m = ((np.sin(ang * 60 + int(t * 20) * 2.3) > .90) * np.clip((rad - 400) / 200, 0, 1) * 80).astype(np.uint8)
        fr.paste((255, 255, 255), (0, 0), Image.fromarray(m))
    return fr


RIDE_SEC = 6.0


def ride(name, who) -> bytes:
    """타고 달리는 영상 (중간에 한 번 포효)."""
    n = int(RIDE_SEC * FPS)
    def frames(idx):
        for i in idx:
            t = i / FPS if i else 1.6
            fr = ride_frame(name, t)
            _titles(fr, f"{who}님 {name} 탑승", "", 0)
            yield fr
    return encode(spread(frames, n + 1))


# ---------------------------------------------------------------- 포효: 쫓기다가 잡아먹힘
LOOK, NEAR, BITE, DARK, END = 1.9, 4.3, 5.25, 5.62, 8.2


def _jaws(k, t):
    """입 안에서 본 화면: 위아래 이빨이 닫힘. k 0=열림 1=닫힘"""
    s, up, dn = 2, H * (-.42 + .92 * k), H * (1.42 - .92 * k)
    im = Image.new("RGBA", (W, H))
    d = ImageDraw.Draw(im)
    for sg, y in ((1, up), (-1, dn)):
        edge = [(x, y - sg * 190 * (abs(x / W - .5) * 2) ** 2 * -1) for x in range(-20, W + 21, 20)]
        back = -40 if sg > 0 else H + 40
        d.polygon([(-20, back)] + edge + [(W + 20, back)], fill=(96, 22, 26, 255))
        d.line([(x, yy - sg * 20) for x, yy in edge], fill=(168, 58, 60, 255), width=46)
        d.line([(x, yy - sg * 34) for x, yy in edge], fill=(206, 96, 92, 255), width=9)
        for j in range(13):
            u = (j + .5) / 13
            x, L = W * u, (150 - 150 * abs(u - .5)) * (1.12 if j % 3 == 1 else .86)
            yy, q = y + sg * 190 * (abs(u - .5) * 2) ** 2, 25
            for e, c in ((1, (120, 92, 60)), (.86, (226, 210, 168)), (.42, (252, 246, 224))):
                ox = -5 * (1 - e)
                d.polygon([(x - q * e + ox, yy - sg * 10), (x + q * e + ox, yy - sg * 10), (x + q * .35 * e + ox, yy + sg * L * .62), (x + ox * .4, yy + sg * L * (1 - (1 - e) * .15)), (x - q * .42 * e + ox, yy + sg * L * .55)], fill=(*c, 255))
    return im


def roar(who, target=None) -> bytes:
    """1인칭: 숲에서 도망 → 뒤돌아보니 티라노 → 포효 → 덮침."""
    name = "티라노사우루스"
    fp = Image.open(os.path.join(BASE, "dino", f"{name}.webp"))
    ratio = fp.height / fp.width
    boom = _word("크아아앙!!", 170, ((255, 246, 214), (255, 120, 40), (170, 20, 14)))
    kung = _word("쿵!", 120, ((255, 255, 255), (230, 214, 190), (130, 100, 80)))
    gulp = _word("꿀꺽", 210, ((255, 246, 214), (255, 120, 40), (170, 20, 14)))
    sub = _word(f"{who}님의 티라노가 {target}님을 삼켰다" if target else f"{who}님의 티라노가 나타났다", 46, ((255, 255, 255), (255, 226, 190), (240, 160, 90)))
    run = _word(f"{target}님 도망쳐!" if target else "모두 도망쳐!", 74, ((255, 255, 255), (255, 226, 120), (240, 130, 30)))
    fit = [im.resize((W - 60, int(im.height * (W - 60) / im.width)), Image.LANCZOS) if im.width > W - 60 else im for im in (sub, run)]
    sub, run = fit
    light = (1.08, .84, .72)

    def world(t):
        run_ph = t * 2.9
        thump = max(0, math.cos((t * 2.1) * 2 * math.pi)) ** 8
        q = (3 + 13 * thump * min(1, t / 1.4)) if t < BITE else 26
        sx, sy = q * math.sin(t * 101), q * math.cos(t * 127)
        if t < LOOK:
            hz = H * .46 + 15 * abs(math.sin(run_ph * math.pi)) + sy
            fr = forward("fire", t * 4.6, hz, .22 * math.sin(run_ph * math.pi) + sx * .004)
            return fr.resize((W + 60, int((W + 60) * H / W)), Image.BILINEAR).rotate(2.0 * math.sin(run_ph * math.pi), Image.BILINEAR).crop((30, 20, 30 + W, 20 + H))
        p = (t - LOOK) / (NEAR - LOOK)
        hz = H * .47 + sy
        fr = forward("fire", 20 - (t - LOOK) * 2.4, hz, sx * .004, back=True)
        a = np.asarray(fr, np.float32).copy()
        z = 1 / (1 / 7.5 + (1 / 1.12 - 1 / 7.5) * min(1, p) ** 1.7)  # 거리
        r = fx.ease_in_out(fx.prog(t, NEAR - .15, .3))
        lunge = max(0, (t - BITE + .34) / .30) ** 2
        w = min(5200, int((H - hz) * 5.6 / z * (1 + 1.3 * lunge)) // 8 * 8)
        turn = .52 + .14 * min(1, p)  # 비스듬히 달려오는 느낌 (가로로 줄임)
        big = min(w, 1600)
        spr = beast(name, big, t * 2.1, r, 1 if t < NEAR - .1 else .15)
        im = Image.fromarray(np.clip(spr, 0, 255).astype(np.uint8), "RGBA")
        k = w / big
        im = im.resize((max(2, int(im.width * k * turn)), max(2, int(im.height * k * (1.0 + .12 * min(1, p))))), Image.BILINEAR)
        pad = int(w * .06)
        hx, hy = (pad + w * .90) * turn, pad + w * ratio * .20  # 머리
        foot = hz + (H - hz) / z * 1.9
        tx = W * (.24 + .42 * min(1, p) ** 1.5 - .10 * min(1.5, lunge)) + sx  # 머리가 화면 가운데로
        ty = foot - (im.height - pad) + hy
        ty = ty + (H * .40 - ty) * fx.ease_in_out(fx.prog(t, NEAR - .9, .8)) + sy
        if p < .8:
            _shadow(a, tx - hx + im.width * .60, foot - 3, im.width * .34, 14 / z * 9, .5)
        _paste(a, np.asarray(im, np.float32), tx - hx, ty - hy, light)
        fr = _img(a)
        if p < .8:  # 발밑 흙먼지
            m = Image.new("L", (W // 4, H // 4))
            d = ImageDraw.Draw(m)
            for j in range(34):
                v = (j * .618 + t * 1.4) % 1
                x, y, e = tx - hx + im.width * (.40 + .4 * ((j * .37) % 1)) - 300 * v / z, foot - 200 * v / z, 420 * v * (1 - v) / z
                d.ellipse(((x - e) / 4, (y - e * .55) / 4, (x + e) / 4, (y + e * .55) / 4), fill=int(170 * (1 - v)))
            fr.paste((150, 92, 70), (0, 0), m.filter(Blur(3)).resize((W, H), Image.BILINEAR))
        return _roar(fr, r * (1 if t < BITE else .5), t, tx, ty) if r > .02 else fr

    def frames(idx):
        for i in idx:
            t = i / FPS if i else NEAR + .45
            if t < DARK:
                fr = world(t)
                if abs(t - LOOK) < .16:  # 홱 돌아봄
                    k = int(150 * (1 - abs(t - LOOK) / .16)) + 2
                    fr = fr.resize((max(4, W // k), H), Image.BOX).resize((W, H), Image.BILINEAR)
                if t < LOOK:
                    p = (t * 2.1) % 1
                    if t > .3 and p < .45:
                        _stamp(fr, kung, W * (.20 if int(t * 2.1) % 2 else .80), H * .30, 1.3 - .3 * min(1, p / .1), 1 - p / .45)
                    _stamp(fr, run, W / 2, H * .84, 1, min(1, t / .25))
                if NEAR <= t < BITE - .05:
                    p = t - NEAR
                    s = 2.2 - 1.2 * min(1, p / .14)
                    _stamp(fr, boom, W / 2 + 9 * math.sin(t * 140), H * .84 + 7 * math.cos(t * 120), s, min(1, p / .1))
                if t > BITE - .12:
                    k = fx.ease_in_out(min(1, (t - BITE + .12) / (DARK - BITE + .06)))
                    fr = Image.blend(fr, Image.new("RGB", (W, H), (60, 8, 10)), .5 * k)
                    j = _jaws(k, t)
                    fr.paste(j, (0, 0), j)
            else:
                p = t - DARK
                y, x = np.mgrid[0:H, 0:W].astype(np.float32)
                g = np.clip(1 - np.hypot(x - W / 2, (y - H * .45) * 1.3) / 620, 0, 1)[..., None] * (.6 + .15 * math.sin(p * 6))
                fr = _img(g * np.array((120, 22, 16), np.float32))
                e = min(1, p / .16)
                if target:
                    _stamp(fr, gulp, W / 2, H * .42, (2.4 - 1.4 * e) * (1 + .05 * math.sin(p * 9) * math.exp(-p * 2)), e)
                else:
                    _stamp(fr, boom, W / 2, H * .42, 2.4 - 1.4 * e, e)
                q = fx.ease_out(fx.prog(p, .45, .3))
                if q:
                    _stamp(fr, sub, W / 2, H * .72 + 24 * (1 - q), 1, q)
            ImageDraw.Draw(fr).text((W - 32, 40), "제주유흥도감", font=fx.ko(20), fill=(255, 226, 150), anchor="rm", stroke_width=2, stroke_fill=(10, 8, 20))
            yield fr
    roar.frames = frames
    return encode(spread(frames, int(END * FPS) + 1))
