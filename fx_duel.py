"""1:1 대결 영상 (주사위 두 개씩 · 카드 한 장씩). 결과는 부르는 쪽에서 정해져 들어오고 여기서는 그리기만 함."""
import functools
import math
import random

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageEnhance

import fx
import fx_bac as X
from fx_misc import BLUE, GOLD, RED, WHITE, _bg, _coins, _rays, _tag, _w, _xx
from fx_park import FPS, H, W, _add, _glow, encode, spread
from fx_power import _stamp

LX, RX, CY = W * .24, W * .76, H * .49
OPEN_A, OPEN_B, WIN_AT = 2.6, 4.1, 4.9  # 왼쪽 공개 · 오른쪽 공개 · 승부
REVEAL = WIN_AT + .3
PIPS = {1: [(0, 0)], 2: [(-1, -1), (1, 1)], 3: [(-1, -1), (0, 0), (1, 1)], 4: [(-1, -1), (1, -1), (-1, 1), (1, 1)],
        5: [(-1, -1), (1, -1), (0, 0), (-1, 1), (1, 1)], 6: [(-1, -1), (1, -1), (-1, 0), (1, 0), (-1, 1), (1, 1)]}


@functools.lru_cache(16)
def _face(v, red):
    q = 200
    im = Image.new("RGBA", (q, q), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    body, edge = ((206, 28, 44), (120, 8, 22)) if red else ((38, 104, 226), (12, 44, 132))
    d.rounded_rectangle((0, 0, q - 1, q - 1), 26, fill=edge)
    d.rounded_rectangle((6, 6, q - 7, q - 7), 24, fill=body)
    r = 25 if v == 1 else 19
    for x, y in PIPS[v]:
        cx, cy = q / 2 + x * 52, q / 2 + y * 52
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(255, 255, 255))
    return im


def _persp(quad, q=200):
    """화면의 네 점 → 면 그림의 네 모서리 변환 계수."""
    a, b = [], []
    for (x, y), (u, v) in zip(quad, ((0, 0), (q, 0), (q, q), (0, q))):
        a += [[x, y, 1, 0, 0, 0, -u * x, -u * y], [0, 0, 0, x, y, 1, -v * x, -v * y]]
        b += [u, v]
    return np.linalg.solve(np.array(a, float), np.array(b, float))


def _rot(ax, ay, az):
    cx, sx, cy, sy, cz, sz = math.cos(ax), math.sin(ax), math.cos(ay), math.sin(ay), math.cos(az), math.sin(az)
    return (np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]]) @ np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])
            @ np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]]))


def _die(v, red, spin, size=118):
    """v 가 앞을 보는 주사위. spin 0 = 멈춘 모습."""
    n, half = int(size * 2.1), size / 2
    rest = [p for p in ((1, 6), (2, 5), (3, 4)) if v not in p]
    vals = [v, 7 - v, *rest[0], *rest[1]]  # 앞 뒤 / 오른 왼 / 위 아래
    axes = [((1, 0, 0), (0, 1, 0), (0, 0, 1)), ((-1, 0, 0), (0, 1, 0), (0, 0, -1)), ((0, 0, -1), (0, 1, 0), (1, 0, 0)),
            ((0, 0, 1), (0, 1, 0), (-1, 0, 0)), ((1, 0, 0), (0, 0, 1), (0, -1, 0)), ((1, 0, 0), (0, 0, -1), (0, 1, 0))]
    m = _rot(-.32 + spin * 7.3, .38 + spin * 9.1, spin * 3.7)
    out = Image.new("RGBA", (n, n))
    light = np.array([-.35, -.6, .75]) / 1.02
    for val, (u, w, nn) in zip(vals, axes):
        u, w, nn = (m @ np.array(k, float) for k in (u, w, nn))
        quad = []
        for su, sw in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            p = (nn + su * u + sw * w) * half
            f = 620 / (620 - p[2])
            quad.append((n / 2 + p[0] * f, n / 2 + p[1] * f))
        area = sum(quad[i][0] * quad[(i + 1) % 4][1] - quad[(i + 1) % 4][0] * quad[i][1] for i in range(4))
        if area < 60:  # 뒤를 보는 면
            continue
        im = _face(val, red).transform((n, n), Image.PERSPECTIVE, tuple(_persp(quad)), Image.BICUBIC)
        s = .62 + .50 * max(0, float(nn @ light))
        rgb = ImageEnhance.Brightness(im.convert("RGB")).enhance(s)
        out.paste(rgb, (0, 0), im.getchannel("A"))
        out.putalpha(ImageChops.lighter(out.getchannel("A"), im.getchannel("A")))
    return out


@functools.lru_cache(2)
def _arena():
    base = np.asarray(_bg(None, (56, 34, 66), (8, 6, 16))).astype(np.float32)
    side = np.clip((_xx - W / 2) / (W * .30), -1, 1)[..., None]
    tint = np.where(side < 0, np.array([24, 74, 190], np.float32), np.array([190, 26, 40], np.float32))
    return Image.fromarray(np.clip(base * .8 + tint * np.abs(side) * .55, 0, 255).astype(np.uint8))


def _plate(name, red):
    im = Image.new("RGBA", (330, 74))
    c1, c2 = ((226, 62, 66), (112, 10, 26)) if red else ((74, 140, 246), (16, 48, 140))
    im.alpha_composite(fx.gradient_box(330, 74, c1, c2, radius=26, outline=(255, 226, 150), width=3).convert("RGBA"))
    ImageDraw.Draw(im).text((165, 38), name, font=fx.ko(36 if len(name) < 8 else 28), fill=(255, 255, 255), anchor="mm",
                            stroke_width=2, stroke_fill=(20, 10, 24))
    return im


def _shadow(fr, x, y, w, k):
    sh = Image.new("L", (int(w), 34), 0)
    ImageDraw.Draw(sh).ellipse((0, 0, w - 1, 33), fill=int(130 * k))
    fr.paste((0, 0, 0), (int(x - w / 2), int(y)), sh)


def video(game, a, b, ra, rb, won, label) -> bytes:
    """game '주사위': ra·rb = (눈, 눈) / '카드': ra·rb = [숫자, 무늬]. won = 왼쪽이 이겼는지. label = 판돈 글."""
    bg, cs = _arena(), _coins()
    pa, pb = _plate(a, False), _plate(b, True)
    vs, pot = _w("VS", 150, GOLD), _w(f"각자 {label}", 46, GOLD, 520)
    win, plus = _w(f"{a if won else b} 승리!", 68, BLUE if won else RED, 620), _w(f"+{label}", 50, GOLD, 560)
    r = random.Random(3)
    coins = [(r.uniform(0, 1.3), r.uniform(20, W - 20), r.uniform(520, 820), r.randrange(8), r.uniform(.5, 1)) for _ in range(70)]
    if game == "주사위":
        sa, sb = _w(str(sum(ra)), 84, WHITE), _w(str(sum(rb)), 84, WHITE)
        still = {(v, red): _die(v, red, 0) for v, red in {(v, False) for v in ra} | {(v, True) for v in rb}}

    def dice(fr, vals, red, cx, t, land):
        for j, v in enumerate(vals):
            end = land - .16 * (1 - j)
            left = max(0, end - t)
            x, y = cx + (j * 2 - 1) * 78, CY + (j * 2 - 1) * 8
            if t < .95:
                continue
            q = max(0.0, 1 - left / .95)  # 마지막 0.95초 동안 멈춤
            spin = left * 1.0 if left > .95 else .95 * (1 - q) ** 1.6
            jump = 74 * abs(math.sin(left * 5.2)) * min(1, left / .8)
            im = still[(v, red)] if left <= 0 else _die(v, red, spin + j * .37 * min(1, left))
            _shadow(fr, x, CY + 72, 130 - jump * .5, 1 - jump / 130)
            _stamp(fr, im, x, y - jump, 1 + .10 * math.exp(-max(0, t - end) * 9) * (t >= end))

    def card(fr, c, cx, t, at):
        k = fx.prog(t, .95, .4)
        if k <= 0:
            return
        e, f = fx.ease_out(k), fx.prog(t, at - .5, .5)
        face = X._card(*c) if f >= .5 else X._back()
        s = 1.34
        face = face.resize((max(2, int(face.width * s * max(.03, abs(math.cos(math.pi * f))))), int(face.height * s)), Image.LANCZOS)
        shake = math.sin(t * 60) * 3 * (at - 1.1 < t < at - .5)
        X._place_card(fr, face.convert("RGBA"), W / 2 + (cx - W / 2) * e + shake, -160 + (CY + 160) * e, (1 - e) * 200, math.sin(math.pi * f) * .6)

    def frames(idx):
        for i in idx:
            t = i / FPS if i else .85  # 첫 장면 = 표지 (결과는 안 보이게)
            hit = math.exp(-(t - WIN_AT) * 5) if t >= WIN_AT else 0
            done = fx.ease_out(fx.prog(t, WIN_AT, .4))
            fr = ImageEnhance.Brightness(bg).enhance(min(1, .5 + t / .3) * (1 + .6 * hit))
            wx = LX if won else RX
            if done:
                fr = ImageChops.screen(fr, _rays(wx, CY, t, (255, 190, 70), .6 * done))
                _add(fr, _glow(560, (255, 190, 70), .5 * done + .4 * hit), wx, CY)
            e = fx.back_out(min(1, t / .45)) if t < .45 else 1
            _stamp(fr, pa, LX - 420 * (1 - e), H * .235, 1 + .10 * (done if won else 0))
            _stamp(fr, pb, RX + 420 * (1 - e), H * .235, 1 + .10 * (0 if won else done))
            z = fx.prog(t, .3, .22)
            if z:  # VS 가 쾅
                sm = fx.prog(t, .9, .35)
                _stamp(fr, vs, W / 2, H * .49, (2.6 - 1.6 * fx.ease_out(z)) * (1 - .38 * sm), z)
            if t > .6 and not done:
                _stamp(fr, pot, W / 2, H * .885, 1, fx.prog(t, .6, .25))
            if game == "주사위":
                dice(fr, ra, False, LX, t, OPEN_A)
                dice(fr, rb, True, RX, t, OPEN_B)
                for im, x, at in ((sa, LX, OPEN_A), (sb, RX, OPEN_B)):
                    if t >= at:
                        _stamp(fr, im, x, H * .72, 1 + .7 * math.exp(-(t - at) * 9))
            else:
                card(fr, ra, LX, t, OPEN_A)
                card(fr, rb, RX, t, OPEN_B)
            if done:
                lose = np.asarray(fr).astype(np.float32)  # 진 쪽은 어둡게
                m = np.clip((_xx - W / 2) / 90 * (1 if won else -1) + .5, 0, 1)[..., None]
                fr = Image.fromarray((lose * (1 - .62 * done * m)).astype(np.uint8))
                for st, x, v, f, s in coins:
                    p = t - WIN_AT - st
                    y = -50 + v * p
                    if p > 0 and y < H + 40:
                        c = cs[(i // 2 + f) % 8]
                        c = c.resize((int(64 * s), int(64 * s)))
                        fr.paste(c, (int(x), int(y)), c)
                _stamp(fr, win, W / 2, H * .855, 1.9 - .9 * done, done)
                p = fx.ease_out(fx.prog(t, WIN_AT + .35, .3))
                if p:
                    _stamp(fr, plus, W / 2, H * .945 + 20 * (1 - p), 1, p)
            _tag(fr, f"1:1 {game} 대결")
            yield fr
    return encode(spread(frames, int((WIN_AT + 2.6) * FPS) + 1))
