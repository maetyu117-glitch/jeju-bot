"""세뱃돈 영상: 새해 해돋이 앞에서 수빈이가 비단 복주머니를 던지고 → 떨어져 튕기고 → 끈이 풀리며 금화와 금액이 솟음."""
import functools
import math
import os
import random

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps

import fx
from fx_misc import GOLD, WHITE, _coins, _rays, _w
from fx_park import FPS, H, W, _add, _glow, encode, spread
from fx_power import _stamp

THROW, LAND, POP, LEN = 1.0, 1.65, 3.0, 6.0
GLOW = ((255, 190, 90), (255, 200, 90), (110, 255, 160), (200, 120, 255), (255, 176, 40))
RANK = ("새해 복!", "복 들어왔다!", "두둑하다!", "대박!!", "전설!!!")
SKY, HOR = H, int(H * .60)
S = 460


def _lit(z, col, spec=.55, amb=.34):
    """높이 그림 → 빛 받은 색"""
    gy, gx = np.gradient(z)
    n = np.sqrt(gx * gx + gy * gy + 1)
    nx, ny, nz = -gx / n, -gy / n, 1 / n
    k = np.clip(nx * -.45 + ny * -.60 + nz * .66, 0, 1)
    h = np.clip(nx * -.26 + ny * -.36 + nz * .90, 0, 1) ** 26
    rim = np.clip(1 - nz, 0, 1) ** 3 * np.clip(nx, 0, 1)
    return np.clip(np.array(col, np.float32) * (amb + .92 * k)[..., None] + 255 * spec * h[..., None] + np.array((255, 150, 90)) * .35 * rim[..., None], 0, 255)


@functools.lru_cache(2)
def pouch(opened=False):
    """비단 복주머니 (면마다 주름을 계산해서 빛을 입힘)."""
    y, x = np.mgrid[0:S, 0:S].astype(np.float32)
    v, u = y / S, (x - S / 2) / S
    top, neck = (.05 if not opened else .10), .25
    body = np.clip((v - neck) / (.97 - neck), 0, 1)
    hw = .115 + .355 * np.sin(np.clip(body, 0, 1) ** .72 * math.pi * .74) ** .9          # 몸통 반너비
    hw = np.where(body > .72, hw * np.sqrt(np.clip(1 - (np.maximum(body - .72, 0) / .28) ** 2.6, 0, 1)), hw)
    ruf = np.clip((neck - v) / (neck - top), 0, 1)
    hr = .115 + (.30 if opened else .17) * ruf ** .8                                        # 주둥이 주름
    up = v < neck
    w = np.where(up, hr, hw)
    q = np.clip(u / np.maximum(w, 1e-3), -1, 1)
    a = np.arcsin(q)
    edge = top + .016 * np.cos(a * 11) + (0 if not opened else -.035 * q * q)
    mask = (np.abs(u) < w) & (v > edge) & (v < .97)
    z = np.sqrt(np.clip(1 - q * q, 0, 1)) * w * S * .9
    fold = np.where(up, .055 + .03 * ruf, .060 * np.exp(-body * 4.2))
    z = z + S * fold * .35 * np.cos(a * 13 + .5 * np.sin(v * 9))
    # 비단 무늬: 은은한 꽃살
    px, py = a * 9, v * 26
    pat = np.clip(np.cos(px + py) * np.cos(px - py) * 3 - 1.4, 0, 1)
    col = np.array((206, 22, 44), np.float32) + pat[..., None] * np.array((36, 26, 10))
    col = np.where(up[..., None], np.array((244, 176, 52), np.float32), col)
    band = (body > .80)[..., None]                                                           # 밑단 색동
    st = np.array(((30, 92, 190), (250, 196, 60), (24, 150, 96), (250, 244, 232), (214, 60, 130)), np.float32)[(np.floor((a / math.pi + .5) * 15).astype(int)) % 5]
    col = np.where(band, st, col)
    rgb = _lit(z, col)
    al = Image.fromarray((mask * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1))
    im = Image.fromarray(rgb.astype(np.uint8)).convert("RGBA")
    im.putalpha(al)
    d = ImageDraw.Draw(im)
    yb = int((neck + .80 * (.97 - neck)) * S)
    hb = int(np.interp(.80, body[:, 0], hw[:, 0]) * S)
    d.arc((S / 2 - hb, yb - 9, S / 2 + hb, yb + 9), 0, 180, fill=(255, 220, 120), width=6)
    # 금박 '복'
    e = Image.new("L", (S, S), 0)
    ed = ImageDraw.Draw(e)
    c, cy = S / 2, S * .60
    ed.ellipse((c - 84, cy - 84, c + 84, cy + 84), outline=255, width=9)
    ed.ellipse((c - 70, cy - 70, c + 70, cy + 70), outline=190, width=3)
    for k in range(12):
        t = k * math.pi / 6
        ed.ellipse((c + 97 * math.cos(t) - 6, cy + 97 * math.sin(t) - 6, c + 97 * math.cos(t) + 6, cy + 97 * math.sin(t) + 6), fill=255)
    ed.text((c, cy), "복", font=fx.ko(96), fill=255, anchor="mm")
    hz = np.asarray(e.filter(ImageFilter.GaussianBlur(2.2)), np.float32) / 255 * 9
    g = Image.fromarray(_lit(hz, (246, 186, 60), .9, .42).astype(np.uint8))
    im.paste(g, (0, 0), ImageChops.multiply(e, al))
    if opened:  # 벌어진 입
        d.ellipse((S / 2 - hr.max() * S + 12, S * top - 22, S / 2 + hr.max() * S - 12, S * top + 30), fill=(70, 8, 18), outline=(255, 214, 110), width=6)
    else:       # 매듭 끈
        ny = S * neck
        for s in (-1, 1):
            d.arc((S / 2 + (s * 46) - 46, ny - 34, S / 2 + (s * 46) + 46, ny + 34), 0, 360, fill=(120, 70, 8), width=14)
            d.arc((S / 2 + (s * 46) - 44, ny - 32, S / 2 + (s * 46) + 44, ny + 32), 0, 360, fill=(255, 206, 84), width=9)
            pts = [(S / 2 + s * (10 + 60 * t + 10 * math.sin(t * 5)), ny + 130 * t) for t in np.linspace(0, 1, 14)]
            d.line(pts, fill=(120, 70, 8), width=14, joint="curve")
            d.line(pts, fill=(255, 206, 84), width=9, joint="curve")
            tx, ty = pts[-1]
            d.polygon((tx - 8, ty, tx + 8, ty, tx + 15, ty + 50, tx - 15, ty + 50), fill=(30, 110, 200))
            for j in range(-2, 3):
                d.line((tx + j * 3, ty + 6, tx + j * 6, ty + 50), fill=(130, 190, 250), width=2)
            d.ellipse((tx - 12, ty - 12, tx + 12, ty + 10), fill=(255, 214, 100), outline=(120, 70, 8), width=2)
        d.ellipse((S / 2 - 22, ny - 19, S / 2 + 22, ny + 21), fill=(255, 214, 100), outline=(120, 70, 8), width=4)
    return im


@functools.lru_cache(1)
def _scene():
    """새해 첫 해: 바다, 한라산, 구름."""
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    t = np.clip(y / HOR, 0, 1)[..., None]
    a = np.array((38, 20, 70)) * (1 - t) ** 1.2 + np.array((255, 132, 62)) * t ** 1.6 + np.array((120, 24, 70)) * (4 * t * (1 - t)) * .6
    r = np.hypot(x - W / 2, (y - HOR + 60))[..., None]
    a = a + np.array((255, 190, 90)) * np.exp(-(r / 190) ** 1.3) * .8
    a = np.where(r < 96, np.array((255, 236, 170), np.float32), a)
    m = HOR - 150 * np.exp(-np.abs((x - 150) / 210) ** 1.5) - 8 * np.sin(x / 23) * np.exp(-np.abs((x - 150) / 260) ** 2)
    m2 = HOR - 78 * np.exp(-np.abs((x - 850) / 150) ** 1.7)
    a = np.where((y > m)[..., None], np.array((70, 26, 60), np.float32), a)
    a = np.where((y > m2)[..., None], np.array((88, 32, 62), np.float32), a)
    s = np.clip((y - HOR) / (H - HOR), 0, 1)[..., None]
    sea = np.array((190, 72, 60)) * (1 - s) + np.array((30, 12, 44)) * s
    wv = np.clip(np.sin(y * .9 + 3 * np.sin(x / 37 + y / 9)) - .2, 0, 1)[..., None] * np.exp(-((x - W / 2) / (90 + 260 * s[..., 0])) ** 2)[..., None]
    a = np.where((y > HOR)[..., None], sea + wv * np.array((230, 150, 70)), a)
    im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    c = Image.new("L", (W, H), 0)
    d, q = ImageDraw.Draw(c), random.Random(5)
    for cx, cy in ((120, 110), (330, 190), (700, 150), (880, 80), (560, 70)):
        for _ in range(9):
            w = q.uniform(50, 150)
            X, Y = cx + q.gauss(0, 70), cy + q.gauss(0, 9)
            d.ellipse((X - w / 2, Y - 9, X + w / 2, Y + 9), fill=110)
    im.paste((255, 170, 140), (0, 0), c.filter(ImageFilter.GaussianBlur(9)))
    return im


@functools.lru_cache(1)
def _subin():
    im = Image.open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "bot_avatar.jpg")).convert("RGB")
    im = ImageOps.fit(im, (300, 300), Image.LANCZOS)
    m = Image.new("L", (1200, 1200), 0)
    ImageDraw.Draw(m).ellipse((40, 40, 1160, 1160), fill=255)
    out = Image.new("RGBA", (300, 300))
    r = Image.new("L", (1200, 1200), 0)
    ImageDraw.Draw(r).ellipse((0, 0, 1199, 1199), fill=255)
    out.paste((255, 214, 110), (0, 0), r.resize((300, 300), Image.LANCZOS))
    out.paste(im, (0, 0), m.resize((300, 300), Image.LANCZOS))
    return out


@functools.lru_cache(1)
def _bubble():
    im = Image.new("RGBA", (470, 130))
    d = ImageDraw.Draw(im)
    d.polygon(((8, 92), (60, 50), (70, 96)), fill=(255, 252, 244))
    d.rounded_rectangle((36, 6, 464, 110), 34, fill=(255, 252, 244))
    d.text((250, 58), "새해 복 많이 받아~", font=fx.ko(44), fill=(176, 26, 50), anchor="mm")
    return im


def _shadow(fr, x, y, k):
    m = Image.new("L", (460, 110), 0)
    ImageDraw.Draw(m).ellipse((60, 26, 400, 84), fill=170)
    m = m.filter(ImageFilter.GaussianBlur(14)).resize((max(4, int(460 * k)), max(4, int(110 * k))))
    fr.paste((20, 4, 16), (int(x - m.width / 2), int(y - m.height / 2)), m)


def _put(fr, im, x, base, s, rot=0.0, sq=1.0):
    """아래 끝을 base 에 맞춰 놓음."""
    w, h = int(im.width * s * (2 - sq)), int(im.height * s * sq)
    p = im.resize((max(2, w), max(2, h)), Image.BILINEAR)
    if rot:
        p = p.rotate(rot, Image.BICUBIC, expand=True)
    fr.paste(p.convert("RGB"), (int(x - p.width / 2), int(base - h / 2 - p.height / 2)), p.getchannel("A"))


def throw(amount, g) -> bytes:
    bg, sub, bub, shut, wide = _scene(), _subin(), _bubble(), pouch(), pouch(True)
    col, cs, r, floor = GLOW[g], _coins(), random.Random(11), H * .93
    word = _w(RANK[g], (80, 80, 84, 94, 100)[g], WHITE if g < 2 else GOLD)
    money = _w("+" + amount, 128, GOLD, W - 160)
    bits = [(r.uniform(-1, 1), r.uniform(.55, 1.35), r.uniform(.6, 1.15), r.randrange(8), r.uniform(0, .7 + .3 * g)) for _ in range((40, 60, 100, 150, 210)[g])]
    conf = [(r.uniform(0, W), r.uniform(-H, 0), r.uniform(120, 300), r.uniform(0, 6), r.choice(((226, 40, 60), (255, 204, 70), (50, 120, 220), (40, 170, 110), (250, 240, 230)))) for _ in range((30, 45, 80, 130, 200)[g])]

    def frames(idx):
        for i in idx:
            t = i / FPS if i else POP + 1.6  # 첫 장면 = 표지
            fr = bg.copy()
            p = t - POP
            if t < 2.1:  # 수빈이
                k = fx.back_out(min(1, t / .4), 1.4) if t < 1.6 else 1 - min(1, (t - 1.6) / .4)
                x = -160 + 330 * k
                _stamp(fr, sub, x, H * .60 + 5 * math.sin(t * 5), 1 + .05 * math.sin(min(1, max(0, (t - .75) / .5)) * math.pi))
                if .3 < t < 1.7:
                    _stamp(fr, bub, x + 360, H * .36, fx.back_out(min(1, (t - .3) / .25), 1.5))
            if t < THROW:
                pass
            elif t < LAND:  # 날아옴
                q = (t - THROW) / (LAND - THROW)
                x, b = 230 + (W / 2 - 230) * q, H * .72 + (floor - H * .72) * q - 330 * 4 * q * (1 - q) * .8
                s = .28 + .62 * q
                _shadow(fr, x, floor - 6, .4 + .6 * q)
                _put(fr, shut, x, b, s, -360 * (1 - q))
            elif t < POP:
                q = t - LAND
                hop = 90 * abs(math.sin(q * 9)) * math.exp(-q * 5)
                k = 0 if q < .5 else min(1, (q - .5) / .8)
                sq = 1 - .20 * math.exp(-q * 9) * math.cos(q * 18) + .05 * k * math.sin(i * 2.2)
                _shadow(fr, W / 2, floor - 6, 1 - hop / 300)
                _add(fr, _glow(820, col, .12 + .7 * k), W / 2, floor - 210)
                _put(fr, shut, W / 2 + 9 * k * math.sin(i * 2.5), floor - hop - 8 * k * abs(math.sin(i * 1.7)), .90, 5 * k * math.sin(i * 1.9), sq)
                if q < .3:  # 먼지
                    for j in (-1, 1):
                        _add(fr, _glow(170, (190, 120, 90), .5 * (1 - q / .3)), W / 2 + j * (110 + 520 * q), floor - 14)
            else:
                fl = math.exp(-p * 6)
                fr = ImageChops.screen(fr, _rays(W / 2, floor - 300, p * .5, col, .16 + .07 * g + .5 * fl, 14 + g * 2))
                dn = fx.ease_out(min(1, p / .5))
                s = .90 - .26 * dn
                sq = 1 + .16 * math.exp(-p * 6) * math.cos(p * 20)
                mouth = floor - S * s * .88
                _shadow(fr, W / 2, floor - 6, s * 1.05)
                _add(fr, _glow(700, col, .45 + .1 * g + .4 * fl), W / 2, mouth)
                late = []
                for vx, vy, z, f, st in bits:
                    q = p - st
                    y = mouth - 640 * vy * q + 760 * q * q
                    if 0 < q and y < H + 40:
                        late.append((z, int(W / 2 + vx * 420 * q), int(y), f))
                _put(fr, wide, W / 2, floor, s, 0, sq)
                for z, x, y, f in sorted(late):
                    c = cs[(i // 2 + f) % 8].resize((int(58 * z), int(58 * z)))
                    fr.paste(c, (x - c.width // 2, y - c.height // 2), c)
                d = ImageDraw.Draw(fr)
                for x, y1, v, ph, c in conf:
                    yy = y1 + v * p * 2.4
                    if -10 < yy < H:
                        w = 9 * abs(math.cos(ph + t * 6)) + 2
                        xx = x + 24 * math.sin(ph + t * 2)
                        d.rectangle((xx, yy, xx + w, yy + 13), fill=c)
                e = fx.back_out(min(1, p / .5), 1.6)
                y = mouth - (mouth - H * .36) * dn + 4 * math.sin(t * 2.6)
                _stamp(fr, money, W / 2, y, max(.05, e) * (1 + .03 * math.sin(t * 7) * (g > 1)))
                if p > .35:
                    q = min(1, (p - .35) / .16)
                    _stamp(fr, word, W / 2, 104, 2 - q, q)
                if fl > .04:
                    fr = Image.blend(fr, Image.new("RGB", (W, H), (255, 248, 226)), min(.9, fl * (.5 + .12 * g)))
            d = ImageDraw.Draw(fr)
            d.text((30, 34), "2027 새해 세뱃돈", font=fx.ko(26), fill=(255, 244, 222), anchor="lm", stroke_width=3, stroke_fill=(60, 10, 30))
            d.text((W - 30, 34), "제주유흥도감", font=fx.ko(20), fill=(255, 226, 150), anchor="rm", stroke_width=2, stroke_fill=(60, 10, 30))
            yield fr
    return encode(spread(frames, int(LEN * FPS) + 1))
