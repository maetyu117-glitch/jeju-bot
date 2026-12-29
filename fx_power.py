"""신의 권능 짤: 먹구름 속 제우스가 눈을 뜨고 번개를 내리꽂음. 재미용 (포인트 변화 없음)."""
import math
import random

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter

import fx
from fx_park import FPS, H, W, _add, _glow, encode, spread
from fx_show import _open, _over, _pre, _zoom

Blur = ImageFilter.GaussianBlur
HIT, BOOM2, DUR = 2.0, 4.0, 7.0  # 1차 번개, 2차 폭발, 길이
EYES = ((.445, .367), (.542, .363))


def _branch(d, x, y, x2, y2, r, w, depth=0):
    n = 11
    p = [(x, y)] + [(x + (x2 - x) * i / n + r.uniform(-30, 30), y + (y2 - y) * i / n + r.uniform(-9, 9)) for i in range(1, n)] + [(x2, y2)]
    for i in range(n):
        d.line((p[i], p[i + 1]), fill=255, width=max(2, int(w * (1 - i / n * .6))))
    if depth < 2:
        for i in r.sample(range(2, n - 1), 2):
            _branch(d, *p[i], p[i][0] + r.uniform(-150, 150), p[i][1] + r.uniform(60, 170), r, w * .45, depth + 1)


def _bolt(seed, x, y, x2, y2, w, col=(110, 160, 255)):
    l = Image.new("L", (W, H), 0)
    _branch(ImageDraw.Draw(l), x, y, x2, y2, random.Random(seed), w)
    im = Image.new("RGB", (W, H))
    for r, k in ((30, 3.2), (9, 2.4)):
        g = Image.new("RGB", (W, H))
        g.paste(col, (0, 0), l.filter(Blur(r)).point(lambda v, k=k: min(255, int(v * k))))
        im = ImageChops.screen(im, g)
    im.paste((255, 255, 246), (0, 0), l.filter(Blur(.8)))
    return im


def _word(text, size, face=((255, 250, 214), (255, 190, 48), (206, 98, 14))):
    """금색 입체 글자 한 덩어리 (RGBA)."""
    f = fx.ko(size)
    x0, y0, x1, y1 = ImageDraw.Draw(Image.new("L", (9, 9))).textbbox((0, 0), text, font=f, stroke_width=size // 14)
    pad, dep = size // 5, size // 11
    w, h = x1 - x0 + pad * 2, y1 - y0 + pad * 2 + dep
    im, at = Image.new("RGBA", (w, h)), (pad - x0, pad - y0)
    d = ImageDraw.Draw(im)
    for i in range(dep, -1, -1):  # 아래로 두께
        d.text((at[0], at[1] + i), text, font=f, fill=(74, 22, 10), stroke_width=size // 14, stroke_fill=(26, 10, 24) if i in (dep, 0) else (112, 40, 12))
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).text(at, text, font=f, fill=255)
    t = np.linspace(0, 1, h)[:, None]
    a, b, c = (np.array(v, np.float32) for v in face)
    g = np.where(t < .5, a + (b - a) * t * 2, b + (c - b) * (t * 2 - 1))
    im.paste(Image.fromarray(np.repeat(g[:, None].astype(np.uint8), w, 1)), (0, 0), m)
    return im


def _circle(q=940):
    """황금 마법진 (검은 바탕 → 빛으로 더함)."""
    im = Image.new("RGB", (q, q))
    d, c = ImageDraw.Draw(im), q / 2
    g, w = (255, 190, 70), (255, 236, 170)
    pt = lambda r, a: (c + r * math.cos(a), c + r * math.sin(a))
    for r, k, col in ((456, 7, g), (438, 2, w), (372, 3, w), (360, 6, g), (232, 4, g)):
        d.ellipse((c - r, c - r, c + r, c + r), outline=col, width=k)
    for i in range(48):
        a = i * math.pi / 24
        d.line((pt(376, a), pt(396 if i % 4 else 432, a)), fill=w if i % 4 else g, width=3 if i % 4 else 7)
    for i in range(12):  # 테두리 보석과 번개무늬
        a = i * math.pi / 6 + math.pi / 12
        d.polygon([pt(428, a), pt(405, a + .05), pt(382, a), pt(405, a - .05)], fill=w)
        d.line((pt(352, a - .09), pt(318, a + .02), pt(322, a - .03), pt(280, a + .06)), fill=g, width=6)
    for o in (0, math.pi / 6, math.pi / 12, math.pi / 4):
        d.polygon([pt(358, o + j * 2 * math.pi / 3) for j in range(3)], outline=g if o else w)
        for j in range(3):
            d.line((pt(358, o + j * 2 * math.pi / 3), pt(358, o + (j + 1) * 2 * math.pi / 3)), fill=g, width=4)
    return ImageChops.add(im, im.filter(Blur(12)).point(lambda v: min(255, int(v * 1.6))))


def _stamp(fr, im, cx, cy, s=1.0, alpha=1.0):
    if s != 1:
        im = im.resize((max(2, int(im.width * s)), max(2, int(im.height * s))), Image.BILINEAR)
    a = im.getchannel("A")
    fr.paste(im.convert("RGB"), (int(cx - im.width / 2), int(cy - im.height / 2)), a if alpha >= 1 else a.point(lambda v: int(v * alpha)))


def _zoom_sq(im, s, rot):
    c, n, q = math.cos(rot) / s, math.sin(rot) / s, im.width / 2
    ox, oy = W / 2, H * .40
    return im.transform((W, H), Image.AFFINE, (c, n, q - c * ox - n * oy, -n, c, q + n * ox - c * oy), Image.BILINEAR)


def _beams(eyes, k, t):
    """눈에서 나가는 광선 (반 크기로 그려 키움)."""
    l = Image.new("L", (W // 2, H // 2), 0)
    d = ImageDraw.Draw(l)
    for j, (x, y) in enumerate(eyes):
        a = (math.pi - .10 - .55 * k) if j == 0 else (.10 + .55 * k)
        x2, y2 = x + 1300 * math.cos(a), y + 1300 * math.sin(a)
        nx, ny, w = -math.sin(a), math.cos(a), 17 + 4 * math.sin(t * 60)
        d.polygon([(v / 2) for v in (x + nx * 4, y + ny * 4, x2 + nx * w * 3, y2 + ny * w * 3, x2 - nx * w * 3, y2 - ny * w * 3, x - nx * 4, y - ny * 4)], fill=255)
    out = Image.new("RGB", l.size)
    for r, c in ((16, (40, 120, 255)), (6, (90, 200, 255)), (1, (240, 252, 255))):
        g = Image.new("RGB", l.size)
        g.paste(c, (0, 0), l.filter(Blur(r)))
        out = ImageChops.screen(out, g)
    return out.resize((W, H), Image.BILINEAR)


def video(who, target=None) -> bytes:
    bg = _open("toon", "제우스의왕좌_bg.jpg").convert("RGB").resize((W, H), Image.LANCZOS)
    fg = _open("toon", "제우스의왕좌_fg.png").convert("RGBA").resize((W, H), Image.LANCZOS)
    dark = Image.new("RGBA", (W, H), (10, 8, 30, 255))
    dark.putalpha(fg.getchannel("A"))
    fg, dark = _pre(fg), _pre(dark)
    side = []
    for n, x, sx in (("아테나의방패", .16, 1), ("포세이돈의바다", .84, -1)):
        im = _open("toon", f"{n}_fg.png").convert("RGBA").resize((W, H), Image.LANCZOS)
        if n == "포세이돈의바다":  # 파도 위 상반신만
            im = im.crop((0, 0, W, int(H * .60)))
        im = im.crop(im.getchannel("A").getbbox())
        q = 540 / im.height
        side.append((im.resize((int(im.width * q), 540), Image.LANCZOS), W * x, sx))
    far = [_bolt(s, x, -10, x2, 430, 9) for s, x, x2 in ((3, 120, 60), (8, 850, 900), (14, 300, 180), (21, 700, 800))]
    big = [_bolt(s, x, -10, x2, H + 10, w, c) for s, x, x2, w, c in
           ((31, 250, 170, 20, (120, 170, 255)), (32, 720, 800, 20, (120, 170, 255)), (33, 470, 480, 30, (255, 220, 130)))]
    title = _word("신의 권능", 212)
    if title.width > W - 40:
        title = title.resize((W - 40, int(title.height * (W - 40) / title.width)), Image.LANCZOS)
    tg = np.asarray(title).astype(np.int16)
    face = Image.fromarray((((tg[..., 0] > 170) & (tg[..., 3] > 200)) * 255).astype(np.uint8))
    fire = Image.new("RGB", (title.width + 160, title.height + 160))
    fire.paste((255, 120, 20), (80, 80), title.getchannel("A"))
    fire = fire.filter(Blur(26)).point(lambda v: min(255, int(v * 1.2)))
    sub = _word(f"{target}님에게 천벌!" if target else f"{who}님 강림", 50, ((255, 255, 255), (206, 228, 255), (120, 170, 255)))
    if sub.width > W - 80:
        sub = sub.resize((W - 80, int(sub.height * (W - 80) / sub.width)), Image.LANCZOS)
    circle = _circle()
    embers = [(random.Random(k).uniform(0, W), random.Random(k + 999).uniform(0, 1), random.Random(k + 77).uniform(.25, .8), random.Random(k + 5).uniform(1.5, 5)) for k in range(150)]
    r = random.Random(9)
    sparks = [(r.uniform(-1, 1), r.uniform(-1.1, .1), r.uniform(.5, 1.4), r.uniform(2, 5)) for _ in range(150)]
    y, x = np.mgrid[0:H, 0:W]
    ang, rad = np.arctan2(y - H * .36, x - W / 2), np.hypot(x - W / 2, y - H * .36)
    lines = [Image.fromarray(((np.sin(ang * 46 + p) > .72) * np.clip((rad - 300) / 260, 0, 1) * 150).astype(np.uint8)).filter(Blur(1)) for p in (0, 1.9, 4.1)]

    def frames(idx):
        for i in idx:
            t = i / FPS if i else 3.45  # 첫 장면은 표지 (재생 전에 까만 화면으로 보이지 않게)
            after = max(0.0, t - HIT)
            wake = fx.ease_in_out(fx.prog(t, .7, 1.1))  # 어둠에서 드러남
            two = max(0.0, t - BOOM2)
            boom = (math.exp(-after * 3.2) if t >= HIT else 0) + (1.1 * math.exp(-two * 3) if t >= BOOM2 else 0)
            shake = 22 * boom + 2.5 * wake * (t < HIT)
            sx, sy = shake * math.sin(t * 131), shake * math.cos(t * 157)
            b = _zoom(bg, 1.16 + .05 * t / DUR, W / 2, H / 2, sx * .4, sy * .4)
            fr = ImageEnhance.Brightness(b).enhance(.22 + .30 * wake + (.12 if t >= HIT else 0) + .9 * boom)
            if t >= HIT:  # 돌아가는 황금 후광 + 마법진
                p = fx.ease_out(min(1, after / .5))
                w = np.clip(np.sin(ang * 14 + t * 1.5) * 3, 0, 1) * np.clip(1.15 - rad / 760, 0, 1) * (.62 + .3 * boom) * p
                col = np.array((255, 176, 60) if t < BOOM2 else (255, 120 + 60 * math.sin(t * 5), 150 + 100 * math.sin(t * 5 + 2)), np.float32)
                fr = ImageChops.screen(fr, Image.fromarray(np.clip(w[..., None] * col, 0, 255).astype(np.uint8)))
                m = _zoom_sq(circle, (.35 + .65 * p) * (1 + .05 * boom), t * .7)
                fr = ImageChops.screen(fr, ImageEnhance.Brightness(m).enhance(p * (.85 + .15 * math.sin(t * 12))))
            for k, (l, st) in enumerate(zip(far, (.25, .8, 1.25, 1.6))):  # 멀리서 치는 번개
                p = t - st
                if 0 <= p < .28:
                    fr = ImageChops.screen(fr, ImageEnhance.Brightness(l).enhance((1, .35, .9, .6, .3, .1)[min(5, int(p * FPS))]))
            if t >= HIT:
                k = fx.ease_out(min(1, after / .35))
                for im, cx, d in side:  # 양옆 신들 등장
                    _stamp(fr, im, cx - d * 320 * (1 - k) + sx, H - 258 + sy)
            z = 1.0 + .16 * wake + (.10 * math.exp(-after * 5) if t >= HIT else 0) + .02 * after
            oy = 40 * (1 - fx.ease_out(min(1, t / 1.4))) - 14
            L = _zoom(fg, z, W / 2, H * .36, sx, oy + sy)
            if wake < 1:
                L = Image.blend(_zoom(dark, z, W / 2, H * .36, sx, oy + sy), L, wake)
            fr = _over(fr, L)
            eye = fx.prog(t, .45, .5) * (.75 + .25 * math.sin(t * 34)) + 1.1 * boom
            if eye > 0:
                for u, v in EYES:
                    ex, ey = W / 2 + (u - .5) * W * z + sx, H * .36 + (v - .36) * H * z + oy + sy
                    _add(fr, _glow(int(120 + 130 * eye), (70, 170, 255), min(1, .8 * eye)), ex, ey)
                    _add(fr, _glow(46, (235, 250, 255), min(1, eye)), ex, ey)
                    if t < HIT and wake > .3:  # 눈빛이 옆으로 번짐
                        s = _glow(200, (120, 200, 255), .8 * wake).resize((int(440 * wake), 14))
                        _add(fr, s, ex, ey)
            if HIT + .95 < t < BOOM2 + .1 or t > BOOM2 + 1.1:  # 눈 광선
                t1 = HIT + .95 if t < BOOM2 + .5 else BOOM2 + 1.1
                k = min(1, (t - t1) / .95)
                at = [(W / 2 + (u - .5) * W * z + sx, H * .36 + (v - .36) * H * z + oy + sy) for u, v in EYES]
                f = min(1, (t - t1) / .12) * min(1, max(0, (DUR - .15 - t) / .3))
                fr = ImageChops.screen(fr, ImageEnhance.Brightness(_beams(at, k, t)).enhance(f))
            for l, st in [*zip(big, (0, .09, .2)), *zip(big, (BOOM2 - HIT + .1, BOOM2 - HIT + .18, BOOM2 - HIT))]:  # 큰 번개
                p = after - st
                if t >= HIT and 0 <= p < .5:
                    fr = ImageChops.screen(fr, ImageEnhance.Brightness(l).enhance((1.2, 1.2, .5, 1.1, .8, .5, .35, .2, .1, .05)[min(9, int(p * FPS))]))
            if t >= HIT + .9:  # 뒤에도 계속 번쩍
                p = (after - .9) % 1.05
                if p < .3:
                    j = int((after - .9) / 1.05)
                    fr = ImageChops.screen(fr, ImageEnhance.Brightness(far[(j * 3 + 1) % 4]).enhance((1, .4, .8, .5, .25, .1)[min(5, int(p * FPS))]))
            if t >= HIT:
                if after < 1.1:  # 만화 집중선
                    fr.paste((255, 255, 255), (0, 0), lines[i % 3].point(lambda v, q=1 - after / 1.1: int(v * q)))
                if t >= BOOM2 and two < 1.1:
                    fr.paste((255, 240, 180), (0, 0), lines[i % 3].point(lambda v, q=1 - two / 1.1: int(v * q)))
                rg = Image.new("RGB", (W // 2, H // 2))  # 충격파 고리
                d = ImageDraw.Draw(rg)
                for st, c in ((HIT, (150, 200, 255)), (HIT + .28, (255, 200, 90)), (BOOM2, (255, 220, 120)), (BOOM2 + .12, (255, 110, 200)), (BOOM2 + .26, (110, 220, 255))):
                    p = (t - st) / .75
                    if 0 < p < 1:
                        q, f = 560 * fx.ease_out(p), 1 - p
                        d.ellipse((W / 4 - q, H * .22 - q * .8, W / 4 + q, H * .22 + q * .8), outline=tuple(int(v * f) for v in c), width=max(1, int(26 * f)))
                for x0, ph, sp, q in embers:  # 떠오르는 불티
                    p = (ph + after * sp) % 1
                    f = math.sin(p * math.pi) * min(1, after * 2)
                    ex, ey = (x0 + 26 * math.sin(t * 3 + ph * 20)) / 2, H / 2 * (1.05 - 1.15 * p)
                    d.ellipse((ex - q * .6, ey - q * .6, ex + q * .6, ey + q * .6), fill=(int(255 * f), int(190 * f), int(70 * f)))
                rg = ImageChops.add(rg, rg.filter(Blur(5)))
                fr = ImageChops.screen(fr, rg.resize((W, H), Image.BILINEAR))
                d = ImageDraw.Draw(fr)
                for u, v, sp, q in sparks:
                    p = (after if t < BOOM2 else two) * sp
                    if p < 1.5:
                        px, py = W / 2 + u * 760 * p, H * .72 + v * 660 * p + 330 * p * p
                        e = q * 1.5 * (1 - p / 1.5)
                        d.ellipse((px - e, py - e, px + e, py + e), fill=(255, 226, 140))
                p = after - .12  # 글자가 쾅
                if p >= 0:
                    e = min(1, p / .16)
                    s = 2.6 - 1.6 * e * e if e < 1 else 1 + .07 * math.exp(-(p - .16) * 9) * math.cos((p - .16) * 40)
                    shade = Image.new("L", (1, H), 0)
                    for yy in range(int(H * .55), H):
                        shade.putpixel((0, yy), int(175 * e * (yy / H - .55) / .45))
                    fr.paste((8, 4, 20), (0, 0), shade.resize((W, H)))
                    _add(fr, _glow(900, (255, 170, 40), .30 * e), W / 2, H * .75)
                    if t >= BOOM2:
                        s *= 1 + .13 * math.exp(-two * 6)
                    pulse = .5 + .5 * math.sin(t * 11)
                    _add(fr, fire, W / 2 + sx * .6, H * .72 + sy * .6) if e >= 1 and pulse > .25 else None
                    ti = title
                    g = ((p - .35) % 1.15) / .5  # 글자 위로 빛이 훑음
                    if p > .35 and g < 1:
                        m = Image.new("L", title.size, 0)
                        gx = -120 + (title.width + 240) * g
                        ImageDraw.Draw(m).polygon([(gx + 40, 0), (gx + 110, 0), (gx + 10, title.height), (gx - 60, title.height)], fill=230)
                        ti = title.copy()
                        ti.paste((255, 255, 255), (0, 0), ImageChops.multiply(m.filter(Blur(10)), face))
                    _stamp(fr, ti, W / 2 + sx * .6, H * .72 + sy * .6, s, .3 + .7 * e)
                p = after - .75
                if p >= 0:
                    e = fx.ease_out(min(1, p / .22))
                    _stamp(fr, sub, W / 2, H * .915 + 30 * (1 - e), 1, e)
            if boom > .12:  # 색 번짐
                a, b_, c = fr.split()
                o = int(13 * min(1, boom))
                fr = Image.merge("RGB", (ImageChops.offset(a, o, 0), b_, ImageChops.offset(c, -o, 0)))
            fl = max(0, 1 - abs(t - HIT) / .11, .85 * (1 - abs(t - BOOM2) / .09))
            if fl:
                fr = Image.blend(fr, Image.new("RGB", (W, H), (255, 250, 232)), .9 * fl)
            ImageDraw.Draw(fr).text((W - 32, 40), "제주유흥도감", font=fx.ko(20), fill=(255, 226, 150), anchor="rm", stroke_width=2, stroke_fill=(10, 8, 20))
            yield fr
    return encode(spread(frames, int(DUR * FPS) + 1, 6))
