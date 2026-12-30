"""만화풍 격투 영상: fx3d/fight (맥 SceneKit) 이 그린 장면 위에 집중선·효과음 글자·컷인·체력바를 입힘. 선수는 모두 가상."""
import functools
import io
import json
import math
import os
import platform
import random
import subprocess
import tempfile
import threading

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter, ImageFont

import fx

W, H, FPS = 960, 640, 30
HERE = os.path.dirname(os.path.abspath(__file__))
RED, BLUE, YEL = (232, 38, 40), (40, 92, 236), (255, 214, 40)
LIGHT, TAN, DEEP = [.93, .70, .56], [.80, .56, .42], [.56, .36, .26]
# 이름: (힘, 한마디, 모습)
MEN = {
    "한라산 불주먹": (88, "한 방이면 끝난다", dict(skin=TAN, hair="mohawk", hairc=[.92, .20, .06], bulk=1.08)),
    "서귀포 킥마스터": (86, "다리가 안 보인다", dict(skin=LIGHT, hair="short", hairc=[.10, .08, .10], bulk=.97)),
    "성산포 회오리": (84, "두 바퀴는 기본", dict(skin=TAN, hair="curly", hairc=[.20, .12, .10], bulk=.96)),
    "돌하르방": (82, "맞아도 안 쓰러진다", dict(skin=[.66, .52, .44], hair="bald", hairc=[.24, .22, .22], bulk=1.16)),
    "감귤 폭격기": (78, "새콤하게 터뜨린다", dict(skin=LIGHT, hair="mohawk", hairc=[1.0, .56, .06], bulk=1.02)),
    "우도 땅콩": (72, "작아도 맵다", dict(skin=[.90, .66, .48], hair="bun", hairc=[.42, .24, .12], bulk=.94)),
    "흑돼지 태클": (76, "깔리면 끝이다", dict(skin=DEEP, hair="short", hairc=[.12, .09, .09], bulk=1.18)),
    "애월 번개": (80, "번쩍하면 끝나 있다", dict(skin=DEEP, hair="mohawk", hairc=[.98, .90, .30], bulk=.99)),
}
# 기운: 이름, 색, 종류
AURA = {"한라산 불주먹": ("용암", (255, 84, 16), "fire"), "서귀포 킥마스터": ("파도", (30, 150, 255), "wind"), "성산포 회오리": ("태풍", (40, 235, 170), "wind"), "돌하르방": ("바위", (225, 170, 90), "rock"),
        "감귤 폭격기": ("감귤", (255, 150, 0), "fire"), "우도 땅콩": ("땅콩", (255, 206, 60), "rock"), "흑돼지 태클": ("흑돼지", (176, 70, 255), "fire"), "애월 번개": ("번개", (120, 130, 255), "bolt")}
MOVES = {"spin720": "720도 돌려차기!!", "spin": "회오리 뒤차기!!", "super": "슈퍼 점프 펀치!!", "knee": "플라잉 니킥!!", "rise": "승천 어퍼컷!!", "high": "초승달 하이킥!!"}
SOUND = {"jab": "팍!", "cross": "퍽!", "hook": "빡!", "upper": "뻐억!", "high": "빠악!", "body": "퍼억!", "low": "탁!", "rush": "두두두두두!!"}
WAY = {"KO": "KO", "SUB": "서브미션", "DEC": "판정"}
SLOW = platform.machine() == "x86_64"   # 인텔 맥은 느려서 조금 가볍게 그림
T = 7.6        # 승부가 나는 순간 (장면 속 시간)
VS_N, T0 = 44, .80   # 얼굴 맞대결 장면 수 · 그다음 경기 장면이 시작하는 시간


@functools.lru_cache(400)
def word(text, size, col=(255, 255, 255), edge=(12, 8, 16), out=None, rot=0, slant=0.0):
    f = fx.ko(size)
    x0, y0, x1, y1 = f.getbbox(text, stroke_width=size // 9)
    p = size // 3 + 8
    w, h = x1 - x0 + p * 2, y1 - y0 + p * 2
    im = Image.new("RGBA", (w, h))
    d, at = ImageDraw.Draw(im), (p - x0, p - y0)
    if out:
        d.text(at, text, font=f, fill=out, stroke_width=size // 9 + max(3, size // 16), stroke_fill=out)
    d.text(at, text, font=f, fill=edge, stroke_width=size // 9, stroke_fill=edge)
    m = Image.new("L", (w, h))
    ImageDraw.Draw(m).text(at, text, font=f, fill=255)
    g = np.linspace(0, 1, h)[:, None, None]
    top, bot = np.minimum(255, np.array(col) * 1.0 + 60), np.array(col, float)
    im.paste(Image.fromarray(np.broadcast_to(np.where(g < .5, top, bot), (h, w, 3)).astype(np.uint8)), (0, 0), m)
    if slant:
        im = im.transform((w + int(h * abs(slant)), h), Image.AFFINE, (1, slant, -h * slant if slant > 0 else 0, 0, 1, 0), Image.BICUBIC)
    return im.rotate(rot, Image.BICUBIC, expand=True) if rot else im


def stamp(fr, im, x, y, s=1.0, a=1.0):
    if s <= 0 or a <= 0:
        return
    if abs(s - 1) > .01:
        im = im.resize((max(1, int(im.width * s)), max(1, int(im.height * s))), Image.BILINEAR)
    if a < 1:
        im = im.copy()
        im.putalpha(im.getchannel("A").point(lambda v: int(v * a)))
    fr.paste(im, (int(x - im.width / 2), int(y - im.height / 2)), im)


def lines(fr, x, y, seed, col=(255, 255, 255), inner=230, n=70, a=235, wide=1.0):
    """한 점으로 모이는 만화 집중선"""
    r, m = random.Random(seed), Image.new("L", (W, H))
    d = ImageDraw.Draw(m)
    for _ in range(n):
        q, w = r.uniform(0, 6.283), r.uniform(.004, .022) * wide
        i = inner * r.uniform(.85, 1.6)
        c, s = math.cos(q), math.sin(q)
        d.polygon([(x + c * i * 1.25, y + s * i), (x + math.cos(q - w) * 1300, y + math.sin(q - w) * 1300), (x + math.cos(q + w) * 1300, y + math.sin(q + w) * 1300)], fill=a)
    fr.paste(col, (0, 0), m)


def burst(fr, x, y, size, seed, col=YEL):
    r, d = random.Random(seed), ImageDraw.Draw(fr)
    for k, c in ((1.0, (14, 8, 16)), (.88, col), (.55, (255, 255, 255))):
        pts, r = [], random.Random(seed)
        for i in range(26):
            q, l = i / 26 * 6.283, size * k * (r.uniform(.8, 1.25) if i % 2 == 0 else .48)
            pts.append((x + math.cos(q) * l * 1.15, y + math.sin(q) * l))
        d.polygon(pts, fill=c)


@functools.lru_cache(4)
def dots(step=9):
    """모서리의 만화 망점"""
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    e = np.clip((np.hypot((xx - W / 2) / W, (yy - H / 2) / H) - .46) * 2.6, 0, 1)
    u, v = (xx + yy) / step, (xx - yy) / step
    c = np.hypot(u - np.round(u), v - np.round(v))
    return Image.fromarray((np.clip((e * .62 - c) * 9, 0, 1) * 150).astype(np.uint8))


def impact(fr, red):
    """맞는 순간의 흑백 반전 컷"""
    g = np.asarray(fr.convert("L"), np.float32)
    v = np.where(g > 118, 0, np.where(g > 58, 150, 255)).astype(np.uint8)
    a = np.repeat(v[..., None], 3, 2)
    a[(g <= 58)] = (255, 244, 214) if not red else (255, 60, 44)
    return Image.fromarray(a)


def plan(win, end, seed):
    """경기 흐름. win 0=홍(왼쪽) 1=청 → (치고받기, 필살기 이름)"""
    r = random.Random(seed)
    out, t, who = [], 1.98, r.randrange(2)
    quick = [("jab", "cross"), ("jab", "jab", "hook"), ("low", "cross", "hook"), ("jab", "body", "upper"), ("cross", "hook", "high"), ("body", "upper")]
    big = ["rush", "spin", "super", "knee"]
    r.shuffle(quick), r.shuffle(big)
    turn = [quick[0], (big[0],), quick[1], (quick[2][0], big[1]), quick[3], (big[2],)]
    end_t = T - 1.45
    for combo in turn:
        for k, kind in enumerate(combo):
            t += {"spin": .34, "super": .30, "knee": .30}.get(kind, .08 if kind in ("high", "body", "low") else 0)
            if t + (1.05 if kind == "rush" else .1) > end_t:
                break
            last = k == len(combo) - 1
            out.append(dict(t=round(t, 3), who=who, kind=kind, land=last or kind in big or r.random() < .75))
            t += 1.22 if kind == "rush" else .62 if kind in big else .52 if last else .33
        who = 1 - who
    fin = r.choices(("spin720", "rise", "super", "knee", "spin"), (45, 18, 13, 12, 12))[0]
    if end == "KO":
        out.append(dict(t=T, who=win, kind=fin, land=True))
    return out, fin


def health(hits, win, end):
    """맞을 때마다 줄어드는 체력 [(때, 홍, 청)]"""
    hp, out = [1.0, 1.0], [(-9, 1.0, 1.0)]
    final = {"KO": 0.0, "SUB": .12, "DEC": .30}[end]
    n = [sum(h["land"] and h["who"] != i and h["t"] < T - .01 for h in hits) for i in (0, 1)]
    goal = [0, 0]
    goal[win], goal[1 - win] = (.52 if n[win] else 1.0), (.34 if end == "KO" else final)
    for h in hits:
        if h["land"]:
            d = 1 - h["who"]
            hp[d] = 0.0 if h["t"] >= T - .01 else hp[d] - (1 - goal[d]) / n[d]
            out.append((h["t"], *hp))
    if end != "KO":
        hp[1 - win] = min(hp[1 - win], final)
        out.append((T, *hp))
    return out


def timeline(end):
    """[(장면 시간, 종류)] · 컷인, 느린 동작, 멈춤 포함"""
    dt, out = 1 / FPS, [(4000 + k * .01, "vs") for k in range(VS_N)]
    t = T0
    while t < T - 1.10:
        out.append((t, "")); t += dt
    out += [(1000 + t + k * .01, "face") for k in range(30)]
    if end == "KO":
        while t < T - .02:
            out.append((t, "go")); t += dt * (.62 if t > T - .45 else .9)
        out += [(T, "hit")] * 7
        for cam in (2, 3):   # 같은 한 방을 다른 각도로 두 번 더
            out += [(cam * 1000 + T - .20 + k * .026, "again") for k in range(8)] + [(cam * 1000 + T + .012, "boom")] * 5
        t = T
        while t < T + .55:
            out.append((t, "slow")); t += dt * .42
        stop = T + 3.4
    else:
        t = T - .3
        while t < T:
            out.append((t, "go")); t += dt
        t, stop = T + .001, T + 4.0
    while t < stop:
        out.append((t, "end")); t += dt
    return out


def reveal(end) -> float:
    return next(i for i, (t, k) in enumerate(timeline(end)) if k not in ("hit", "again", "boom") and T - .001 <= t < 1000) / FPS + .2


class Glow:
    """빛나는 효과를 모아 반 크기로 그리고 번지게 한 뒤 더함"""
    def __init__(self):
        self.im = Image.new("RGB", (W // 2, H // 2))
        self.d, self.used = ImageDraw.Draw(self.im), False

    def dot(self, x, y, r, c):
        self.used = True
        self.d.ellipse(((x - r) / 2, (y - r) / 2, (x + r) / 2, (y + r) / 2), fill=c)

    def line(self, pts, w, c):
        self.used = True
        self.d.line([(x / 2, y / 2) for x, y in pts], fill=c, width=max(1, int(w / 2)), joint="curve")

    def ring(self, x, y, rx, ry, w, c):
        self.used = True
        self.d.ellipse(((x - rx) / 2, (y - ry) / 2, (x + rx) / 2, (y + ry) / 2), outline=c, width=max(1, int(w / 2)))

    def merge(self, fr):
        if not self.used:
            return fr
        a = self.im.filter(ImageFilter.GaussianBlur(9))
        g = ImageChops.add(ImageChops.add(self.im.filter(ImageFilter.GaussianBlur(1)), a), a)
        return ImageChops.screen(fr, g.resize((W, H), Image.BILINEAR))


dim = lambda c, k: tuple(max(0, min(255, int(v * k))) for v in c)
hot = lambda c, k: tuple(int(v + (255 - v) * k) for v in c)


def bolt(g, x0, y0, x1, y1, c, r, w=7, jag=26):
    n = max(3, int(math.hypot(x1 - x0, y1 - y0) / 34))
    pts = [(x0 + (x1 - x0) * i / n + (r.uniform(-jag, jag) if 0 < i < n else 0), y0 + (y1 - y0) * i / n + (r.uniform(-jag, jag) if 0 < i < n else 0)) for i in range(n + 1)]
    g.line(pts, w * 2.4, dim(c, .7))
    g.line(pts, w * .8, (255, 255, 255))


def aura(g, p, who, name, rt, power=1.0):
    """선수를 감싸는 기운: 불꽃·번개·회오리·바위"""
    _, c, kind = AURA[name]
    hx, hy, bx, by = p[who * 2], p[who * 2 + 1], p[who * 2 + 4], p[who * 2 + 5]
    L = max(60, math.hypot(hx - bx, hy - by))
    foot = by + L * 1.15
    for j in range(int(46 * power)):   # 아래에서 위로 솟는 불티
        q = random.Random(j * 97 + who)
        v = (rt * q.uniform(.9, 1.9) + q.random()) % 1
        side = q.choice((-1, 1)) * q.uniform(.32, .95)
        x = bx + (hx - bx) * v + side * L * (.95 - .55 * v) + math.sin(rt * 9 + j) * 7
        y = foot - v * L * 2.75
        s = (q.uniform(7, 17) if kind == "fire" else q.uniform(4, 10)) * min(1, v * 7) * (1 - v) * (L / 170) * (.7 + .5 * power)
        col = dim(hot(c, .22 * (1 - v)), .62 * (1 - v * .7))
        if kind == "rock":
            g.used = True
            a = j + rt * 7
            g.d.polygon([((x + math.cos(a + z * 2.1) * s) / 2, (y + math.sin(a + z * 2.1) * s) / 2) for z in range(3)], fill=col)
        elif kind == "fire":
            g.used = True   # 위로 뾰족한 불꽃
            k = math.sin(rt * 13 + j) * s * .8
            g.d.polygon([(px / 2, py / 2) for px, py in ((x - s, y), (x - s * .55, y - s * 1.5), (x + k, y - s * 3.8), (x + s * .6, y - s * 1.4), (x + s, y), (x, y + s))], fill=col)
            g.dot(x, y, s * .45, dim((255, 220, 130), .55 * (1 - v)))
        else:
            g.line([(x, y), (x, y + s * 4.5)], 3, col)
    r = random.Random(int(rt * 15) * 31 + who)
    if kind == "bolt":
        for _ in range(int(3 * power) + 1):
            a, b = r.choice((-1, 1)) * r.uniform(.5, 1.1) * L, r.uniform(-.2, 1) * L
            bolt(g, bx + a, by - L * 1.7 + b, bx + a * .5 + r.uniform(-30, 30), by + b + 30, c, r, 5, 20)
    if kind == "wind":
        for z in range(4):
            y, s, a = foot - z * L * .62 - 14, L * (.52 + .13 * z), rt * 720 + z * 97
            g.used = True
            g.d.arc(((bx - s) / 2, (y - s * .24) / 2, (bx + s) / 2, (y + s * .24) / 2), a % 360, a % 360 + 215, fill=dim(hot(c, .3), .9), width=4)
    g.ring(bx, foot, L * (.55 + .1 * math.sin(rt * 11)), L * .13, 6, dim(c, .75))


LIMB = {"jab": (0,), "hook": (0,), "cross": (1,), "upper": (1,), "super": (1,), "rise": (1,), "rush": (0, 1)}


def trails(g, hist, h, c):
    """때리는 손발이 지나간 빛줄기"""
    for k in LIMB.get(h["kind"], (3,)):
        o = 8 + h["who"] * 8 + k * 2
        pts = [(q[o], q[o + 1]) for q in hist if len(q) > o + 1]
        for i in range(1, len(pts)):
            v = i / len(pts)
            g.line(pts[i - 1:i + 1], 40 * v, dim(c, .25 + .75 * v))
        for i in range(max(1, len(pts) - 4), len(pts)):
            g.line(pts[i - 1:i + 1], 13 * i / len(pts), (255, 255, 255))
        if pts:
            g.dot(*pts[-1], 24, hot(c, .5))


def blast(g, x, y, u, c, seed, size=1.0):
    """맞은 자리의 충격파와 불꽃"""
    v = min(1, u / .38)
    if v >= 1:
        return
    e, r = fx.ease_out(v), random.Random(seed)
    g.ring(x, y, 260 * e * size, 200 * e * size, 26 * (1 - v) + 2, dim(hot(c, .4), 1 - v))
    g.ring(x, y, 150 * e * size, 120 * e * size, 14 * (1 - v) + 1, dim((255, 255, 255), 1 - v))
    for _ in range(int(26 * size)):
        a, l = r.uniform(0, 6.283), r.uniform(110, 330) * size
        p0, p1 = l * e, l * max(0, e - .28)
        dy = 150 * v * v
        g.line([(x + math.cos(a) * p1, y + math.sin(a) * p1 + dy * .6), (x + math.cos(a) * p0, y + math.sin(a) * p0 + dy)], 7 * (1 - v) + 1, dim(hot(c, r.uniform(0, .7)), 1.1 - v))
    if u < .1:
        g.dot(x, y, 58 * min(size, 1.3) * (1 - u / .1) + 12, hot(c, .5))


@functools.lru_cache(2)
def spot(big):
    yy, xx = np.mgrid[0:H * 2, 0:W * 2].astype(np.float32)
    v = np.clip(1.25 - np.hypot((xx - W) / W, (yy - H) / H / .95) * (1.25 if big else 1.9), .0, 1)
    return Image.fromarray((v * 255).astype(np.uint8))


def focus(fr, x, y, k):
    """선수 둘레만 밝게 두고 나머지를 어둡게"""
    x, y = int(max(0, min(W, x))), int(max(0, min(H, y)))
    m = spot(False).crop((W - x, H - y, W * 2 - x, H * 2 - y))
    return Image.composite(fr, Image.blend(fr, Image.new("RGB", (W, H), (6, 4, 22)), k), m)


def punch(fr, x, y, z, i):
    """맞은 자리를 중심으로 확 당기고 흔듦"""
    if z < .004:
        return fr
    s, r = 1 / (1 + z), random.Random(i)
    ox, oy = x - x * s + r.uniform(-1, 1) * z * 130, y - y * s + r.uniform(-1, 1) * z * 130
    ox, oy = max(0, min(W - W * s, ox)), max(0, min(H - H * s, oy))
    return fr.transform((W, H), Image.AFFINE, (s, 0, ox, 0, s, oy), Image.BILINEAR)


def split(fr, k=7):
    """색이 갈라지는 충격"""
    a, b, c = fr.split()
    return Image.merge("RGB", (ImageChops.offset(a, k, 0), b, ImageChops.offset(c, -k, 0)))


def works(g, t, seed=5):
    """폭죽"""
    for j in range(16):
        r = random.Random(seed * 50 + j)
        u = t - j * .27
        if not 0 <= u < 1.25:
            continue
        x, y, c = r.uniform(70, W - 70), r.uniform(70, 250), r.choice(((255, 90, 60), (90, 170, 255), (255, 214, 60), (110, 255, 160), (230, 110, 255)))
        if u < .18:
            v = u / .18
            g.line([(x, H * .8 + (y - H * .8) * max(0, v - .25)), (x, H * .8 + (y - H * .8) * v)], 5, hot(c, .5))
            continue
        v = (u - .18) / 1.07
        e = 1 - (1 - v) ** 3
        for q in range(34):
            a, l = q / 34 * 6.283 + r.uniform(-.06, .06), r.uniform(90, 150)
            px, py = x + math.cos(a) * l * e, y + math.sin(a) * l * e + 90 * v * v
            g.line([(x + math.cos(a) * l * max(0, e - .2), y + math.sin(a) * l * max(0, e - .2) + 80 * v * v), (px, py)], 5 * (1 - v) + 1, dim(hot(c, .5 * (1 - v)), 1.15 * (1 - v)))


def versus(fa, fb, a, b, la, lb, k):
    """얼굴 맞대결: 왼쪽 홍, 오른쪽 청, 가운데 번개"""
    e, rt = fx.ease_out(min(1, k / 9)), k / FPS
    out = Image.new("RGB", (W, H))
    for side, (f, c, el) in enumerate(((fa, RED, AURA[la][1]), (fb, BLUE, AURA[lb][1]))):
        z = 1.0 + .0022 * k
        w, h = int(W * z), int(H * z)
        im = f.resize((w, h), Image.BILINEAR)
        tint = Image.new("RGB", (W, H), dim(c, .42))
        im = ImageChops.screen(im.crop(((w - W) // 2, (h - H) // 2, (w - W) // 2 + W, (h - H) // 2 + H)), tint)
        g = Glow()
        for j in range(60):   # 뒤에서 솟는 기운
            q = random.Random(j * 7 + side)
            v = (rt * q.uniform(.6, 1.3) + q.random()) % 1
            g.dot(q.uniform(120, W - 120), H - v * H * 1.05, q.uniform(8, 26) * (1 - v), dim(hot(el, .4 * (1 - v)), .75 * (1 - v)))
        im = g.merge(im)
        lines(im, W / 2, H * .45, k // 2 + side * 50, hot(c, .75), 330, 60, 130, 1.3)
        off = int((-W * .27 if side == 0 else W * .27) + (-1 if side == 0 else 1) * W * .6 * (1 - e))
        m = Image.new("L", (W, H))
        ImageDraw.Draw(m).polygon([(0, 0), (W * .56, 0), (W * .44, H), (0, H)] if side == 0 else [(W * .56, 0), (W, 0), (W, H), (W * .44, H)], fill=255)
        lay = Image.new("RGB", (W, H), dim(c, .5))
        lay.paste(im, (off, 0))
        out.paste(lay, (0, 0), m)
    g, r = Glow(), random.Random(k // 2)
    if k > 5:
        bolt(g, W * .56, -10, W * .44, H + 10, (150, 190, 255), r, 13, 30)
        bolt(g, W * .56, -10, W * .44, H + 10, (255, 170, 80), r, 6, 46)
    out = g.merge(out)
    d = ImageDraw.Draw(out)
    for side, (n, c, el) in enumerate(((a, RED, AURA[la][0]), (b, BLUE, AURA[lb][0]))):
        s = 1 if side else -1
        x = s * W * (1 - fx.ease_out(fx.prog(k, 6, 8)))
        y = 474 if side == 0 else 52
        q = [(0, y), (520, y - 10), (492, y + 88), (0, y + 98)] if side == 0 else [(468, y - 10), (W, y), (W, y + 98), (440, y + 88)]
        d.polygon([(px + x, py) for px, py in q], fill=(12, 8, 16))
        d.polygon([(px + x, py + (6 if j < 2 else -6)) for j, (px, py) in enumerate(q)], fill=c)
        im = word(n, 52, (255, 255, 255), slant=.12)
        z = min(1, 440 / im.width)
        stamp(out, im, x + (246 if side == 0 else W - 246), y + 36, z)
        stamp(out, word(("홍 코너" if side == 0 else "청 코너") + f" · {el}의 기운", 24, (255, 236, 160)), x + (246 if side == 0 else W - 246), y + 76)
    if k > 12:
        stamp(out, word("VS", 190, YEL, out=(232, 38, 40), rot=7), W / 2, H / 2, 3.2 - 2.2 * fx.ease_out(fx.prog(k, 12, 6)))
    if 17 <= k < 21:
        out = punch(split(out, 9), W / 2, H / 2, .06, k)
    if k >= VS_N - 4:
        out = Image.blend(out, Image.new("RGB", (W, H), (255, 255, 255)), (k - VS_N + 5) / 5)
    return out


def _bars(fr, names, hp, show, i):
    d = ImageDraw.Draw(fr)
    for k, (n, c) in enumerate(zip(names, (RED, BLUE))):
        x0, x1 = (24, 424) if k == 0 else (536, 936)
        d.polygon([(x0 - 5, 24), (x1 + 5, 24), (x1 - 9, 58), (x0 - 19, 58)], fill=(10, 8, 14))
        for v, col in ((show[k], (255, 236, 150)), (hp[k], c if hp[k] > .3 or i % 8 < 4 else (255, 120, 30))):
            if v > .005:
                w = (x1 - x0) * v
                a, b = (x1 - w, x1) if k == 0 else (x0, x0 + w)
                d.polygon([(a, 29), (b, 29), (b - 12, 53), (a - 12, 53)], fill=col)
                d.polygon([(a - 1, 31), (b - 1, 31), (b - 4, 37), (a - 4, 37)], fill=tuple(min(255, q + 90) for q in col))
        im = word(n, 27, (255, 255, 255))
        fr.paste(im, (x0 - 22, 54) if k == 0 else (x1 - im.width + 14, 54), im)
    stamp(fr, word("VS", 40, YEL, rot=6), W / 2, 42)


TRICK = ("spin720", "spin", "super", "knee", "rise")


def _frames(nxt, tl, hits, hp, a, b, win, end, fin, look):
    """nxt() → 다음 3D 장면 (그림, 화면 속 위치들). 맨 앞 두 장은 홍·청 얼굴"""
    names, tag = (a, b), word("제주 파이트 나이트", 19, (255, 236, 180))
    show, prev, hist = [1.0, 1.0], None, []
    w_name, w_col, foe = names[win], (RED, BLUE)[win], 1 - win
    glow_c = [AURA[n][1] for n in look]
    fa, fb = nxt()[0], nxt()[0]
    parts = fx.confetti(130, W, H, seed=3)
    combo = (0, 0, -9)     # 때린 쪽, 연속 수, 때
    done = set()
    for i, (t, kind) in enumerate(tl):
        rt = i / FPS
        if kind == "vs":
            yield versus(fa, fb, a, b, *look, VS_N - 8 if i == 0 else i)   # 첫 장면 = 표지. 결과는 안 보이게
            continue
        fr, p = nxt()
        ts = t % 1000
        cur = [x for x in hp if x[0] <= ts][-1][1:]
        show = [max(c, s - .022) for c, s in zip(cur, show)]
        if kind == "face":   # 필살기 컷인
            k = sum(1 for j in range(max(0, i - 44), i + 1) if tl[j][1] == "face")
            c, g, el = glow_c[win], Glow(), AURA[look[win]]
            fr = ImageChops.screen(fr, Image.new("RGB", (W, H), dim(c, .16 + .06 * math.sin(k))))
            for j in range(80):
                q = random.Random(j * 13)
                v = (rt * q.uniform(1.0, 2.0) + q.random()) % 1
                x = q.choice((q.uniform(-20, 250), q.uniform(W - 250, W + 20)))
                g.dot(x, H - v * H * 1.1, q.uniform(12, 42) * (1 - v), dim(hot(c, .5 * (1 - v) ** 2), .95 * (1 - v)))
            r = random.Random(k // 2)
            if el[2] == "bolt" or k % 7 < 3:
                for _ in range(3):
                    x = r.choice((r.uniform(0, 250), r.uniform(W - 250, W)))
                    bolt(g, x, 60, x + r.uniform(-90, 90), H - 110, hot(c, .2), r, 6, 34)
            fr = g.merge(fr)
            lines(fr, W * .5, H * .46, i // 2, hot(c, .8), 300, 90, 235, 1.5)
            d = ImageDraw.Draw(fr)
            e = max(0, 1 - k / 5)
            for y0, y1, s in ((0, 104, -1), (H - 150, H, 1)):
                off = s * 220 * e
                d.polygon([(0, y0 + off - (30 if s > 0 else 0)), (W, y0 + off), (W, y1 + off - (28 if s < 0 else 0)), (0, y1 + off)], fill=(12, 8, 16))
                d.line([(0, (y1 if s < 0 else y0 - 30) + off), (W, (y1 - 28 if s < 0 else y0) + off)], fill=c, width=6)
            stamp(fr, word(w_name, 44, YEL), W * .5, 46 - 120 * e)
            title = word(f"{el[0]} {MOVES[fin]}" if end == "KO" else "이대로 끝낸다!!", 78, c, (255, 255, 255), (12, 8, 16), slant=.18)
            stamp(fr, title, W * .5 + 700 * max(0, 1 - k / 6) + math.sin(k * 2.4) * 4, H - 76, min(1, (W - 40) / title.width) * (1 + .025 * math.sin(k)))
            if k <= 2:
                fr = Image.blend(fr, Image.new("RGB", (W, H), (255, 255, 255)), .85 - .3 * k)
            elif k in (7, 8, 9):
                fr = punch(split(fr, 8), W / 2, H / 2, .05, k)
            prev, hist = None, []
            yield fr
            continue
        if kind in ("again", "boom"):   # 다른 각도로 다시
            j = next(q for q in range(i, -1, -1) if tl[q][1] != kind)
            k, hx, hy = i - j, p[foe * 2], p[foe * 2 + 1]
            g, last = Glow(), dict(kind=fin, who=win)
            hist = (hist if k > 1 or kind == "boom" else []) + [p]
            fr = focus(fr, (hx + p[win * 2]) / 2, (hy + p[win * 2 + 1]) / 2 + 60, .72)
            aura(g, p, win, look[win], rt, 1.2)
            trails(g, hist[-7:], last, glow_c[win])
            if kind == "again":
                fr = g.merge(fr)
                lines(fr, hx, hy, i // 2, hot(glow_c[win], .7), 260, 60, 190)
            else:
                blast(g, hx, hy, (k - 1) * .045, glow_c[win], i // 5, 1.5)
                fr = punch(split(g.merge(fr), 12), hx, hy, .16 - .03 * k, i)
                if k == 1:
                    fr = impact(fr, False)
                lines(fr, hx, hy, k, (255, 255, 255), 170, 100, 255, 1.5)
                burst(fr, hx, hy, 130 - 12 * k, k, hot(glow_c[win], .1))
                stamp(fr, word("퍼억!!" if t // 1000 == 2 else "콰직!!", 118, YEL, out=(232, 38, 40), rot=-9 if t // 1000 == 2 else 9), W * (.27 if hx > W / 2 else .73), 170, 1.5 - .1 * k)
            fr.paste((12, 8, 16), (0, 0), dots())
            yield fr
            continue
        # ---- 빛 효과 (사람 위에 더함)
        g, u = Glow(), t - T
        hist = (hist + [p])[-7:]
        trick = next((h for h in hits if h["kind"] in TRICK and -.75 < t - h["t"] < .02), None)
        dark = 0
        if t < 1.75:      # 등장: 둘 다 기운을 뿜음
            for w in (0, 1):
                aura(g, p, w, look[w], rt, .8 * min(1, (1.75 - t) / .3))
        elif kind == "go" or trick:
            w = win if kind == "go" else trick["who"]
            dark = .62 if kind == "go" else .34
            aura(g, p, w, look[w], rt, 1.25 if kind == "go" else .7)
        elif end == "KO" and u >= .75:
            aura(g, p, win, look[win], rt, min(1, (u - .75) / .5))
        zoom = (0, 0, 0)
        for h in hits:
            v = t - h["t"]
            if -.17 < v < (1.0 if h["kind"] == "rush" else .07) and not (h["t"] >= T - .01 and kind == "slow"):
                trails(g, hist, h, glow_c[h["who"]])
            if h["t"] >= T - .01 or not h["land"] or not 0 <= v < 1.1:
                continue
            f, body = 1 - h["who"], h["kind"] in ("body", "low")
            x, y = (p[f * 2], p[f * 2 + 1]) if not body else (p[f * 2 + 4], p[f * 2 + 5] + (90 if h["kind"] == "low" else -40))
            x -= 34 if f else -34
            if h["kind"] == "rush":
                if v < .95:
                    n = int(v / .1)
                    q = random.Random(n)
                    blast(g, x + q.uniform(-40, 40), y + q.uniform(-20, 120), v % .1 * 2, glow_c[h["who"]], n, .7)
                    zoom = (x, y, .03)
            else:
                size = 1.25 if h["kind"] in TRICK else .85
                blast(g, x, y, v, glow_c[h["who"]], int(h["t"] * 99), size)
                if v < .16:
                    zoom = (x, y, (.10 if h["kind"] in TRICK else .055) * (1 - v / .16))
        if dark:
            q = (win if kind == "go" else trick["who"]) * 2
            fr = focus(fr, p[q + 4], p[q + 5] - 40, dark)
        if kind in ("hit", "slow"):
            blast(g, p[foe * 2] - (30 if foe else -30), p[foe * 2 + 1], .02 if kind == "hit" else u * .8, glow_c[win], 77, 1.9)
        if u > 1.0 and end != "SUB" or u > 1.5:
            works(g, u - 1.0)
        fr = g.merge(fr)
        if zoom[2]:
            fr = punch(fr, *zoom, i)
            if zoom[2] > .05:
                fr = split(fr, int(zoom[2] * 90))
        # ---- 만화 효과
        if trick:   # 잔상 + 집중선
            if prev is not None:
                fr = ImageChops.lighter(fr, Image.blend(Image.new("RGB", (W, H)), prev, .45))
            q = p[trick["who"] * 2 + 4:][:2]
            lines(fr, q[0], q[1], i // 2, hot(glow_c[trick["who"]], .7), 250, 46, 170)
            if t - trick["t"] < -.12:
                stamp(fr, word({"spin720": "휘리릭~", "spin": "휘릭!", "rise": "우오오!"}.get(trick["kind"], "슈웅!"), 62, hot(glow_c[trick["who"]], .45), rot=10), W * (.24 if trick["who"] else .76), 190, 1 + .06 * math.sin(i))
        prev = fr.copy() if trick else None
        for n, h in enumerate(hits):
            v = t - h["t"]
            f = 1 - h["who"]
            last = h["t"] >= T - .01
            long = .95 if h["kind"] == "rush" else .34
            if v >= 0 and h["land"] and n not in done:   # 콤보 세기
                done.add(n)
                k = 7 if h["kind"] == "rush" else 1
                combo = (h["who"], combo[1] + k if combo[0] == h["who"] and h["t"] - combo[2] < .8 else k, h["t"])
            if last or not -.001 <= v < long:
                continue
            hx, hy = (p[f * 2], p[f * 2 + 1]) if h["kind"] not in ("body", "low") else (p[f * 2 + 4], p[f * 2 + 5] - (40 if h["kind"] == "body" else -90))
            side = 1 if f else -1
            hx -= side * 38
            if h["land"]:
                if h["kind"] == "rush":
                    r = random.Random(i // 2 * 31)
                    lines(fr, hx, hy + 40, i // 2, (255, 255, 255), 210, 60, 220)
                    burst(fr, hx + r.uniform(-46, 46), hy + r.uniform(-20, 110), 58, i // 2)
                    stamp(fr, word(SOUND["rush"], 74, YEL, out=(232, 38, 40), rot=side * -7), W / 2 + r.uniform(-7, 7), 168 + r.uniform(-6, 6), min(1.05, .4 + v * 4))
                else:
                    if v < .11:
                        lines(fr, hx, hy, n * 9 + i // 2, (255, 255, 255), 170, 60, 240)
                        burst(fr, hx, hy, (104 if h["kind"] in TRICK else 78) - 200 * v, n)
                    s = 1.7 - .7 * min(1, v / .07)
                    stamp(fr, word(SOUND.get(h["kind"], "콰앙!"), 92 if h["kind"] not in SOUND else 74, YEL if n % 2 else (255, 255, 255), out=(232, 38, 40), rot=side * 12), hx - side * 120, max(170, hy - 86), s, min(1, (long - v) / .1))
            else:
                stamp(fr, word("막았다!" if h["kind"] not in ("jab", "cross") else "휙!", 52, (170, 224, 255), rot=side * -8), hx + side * 40, max(160, hy - 80), 1, min(1, (long - v) / .1))
        if combo[1] > 1 and 0 <= t - combo[2] < 1.0 and u < 0 and kind != "go" and not trick:
            v = t - combo[2]
            num = combo[1] if combo[1] < 7 else max(2, min(combo[1], combo[1] - 6 + int(v / .13)))
            z = 1 + .5 * max(0, 1 - (v % .13 if combo[1] >= 7 and v < .9 else v) / .09)
            x = 128 if combo[0] == 0 else W - 128
            stamp(fr, word(str(num), 104, hot(glow_c[combo[0]], .25), (255, 255, 255), (12, 8, 16), rot=6), x - 48, 168, z, min(1, (1.0 - v) / .15))
            stamp(fr, word("콤보!", 42, YEL, rot=6), x + 48, 188, 1, min(1, (1.0 - v) / .15))
        if kind == "hit":
            k = i - next(j for j in range(i, -1, -1) if tl[j][1] != "hit")
            hx, hy = p[foe * 2] - (30 if foe else -30), p[foe * 2 + 1]
            fr = punch(fr, hx, hy, .10, i)
            if k in (1, 2, 4):
                fr = impact(fr, k == 4)
                lines(fr, hx, hy, k, (12, 8, 16) if k != 4 else (255, 255, 255), 130, 110, 255, 1.6)
            else:
                lines(fr, hx, hy, k, (255, 255, 255), 150, 100, 255, 1.4)
                burst(fr, hx, hy, 170, k)
            stamp(fr, word("콰아앙!!", 128, YEL, out=(232, 38, 40), rot=8), W * .5, 168, 1.5 - .07 * k)
        elif kind == "slow":
            lines(fr, p[foe * 2 + 4], p[foe * 2 + 5], i // 2, hot(glow_c[win], .75), 230, 60, 200)
            stamp(fr, word("콰아앙!!", 128, YEL, out=(232, 38, 40), rot=8), W * .5, 168, 1, max(0, 1 - u / .5))
        elif kind == "end" and end == "SUB" and .7 < u < 2.0:
            stamp(fr, word("탭!", 60, (150, 226, 255), rot=-12), W * (.76 if win == 0 else .24), 300 + 14 * (i % 4 < 2), 1 + .15 * (i % 6 < 3))
        if end != "KO" and 0 <= u < .16:
            fr = Image.blend(fr, Image.new("RGB", (W, H), (255, 255, 255)), 1 - u / .16)
        at = {"KO": 1.05, "SUB": .75, "DEC": .75}[end]
        if u >= at:   # 승부 결과
            v = u - at
            fx.draw_confetti(fr, parts, v, H)
            if v < .12:
                lines(fr, W / 2, 200, i, (255, 255, 255), 200, 90, 255, 1.4)
            y = 176 if end == "KO" else 76
            if v < .7:
                q = Glow()
                blast(q, W / 2, y, max(0, v - .12) * .6, (255, 170, 40), 9, 1.7)
                fr = q.merge(fr)
            big = {"KO": "K.O.!!", "SUB": "서브미션!!", "DEC": "판정승!!"}[end]
            z = 2.8 - 1.8 * fx.ease_out(min(1, v / .16)) + .03 * math.sin(rt * 9)
            stamp(fr, word(big, 158 if end == "KO" else 92, (255, 60, 44), (255, 255, 255), (12, 8, 16), rot=5 if end == "KO" else 2), W * .5, y, z)
            if .12 < v < .34:
                fr = punch(split(fr, 10), W / 2, y, .07 * (1 - (v - .12) / .22), i)
            e = fx.ease_out(fx.prog(v, .35, .3))
            if e > 0:
                d = ImageDraw.Draw(fr)
                x = W * (1 - e) * (1 if win else -1)
                d.polygon([(x - 20, H - 128), (x + W, H - 150), (x + W, H - 34), (x - 20, H - 14)], fill=(12, 8, 16))
                d.polygon([(x - 20, H - 120), (x + W, H - 142), (x + W, H - 42), (x - 20, H - 22)], fill=w_col)
                sh = (v * 900) % 2100 - 300   # 띠 위로 지나가는 빛
                if sh < W:
                    m = Image.new("L", (W, H))
                    ImageDraw.Draw(m).polygon([(sh, H - 142), (sh + 90, H - 142), (sh + 40, H - 20), (sh - 50, H - 20)], fill=95)
                    fr.paste((255, 255, 255), (0, 0), m)
                im = word(f"{w_name} 승리!", 66, (255, 255, 255), slant=.12)
                stamp(fr, im, W / 2 + x, H - 86, min(1, (W - 40) / im.width))
        fr.paste((12, 8, 16), (0, 0), dots())
        if t < 1.35:
            if t < T0 + .14:
                fr = Image.blend(Image.new("RGB", (W, H), (255, 255, 255)), fr, min(1, (t - T0) / .14 + .1))
            stamp(fr, word("준비…", 84, (255, 255, 255), out=(12, 8, 16)), W / 2, 220, 1, fx.prog(t, T0 + .1, .12) * min(1, (1.35 - t) / .06))
        elif t < 1.82:
            v = t - 1.35
            if v < .1:
                lines(fr, W / 2, 230, i, (255, 255, 255), 230, 90, 255, 1.4)
            stamp(fr, word("파이트!!", 142, YEL, out=(232, 38, 40), rot=5), W / 2, 230, 2.0 - 1.0 * fx.ease_out(v / .12), min(1, (1.82 - t) / .12))
        if u < at:
            _bars(fr, names, cur, show, i)
        fr.paste(tag, (W // 2 - tag.width // 2, H - 34), tag)
        yield fr


def _ask(a, b, times, **kw):
    return json.dumps(dict(dict(hits=[], end="DEC", win=0), men=[{**MEN[a][2], "color": [.90, .06, .07]}, {**MEN[b][2], "color": [.05, .20, .88]}], at=T, times=times, w=W, h=H, **kw))


def poster(a, b) -> bytes:
    """베팅 글에 붙는 VS 그림"""
    with tempfile.TemporaryFile() as f:
        f.write(_ask(a, b, [4000.0, 5000.0], ss=1 if SLOW else 2).encode())
        f.seek(0)
        p = subprocess.run([os.path.join(HERE, "fx3d", "fight")], stdin=f, capture_output=True, timeout=60)
    n = W * H * 4
    if len(p.stdout) < n * 2:
        raise RuntimeError("fight3d")
    fa, fb = (Image.frombytes("RGB", (W, H), p.stdout[k * n:(k + 1) * n], "raw", "BGRX") for k in (0, 1))
    out = io.BytesIO()
    versus(fa, fb, a, b, a, b, VS_N - 8).save(out, "JPEG", quality=92)
    return out.getvalue()


def _sound(tl, hits, end, path):
    """장면에 맞춘 소리"""
    import fx_bac
    at = lambda s: next((i for i, (t, k) in enumerate(tl) if t < 1000 and k not in ("vs", "face") and t >= s - .001), len(tl)) / FPS
    first = lambda kind: next((i for i, (_, k) in enumerate(tl) if k == kind), len(tl)) / FPS
    dur = len(tl) / FPS
    ev = [(0, "f_crowd", .16), (.2, "f_whoosh", .6), (.4, "f_slam", .9), (at(1.35), "f_bell", .55), (first("face") - .1, "f_slam", .8), (first("face") + .1, "f_charge", .6)]
    for h in hits:
        if h["t"] >= T - .01:
            continue
        x = at(h["t"])
        ev.append((x - .2, "f_whoosh", .5))
        if h["kind"] == "rush":
            ev += [(x + .1 * k, "f_hit", .6 + .08 * (k % 3)) for k in range(9)]
        else:
            ev.append((x, ("f_heavy" if h["kind"] in TRICK + ("high", "upper") else "f_hit") if h["land"] else "f_block", .9 if h["land"] else .6))
    if end == "KO":
        ev += [(at(T - .4), "f_whoosh", .9), (at(T), "f_ko", 1.0)] + [(i / FPS, "f_heavy", 1.0) for i, (_, k) in enumerate(tl) if k == "boom" and tl[i - 1][1] != "boom"]
        ev.append((at(T + .85), "f_slam", .7))
    res = at(T + (1.05 if end == "KO" else .75))
    ev += [(res + .12, "f_slam", 1.0), (res - .1, "f_roar", .6), (res + .2, "f_bell", .4)]
    fx_bac._mix([(max(0, x), n, v) for x, n, v in ev], dur, path)


def video(a, b, win, end, seed, look=None) -> bytes:
    """a=홍(왼쪽) b=청(오른쪽) 선수 이름, win 0/1, end KO|SUB|DEC"""
    hits, fin = plan(win, end, seed)
    hp, tl = health(hits, win, end), timeline(end)
    look = tuple(look or (a, b))  # 1:1 대결은 멤버 이름 + 고른 선수 모습
    times = [4000.0, 5000.0] + [t for t, k in tl if k != "vs"]
    with tempfile.TemporaryDirectory() as td:
        out, src, wav = os.path.join(td, "p.mp4"), os.path.join(td, "in.json"), os.path.join(td, "a.wav")
        with open(src, "w") as f:
            f.write(_ask(*look, times, hits=hits, end=end, win=win, ss=1 if SLOW else 1.5))
        _sound(tl, hits, end, wav)
        with open(src) as f:
            p = subprocess.Popen([os.path.join(HERE, "fx3d", "fight")], stdin=f, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        q = subprocess.Popen([fx.FFMPEG, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-i", wav,
                              "-vf", "tpad=stop_mode=clone:stop_duration=20", "-c:v", "libx264", "-preset", "veryfast" if SLOW else "fast", "-crf", "28", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "96k",
                              "-movflags", "+faststart", out], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL)
        where, got = [], threading.Condition()

        def listen():
            for ln in p.stderr:
                try:
                    v = [float(x) for x in ln.split()]
                except ValueError:
                    continue
                if len(v) == 24:
                    with got:
                        where.append(v)
                        got.notify_all()
            with got:
                where.extend([[W / 2, H / 2] * 12] * (len(times) + 9))
                got.notify_all()
        threading.Thread(target=listen, daemon=True).start()
        size, count = W * H * 4, iter(range(10 ** 6))

        def nxt():
            i, buf = next(count), p.stdout.read(size)
            if len(buf) < size:
                raise RuntimeError("fight3d")
            with got:
                got.wait_for(lambda: len(where) > i, 20)
            return Image.frombytes("RGB", (W, H), buf, "raw", "BGRX"), where[i]
        kill = threading.Timer(240, lambda: [x.kill() for x in (p, q) if x.poll() is None])
        kill.start()
        try:
            for fr in _frames(nxt, tl, hits, hp, a, b, win, end, fin, look):
                q.stdin.write(fr.tobytes())
            q.stdin.close()
            if q.wait(60) or p.wait(10):
                raise RuntimeError("fight video")
        finally:
            kill.cancel()
            for x in (p, q):
                if x.poll() is None:
                    x.kill()
        with open(out, "rb") as f:
            return f.read()
