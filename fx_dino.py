"""공룡시대: 등장 영상, 1인칭 탑승, 1인칭으로 쫓기다 잡아먹히는 포효. 공룡 그림은 위키미디어(TotalDino), 등장 배경은 직접 그림, 1인칭 배경은 위키미디어 사진."""
import functools
import math
import os
import random
import subprocess
import tempfile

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
EYE = {"벨로시랩터": (.923, .065), "프테라노돈": (.76, .71), "스테고사우루스": (.96, .507), "트리케라톱스": (.80, .347), "모사사우루스": (.915, .24),
       "스피노사우루스": (.93, .16), "아르젠티노사우루스": (.974, .04), "티라노사우루스": (.916, .07)}  # 그림 속 눈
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
        for rad, col in ((h * .05, (190, 40, 6)), (h * .015, (220, 70, 10)), (1.2, (190, 84, 24))):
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
    k = np.clip((a - .5) * 1.5 + (b - .5) * .9 + .5, 0, 1)[..., None]
    im = lo * 1.1 + (hi * 1.18 - lo) * k + ((c - .5) * 46)[..., None]
    g = np.clip((tile(90, 31) - .50) * 4, 0, 1)[..., None] * .5  # 풀이 난 자리
    im = im * (1 - g) + (leaf * 1.35 + ((c - .5) * 60)[..., None]) * g
    im = np.clip(im, 0, 255)
    return im, np.asarray(_img(im).filter(Blur(6)), np.float32)


@functools.lru_cache(8)
def _grid(w, h):
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    z = 1 / ((y + 2) / h)
    return (x - w / 2) / h * z, z


def floor(w, h, tone, cx=0.0, cz=0.0, path=0.0):
    """원근이 있는 땅. cx·cz = 카메라 위치 (땅 단위, 1 = 화면 높이쯤)"""
    u, z = _grid(w, h)
    near, far = _tex(tone)
    i = (((z * 1.0 + cz) * 300).astype(np.int32) % 1024) * 1024 + ((u + cx) * 300).astype(np.int32) % 1024
    q = np.clip((z - 2.2) / 3, 0, 1)[..., None]
    im = near.reshape(-1, 3)[i] * (1 - q) + far.reshape(-1, 3)[i] * q
    if path:  # 가운데로 난 흙길
        e = np.abs(u + cx - .22 * np.sin((z + cz) * .55) * np.clip(z / 6, 0, 1))
        p = np.clip((path - e) / (.25 * path) + (im[..., 1] - 70) / 90, 0, 1)[..., None] * .62
        im = im * (1 - p) + (np.array(TONE[tone][4], np.float32) * 1.05 + 26 + (im - im.mean()) * .35) * p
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
        ex, ey = EYE[name]
        fr.info["eye"] = (x + pad + w * ex, y + bh * ey)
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
        y = H * .40 - spr.shape[0] / 2 + 46 * math.sin(s * 1.9) + 90 * (1 - e) - 16 * math.sin(s * o["step"] * 2 * math.pi)
        _paste(a, spr, x, y, (1.04, 1.02, 1))
        fr = _img(a)
        im, sp, yy = cl[2]
        fr.paste(im, (int(W - (s * 260 * sp) % (W + im.width)), int(H * yy)), im)
        q = int(w * .06)
        fr.info["eye"] = (x + q + w * EYE[name][0], y + q + (spr.shape[0] - 2 * q) * EYE[name][1])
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


# ---------------------------------------------------------------- 1인칭 (실제 사진으로 미리 만든 영상: assets/make_dino_film.py)
FILM = os.path.join(BASE, "dino", "film")
RIDE = os.path.join(BASE, "ride")  # 오토바이·요트·비행기: 실제로 타며 찍은 영상 (assets/make_ride_film.py)
RIDES = ("할리데이비슨", "두카티", "가와사키", "아구스타", "브로슈페리어", "요트", "비행기", "헬기", "전투기")


def ride(name, who) -> bytes:
    """내 공룡·오토바이·요트·비행기의 겉모습 → 1인칭으로 달림. 영상에 이름만 얹음."""
    t = Image.new("RGBA", (W, H))
    _titles(t, f"{who}님의 {name}", "", 0)
    with tempfile.TemporaryDirectory() as td:
        png, out = os.path.join(td, "t.png"), os.path.join(td, "o.mp4")
        t.save(png)
        subprocess.run([fx.FFMPEG, "-y", "-loglevel", "error", "-i", os.path.join(RIDE if name in RIDES else FILM, name + ".mp4"), "-i", png, "-filter_complex",
                        "[0][1]overlay,tpad=stop_mode=clone:stop_duration=25", "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "25",
                        "-pix_fmt", "yuv420p", "-movflags", "+faststart", out], check=True, timeout=120)
        with open(out, "rb") as f:
            return f.read()


def _film(name):
    """영상의 장면을 하나씩."""
    p = subprocess.Popen([fx.FFMPEG, "-loglevel", "error", "-i", os.path.join(FILM, name + ".mp4"), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    try:
        while len(b := p.stdout.read(W * H * 3)) == W * H * 3:
            yield Image.frombytes("RGB", (W, H), b)
    finally:
        p.stdout.close()
        p.kill()
        p.wait()


# ---------------------------------------------------------------- 포효
LOOK, HUSH, NEAR, BITE, DARK, END = 1.7, 3.55, 4.15, 5.45, 5.82, 8.4  # 돌아봄, 조용해짐, 머리가 튀어나옴, 덮침, 암전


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
                tip = (.5 - u) * 46  # 이빨 끝이 안쪽으로 휨
                pts = [(x + ox + a * q * e * (1 - v ** 1.7) + tip * v * v, yy - sg * 10 + sg * L * v * (1 - (1 - e) * .15)) for a, vs in ((-1, range(0, 11)), (1, range(10, -1, -1))) for v in (n / 10 for n in vs)]
                d.polygon(pts, fill=(*c, 255))
    a = np.asarray(im.filter(Blur(2.2)), np.float32).copy()
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    a[..., :3] *= np.clip(1.15 - ((x / W - .5) ** 2 * 2.6 + (y / H - .5) ** 2 * 2.2), .12, 1.1)[..., None]
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGBA")


def roar(who, target=None) -> bytes:
    """1인칭: 숲에서 도망 → 뒤돌아보니 티라노 → 포효 → 덮침."""
    name = "티라노사우루스"
    boom = _word("크아아앙!!", 170, ((255, 246, 214), (255, 120, 40), (170, 20, 14)))
    kung = _word("쿵!", 120, ((255, 255, 255), (230, 214, 190), (130, 100, 80)))
    hush = _word("...?", 90, ((255, 255, 255), (230, 220, 210), (150, 130, 120)))
    gulp = _word("꿀꺽", 210, ((255, 246, 214), (255, 120, 40), (170, 20, 14)))
    sub = _word(f"{who}님의 티라노가 {target}님을 삼켰다" if target else f"{who}님의 티라노가 나타났다", 46, ((255, 255, 255), (255, 226, 190), (240, 160, 90)))
    run = _word(f"{target}님 도망쳐!" if target else "모두 도망쳐!", 74, ((255, 255, 255), (255, 226, 120), (240, 130, 30)))
    fit = [im.resize((W - 60, int(im.height * (W - 60) / im.width)), Image.LANCZOS) if im.width > W - 60 else im for im in (sub, run)]
    sub, run = fit

    def frames():
        film = _film("포효")
        for i in range(int(END * FPS) + 1):
            t = i / FPS
            fr = next(film, None) if t < DARK else None
            if fr:
                if t < LOOK:
                    p = (t * 2.1) % 1
                    if t > .3 and p < .45:
                        _stamp(fr, kung, W * (.20 if int(t * 2.1) % 2 else .80), H * .30, 1.3 - .3 * min(1, p / .1), 1 - p / .45)
                    _stamp(fr, run, W / 2, H * .84, 1, min(1, t / .25))
                if HUSH < t < NEAR - .05:
                    _stamp(fr, hush, W / 2, H * .30, 1, min(1, (t - HUSH) / .15))
                if NEAR <= t < BITE - .05:
                    p = t - NEAR
                    s = 2.2 - 1.2 * min(1, p / .14)
                    _stamp(fr, boom, W * .40 + 9 * math.sin(t * 140), H * .86 + 7 * math.cos(t * 120), s, min(1, p / .1))
            else:
                p = max(0, t - DARK)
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
    return encode(frames())
