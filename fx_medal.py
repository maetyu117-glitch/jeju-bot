"""연승 메달: 높이 그림에서 빛을 계산한 금속 메달이 돌면서 떨어져 박히는 영상 / 메달판 그림."""
import functools
import io
import math
import random

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter

import fx
from fx_misc import GOLD, WHITE, _bg, _coins, _rays, _w
from fx_park import FPS, H, W, _add, _glow, encode, spread
from fx_power import _stamp

S = 420
HIT, LEN = 1.35, 5.0   # 메달이 멈추는 때 / 길이(초)
# 연승: (금속 밝은 색, 어두운 색, 가운데 바탕, 빛, 배경)
SKIN = {3: ((255, 190, 140), (110, 52, 24), (150, 74, 38), (255, 150, 80), (70, 36, 22)),
        5: ((244, 248, 255), (92, 102, 124), (128, 140, 164), (190, 214, 255), (40, 50, 74)),
        7: ((255, 232, 140), (142, 84, 10), (206, 140, 26), (255, 206, 80), (84, 54, 14)),
        10: ((255, 232, 140), (142, 84, 10), (12, 128, 84), (80, 255, 170), (8, 62, 48)),
        15: ((255, 232, 140), (142, 84, 10), (176, 18, 44), (255, 90, 110), (84, 10, 28)),
        777: ((255, 240, 160), (150, 84, 8), (196, 24, 30), (255, 196, 60), (110, 30, 12)),
        -1: ((170, 196, 226), (40, 56, 84), (44, 72, 116), (90, 150, 230), (22, 34, 60)),  # 연패
        20: ((250, 252, 255), (96, 110, 150), (70, 60, 200), (170, 200, 255), (44, 30, 110))}


def _skin(t):
    return SKIN[max(-1, t)]


def _star(c, r, k, n, rot=-math.pi / 2):
    return [(c + (r if i % 2 == 0 else r * k) * math.cos(rot + i * math.pi / n), c + (r if i % 2 == 0 else r * k) * math.sin(rot + i * math.pi / n)) for i in range(n * 2)]


@functools.lru_cache(8)
def _shape(t):
    """→ (법선, 가운데 바탕 가리개, 겉모양). 두 배로 그려 줄임"""
    q = S * 2
    c = q / 2
    word, num = ("잭팟", "777") if t == 777 else ("연패", str(-t)) if t < 0 else ("연승", str(t))
    hi, inner, out = (Image.new("L", (q, q), 0) for _ in range(3))
    d, di, do = ImageDraw.Draw(hi), ImageDraw.Draw(inner), ImageDraw.Draw(out)
    def disc(dr, r, v):
        dr.ellipse((c - r, c - r, c + r, c + r), fill=v)
    if t >= 10:  # 높은 메달은 뾰족한 테두리
        pts = _star(c, c - 6, .90, 24 if t != 20 else 16)
        d.polygon(pts, fill=90)
        do.polygon(pts, fill=255)
    else:
        disc(d, c - 6, 90)
        disc(do, c - 6, 255)
    disc(d, c * .90, 190)
    disc(d, c * .80, 90)
    for i in range(40):  # 구슬 테
        a = i * math.pi / 20
        x, y = c + c * .85 * math.cos(a), c + c * .85 * math.sin(a)
        d.ellipse((x - 11, y - 11, x + 11, y + 11), fill=250)
    disc(d, c * .77, 40)
    disc(di, c * .77, 255)
    for i in range(12):  # 햇살 무늬
        a = i * math.pi / 6 + math.pi / 12
        d.polygon([(c, c), (c + c * .75 * math.cos(a - .07), c + c * .75 * math.sin(a - .07)), (c + c * .75 * math.cos(a + .07), c + c * .75 * math.sin(a + .07))], fill=70)
    mark = Image.new("L", (q, q), 0)
    m = ImageDraw.Draw(mark)
    m.text((c, c * .90), num, font=fx.ko(int(q * (.40, .35, .27)[len(num) - 1])), fill=255, anchor="mm")
    m.text((c, c * 1.40), word, font=fx.ko(int(q * .115)), fill=255, anchor="mm")
    for a in (-.62, 0, .62):
        x, y, r = c + c * .60 * math.sin(a), c - c * .60 * math.cos(a), 34
        m.polygon([(px - c + x, py - c + y) for px, py in _star(c, r, .45, 5)], fill=255)
    di.bitmap((0, 0), mark, fill=0)
    d.bitmap((0, 0), mark.filter(ImageFilter.MaxFilter(9)), fill=50)
    d.bitmap((0, 0), mark, fill=225)
    h = np.asarray(hi.filter(ImageFilter.GaussianBlur(3.2)).resize((S, S), Image.LANCZOS), np.float32) / 255
    gy, gx = np.gradient(h * 26)
    nz = 1 / np.sqrt(gx**2 + gy**2 + 1)
    return np.stack([-gx * nz, -gy * nz, nz], -1), np.asarray(inner.resize((S, S), Image.LANCZOS), np.float32) / 255, out.resize((S, S), Image.LANCZOS)


@functools.lru_cache(256)
def _face(t, k, dark=False):
    """빛이 k(0~23)만큼 돌아간 메달 앞면."""
    n, inner, out = _shape(t)
    hi, lo, enamel = (np.array(c, np.float32) for c in _skin(t)[:3])
    a = k / 24 * 2 * math.pi
    L = np.array([-.55 + .5 * math.sin(a), -.62, .62])
    L = L / np.linalg.norm(L)
    y, x = np.mgrid[0:S, 0:S].astype(np.float32) / S - .5
    dif = np.clip(np.einsum('ijk,k', n, L), 0, 1)
    env = .5 + .5 * np.sin((n[..., 0] * 2.6 + n[..., 1] * 3.4 + x * 1.4 - y * 2.2) * 3 + a)  # 주변이 비친 띠
    v = np.clip(.18 + .62 * dif + .30 * env, 0, 1)[..., None]
    metal = lo * (1 - v) + hi * v
    en = enamel * (.55 + .75 * dif[..., None]) + 60 * np.exp(-((x + y * .6 - .5 * math.sin(a)) / .09) ** 2)[..., None]
    half = np.linalg.norm(L + np.array([0, 0, 1]))
    sp = np.clip(np.einsum('ijk,k', n, ((L + np.array([0, 0, 1])) / half)), 0, 1) ** 40
    rgb = metal * (1 - inner[..., None]) + en * inner[..., None] + 190 * (sp * (1 - .6 * inner))[..., None]
    if dark:
        g = rgb.mean(-1, keepdims=True)
        rgb = 24 + g * .20 * np.array([.95, .95, 1.1])
    im = Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8)).convert("RGBA")
    im.putalpha(out)
    return im


@functools.lru_cache(8)
def _edge(t):
    im = Image.new("RGBA", (S, S), tuple(int(c * .8) for c in _skin(t)[1]) + (255,))
    im.putalpha(_shape(t)[2])
    return im


def _coin(fr, t, cx, cy, s, ang, k):
    """세로축으로 ang 만큼 돈 메달. 두께는 옆면을 겹쳐 그림."""
    c, q = math.cos(ang), math.sin(ang)
    w, h = max(3, int(S * s * abs(c))), max(3, int(S * s))
    f = _face(t, k % 24)
    thick = 16 * s * abs(q) + 5 * s
    e = _edge(t).resize((w, h), Image.BILINEAR)
    way = -1 if (c > 0) == (q > 0) else 1
    for j in range(max(1, int(thick / 2)), 0, -1):
        fr.paste(e, (int(cx - w / 2 + way * j * 2), int(cy - h / 2)), e)
    f = f.resize((w, h), Image.BILINEAR)
    fr.paste(f, (int(cx - w / 2), int(cy - h / 2)), f)


def video(who, game, t, title, amount) -> bytes:
    """메달이 돌며 날아와 박히고 → 이름·메달 이름·상금."""
    jp = game == "잭팟"
    t = 777 if jp else t
    col, bg = _skin(t)[3], _bg(None, _skin(t)[4], (8, 6, 14))
    lv = 5 if jp else 0 if t < 0 else (3, 5, 7, 10, 15, 20).index(t)
    top, name = _w("잭팟 당첨!!" if jp else f"{game} {-t}연패…" if t < 0 else f"{game} {t}연승!", 78, GOLD), _w(who, 58, WHITE, 420)
    med, amt, tag = _w(title, 50, GOLD, 440), _w(f"+{amount}", 66, GOLD, 440), _w("잭팟 이벤트" if jp else "힘내요!" if t < 0 else "업적 달성" if title[0] == "「" else "연승 이벤트", 36, WHITE)
    conf = fx.confetti(40 + 40 * lv if t > 0 else 0, W, H, seed=1)
    cs = _coins()
    rnd = random.Random(t)
    sparks = [(rnd.uniform(0, 6.28), rnd.uniform(260, 760), rnd.uniform(2, 5)) for _ in range(40 + 25 * lv)]
    rain = [(rnd.uniform(0, W), rnd.uniform(-900, -40), rnd.uniform(420, 700), rnd.randrange(8), rnd.randint(34, 72)) for _ in range(110 if jp else 0)]

    def frames(idx):
        for i in idx:
            u = i / FPS if i else .9
            p = u - HIT
            fl = math.exp(-p * 6) if p >= 0 else 0
            fr = ImageChops.screen(bg, _rays(270, 330, u * .5, col, .10 + .05 * lv + .5 * fl, 14))
            if p < 0:
                e = fx.ease_out(u / HIT)
                cx, cy, s = W / 2 - (W / 2 - 270) * e ** 3, 330 + 60 * math.sin(e * math.pi), 2.3 - 1.4 * e
                ang = (1 - e) * 5 * 2 * math.pi
            else:
                cx, cy = 270, 330 + 5 * math.sin(p * 2)
                s = .9 * (1 + .10 * math.exp(-p * 7) * math.cos(p * 26))
                ang = .30 * math.sin(p * 1.7)
            _add(fr, _glow(720, col, .45 + .08 * lv + .4 * fl), cx, cy)
            _coin(fr, t, cx, cy, s, ang, int(u * 11))
            if p >= 0:
                d = ImageDraw.Draw(fr)
                for a, v, r in sparks:
                    if p < 1.1:
                        x, y, z = cx + (185 + v * p) * math.cos(a), cy + (185 + v * p) * math.sin(a) + 260 * p * p, r * (1.1 - p)
                        d.ellipse((x - z, y - z, x + z, y + z), fill=(255, 244, 200))
                for im, x, y, at in ((tag, 700, 150, .1), (top, 700, 218, .15), (name, 700, 320, .5), (med, 700, 398, .8), (amt, 700, 492, 1.15)):
                    if p > at:
                        k = min(1, (p - at) / .18)
                        lim = min(1, 460 / im.width)
                        _stamp(fr, im, x, y, lim * (1.8 - .8 * k), k)
                for x, y1, v, f, z in rain:
                    y = y1 + v * p
                    if -80 < y < H:
                        c = cs[(i // 2 + f) % 8].resize((z, z))
                        fr.paste(c, (int(x), int(y)), c)
                fx.draw_confetti(fr, conf, p * 1.3, H)
                if fl > .04:
                    fr = Image.blend(fr, Image.new("RGB", (W, H), (255, 252, 240)), min(.85, fl))
                    j = 12 * fl
                    fr = ImageChops.offset(fr, int(j * math.sin(i * 3)), int(j * math.cos(i * 4)))
            ImageDraw.Draw(fr).text((W - 30, H - 30), "제주유흥도감", font=fx.ko(20), fill=(255, 226, 150), anchor="rm", stroke_width=2, stroke_fill=(10, 8, 16))
            yield fr
    return encode(spread(frames, int(LEN * FPS) + 1))


@functools.lru_cache(16)
def _small(t, dark, size):
    return _face(t, 3, dark).resize((size, size), Image.LANCZOS)


def board(who, tracks, tiers, rec, have) -> bytes:
    """게임 × 단계 메달판. 못 딴 것은 어둡게."""
    BW, x0, y0, cw, ch = 1200, 330, 176, 142, 118
    BH = y0 + ch * len(tracks) + 40
    im = fx.radial_bg(BW, BH, (66, 40, 92), (16, 10, 30)).convert("RGBA")
    d = ImageDraw.Draw(im)
    d.text((40, 58), f"{who}님의 메달판", font=fx.ko(46), fill=(255, 232, 160), anchor="lm", stroke_width=3, stroke_fill=(20, 8, 30))
    d.text((BW - 40, 58), f"메달 {len(have)} / {len(tracks) * len(tiers)}", font=fx.ko(36), fill=(255, 255, 255), anchor="rm", stroke_width=3, stroke_fill=(20, 8, 30))
    for j, t in enumerate(tiers):
        d.text((x0 + cw * (j + .5), 140), f"{t}연승", font=fx.ko(27), fill=_skin(t)[3], anchor="mm")
    for i, g in enumerate(tracks):
        y = y0 + ch * i
        cur, best = rec.get(g, (0, 0))
        d.rounded_rectangle((24, y + 5, BW - 24, y + ch - 5), 20, fill=(52, 34, 78) if i % 2 else (42, 27, 66), outline=(255, 150, 60) if cur > 1 else None, width=3)
        d.text((48, y + 40), g, font=fx.ko(33), fill=(255, 255, 255), anchor="lm")
        d.text((48, y + 80), f"지금 {cur} · 최고 {best}" if best else "아직 기록 없음", font=fx.ko(23), fill=(255, 176, 90) if cur > 1 else (176, 160, 204), anchor="lm")
        for j, t in enumerate(tiers):
            m = _small(t, (g, t) not in have, 100)
            im.alpha_composite(m, (int(x0 + cw * (j + .5) - 50), int(y + ch / 2 - 50)))
    b = io.BytesIO()
    im.convert("RGB").save(b, "JPEG", quality=91)
    return b.getvalue()
