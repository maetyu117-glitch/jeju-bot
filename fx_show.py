"""산 물건 자랑 영상: 로켓 발사, 우주, 신화, 입체 카메라 무빙, 전 재산 슬라이드."""
import math
import os
import random

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter, ImageOps

import fx
from fx_dock import _titles
from fx_park import BASE, FPS, H, W, _add, _glow, encode, spread

SPACE = ("지구", "달", "화성", "태양", "토성")
GODS = {"제우스의왕좌": (150, 190, 255), "아테나의방패": (255, 214, 120), "포세이돈의바다": (130, 240, 255),
        "올림포스산": (255, 236, 180), "파르테논신전": (255, 210, 130)}
FLY = {"전투기": (1.2, -.55)}  # 날아 들어오는 쪽
Blur = ImageFilter.GaussianBlur


def _open(*p):
    return Image.open(os.path.join(BASE, *p))


def _zoom(im, s, cx, cy, dx=0.0, dy=0.0, rot=0.0):
    """(cx,cy)를 고정점으로 s배, 부드럽게(소수점 이동)."""
    c, n = math.cos(rot) / s, math.sin(rot) / s
    ox, oy = cx + dx, cy + dy
    return im.transform((W, H), Image.AFFINE, (c, n, cx - c * ox - n * oy, -n, c, cy + n * ox - c * oy), Image.BILINEAR)


def _pre(im):
    """투명 가장자리에 검은 테가 안 생기게 미리 곱하기."""
    a = im.getchannel("A")
    return Image.merge("RGBA", (*ImageChops.multiply(im.convert("RGB"), Image.merge("RGB", (a, a, a))).split(), a))


def _over(bg, fg):
    a = ImageChops.invert(fg.getchannel("A"))
    return ImageChops.add(ImageChops.multiply(bg, Image.merge("RGB", (a, a, a))), fg.convert("RGB"))


def _stars(seed, n=260):
    r = random.Random(seed)
    im = Image.new("RGB", (W, H), (4, 4, 12))
    neb = ImageOps.fit(_open("창조의기둥.jpg").convert("RGB"), (W, H)).filter(Blur(46))
    im = ImageChops.screen(im, ImageEnhance.Brightness(neb).enhance(.30))
    d = ImageDraw.Draw(im)
    for _ in range(n):
        x, y, q, v = r.uniform(0, W), r.uniform(0, H), r.choice((.6, .8, 1.1, 1.7)), r.randint(120, 255)
        d.ellipse((x - q, y - q, x + q, y + q), fill=(v, v, min(255, v + 20)))
    return im


def _frame_box(im):
    """원본 사진 → 화면 꽉 차게 자를 때의 (크기, 왼쪽 위)."""
    s = max(W / im.width, H / im.height)
    w, h = round(im.width * s), round(im.height * s)
    return (w, h), ((w - W) // 2, (h - H) // 2)


def _dino(name):
    return os.path.exists(os.path.join(BASE, "dino", f"{name}.webp"))


def scene(name):
    """이름 → (0~1 시각을 받아 화면을 그리는 함수)"""
    if _dino(name):
        import fx_dino
        return fx_dino.scene(name)
    if name in GODS:
        bg = _open("toon", f"{name}_bg.jpg").convert("RGB").resize((W, H), Image.LANCZOS)
        fg = _open("toon", f"{name}_fg.png").convert("RGBA").resize((W, H), Image.LANCZOS)
        fg = _pre(fg)
        storm = name in ("제우스의왕좌", "포세이돈의바다")

        def f(t):
            b = _zoom(bg, 1.14 - .08 * t, W / 2, H / 2)
            flash = max(0, 1 - abs(t - .18) / .05, 1 - abs(t - .27) / .03, .7 * (1 - abs(t - .72) / .05)) if storm else 0
            b = ImageEnhance.Brightness(b).enhance((.72 if storm else .9) + 1.0 * flash + .12 * math.sin(t * 9))
            shake = 7 * flash
            g = _zoom(fg, 1.02 + .13 * fx.ease_in_out(t), W * .5, H * .62, shake * math.sin(t * 190), 60 * (1 - fx.ease_out(min(1, t / .25))) + shake * math.cos(t * 170))
            fr = _over(b, g)
            if storm and t > .1:
                k = .5 + .5 * math.sin(t * 22)
                pts = ((.445, .367), (.542, .363)) if name == "제우스의왕좌" else ((.27, .10),)
                s = 1.02 + .13 * fx.ease_in_out(t)
                for u, v in pts:
                    _add(fr, _glow(150, (90, 190, 255), .75 * k + .25), W * .5 + (W * u - W * .5) * s, H * .62 + (H * v - H * .62) * s)
            return fr
        return f
    im = _open(f"{name}.jpg").convert("RGB")
    if name in SPACE:
        m = _open("mask", f"{name}.png").convert("L").resize(im.size, Image.LANCZOS)
        box = m.point(lambda v: 255 if v > 90 else 0).getbbox()
        ob = im.convert("RGBA")
        ob.putalpha(m.filter(Blur(1.5)))
        ob = ob.crop(box)
        q = min((W * .86) / ob.width, (H * .80) / ob.height)
        ob = ob.resize((int(ob.width * q), int(ob.height * q)), Image.LANCZOS)
        lay = Image.new("RGBA", (W, H))
        lay.paste(ob, ((W - ob.width) // 2, int(H * .47 - ob.height / 2)))
        lay, st = _pre(lay), _stars(len(name) * 7 + ord(name[0]) % 97)
        col = {"지구": (80, 140, 255), "달": (230, 220, 180), "화성": (255, 130, 80), "태양": (255, 150, 40), "토성": (230, 205, 150)}[name]
        spin = {"토성": .05}.get(name, .30)

        def f(t):
            e = fx.ease_out(min(1, t / .62))
            s = .10 + .82 * e + .08 * t
            fr = _zoom(st, 1.04 + .22 * t, W / 2, H * .47)
            r = max(ob.size) * s * 1.55
            _add(fr, _glow(int(r), col, (.55 if name != "태양" else .95) + .06 * math.sin(t * 20)), W / 2, H * .47)
            return _over(fr, _zoom(lay, s, W / 2, H * .47, rot=spin * (t - 1)))
        return f
    size, (ox, oy) = _frame_box(im)
    big = im.resize(size, Image.LANCZOS).crop((ox, oy, ox + W, oy + H))
    mp = os.path.join(BASE, "mask", f"{name}.png")
    if im.width / im.height < 1.02 or not os.path.exists(mp):  # 정사각형에 가깝거나 오릴 것이 없는 사진: 카메라만 움직임
        up = im.height / im.width > .98

        def f(t):
            return _zoom(big, 1.03 + .16 * fx.ease_in_out(t), W * .5, H * (.5 if up else .55), 22 * (t - .5))
        return f
    m = _open("mask", f"{name}.png").convert("L").resize(size, Image.LANCZOS).crop((ox, oy, ox + W, oy + H))
    hole = m.filter(ImageFilter.MaxFilter(15)).filter(Blur(5))
    soft = big.copy()
    a = np.asarray(big).astype(np.float32)
    w = 1 - np.asarray(hole).astype(np.float32) / 255
    num = [np.asarray(Image.fromarray((a[..., i] * w).astype(np.uint8)).filter(Blur(38))).astype(np.float32) for i in range(3)]
    den = np.asarray(Image.fromarray((w * 255).astype(np.uint8)).filter(Blur(38))).astype(np.float32) / 255 + 4e-3
    soft = Image.fromarray(np.clip(np.stack([n / den for n in num], -1), 0, 255).astype(np.uint8))
    bg = Image.composite(soft, big, hole)  # 물건을 지운 뒷배경
    if name in FLY:
        bg = ImageOps.fit(_open("펜션.jpg").convert("RGB").crop((205, 0, 1075, 470)), (W, H), Image.LANCZOS).filter(Blur(2))
    fg = big.convert("RGBA")
    fg.putalpha(m.filter(Blur(.8)))
    fg = _pre(fg)
    bx = m.point(lambda v: 255 if v > 90 else 0).getbbox() or (0, 0, W, H)
    cx, cy = (bx[0] + bx[2]) / 2, (bx[1] + bx[3]) / 2
    edge = bx[3] >= H - 4
    if name in FLY:
        vx, vy = FLY[name]

        def f(t):
            e = fx.ease_out(min(1, t / .5))
            fr = _zoom(bg, 1.12, W / 2, H / 2, 40 * (.5 - t))
            k = 1 - e
            s = (.35 + .85 * e + .10 * t)
            return _over(fr, _zoom(fg, s, cx, cy, W * vx * k + (W / 2 - cx) + 5 * math.sin(t * 14), H * vy * k + (H * .46 - cy) + 9 * math.sin(t * 9), rot=.22 * k * (1 if vx > 0 else -1)))
        return f

    def f(t):
        e = fx.ease_in_out(t)
        return _over(_zoom(bg, 1.03 + .03 * e, W / 2, H / 2, 16 * (t - .5)),
                     _zoom(fg, 1.04 + .13 * e, cx, H if edge else cy, -14 * (t - .5)))
    return f


def _shine(fr, t, rnd):
    """금빛이 한 번 훑고 지나가고 반짝이가 뜬다."""
    p = (t - .30) / .32
    if 0 < p < 1:
        x = -260 + (W + 520) * p
        l = Image.new("L", (W, H), 0)
        ImageDraw.Draw(l).polygon([(x + 120, 0), (x + 210, 0), (x - 10, H), (x - 100, H)], fill=120)
        c = Image.new("RGB", (W, H))
        c.paste((255, 226, 160), (0, 0), l.filter(Blur(26)))
        fr.paste(ImageChops.screen(fr, c), (0, 0))
    for x, y, st, r in rnd:
        k = math.sin(max(0, min(1, (t - st) / .16)) * math.pi)
        if k > .05:
            _add(fr, _glow(int(r * 3), (255, 224, 150), .6 * k), x, y)
            d = ImageDraw.Draw(fr)
            for a, b in ((r, 1.3), (1.3, r)):
                d.polygon([(x - a * k, y), (x, y - b * k), (x + a * k, y), (x, y + b * k)], fill=(255, 250, 230))


def show(name, title, foot) -> bytes:
    if name == "로켓":
        return rocket(title, foot)
    f, dur, dino = scene(name), 4.6, _dino(name)
    r = random.Random(len(name) + ord(name[0]))
    sp = [(r.uniform(60, W - 60), r.uniform(80, H - 120), r.uniform(.32, .85), r.uniform(9, 22)) for _ in range(16)]

    n = int(dur * FPS)

    def frames(idx):
        for i in idx:
            t = i / n
            if dino and i == 0:  # 첫 장면은 표지
                t = .26 if name == "모사사우루스" else .66
            fr = f(t)
            if not dino:
                _shine(fr, t, sp)
            k = 1 if dino else min(1, .55 + t / .10)
            if k < 1:
                fr = ImageEnhance.Brightness(fr).enhance(k)
            _titles(fr, title, foot, fx.ease_out(fx.prog(t, .55, .12)))
            yield fr
    return encode(spread(frames, n + 1))


def slides(names, title, foot) -> bytes:
    """가진 것 여러 개를 이어서 (비싼 것이 마지막)."""
    each = 1.7

    def frames():
        prev = None
        for j, nm in enumerate(names):
            f, n, last = scene(nm), int(each * FPS), j == len(names) - 1
            n += 16 if last else 0
            for i in range(n + 1):
                t = i / n
                fr = f((.06 + .24 * t if nm == "모사사우루스" else .22 + .60 * t) if _dino(nm) else .25 + .75 * t if nm in SPACE or nm in FLY or nm in GODS else t)
                if prev is not None and i < 6:
                    fr = Image.blend(prev, fr, (i + 1) / 7)
                raw = fr.copy() if i == n else None
                _titles(fr, title, foot if last and t > .55 else nm, 1)
                yield fr
            prev = raw
    return encode(frames())


def rocket(title, foot) -> bytes:
    pad = _open("cut", "발사장.png").convert("RGB")
    src = _open("cut", "로켓.png").convert("RGBA")
    # 로켓 앞을 가리는 연기 (밝고 색이 옅은 곳)
    a = np.asarray(pad).astype(np.float32)
    mk = np.clip((a.min(-1) - 120) * 3, 0, 255)
    mk[:425] = 0
    mk[:, :265] = 0
    mk[:, 548:] = 0
    smoke = pad.convert("RGBA")
    smoke.putalpha(Image.fromarray(mk.astype(np.uint8)).filter(Blur(2)))
    top = a[:6].mean((0, 1))
    padm = Image.new("L", (W, H), 255)
    for y in range(110):
        padm.paste(int(255 * y / 110), (0, y, W, y + 1))
    stars = _stars(3, 330)
    earth = _open("지구.jpg").convert("RGB")
    em = _open("mask", "지구.png").convert("L").resize(earth.size)
    earth.putalpha(em)
    earth = earth.crop(em.point(lambda v: 255 if v > 90 else 0).getbbox()).resize((1500, 1500), Image.LANCZOS)
    rx, ground, rh = 479, 500, 262
    t0, dur = 1.6, 9.0  # 점화 시각, 길이
    rnd = random.Random(2)
    puffs = [(rnd.uniform(-1, 1), rnd.uniform(0, 1), rnd.uniform(.6, 1.5), rnd.uniform(0, 1.6)) for _ in range(70)]

    def alt(t):
        u = max(0, t - t0 - .35)
        return 26 * u ** 2.75

    def sky(c):
        ys = np.arange(H, dtype=np.float32)
        h = np.clip((c - ys) / 2300, 0, 1)[:, None]
        mid, hi = np.array((18, 46, 104), np.float32), np.array((3, 4, 14), np.float32)
        col = np.where(h < .4, top + (mid - top) * (h / .4), mid + (hi - mid) * ((h - .4) / .6))
        return Image.fromarray(np.repeat(col.clip(0, 255).astype(np.uint8)[:, None], W, 1)), float(np.clip((c - 1000) / 1500, 0, 1))

    def frames(idx):
        for i in idx:
            t = i / FPS
            h = alt(t)
            c = max(0.0, h - 45) if h < 6000 else h
            fr, sp = sky(c)
            if sp > 0:
                fr = ImageChops.screen(fr, ImageEnhance.Brightness(stars).enhance(sp))
            quake = 0 if t < t0 - .3 else 5 * math.exp(-max(0, t - t0 - 1.0) * .9) + (1.5 if sp < 1 else 0)
            sx, sy = quake * math.sin(t * 71), quake * math.cos(t * 83)
            if c < H:
                fr.paste(pad, (int(sx), int(c + sy)), padm)
            if sp > .25:  # 지구가 아래에서 떠오름
                k = fx.ease_out(min(1, (sp - .25) / .75))
                y = int(H - 210 * k)
                _add(fr, _glow(1900, (60, 130, 255), .55 * k), W / 2, y + 760)
                fr.paste(earth, (W // 2 - 750, y), earth.getchannel("A").point(lambda v: int(v * min(1, k * 1.4))))
            lit = fx.prog(t, t0 - .35, .4)
            end = fx.ease_in_out(fx.prog(t, 6.6, 2.2))  # 우주에서 비스듬히 멀어짐
            z = 1 + .55 * fx.ease_in_out(fx.prog(t, t0 + 1.0, 2.6)) - .55 * end
            by = ground - h + c + sy - 10 * fx.prog(t, t0 + .8, 2) - 85 * end
            bx = rx + sx + 170 * end
            ang = -32 * end
            hh = rh * z
            # 불꽃
            if lit > 0:
                fl = hh * (.55 + .5 * min(1, h / 300)) * lit * (.9 + .1 * math.sin(t * 90)) * (1 - .35 * end)
                lay = Image.new("L", (int(hh * .7), int(fl) + 90), 0)
                d = ImageDraw.Draw(lay)
                mx, ww = lay.width / 2, hh * .036
                d.polygon([(mx - ww, 48), (mx + ww, 48), (mx + ww * 1.9, 48 + fl * .42), (mx, 48 + fl), (mx - ww * 1.9, 48 + fl * .42)], fill=255)
                L = lay.width
                box = Image.new("RGB", (L, lay.height * 2))
                for rr, col in ((22, (255, 96, 20)), (10, (255, 170, 50)), (3, (255, 246, 214))):
                    g = Image.new("RGB", lay.size)
                    g.paste(col, (0, 0), lay.filter(Blur(rr * z)))
                    box.paste(ImageChops.screen(box.crop((0, lay.height - 48, L, lay.height * 2 - 48)), g), (0, lay.height - 48))
                box = box.rotate(ang, Image.BICUBIC)
                _add(fr, box, bx, by - 6)
                _add(fr, _glow(int(hh * 1.5), (255, 150, 60), .55 * lit * (1 - .4 * end)), bx - math.sin(math.radians(-ang)) * 30, by + 24)
            # 로켓
            r = src.resize((max(4, int(src.width * hh / src.height)), int(hh)), Image.LANCZOS)
            cv = Image.new("RGBA", (int(hh * 2.2), int(hh * 2.2)))
            cv.paste(r, ((cv.width - r.width) // 2, cv.height // 2 - r.height))
            cv = _pre(cv).rotate(ang, Image.BICUBIC)
            x, y = int(bx - cv.width / 2), int(by - cv.height / 2)
            lay = Image.new("RGBA", (W, H))
            lay.paste(cv, (x, y))
            fr = _over(fr, lay)
            if c < H and lit > 0:  # 발사대 연기
                s2 = Image.new("L", (W, H), 0)
                d = ImageDraw.Draw(s2)
                for u, v, q, st in puffs:
                    p = (t - t0 - st * .8) / 2.6
                    if 0 < p < 1.6:
                        e = 1 - math.exp(-p * 2.2)
                        rr = 26 + 92 * e * q
                        px, py = rx + u * (60 + 330 * e), 590 - v * 95 * e + c
                        d.ellipse((px - rr, py - rr * .8, px + rr, py + rr * .8), fill=int(235 * min(1, p * 5) * max(0, 1 - p * .45)))
                s2 = s2.filter(Blur(11))
                tex = Image.blend(Image.new("RGB", (W, H), (250, 240, 228)), Image.new("RGB", (W, H), (255, 176, 96)), .35 * max(0, 1 - (t - t0) / 3))
                fr.paste(tex, (0, 0), s2)
                if t < t0 + 1.2:
                    fr.paste(smoke, (int(sx), int(c + sy)), smoke)
            v = max(0, 1 - abs(t - t0) / .16)
            if v:
                fr = Image.blend(fr, Image.new("RGB", (W, H), (255, 236, 200)), .55 * v)
            if t < t0 - .1:  # 카운트다운
                n = 3 - int(t / .5)
                if 1 <= n <= 3:
                    p = (t % .5) / .5
                    im = Image.new("RGBA", (W, H))
                    ImageDraw.Draw(im).text((W / 2, H * .45), str(n), font=fx.ko(int(300 - 70 * p)), fill=(255, 214, 120, int(255 * (1 - p * .7))), anchor="mm", stroke_width=6, stroke_fill=(20, 12, 10, int(220 * (1 - p * .7))))
                    fr.paste(im, (0, 0), im)
            _titles(fr, title, foot, fx.ease_out(fx.prog(t, 7.4, .5)))
            yield fr
    return encode(spread(frames, int(dur * FPS) + 1))
