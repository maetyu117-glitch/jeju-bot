"""랜덤박스 영상: 입체 상자가 흔들리고 → 틈으로 빛이 새고 → 뚜껑이 날아가며 물건이 솟음. 결과는 부르는 쪽에서 정해져 들어옴."""
import functools
import io
import math
import os
import random

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter, ImageOps

import fx
from fx_misc import GOLD, WHITE, _coins, _rays, _w
from fx_park import BASE, FPS, H, W, _add, _glow, encode, spread
from fx_power import _stamp

POP, LEN = 2.75, 5.6           # 뚜껑이 열리는 때 / 전체 길이(초)
TEN_AT, TEN_GAP = 2.2, .22     # 10개: 첫 카드 / 카드 사이
TEN_END = TEN_AT + TEN_GAP * 10 + .5
S = 360                        # 상자 겉면 그림 크기
GLOW = ((150, 160, 180), (110, 200, 255), (90, 255, 150), (190, 110, 255), (255, 170, 40))  # 등급 빛깔
EDGE = ((120, 124, 140), (90, 170, 230), (60, 210, 120), (170, 90, 250), (255, 190, 50))
RANK = ("꽝", "획득", "당첨!", "대박!!", "전설!!!")
SKIN = {"나무": ((150, 92, 46), (98, 56, 26), (66, 66, 74), (170, 172, 184)), "은": ((188, 198, 214), (120, 132, 154), (70, 92, 150), (150, 190, 255)),
        "황금": ((246, 190, 66), (190, 118, 22), (150, 24, 36), (255, 236, 150))}


# ---------------------------------------------------------------- 상자 (면마다 그림을 입혀 원근으로 놓음)
@functools.lru_cache(16)
def _face(tier, part):
    """part: side(몸통 옆) · front(몸통 앞) · lid(뚜껑 옆) · top(윗면) · in(안쪽)"""
    a, b, band, stud = SKIN[tier]
    r = np.random.RandomState(hash((tier == "은", tier == "황금", part == "top")) % 1000)
    y, x = np.mgrid[0:S, 0:S].astype(np.float32) / S
    if tier == "나무":
        n = 5
        g = .5 + .5 * np.sin((y * 90 + 4 * np.sin(x * 5 + np.floor(y * n) * 2.1) + np.floor(y * n) * 7))
        k = np.clip(.35 + .45 * g + r.rand(S, S) * .18, 0, 1) * np.where((y * n) % 1 < .045, .35, 1)
    else:
        k = np.clip(.80 - .55 * y + .30 * np.exp(-((x + y * .5 - .62) / .10) ** 2) + r.rand(S, S) * .03, 0, 1.15)
    im = Image.fromarray(np.clip(np.array(b, np.float32) + (np.array(a, np.float32) - np.array(b, np.float32)) * k[..., None] * 1.05, 0, 255).astype(np.uint8))
    d, t = ImageDraw.Draw(im), 34
    dark = tuple(int(c * .45) for c in band)
    if part == "in":
        return Image.new("RGB", (S, S), (30, 16, 10))
    bars = [(0, 0, S, t), (0, S - t, S, S), (0, 0, t, S), (S - t, 0, S, S)] + ([(S // 2 - 26, 0, S // 2 + 26, S)] if part in ("front", "top", "lid") else [])
    for q in bars:
        d.rectangle(q, fill=band, outline=dark, width=4)
        d.line((q[0] + 5, q[1] + 6, q[2] - 5, q[1] + 6), fill=tuple(min(255, int(c * 1.5 + 25)) for c in band), width=3)
    for u in (17, S // 2, S - 17):
        for v in (17, S // 2, S - 17):
            if (u, v) == (S // 2, S // 2) and part != "top":
                continue
            d.ellipse((u - 8, v - 8, u + 8, v + 8), fill=tuple(int(c * .55) for c in stud))
            d.ellipse((u - 7, v - 8, u + 5, v + 4), fill=stud)
    if part == "front":  # 자물쇠와 물음표
        d.rounded_rectangle((S / 2 - 62, S * .20, S / 2 + 62, S * .80), 22, fill=dark)
        d.rounded_rectangle((S / 2 - 54, S * .22, S / 2 + 54, S * .78), 18, fill=(255, 214, 92) if tier != "은" else (232, 240, 255))
        d.text((S / 2, S * .5), "?", font=fx.ko(150), fill=(120, 52, 8) if tier != "은" else (50, 70, 130), anchor="mm")
    return im


def _coef(dst, w, h):
    """네 점 → 원근 변환 계수"""
    m, v = [], []
    for (X, Y), (u, t) in zip(dst, ((0, 0), (w, 0), (w, h), (0, h))):
        m += [[X, Y, 1, 0, 0, 0, -u * X, -u * Y], [0, 0, 0, X, Y, 1, -t * X, -t * Y]]
        v += [u, t]
    return np.linalg.solve(np.array(m, float), np.array(v, float))


def _rot(p, yaw, pitch, roll):
    x, y, z = p
    c, s = math.cos(roll), math.sin(roll); x, y = x * c - y * s, x * s + y * c
    c, s = math.cos(yaw), math.sin(yaw); x, z = x * c + z * s, -x * s + z * c
    c, s = math.cos(pitch), math.sin(pitch); y, z = y * c - z * s, y * s + z * c
    return x, y, z


def _cube(fr, tier, size, cx, cy, yaw, pitch, roll=0.0, box=(-1, 1, -.62, .62, -1, 1), lid=False, spin=None, hole=False, light=1.0, sq=1.0, cam=.42):
    """육면체 하나. box = (x0,x1,y0,y1,z0,z1), y 는 아래가 +. spin = 따로 도는 뚜껑(중심, yaw, pitch, roll, 옮김)"""
    x0, x1, y0, y1, z0, z1 = box
    P = [(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]
    if spin:
        c, a, b, g, mv = spin
        P = [tuple(q + e + m for q, e, m in zip(_rot(tuple(i - e for i, e in zip(p, c)), a, b, g), c, mv)) for p in P]
    R = [_rot(p, yaw, pitch, roll) for p in P]
    if min(1 + cam * p[2] * .5 for p in R) < .3:  # 화면 앞을 지나쳐 나감
        return
    at = [(cx + size * x / (1 + cam * z * .5), cy + size * y * sq / (1 + cam * z * .5)) for x, y, z in R]
    side = "lid" if lid else "side"
    F = [((0, 4, 6, 2), "lid" if lid else "front", (0, 0, -1)), ((4, 5, 7, 6), side, (1, 0, 0)), ((1, 0, 2, 3), side, (-1, 0, 0)), ((5, 1, 3, 7), side, (0, 0, 1)), ((1, 5, 4, 0), "in" if hole else "top", (0, -1, 0)), ((2, 6, 7, 3), "in" if lid else "top", (0, 1, 0))]
    for idx, part, nm in sorted(F, key=lambda f: -sum(R[i][2] for i in f[0])):
        q = [at[i] for i in idx]
        area = sum(q[i][0] * q[(i + 1) % 4][1] - q[(i + 1) % 4][0] * q[i][1] for i in range(4))
        if area <= 60:
            continue
        if spin:
            nm = _rot(nm, *spin[1:4])
        nx, ny, nz = _rot(nm, yaw, pitch, roll)
        k = max(.32, min(1.25, .62 + .42 * (-.35 * nx - .62 * ny - .70 * nz))) * light
        bx = [max(0, int(min(p[0] for p in q)) - 1), max(0, int(min(p[1] for p in q)) - 1), min(W, int(max(p[0] for p in q)) + 2), min(H, int(max(p[1] for p in q)) + 2)]
        if bx[2] <= bx[0] or bx[3] <= bx[1]:
            continue
        w, h = bx[2] - bx[0], bx[3] - bx[1]
        loc = [(px - bx[0], py - bx[1]) for px, py in q]
        try:
            t = _face(tier, part).transform((w, h), Image.PERSPECTIVE, tuple(_coef(loc, S, S)), Image.BICUBIC)
        except np.linalg.LinAlgError:
            continue
        m = Image.new("L", (w * 2, h * 2), 0)
        ImageDraw.Draw(m).polygon([(a * 2, b * 2) for a, b in loc], fill=255)
        fr.paste(ImageEnhance.Brightness(t).enhance(k), (bx[0], bx[1]), m.resize((w, h), Image.BILINEAR))


def _chest(fr, tier, size, cx, cy, yaw, pitch=.42, roll=0.0, gap=0.0, lid=None, sq=1.0, body=True, light=1.0, opened=False):
    """몸통 + 뚜껑. gap = 뚜껑이 들린 만큼, lid = 날아간 뚜껑 (dx,dy,dz,yaw,pitch,roll)"""
    if body:
        _cube(fr, tier, size, cx, cy, yaw, pitch, roll, (-1, 1, -.35, .72, -1, 1), hole=opened or gap > .02, sq=sq, light=light)
    if not opened:
        L = (-1.07, 1.07, -.74, -.35, -1.07, 1.07)
        dx, dy, dz, a, b, g = lid or (0, -gap, 0, 0, 0, 0)
        _cube(fr, tier, size, cx, cy, yaw, pitch, roll, L, lid=True, spin=((0, -.55, 0), a, b, g, (dx, dy, dz)), sq=sq, light=light)


@functools.lru_cache(4)
def _room(tier):
    """바닥이 있는 어두운 무대."""
    c = {"나무": ((86, 58, 34), (18, 12, 14)), "은": ((44, 62, 104), (8, 10, 24)), "황금": ((112, 30, 40), (22, 6, 14))}[tier]
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    r = np.clip(np.hypot((x - W / 2) / W, (y - H * .5) / H * .8) * 1.7, 0, 1)[..., None]
    a = np.array(c[0]) * (1 - r) + np.array(c[1]) * r
    fl = np.clip((y - H * .70) / (H * .30), 0, 1)[..., None]
    a = a * (1 - .35 * fl) + fl * np.array(c[0]) * .55 * np.exp(-((x - W / 2) / 330) ** 2)[..., None]
    return Image.fromarray(np.clip(a + np.random.RandomState(1).rand(H, W, 1) * 4, 0, 255).astype(np.uint8))


@functools.lru_cache(2)
def _dark():
    m = Image.new("L", (520, 120), 0)
    ImageDraw.Draw(m).ellipse((50, 30, 470, 90), fill=190)
    return m.filter(ImageFilter.GaussianBlur(16))


def _shade(fr, cx, cy, k=1.0):
    m = _dark().resize((max(4, int(520 * k)), max(4, int(120 * k))))
    fr.paste((6, 4, 8), (int(cx - m.width / 2), int(cy - m.height / 2)), m)


# ---------------------------------------------------------------- 상품 카드
def _pic(name, w, h):
    t = os.path.join(BASE, "toon", name + "_bg.jpg")
    if os.path.exists(t):
        im = Image.open(t).convert("RGB")
        f = Image.open(os.path.join(BASE, "toon", name + "_fg.png")).convert("RGBA").resize(im.size)
        im.paste(f, (0, 0), f)
    else:
        im = Image.open(os.path.join(BASE, name + ".jpg")).convert("RGB")
    return ImageOps.fit(im, (w, h), Image.LANCZOS, centering=(.86 if w < 300 and os.path.exists(os.path.join(BASE, "dino", "film", name + ".mp4")) else .5, .5))  # 작은 카드에서는 공룡 머리 쪽을 보여 줌


@functools.lru_cache(64)
def _prize(name, item, g, w=430, h=312):
    """물건 사진 카드, 또는 금화 카드."""
    im = Image.new("RGBA", (w, h))
    d = ImageDraw.Draw(im)
    e = max(5, w // 48)
    d.rounded_rectangle((0, 0, w - 1, h - 1), w // 16, fill=EDGE[g])
    d.rounded_rectangle((e // 2, e // 2, w - 1 - e // 2, h - 1 - e // 2), w // 17, fill=tuple(min(255, c + 70) for c in EDGE[g]))
    iw, ih = w - e * 2, h - e * 2
    if item:
        p = _pic(name, iw, ih)
    else:
        yy, xx = np.mgrid[0:ih, 0:iw].astype(np.float32)
        r = np.clip(np.hypot((xx - iw / 2) / iw, (yy - ih / 2) / ih) * 1.4, 0, 1)[..., None]
        a, b = (((74, 78, 92), (30, 32, 42)) if g == 0 else ((150, 96, 24), (44, 22, 10)))
        p = Image.fromarray((np.array(a) * (1 - r) + np.array(b) * r).astype(np.uint8))
        if g:
            rr, cs = random.Random(3), _coins()
            for i in range(26):
                q = int(w * rr.uniform(.13, .18))
                c = cs[rr.randrange(8)].resize((q, q))
                p.paste(c, (int(rr.gauss(iw / 2, iw * .23) - q / 2), int(ih * rr.uniform(.56, .86) - q / 2)), c)
    m = Image.new("L", (iw, ih), 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, iw - 1, ih - 1), w // 20, fill=255)
    im.paste(p, (e, e), m)
    if item or w < 300 and g:  # 이름표
        bh = int(h * .22)
        bar = Image.new("RGBA", (iw, bh), (8, 6, 12, 205))
        im.paste(bar.convert("RGB"), (e, h - e - bh), ImageChops.multiply(bar.getchannel("A"), m.crop((0, ih - bh, iw, ih))))
        f = fx.ko(int(bh * .60))
        while d.textlength(name, font=f) > iw - 14:
            f = fx.ko(f.size - 1)
        d.text((w / 2, h - e - bh / 2), name, font=f, fill=(255, 246, 224), anchor="mm")
    else:
        f = fx.ko(int(h * (.42 if g == 0 else .24)))
        while d.textlength(name, font=f) > iw - 30:
            f = fx.ko(f.size - 2)
        d.text((w / 2, h * (.46 if g == 0 else .34)), name, font=f, fill=(210, 214, 226) if g == 0 else (255, 236, 150), anchor="mm", stroke_width=5, stroke_fill=(20, 12, 10))
    return im


def _shake(t):
    """흔들림 세기: 세 번, 갈수록 세게"""
    for a, b, k in ((.55, .95, .35), (1.15, 1.6, .65), (1.8, POP, 1.0)):
        if a <= t < b:
            return k * (math.sin((t - a) / (b - a) * math.pi) ** .5 if b != POP else min(1, (t - a) / .3))
    return 0.0


def _lead(fr, tier, t, hint, cy, i):
    """뚜껑이 열리기 전까지: 떨어짐 → 흔들림 → 틈으로 빛"""
    k = _shake(t)
    drop = 0 if t > .35 else -(1 - (t / .35) ** 2) * 420
    sq = 1 - .16 * math.exp(-max(0, t - .35) * 12) if t > .35 else 1.06
    lit = 0 if t < .55 else min(1, (t - .55) / 2.0)
    col = tuple(int(255 + (c - 255) * min(1, max(0, t - 1.7) / .7)) for c in hint)  # 흰 빛 → 등급 빛깔
    _shade(fr, W / 2, cy + 150, 1 + drop / 900)
    if lit:
        _add(fr, _glow(760, col, .10 + .45 * lit * (k + .25)), W / 2, cy - 40)
    jx, jy, rl = 9 * k * math.sin(i * 2.4), -10 * k * abs(math.sin(i * 1.9)), .07 * k * math.sin(i * 2.1)
    gap = .11 * k * (.5 + .5 * math.sin(i * 1.7)) * (t > 1.1)
    _chest(fr, tier, 150, W / 2 + jx, cy + drop + jy, .55 + .05 * k * math.sin(i * 1.3), roll=rl, gap=gap, sq=sq)
    if gap > .015:
        _add(fr, _glow(420, col, min(1, gap * 9)).resize((640, 150)), W / 2 + jx, cy - 62 + jy)


def _burst(fr, t, col, cy, g):
    """뚜껑이 날아간 순간의 섬광·빛줄기"""
    p = t - POP
    fl = math.exp(-p * 7)
    out = ImageChops.screen(fr, _rays(W / 2, cy - 90, p * .5, col, (.12 + .10 * g) + .55 * fl, 12 + g * 2))
    if fl > .03:
        out = Image.blend(out, Image.new("RGB", (W, H), (255, 252, 240)), min(.92, fl * (.45 + .13 * g)))
    return out


def one(tier, name, item, g) -> bytes:
    """상자 하나 열기."""
    room, cy, col = _room(tier), H * .60, GLOW[g]
    card = _prize(name, item, g)
    word = _w("다음 기회에…" if g == 0 else RANK[g], (62, 76, 84, 92, 96)[g], WHITE if g < 2 else GOLD)
    cs, r = _coins(), random.Random(7)
    bits = [(r.uniform(-1, 1), r.uniform(.6, 1.5), r.uniform(.6, 1.1), r.randrange(8), r.uniform(0, .25)) for _ in range((0, 10, 34, 70, 130)[g])]
    conf = [(r.uniform(0, W), r.uniform(-H, 0), r.uniform(150, 330), r.uniform(0, 6), r.choice(((255, 90, 90), (255, 210, 70), (90, 210, 255), (130, 255, 140), (240, 130, 255)))) for _ in range((0, 0, 40, 110, 200)[g])]

    def frames(idx):
        for i in idx:
            t = i / FPS if i else .5
            fr = room.copy()
            if t < POP:
                _lead(fr, tier, t, col, cy, i)
                if 1.8 < t:
                    s = 1 + .06 * (t - 1.8)
                    fr = fr.resize((int(W * s), int(H * s))).crop((int(W * (s - 1) / 2), int(H * (s - 1) / 2), int(W * (s - 1) / 2) + W, int(H * (s - 1) / 2) + H))
            else:
                p = t - POP
                fr = _burst(fr, t, col, cy, g)
                _shade(fr, W / 2, cy + 150)
                dn = 70 * fx.ease_out(min(1, p / .5))
                if p < .9:
                    _chest(fr, tier, 150, W / 2, cy + dn, .55, lid=(1.7 * p * 2, -4.2 * p * 2 + 3.4 * p * p, -.6 * p, p * 5, p * 7, p * 3), body=False)
                _chest(fr, tier, 150, W / 2, cy + dn, .55, opened=True)
                _add(fr, _glow(620, col, .30 + .12 * g + .5 * math.exp(-p * 5)), W / 2, cy - 40 + dn)
                for vx, vy, s, f, st in bits:
                    q = p - st
                    y = cy - 60 - 620 * vy * q + 760 * q * q
                    if q > 0 and y < H + 40:
                        c = cs[(i // 2 + f) % 8].resize((int(56 * s), int(56 * s)))
                        fr.paste(c, (int(W / 2 + vx * 460 * q), int(y)), c)
                if g == 0 and p < 1.6:  # 연기
                    for j in range(7):
                        a = max(0, .30 - p * .19)
                        _add(fr, _glow(200, (170, 174, 190), a), W / 2 + 60 * math.sin(j * 2.2 + p * 2), cy - 60 - 170 * p - j * 16)
                e = fx.back_out(min(1, p / .55), 1.5)
                y = cy - 40 - (cy - 40 - H * .47) * fx.ease_out(min(1, p / .5)) + 5 * math.sin(t * 2.4)
                sc = max(.05, e) * (1.0 + .04 * (g > 2))
                _stamp(fr, card, W / 2, y, sc)
                if g >= 2 and p > .5:  # 카드를 훑는 빛
                    sh = ((p - .5) % 1.7) / .7
                    if sh < 1:
                        x0 = W / 2 - 215 * sc + 430 * sc * sh
                        _add(fr, _glow(220, (255, 255, 255), .35).resize((70, 312)), x0, y)
                if p > .35:
                    q = min(1, (p - .35) / .16)
                    _stamp(fr, word, W / 2, 66, 2.0 - 1.0 * q + (.04 * math.sin(t * 9) if g > 2 else 0), q)
                d = ImageDraw.Draw(fr)
                for x, y1, v, ph, c in conf:
                    yy = y1 + v * p * 2.2
                    if -10 < yy < H:
                        w = 9 * abs(math.cos(ph + t * 6)) + 2
                        xx = x + 24 * math.sin(ph + t * 2)
                        d.rectangle((xx, yy, xx + w, yy + 13), fill=c)
                if p < .3 and g:
                    j = int(14 * (1 - p / .3) * (.5 + g / 4))
                    fr = ImageChops.offset(fr, int(j * math.sin(i * 3)), int(j * math.cos(i * 4)))
            _name(fr, f"{tier}상자")
            yield fr
    return encode(spread(frames, int(LEN * FPS) + 1))


def _name(fr, t):
    d = ImageDraw.Draw(fr)
    d.text((30, H - 30), t, font=fx.ko(25), fill=(250, 243, 228), anchor="lm", stroke_width=3, stroke_fill=(10, 8, 16))
    d.text((W - 30, H - 30), "제주유흥도감", font=fx.ko(20), fill=(255, 226, 150), anchor="rm", stroke_width=2, stroke_fill=(10, 8, 16))


def ten(tier, cards) -> bytes:
    """10개 한꺼번에: 상자가 터지고 카드 10장이 하나씩 뒤집힘. 좋은 것이 나올 때 번쩍."""
    room, top = _room(tier), max(g for _, _, g in cards)
    cw, ch, cy, open_ = 172, 206, H * .60, TEN_AT - .55
    art = [_prize(n, it, g, cw, ch) for n, it, g in cards]
    back = Image.new("RGBA", (cw, ch))
    d = ImageDraw.Draw(back)
    d.rounded_rectangle((0, 0, cw - 1, ch - 1), 12, fill=SKIN[tier][3])
    d.rounded_rectangle((6, 6, cw - 7, ch - 7), 9, fill=SKIN[tier][2])
    d.text((cw / 2, ch / 2), "?", font=fx.ko(110), fill=SKIN[tier][3], anchor="mm")
    spot = [(W / 2 + (i % 5 - 2) * (cw + 12), H * .27 + (i // 5) * (ch + 14)) for i in range(10)]
    end = TEN_AT + TEN_GAP * 10

    def frames(idx):
        for i in idx:
            t = i / FPS if i else .5
            fr = room.copy()
            if t < open_:
                _lead(fr, tier, t * POP / open_, GLOW[top], cy, i)
            else:
                p = t - open_
                fl = math.exp(-p * 6)
                fr = ImageChops.screen(ImageEnhance.Brightness(fr).enhance(.75), _rays(W / 2, H / 2, t * .4, GLOW[top], .16 + .5 * fl, 14))
                hit = 0
                for j, (x, y) in enumerate(spot):
                    fly = fx.ease_out(min(1, max(0, (p - j * .018) / .34)))
                    X, Y = W / 2 + (x - W / 2) * fly, cy + (y - cy) * fly
                    q = (t - TEN_AT - j * TEN_GAP) / .20
                    g = cards[j][2]
                    im = back if q < .5 else art[j]
                    wd = 1 if q <= 0 or q >= 1 else abs(math.cos(q * math.pi))
                    if q >= .5:
                        a = q - .5
                        if g >= 2:
                            _add(fr, _glow(330, GLOW[g], .30 + .25 * (g - 2) + .5 * math.exp(-a * 1.4)), X, Y)
                        if g >= 3:
                            hit = max(hit, math.exp(-a * 1.6) * (.35 + .2 * (g - 3)))
                    s = max(.08, fly) * (1 + (.12 * math.exp(-max(0, q - .5) * .9) if q >= .5 and g >= 2 else 0))
                    c = im.resize((max(2, int(cw * s * wd)), max(2, int(ch * s))), Image.BILINEAR)
                    fr.paste(c.convert("RGB"), (int(X - c.width / 2), int(Y - c.height / 2)), c.getchannel("A"))
                if fl > .04 or hit > .04:
                    fr = Image.blend(fr, Image.new("RGB", (W, H), (255, 250, 236)), min(.9, max(fl, hit)))
            _name(fr, f"{tier}상자 10개")
            yield fr
    return encode(spread(frames, int((end + 1.6) * FPS) + 1))


@functools.lru_cache(1)
def shelf() -> bytes:
    """메뉴 사진: 상자 셋."""
    fr = Image.blend(_room("황금"), _room("은"), .5)
    fr = ImageChops.screen(fr, _rays(W / 2, H * .5, .3, (255, 190, 90), .22, 14))
    for t, x, y, s, g in (("나무", W * .19, H * .60, 104, 1), ("황금", W * .5, H * .55, 134, 4), ("은", W * .81, H * .60, 104, 3)):
        _add(fr, _glow(int(s * 4.4), GLOW[g], .5), x, y - 20)
        _shade(fr, x, y + s, s / 150)
        _chest(fr, t, s, x, y, .55, gap=.09 if t == "황금" else 0)
        _stamp(fr, _w(f"{t}상자", 44, WHITE if t != "황금" else GOLD), x, H * .87)
    _stamp(fr, _w("랜덤박스", 104, GOLD), W / 2, H * .14)
    b = io.BytesIO()
    fr.save(b, "JPEG", quality=92)
    return b.getvalue()
