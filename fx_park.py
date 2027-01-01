"""차고 주차 영상: 문이 열리고, 산 차가 들어와 멈추면 조명이 켜진다."""
import functools
import os
import random
import subprocess
import tempfile

from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter, ImageOps

import fx

W, H, FPS = 960, 640, 12 if fx.SLOW else 20
BASE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "shop")
WALL = 372          # 뒷벽과 바닥이 만나는 높이
DOOR_TOP = 172
GOLD, CREAM = (226, 188, 112), (250, 243, 228)
# 바라보는 쪽(1=오른쪽), 전조등 위치(가로·세로 비율)
CARS = {"경차": (1, ((.66, .50), (.95, .46))), "SUV": (-1, ((.36, .49), (.03, .42))), "벤츠": (1, ((.59, .56), (.97, .50))),
        "포르쉐": (-1, ((.20, .56), (.02, .50))), "람보르기니": (1, ((.60, .57), (.97, .50))),
        "롤스로이스": (-1, ((.32, .43), (.02, .40))), "부가티": (1, ((.36, .60), (.93, .51))),
        "페라리": (-1, ((.37, .61), (.10, .47))), "파가니": (-1, ((.39, .51), (.09, .37))),
        "할리데이비슨": (1, ((.96, .29),)), "두카티": (1, ((.86, .34),)), "가와사키": (1, ()),
        "아구스타": (1, ((.92, .30),)), "브로슈페리어": (1, ((.79, .10),))}
SCALE = {"할리데이비슨": .90, "두카티": .78, "가와사키": .64, "아구스타": .80, "브로슈페리어": .86}  # 오토바이는 차보다 작게
_cut = {}


def _car(name):
    if name not in _cut:
        im = Image.open(os.path.join(BASE, "cut", f"{name}.png")).convert("RGBA")
        im = im.crop(im.getchannel("A").point(lambda v: 255 if v > 40 else 0).getbbox())
        im.thumbnail((900, 700), Image.LANCZOS)
        _cut[name] = im
    return _cut[name]


def _glow(size, col, power=1.0):
    """둥근 빛. 같은 빛은 한 번만 만들어 둠 (장면마다 새로 만들면 느림)"""
    if size > 420:
        return _glow_new(size, col, power)
    return _glow_kept(size, tuple(col), round(power, 2)).copy()


def _glow_new(size, col, power):
    g = Image.radial_gradient("L").resize((size, size))
    a = ImageOps.invert(g).point(lambda v: int(min(255, max(0, v - 75) * 1.42) * power) if v > 75 else 0)
    im = Image.new("RGB", (size, size), (0, 0, 0))
    im.paste(col, (0, 0), a)
    return im


_glow_kept = functools.lru_cache(600)(_glow_new)


def _add(frame, layer, cx, cy):
    """빛 더하기(스크린 합성)."""
    x, y = int(cx - layer.width / 2), int(cy - layer.height / 2)
    x0, y0, x1, y1 = max(0, x), max(0, y), min(W, x + layer.width), min(H, y + layer.height)
    if x1 <= x0 or y1 <= y0:
        return
    part = layer.crop((x0 - x, y0 - y, x1 - x, y1 - y))
    frame.paste(ImageChops.screen(frame.crop((x0, y0, x1, y1)), part), (x0, y0))


def _room(doors, lit):
    """차고 안. doors: [(왼쪽, 오른쪽)]. lit=True 면 조명 켜진 모습."""
    S = 2
    im = Image.new("RGB", (W * S, H * S), (0, 0, 0))
    d = ImageDraw.Draw(im)
    k = 1.0 if lit else 0.52

    def c(r, g, b):
        return int(r * k), int(g * k), int(b * k)
    for y in range(H * S):  # 천장 → 벽 → 바닥
        v = y / S
        if v < 96:
            col = c(20 + v * .12, 19 + v * .12, 23 + v * .12)
        elif v < WALL:
            q = (v - 96) / (WALL - 96)
            col = c(66 - 26 * q, 61 - 25 * q, 64 - 25 * q)
        else:
            q = (v - WALL) / (H - WALL)
            col = c(34 + 34 * q, 32 + 32 * q, 37 + 33 * q)
        d.line((0, y, W * S, y), fill=col)
    for x in range(0, W + 1, 80):  # 벽 패널
        d.line((x * S, 96 * S, x * S, WALL * S), fill=c(30, 27, 30), width=3)
        d.line((x * S + 3, 96 * S, x * S + 3, WALL * S), fill=c(88, 80, 80), width=1)
    for i in range(-14, 15):  # 바닥 타일 (소실점 원근)
        d.line((W / 2 * S + i * 46 * S, WALL * S, W / 2 * S + i * 172 * S, H * S), fill=c(26, 24, 28), width=2)
    for q in (.07, .17, .31, .51, .78):
        y = (WALL + (H - WALL) * q) * S
        d.line((0, y, W * S, y), fill=c(26, 24, 28), width=2)
    for a, b in doors:  # 문틀
        d.rectangle(((a - 9) * S, (DOOR_TOP - 9) * S, (b + 9) * S, WALL * S), fill=c(24, 21, 24))
        d.rectangle(((a - 9) * S, (DOOR_TOP - 9) * S, (b + 9) * S, WALL * S), outline=c(196, 158, 92), width=3)
    im = im.resize((W, H), Image.LANCZOS)
    if lit:  # 천장 LED 와 바닥 반사
        L = Image.new("RGB", (W, H), (0, 0, 0))
        g = ImageDraw.Draw(L)
        for i in (-2, -1, 0, 1, 2):
            g.line((W / 2 + i * 118, 92, W / 2 + i * 330, 0), fill=(255, 238, 208), width=9)
        g.line((0, 97, W, 97), fill=(255, 205, 130), width=4)
        g.line((0, WALL - 1, W, WALL - 1), fill=(210, 160, 88), width=3)
        soft = L.filter(ImageFilter.GaussianBlur(16))
        im = ImageChops.screen(ImageChops.screen(im, soft), L)
        fl = ImageOps.flip(soft.crop((0, 0, W, 97))).resize((W, H - WALL)).filter(ImageFilter.GaussianBlur(14))
        im.paste(ImageChops.screen(im.crop((0, WALL, W, H)), ImageEnhance.Brightness(fl).enhance(.55)), (0, WALL))
    rnd = random.Random(4)
    px = im.load()
    for _ in range(9000):  # 약한 질감
        x, y = rnd.randrange(W), rnd.randrange(WALL, H)
        n = rnd.randint(-5, 7)
        px[x, y] = tuple(max(0, min(255, v + n)) for v in px[x, y])
    return im


def _shutter(w, h):
    im = Image.new("RGB", (w, h))
    d = ImageDraw.Draw(im)
    for y in range(h):
        q = (y % 25) / 25
        v = int(74 - 34 * q) if q > .08 else 18
        d.line((0, y, w, y), fill=(v, v - 3, v))
    d.rectangle((0, h - 7, w, h), fill=(150, 120, 70))
    return im


def _draw_car(frame, name, scale_w, cx, base, bright, lamp, op=1.0):
    src = _car(name)
    w = max(8, int(scale_w))
    h = int(src.height * w / src.width)
    im = src.resize((w, h), Image.BILINEAR)
    if op < 1:
        im.putalpha(im.getchannel("A").point(lambda v: int(v * op)))
    a = im.getchannel("A")
    x, y = int(cx - w / 2), int(base - h)
    # 바닥 반사 + 그림자
    ref_h = int(h * .42)
    ref = ImageOps.flip(im).resize((w, h)).crop((0, 0, w, ref_h)).filter(ImageFilter.GaussianBlur(5))
    fade = Image.linear_gradient("L").resize((w, ref_h)).point(lambda v: int((255 - v) * .20))
    frame.paste(ImageEnhance.Brightness(ref.convert("RGB")).enhance(bright), (x, y + h - int(h * .05)),
                ImageChops.multiply(ref.getchannel("A"), fade))
    pad = 40
    sh = Image.new("L", (w + pad * 2, h + pad * 2), 0)
    sh.paste(a.crop((0, int(h * .5), w, h)), (pad, pad + int(h * .5)))
    sh = sh.filter(ImageFilter.GaussianBlur(max(3, w // 55))).point(lambda v: int(v * .85))
    frame.paste((3, 2, 4), (x - pad, y - pad + max(3, w // 38)), sh)
    frame.paste(ImageEnhance.Brightness(im.convert("RGB")).enhance(bright), (x, y), a)
    if lamp > 0:
        for i, (fx_, fy) in enumerate(CARS[name][1]):
            s = int(w * (.52 if i == 0 else .26))
            _add(frame, _glow(s, (255, 244, 220), .85 * lamp), x + w * fx_, y + h * fy)
            _add(frame, _glow(max(6, s // 4), (255, 255, 255), lamp), x + w * fx_, y + h * fy)


def video(names, title, foot) -> bytes:
    """names: 주차할 차 1~3대 (먼저 들어올 순서)."""
    names = [n for n in names if n in CARS][:3]
    n = len(names)
    bay = W / n
    full = {1: 660, 2: 452, 3: 312}[n]
    # 오른쪽을 보는 차는 왼쪽 자리에 두면 서로 마주 봄
    order = sorted(range(n), key=lambda i: -CARS[names[i]][0])
    slot = {i: s for s, i in enumerate(order)}
    info = []
    for i, nm in enumerate(names):
        cx = bay * (slot[i] + .5)
        dw = full * (.50 if n > 1 else .44)
        dx = cx - CARS[nm][0] * full * .10
        info.append((nm, cx, dx, (int(dx - dw / 2), int(dx + dw / 2))))
    doors = [i[3] for i in info]
    dark, lit = _room(doors, False), _room(doors, True)
    dw, dh = doors[0][1] - doors[0][0], WALL - DOOR_TOP
    city = ImageOps.fit(Image.open(os.path.join(BASE, "펜트하우스.jpg")).convert("RGB"), (W, dh + 20))
    city = city.filter(ImageFilter.GaussianBlur(2.2)).crop((0, 0, W, dh))
    city.paste(Image.new("RGB", (W, 26), (22, 20, 26)), (0, dh - 26))
    shutter = _shutter(dw, dh)
    gap, drive = 1.45, 1.6
    start = [.75 + i * gap for i in range(n)]
    t_lit = start[-1] + drive + .15
    total = t_lit + 1.7
    base_y = {1: 566, 2: 548, 3: 530}[n]

    def frames():
        for f in range(int(total * FPS) + 1):
            t = f / FPS
            on = fx.prog(t, t_lit, .5)
            if 0 < on < .45:  # 형광등처럼 한 번 깜빡
                on = .75 if on < .2 else .15
            fr = Image.blend(dark, lit, on)
            for i, (nm, cx, dx, (a, b)) in enumerate(info):
                o = fx.ease_in_out(fx.prog(t, start[i] - .6, .7)) - fx.ease_in_out(fx.prog(t, start[i] + drive * .75, .6))
                y = int(dh * o)
                if y > 0:
                    fr.paste(ImageEnhance.Brightness(city.crop((a, 0, b, dh))).enhance(1.15), (a, DOOR_TOP))
                fr.paste(shutter.crop((0, y, dw, dh)) if on <= 0 else
                         ImageEnhance.Brightness(shutter.crop((0, y, dw, dh))).enhance(1 + .7 * on), (a, DOOR_TOP)) if y < dh else None
            if on > 0:
                for nm, cx, *_ in info:
                    _add(fr, ImageEnhance.Brightness(spot).enhance(on), cx, base_y - 20)
            cars = []
            for i, (nm, cx, dx, _) in enumerate(info):
                p = fx.prog(t, start[i], drive)
                if p <= 0:
                    continue
                e = fx.ease_out(p) if p < 1 else 1
                e = .35 * p + .65 * e
                sw = full * SCALE.get(nm, 1) * (.40 + .60 * e)
                dip = 3 * max(0, 1 - abs(t - start[i] - drive) / .18)  # 멈출 때 살짝 숙임
                lamp = fx.prog(p, 0, .12) * (1 - fx.prog(t, t_lit + .5, .5) * .85)
                cars.append((e, nm, sw, dx + (cx - dx) * e, WALL + 6 + (base_y - WALL - 6) * e + dip, .52 + .5 * on + .1 * (1 - on) * e, lamp, min(1, p / .1)))
            for _, *c in sorted(cars, key=lambda c: c[0]):
                _draw_car(fr, *c)
            d = ImageDraw.Draw(fr)
            d.text((34, 40), title, font=fx.ko(27), fill=CREAM, anchor="lm", stroke_width=2, stroke_fill=(12, 10, 14))
            d.text((W - 34, 40), "제주유흥도감", font=fx.ko(19), fill=(200, 188, 168), anchor="rm", stroke_width=2, stroke_fill=(12, 10, 14))
            q = fx.ease_out(fx.prog(t, t_lit + .35, .45))
            if q > 0:
                box = Image.new("RGBA", (W, 62), (10, 8, 12, int(205 * q)))
                b = ImageDraw.Draw(box)
                b.line((0, 0, W, 0), fill=GOLD + (int(255 * q),), width=2)
                b.text((W / 2, 32), foot, font=fx.ko(27), fill=GOLD + (int(255 * q),), anchor="mm")
                fr.paste(box, (0, H - 62), box)
            yield fr

    spot = _glow(int(full * 1.35), (120, 98, 66)).resize((int(full * 1.35), int(full * .42)))
    return encode(frames())


def spread(make, total, k=4):
    """장면을 k개 줄로 나눠 동시에 그리고 순서대로 내보냄. make(번호들) → 그 번호의 장면들."""
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(k) as ex:
        gens = [make(range(j, total, k)) for j in range(k)]
        fut = [ex.submit(next, g, None) for g in gens]
        for i in range(total):
            fr = fut[i % k].result()
            if i + k < total:
                fut[i % k] = ex.submit(next, gens[i % k], None)
            yield fr


def encode(frames) -> bytes:
    with tempfile.TemporaryDirectory() as td:
        out = os.path.join(td, "p.mp4")
        cmd = [fx.FFMPEG, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
               "-i", "-", "-an", "-vf", "tpad=stop_mode=clone:stop_duration=25", "-c:v", "libx264", "-preset", "fast",
               "-crf", "28", "-pix_fmt", "yuv420p", "-movflags", "+faststart", out]
        p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        for fr in frames:
            p.stdin.write(fr.tobytes())
        p.stdin.close()
        if p.wait():
            raise RuntimeError("ffmpeg")
        with open(out, "rb") as fh:
            return fh.read()
