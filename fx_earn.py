"""미션판 · 돈벼락 · 배달 · 내 가게 · 은행 털기 그림 (전부 직접 그림). 결과는 부르는 쪽에서 정해져 들어옴."""
import functools
import io
import math
import random

from PIL import Image, ImageChops, ImageDraw, ImageFilter

import fx
from fx_misc import BLUE, GOLD, RED, WHITE, _coins, _rays, _tag, _w
from fx_park import FPS, H, W, _add, _glow, encode, spread
from fx_power import _stamp

INK = (24, 18, 36)


def _jpg(im) -> bytes:
    b = io.BytesIO()
    im.convert("RGB").save(b, "JPEG", quality=92)
    return b.getvalue()


def _v(top, bot, w=W, h=H):
    """위아래 색 번짐"""
    return Image.composite(Image.new("RGB", (w, h), bot), Image.new("RGB", (w, h), top), Image.linear_gradient("L").resize((w, h)))


def _box(d, xy, r, fill, w=4, line=INK):
    d.rounded_rectangle(xy, r, fill=fill, outline=line, width=w)


# ---------------------------------------------------------------- 미션판
def mission_card(who, day, rows, bonus, allof) -> bytes:
    """rows: (이름, 한 수, 목표, 상금 글, 깼는지)"""
    im = _v((38, 52, 120), (18, 14, 44), 1200, 760)
    d = ImageDraw.Draw(im)
    d.text((48, 62), f"{day} 오늘의 미션", font=fx.ko(48), fill=(255, 236, 160), anchor="lm", stroke_width=4, stroke_fill=INK)
    d.text((1152, 46), "제주유흥도감", font=fx.ko(24), fill=(255, 226, 150), anchor="rm")
    d.text((1152, 84), f"{who}님", font=fx.ko(28), fill=(220, 226, 255), anchor="rm")
    for i, (n, a, b, p, ok) in enumerate(rows):
        y = 124 + i * 156
        _box(d, (40, y, 1160, y + 138), 26, (34, 74, 66) if ok else (46, 44, 88), 4, (120, 236, 160) if ok else (96, 92, 160))
        d.ellipse((66, y + 31, 142, y + 107), fill=(70, 210, 120) if ok else (70, 66, 124), outline=(240, 250, 240) if ok else (130, 124, 190), width=4)
        if ok:
            d.line(((86, y + 70), (100, y + 86), (124, y + 54)), fill=(255, 255, 255), width=10, joint="curve")
        else:
            d.text((104, y + 69), str(i + 1), font=fx.ko(40), fill=(226, 224, 255), anchor="mm")
        d.text((170, y + 44), n, font=fx.ko(38), fill=(255, 255, 255), anchor="lm")
        d.text((1130, y + 44), p, font=fx.ko(36), fill=(255, 220, 110), anchor="rm")
        d.rounded_rectangle((170, y + 80, 970, y + 110), 15, fill=(22, 20, 46))
        if a:
            d.rounded_rectangle((170, y + 80, 170 + max(30, int(800 * a / b)), y + 110), 15, fill=(90, 226, 140) if ok else (255, 176, 60))
        d.text((1130, y + 95), f"{a} / {b}", font=fx.ko(32), fill=(226, 230, 250), anchor="rm")
    _box(d, (40, 600, 1160, 724), 26, (150, 92, 20) if allof else (60, 42, 60), 5, (255, 214, 100))
    d.text((80, 662), "셋 다 깨면 보너스" if not allof else "모두 완료! 내일 또 만나요", font=fx.ko(40), fill=(255, 246, 220), anchor="lm")
    d.text((1122, 662), f"+{bonus}", font=fx.ko(54), fill=(255, 226, 110), anchor="rm", stroke_width=3, stroke_fill=INK)
    return _jpg(im)


# ---------------------------------------------------------------- 돈벼락
@functools.lru_cache(1)
def _bill():
    b = Image.new("RGBA", (150, 72))
    d = ImageDraw.Draw(b)
    d.rounded_rectangle((1, 1, 148, 70), 8, fill=(246, 214, 96), outline=(150, 104, 24), width=3)
    d.rounded_rectangle((9, 9, 140, 62), 5, outline=(190, 142, 40), width=2)
    d.ellipse((92, 16, 132, 56), fill=(255, 236, 160), outline=(170, 120, 30), width=2)
    d.text((48, 36), "50000", font=fx.ko(22), fill=(120, 80, 16), anchor="mm")
    d.text((112, 36), "수", font=fx.ko(24), fill=(150, 100, 20), anchor="mm")
    return b


@functools.lru_cache(1)
def rain() -> bytes:
    """먹구름 → 번쩍 → 지폐와 금화가 쏟아짐"""
    bg, cs, bill = _v((44, 30, 92), (16, 12, 34)), _coins(), _bill()
    r = random.Random(8)
    bills = [(r.uniform(0, W), r.uniform(1.0, 4.4), r.uniform(190, 330), r.uniform(0, 6.3), r.uniform(.8, 1.5)) for _ in range(95)]
    coins = [(r.uniform(0, W), r.uniform(1.0, 4.2), r.uniform(420, 700), r.uniform(.5, 1), r.randrange(8)) for _ in range(90)]
    city = [(x, r.randint(70, 200)) for x in range(0, W, 74)]
    title, sub = _w("돈벼락!!", 150, GOLD), _w("먼저 줍는 사람이 임자!", 56, WHITE)
    white = Image.new("RGB", (W, H), (255, 255, 240))

    def frames(idx):
        for i in idx:
            t = i / FPS if i else 3.4
            fr = bg.copy()
            _add(fr, _glow(900, (255, 180, 70), .2 + .35 * min(1, max(0, t - 1))), W / 2, 250)
            d = ImageDraw.Draw(fr)
            for x, h in city:
                d.rectangle((x, H - h, x + 66, H), fill=(18, 15, 36))
                for yy in range(H - h + 12, H - 8, 24):
                    for xx in (x + 12, x + 38):
                        if (xx * 7 + yy * 3) % 5 < 3:
                            d.rectangle((xx, yy, xx + 12, yy + 11), fill=(255, 214, 120))
            for x, st, v, s, f in coins:
                y = -50 + v * (t - st)
                if 0 < t - st and y < H:
                    c = cs[(i // 2 + f) % 8]
                    c = c.resize((int(c.width * s), int(c.height * s)))
                    fr.paste(c, (int(x), int(y)), c)
            for x, st, v, ph, s in bills:
                p = t - st
                y = -80 + v * p
                if 0 < p and y < H + 40:
                    k = math.cos(ph + p * 5)
                    b = bill.resize((int(150 * s), max(6, int(72 * s * abs(k))))).rotate(22 * math.sin(ph + p * 2.4), Image.BILINEAR, expand=True)
                    fr.paste(b, (int(x + 46 * math.sin(ph + p * 2.4) - b.width / 2), int(y - b.height / 2)), b)
            d = ImageDraw.Draw(fr)
            for k, (x, y, q) in enumerate(((120, 30, 120), (300, 10, 150), (500, 24, 160), (700, 8, 150), (880, 34, 120))):
                x += 10 * math.sin(t * 1.5 + k)
                d.ellipse((x - q, y - q * .7, x + q, y + q * .62), fill=(86, 76, 130), outline=(52, 44, 92), width=5)
            if 1.0 < t < 1.35 or 1.5 < t < 1.7:
                z = random.Random(int(t * 10))
                p = [(W / 2 + z.uniform(-60, 60) * (j > 0), 60 + j * 62) for j in range(9)]
                d.line(p, fill=(255, 250, 190), width=12, joint="curve")
                fr = Image.blend(fr, white, .45)
            e = min(1, max(0, t - 1.35) / .22)
            if e:
                _stamp(fr, title, W / 2, H * .43, (2 - e) * (1 + .03 * math.sin(t * 7)), e)
            if t > 1.9:
                _stamp(fr, sub, W / 2, H * .64, 1, min(1, (t - 1.9) / .25))
            _tag(fr, "수빈이가 쏜다")
            yield fr
    return encode(spread(frames, int(5.6 * FPS)))


# ---------------------------------------------------------------- 배달
RIDE_REVEAL = 4.0


@functools.lru_cache(1)
def _scooter():
    """스쿠터와 배달 기사 (바퀴는 따로) 2배로 그려 줄임"""
    im = Image.new("RGBA", (880, 760))
    d = ImageDraw.Draw(im)
    w = 10
    d.rounded_rectangle((60, 250, 290, 450), 26, fill=(246, 76, 60), outline=INK, width=w)   # 배달통
    d.rounded_rectangle((60, 250, 290, 300), 20, fill=(210, 44, 40), outline=INK, width=w)
    d.text((175, 372), "수빈배달", font=fx.ko(46), fill=(255, 255, 255), anchor="mm")
    d.polygon(((120, 560), (160, 462), (420, 462), (470, 590), (620, 590), (650, 400), (720, 400), (740, 640), (560, 660), (150, 650)), fill=(255, 196, 50), outline=INK, width=w)  # 차체
    d.rounded_rectangle((150, 440, 440, 486), 22, fill=(60, 48, 66), outline=INK, width=w)   # 안장
    d.line(((690, 420), (640, 300)), fill=INK, width=34)
    d.line(((690, 420), (640, 300)), fill=(150, 156, 170), width=16)
    d.ellipse((690, 420, 760, 490), fill=(255, 250, 200), outline=INK, width=w)               # 전조등
    d.line(((330, 450), (480, 470), (500, 600)), fill=INK, width=78, joint="curve")           # 다리
    d.line(((330, 450), (480, 470), (500, 600)), fill=(60, 84, 160), width=56, joint="curve")
    d.rounded_rectangle((464, 580, 570, 626), 20, fill=(250, 250, 250), outline=INK, width=w)
    d.polygon(((280, 460), (300, 250), (400, 220), (440, 300), (410, 460)), fill=(70, 196, 160), outline=INK, width=w)  # 몸
    d.line(((390, 280), (520, 350), (640, 310)), fill=INK, width=62, joint="curve")           # 팔
    d.line(((390, 280), (520, 350), (640, 310)), fill=(70, 196, 160), width=42, joint="curve")
    d.ellipse((606, 282, 662, 338), fill=(255, 220, 190), outline=INK, width=w)
    d.ellipse((290, 50, 480, 240), fill=(255, 220, 190), outline=INK, width=w)                # 얼굴
    d.pieslice((270, 26, 490, 246), 170, 365, fill=(246, 76, 60), outline=INK, width=w)       # 헬멧
    d.rounded_rectangle((376, 120, 494, 172), 20, fill=(150, 220, 250), outline=INK, width=8)
    d.arc((400, 176, 456, 214), 10, 170, fill=INK, width=8)
    return im.resize((440, 380), Image.LANCZOS)


def _wheel(d, x, y, a, r=46):
    d.ellipse((x - r, y - r, x + r, y + r), fill=(40, 36, 50), outline=INK, width=5)
    d.ellipse((x - r * .58, y - r * .58, x + r * .58, y + r * .58), fill=(214, 220, 230), outline=INK, width=3)
    for k in range(3):
        c, s = math.cos(a + k * 2.094) * r * .55, math.sin(a + k * 2.094) * r * .55
        d.line((x, y, x + c, y + s), fill=INK, width=5)


@functools.lru_cache(3)
def _road(route):
    """뒤로 흘러가는 풍경 (옆으로 이어지는 긴 그림)"""
    L = W * 2
    sky = (((130, 200, 246), (244, 232, 206)), ((70, 170, 236), (196, 238, 250)), ((96, 120, 190), (246, 190, 140)))[route]
    im = _v(*sky, L, H)
    d, r = ImageDraw.Draw(im), random.Random(route + 3)
    for k in range(9):
        x, y = k * L // 9 + r.randint(0, 80), r.randint(50, 150)
        for dx, q in ((-46, 24), (0, 36), (44, 26)):
            d.ellipse((x + dx - q, y - q, x + dx + q, y + q), fill=(255, 255, 255))
    if route == 0:
        for x in range(0, L, 120):
            h = r.randint(140, 290)
            c = r.choice(((232, 150, 130), (150, 180, 220), (240, 206, 140), (170, 206, 170), (206, 170, 214)))
            d.rectangle((x + 4, 470 - h, x + 114, 470), fill=c, outline=INK, width=4)
            for yy in range(490 - h, 440, 44):
                for xx in (x + 20, x + 66):
                    d.rectangle((xx, yy, xx + 30, yy + 24), fill=(250, 244, 200), outline=INK, width=2)
    elif route == 1:
        d.rectangle((0, 300, L, 470), fill=(36, 130, 196))
        for k in range(60):
            x, y = r.randint(0, L), r.randint(312, 440)
            d.arc((x, y, x + 50, y + 14), 180, 360, fill=(200, 238, 250), width=4)
        for x in (300, 1260):
            d.polygon(((x, 300), (x + 90, 236), (x + 190, 226), (x + 300, 300)), fill=(70, 140, 100), outline=INK, width=4)
        for x in range(60, L, 480):
            d.line((x, 470, x + 14, 330), fill=(130, 90, 56), width=16)
            for a in range(-160, 20, 30):
                d.line((x + 14, 330, x + 14 + 74 * math.cos(math.radians(a)), 340 + 62 * math.sin(math.radians(a))), fill=(50, 150, 84), width=14)
    else:
        for k, (c, top) in enumerate((((94, 110, 150), 170), ((66, 120, 96), 270))):
            for x in range(-200, L + 200, 480):
                q = x + k * 210
                d.polygon(((q - 260, 470), (q - 40, top), (q + 40, top), (q + 280, 470)), fill=c, outline=INK, width=4)
                if not k:
                    d.polygon(((q - 74, top + 36), (q - 40, top), (q + 40, top), (q + 82, top + 36), (q + 30, top + 24), (q, top + 46), (q - 34, top + 24)), fill=(250, 250, 255))
        for x in range(30, L, 130):
            d.polygon(((x, 470), (x + 34, 372), (x + 68, 470)), fill=(38, 92, 66), outline=INK, width=4)
    d.rectangle((0, 466, L, H), fill=(92, 92, 108))
    d.rectangle((0, 462, L, 476), fill=(214, 206, 190), outline=INK, width=2)
    for x in range(0, L, 160):
        d.rounded_rectangle((x, 556, x + 90, 568), 6, fill=(250, 236, 160))
    return im


def ride(route, food, place, won) -> bytes:
    """won 이 비면 실패"""
    road, sc = _road(route), _scooter()
    name = ("시내길", "해안도로", "한라산 지름길")[route]
    lab = _w("배달 완료!" if won else "앗, 미끄덩!", 116, GOLD if won else BLUE)
    sub = _w(f"+{won}" if won else "음식을 쏟았어요…", 70, WHITE)
    tag, parts = f"{food} → {place}", fx.confetti(90, W, H, 4)
    drops = [(random.Random(k).uniform(-1, 1), random.Random(k + 50).uniform(.4, 1), random.Random(k + 7).choice(((250, 240, 220), (236, 120, 70), (120, 190, 90)))) for k in range(30)]

    def frames(idx):
        for i in idx:
            t = i / FPS
            a = t - RIDE_REVEAL
            go = min(t, RIDE_REVEAL - .1)
            x = (go * 560 + 60 * go * go) % (W * 2)
            fr = Image.new("RGB", (W, H))
            fr.paste(road, (int(-x), 0))
            if x > W:
                fr.paste(road, (int(W * 2 - x), 0))
            risk = route and RIDE_REVEAL - 1.2 < t < RIDE_REVEAL
            bob = 5 * math.sin(t * 22) + (9 * math.sin(t * 47) if risk else 0)
            sx, sy = W * .44 + 40 * math.sin(t * 1.3), 360 + bob
            d = ImageDraw.Draw(fr)
            if a < 0:
                for k in range(7):
                    y = 210 + k * 48
                    q = (t * 1500 + k * 230) % (W + 300)
                    d.line((W - q, y, W - q + 130, y), fill=(255, 255, 255), width=4)
            rot = (-9 * math.sin(t * 26) if risk else 0) if a < 0 else 0 if won else -74 * min(1, a / .3)
            s = sc.rotate(rot, Image.BICUBIC, expand=True) if rot else sc
            if a < 0 or won:
                for wx in (-128, 126):
                    _wheel(d, sx + wx, sy + 154, go * 16)
            _stamp(fr, s, sx, sy if won or a < 0 else sy + 40)
            if risk:
                _stamp(fr, _w("위험!", 84, RED), W * .76, 190 + 6 * math.sin(t * 40), 1 + .06 * math.sin(t * 36))
            if a > 0:
                d = ImageDraw.Draw(fr)
                if not won:
                    for u, v, c in drops:
                        q = (sx - 60 + u * 460 * a, 330 - 620 * v * a + 900 * a * a)
                        if q[1] < H:
                            d.ellipse((q[0] - 13, q[1] - 13, q[0] + 13, q[1] + 13), fill=c, outline=INK, width=3)
                k = fx.prog(t, RIDE_REVEAL + .1, .3)
                fr = Image.blend(fr, Image.new("RGB", (W, H), (16, 14, 40)), .45 * k)
                fr = ImageChops.screen(fr, _rays(W / 2, H * .4, t, (255, 190, 70) if won else (100, 140, 220), .55 * k))
                if won:
                    fx.draw_confetti(fr, parts, a, H)
                e = min(1, a / .2)
                _stamp(fr, lab, W / 2, H * .38, 1.8 - .8 * e, e)
                if a > .35:
                    _stamp(fr, sub, W / 2, H * .60, 1, min(1, (a - .35) / .2))
            _tag(fr, f"{name} · {tag}")
            yield fr
    return encode(spread(frames, int((RIDE_REVEAL + 2.2) * FPS)))


# ---------------------------------------------------------------- 내 가게
#         벽, 차양 두 색, 간판, 메뉴
LOOK = (((214, 160, 104), (236, 96, 60), (255, 244, 220), (120, 60, 30), "붕어빵"), ((250, 220, 130), (230, 60, 60), (255, 255, 255), (190, 40, 40), "떡볶이 · 김밥"),
        ((226, 206, 186), (70, 110, 90), (250, 246, 236), (60, 44, 36), "커피 · 케이크"), ((150, 200, 226), (30, 90, 170), (255, 255, 255), (20, 60, 120), "활어회 · 해물탕"),
        ((196, 120, 90), (90, 40, 30), (244, 200, 120), (66, 24, 20), "흑돼지 오겹살"), ((240, 232, 214), (120, 30, 60), (250, 214, 120), (70, 16, 40), "스테이크 · 와인"))


def _food(d, lv, x, y):
    if lv == 0:
        d.ellipse((x - 30, y - 15, x + 20, y + 15), fill=(226, 156, 70), outline=INK, width=3)
        d.polygon(((x + 14, y), (x + 36, y - 16), (x + 36, y + 16)), fill=(226, 156, 70), outline=INK, width=3)
    elif lv == 1:
        d.chord((x - 32, y - 26, x + 32, y + 26), 0, 180, fill=(250, 250, 250), outline=INK, width=3)
        d.ellipse((x - 32, y - 12, x + 32, y + 10), fill=(232, 70, 40), outline=INK, width=3)
    elif lv == 2:
        d.rounded_rectangle((x - 20, y - 20, x + 16, y + 18), 8, fill=(255, 255, 255), outline=INK, width=3)
        d.arc((x + 8, y - 12, x + 32, y + 10), 270, 90, fill=INK, width=5)
        d.ellipse((x - 17, y - 24, x + 13, y - 12), fill=(120, 74, 40), outline=INK, width=3)
    elif lv == 3:
        d.ellipse((x - 34, y - 6, x + 34, y + 20), fill=(250, 250, 255), outline=INK, width=3)
        for k in (-18, 0, 18):
            d.ellipse((x + k - 12, y - 12, x + k + 12, y + 8), fill=(255, 150, 130), outline=INK, width=2)
    elif lv == 4:
        d.ellipse((x - 34, y - 10, x + 34, y + 20), fill=(70, 66, 76), outline=INK, width=3)
        for k in (-14, 8):
            d.rounded_rectangle((x + k - 14, y - 10, x + k + 14, y + 6), 5, fill=(206, 110, 76), outline=INK, width=2)
    else:
        d.ellipse((x - 36, y - 4, x + 36, y + 20), fill=(255, 255, 255), outline=INK, width=3)
        d.pieslice((x - 26, y - 26, x + 26, y + 24), 180, 360, fill=(220, 224, 234), outline=INK, width=3)
        d.ellipse((x - 5, y - 34, x + 5, y - 24), fill=(255, 214, 90), outline=INK, width=2)


def _guest(d, x, y, c, hair, s=1.0):
    d.rounded_rectangle((x - 30 * s, y - 92 * s, x + 30 * s, y), int(22 * s), fill=c, outline=INK, width=4)
    d.ellipse((x - 30 * s, y - 150 * s, x + 30 * s, y - 88 * s), fill=(255, 222, 194), outline=INK, width=4)
    d.pieslice((x - 32 * s, y - 154 * s, x + 32 * s, y - 92 * s), 180, 360, fill=hair, outline=INK, width=4)
    for k in (-10, 10):
        d.ellipse((x + k * s - 3, y - 120 * s, x + k * s + 3, y - 112 * s), fill=INK)
    d.arc((x - 9 * s, y - 112 * s, x + 9 * s, y - 100 * s), 10, 170, fill=INK, width=3)


def store(lv, title, stock, made, rate) -> bytes:
    """가게 앞 그림. stock 0~1 = 남은 재료"""
    w, h = 1200, 860
    wall, a1, a2, sign, menu = LOOK[lv]
    night = lv >= 4
    im = _v((30, 34, 90), (130, 80, 130), w, h) if night else _v((120, 196, 246), (250, 236, 210), w, h)
    d = ImageDraw.Draw(im)
    d.ellipse((1010, 40, 1100, 130), fill=(255, 244, 196) if night else (255, 232, 120))
    d.polygon(((0, 560), (220, 400), (420, 330), (560, 330), (800, 420), (1200, 560)), fill=(60, 66, 110) if night else (126, 176, 150))
    d.rectangle((0, 660, w, h), fill=(96, 90, 110) if night else (196, 184, 168))
    d.rectangle((0, 655, w, 668), fill=INK)
    x0, x1, y0 = ((330, 870, 186), (250, 950, 182), (200, 1000, 176), (150, 1050, 168), (110, 1090, 156), (60, 1140, 130))[lv]
    _box(d, (x0, y0 + 90, x1, 690), 10, wall, 7)
    if lv == 0:  # 노점 바퀴
        for x in (x0 + 90, x1 - 90):
            _wheel(d, x, 700, .4, 50)
    gl = (255, 226, 150) if night else (190, 230, 246)
    a, b = x0 + 40, x1 - 40
    mid = b - 170 if lv else b
    _box(d, (a, y0 + 200, mid - (24 if lv else 0), 560), 12, gl, 7)
    if lv:
        _box(d, (mid, y0 + 200, b, 690), 12, a1, 7)
        _box(d, (mid + 22, y0 + 224, b - 22, 500), 8, gl, 5)
        d.ellipse((mid + 16, 560, mid + 40, 584), fill=(255, 220, 120), outline=INK, width=4)
    n = 4 if lv < 2 else 5 if lv < 4 else 6
    span = mid - (24 if lv else 0) - a
    for k in range(n):
        x = a + span * (k + .5) / n
        if k < math.ceil(n * stock - .01):
            _food(d, lv, x, 536)
        else:
            d.ellipse((x - 26, 536, x + 26, 548), outline=(150, 140, 150), width=3)
    _guest(d, a + span * .5, 516, (255, 255, 255), (70, 44, 34), .86)  # 사장님
    _box(d, (a - 10, 554, mid - (14 if lv else -10), 580), 6, a1, 5)
    m = 12
    q = (x1 - x0 + 60) / m
    for k in range(m):  # 차양
        xx = x0 - 30 + k * q
        c = a1 if k % 2 else a2
        d.polygon(((xx + 14, y0 + 100), (xx + q + 14 * (k < m - 1) - 14 * (k == m - 1), y0 + 100), (xx + q, y0 + 176), (xx, y0 + 176)), fill=c, outline=INK)
        d.pieslice((xx, y0 + 156, xx + q, y0 + 156 + 40), 0, 180, fill=c, outline=INK, width=3)
    _box(d, (x0 + 30, y0, x1 - 30, y0 + 104), 18, sign, 7, (255, 214, 110) if lv > 2 else INK)
    fnt = fx.ko(64)
    while d.textlength(title, font=fnt) > x1 - x0 - 110:
        fnt = fx.ko(fnt.size - 3)
    d.text(((x0 + x1) / 2, y0 + 51), title, font=fnt, fill=(255, 244, 210), anchor="mm")
    _box(d, (x0 - 6, 590, x0 + 190, 700) if lv else (x1 - 120, 590, x1 + 70, 700), 8, (52, 60, 56), 6, (150, 100, 60))
    cx = x0 + 92 if lv else x1 - 25
    for k, s in enumerate(menu.split(" · ")):
        d.text((cx, 645 + (k - (len(menu.split(" · ")) - 1) / 2) * 34), s, font=fx.ko(26), fill=(250, 250, 240), anchor="mm")
    if stock > 0:
        col = (((240, 120, 130), (60, 40, 40)), ((110, 160, 240), (120, 70, 40)), ((250, 200, 90), (40, 36, 50)), ((150, 210, 150), (90, 56, 40)), ((200, 160, 230), (50, 40, 46)), ((250, 160, 90), (70, 50, 40)))
        for k in range(min(6, lv + 2)):
            _guest(d, (x0 + 250 + k * 104) if lv else (x0 + 60 + k * 120), 760 + (k % 2) * 14, *col[k])
    if night:
        gl = Image.new("RGB", (w, h))
        gl.paste(_glow(900, (255, 190, 90), .5), (150, 60))
        im = ImageChops.screen(im, gl)
        d = ImageDraw.Draw(im)
    bar = Image.new("RGBA", (w, h))
    ImageDraw.Draw(bar).rectangle((0, 776, w, h), fill=(18, 14, 30, 225))
    im = im.convert("RGBA")
    im.alpha_composite(bar)
    d = ImageDraw.Draw(im)
    d.text((40, 818), f"쌓인 매출 {made}", font=fx.ko(38), fill=(255, 226, 120), anchor="lm")
    d.text((1160, 818), f"1시간 {rate}", font=fx.ko(28), fill=(220, 224, 240), anchor="rm")
    d.text((664, 818), "재료", font=fx.ko(26), fill=(220, 224, 240), anchor="rm")
    d.rounded_rectangle((676, 804, 886, 832), 14, fill=(60, 52, 80))
    if stock > 0:
        d.rounded_rectangle((676, 804, 676 + max(28, int(210 * stock)), 832), 14, fill=(96, 220, 130) if stock > .3 else (250, 110, 80))
    d.text((40, 38), "내 가게", font=fx.ko(30), fill=(255, 252, 240), anchor="lm", stroke_width=3, stroke_fill=INK)
    d.text((1160, 38), "제주유흥도감", font=fx.ko(24), fill=(255, 236, 170), anchor="rm", stroke_width=3, stroke_fill=INK)
    return _jpg(im)


# ---------------------------------------------------------------- 은행 털기
HEIST_REVEAL = 5.0


@functools.lru_cache(2)
def _door(gold=False):
    """금고 문 560×560"""
    q = 1120
    im = Image.new("RGBA", (q, q))
    d = ImageDraw.Draw(im)
    A = ((255, 226, 130), (190, 130, 30)) if gold else ((206, 214, 228), (92, 100, 122))
    for r, c in ((556, INK), (540, A[1]), (500, A[0]), (420, A[1]), (404, A[0])):
        d.ellipse((560 - r, 560 - r, 560 + r, 560 + r), fill=c)
    for k in range(16):
        a = k * math.pi / 8
        x, y = 560 + 460 * math.cos(a), 560 + 460 * math.sin(a)
        d.ellipse((x - 22, y - 22, x + 22, y + 22), fill=A[1], outline=INK, width=6)
    return im.resize((560, 560), Image.LANCZOS)


@functools.lru_cache(1)
def _dial():
    im = Image.new("RGBA", (640, 640))
    d = ImageDraw.Draw(im)
    for k in range(5):
        a = k * math.pi * 2 / 5
        x, y = 320 + 250 * math.cos(a), 320 + 250 * math.sin(a)
        d.line((320, 320, x, y), fill=INK, width=54)
        d.line((320, 320, x, y), fill=(226, 190, 90), width=32)
        d.ellipse((x - 44, y - 44, x + 44, y + 44), fill=(250, 220, 120), outline=INK, width=9)
    d.ellipse((230, 230, 410, 410), fill=(250, 220, 120), outline=INK, width=10)
    d.ellipse((280, 280, 360, 360), fill=(190, 130, 40), outline=INK, width=8)
    return im.resize((320, 320), Image.LANCZOS)


def _thief(d, x, y, s=1.0, scared=False, k=0):
    d.ellipse((x + 16 * s, y - 96 * s, x + 82 * s, y - 24 * s), fill=(190, 150, 96), outline=INK, width=4)  # 자루
    d.rounded_rectangle((x - 30 * s, y - 92 * s, x + 30 * s, y), int(20 * s), fill=(58, 54, 74), outline=INK, width=4)
    for j in (22, 48, 74):
        d.line((x - 27 * s, y - j * s, x + 27 * s, y - j * s), fill=(226, 226, 236), width=max(3, int(8 * s)))
    d.ellipse((x - 32 * s, y - 152 * s, x + 32 * s, y - 86 * s), fill=(255, 222, 194), outline=INK, width=4)
    d.pieslice((x - 34 * s, y - 158 * s, x + 34 * s, y - 90 * s), 180, 360, fill=(40, 36, 54), outline=INK, width=4)
    d.rounded_rectangle((x - 31 * s, y - 128 * s, x + 31 * s, y - 108 * s), int(8 * s), fill=(30, 26, 40))
    for j in (-12, 12):
        r = 7 * s if scared else 5 * s
        d.ellipse((x + j * s - r, y - 118 * s - r, x + j * s + r, y - 118 * s + r), fill=(255, 255, 255))
    if scared:
        for j in (-1, 1):
            d.line((x + j * 28 * s, y - 70 * s, x + j * 52 * s, y - 150 * s), fill=INK, width=int(18 * s))
        d.ellipse((x - 8 * s, y - 104 * s, x + 8 * s, y - 92 * s), fill=(120, 40, 40))


def heist(n, ok, gold, amt) -> bytes:
    """살금살금 → 다이얼 돌리기 → 열림(돈) 또는 경찰"""
    wall = _v((58, 56, 84), (24, 22, 40))
    d = ImageDraw.Draw(wall)
    for x in range(0, W, 120):
        for y in range(0, 560, 80):
            d.rectangle((x + (y // 80 % 2) * 60 - 60, y, x + (y // 80 % 2) * 60 + 58, y + 78), outline=(44, 42, 66), width=3)
    d.rectangle((0, 556, W, H), fill=(46, 40, 58))
    d.rectangle((0, 552, W, 560), fill=INK)
    door, dial, cs = _door(), _dial(), _coins()
    in_gold = (255, 196, 60)
    CX, CY = W / 2, 292
    lab = _w("황금 금고!!" if gold else "털기 성공!" if ok else "경찰이다!!", 128, GOLD if ok else RED)
    sub = _w(f"한 사람 +{amt}" if ok else "모두 잡혔어요…", 62, WHITE)
    parts = fx.confetti(120, W, H, 9)
    r = random.Random(2)
    drops = [(r.uniform(-1, 1), r.uniform(.3, 1), r.uniform(0, .9), r.randrange(8)) for _ in range(120 if gold else 80)]
    turns = ((1.4, 2.1, 150), (2.4, 3.0, -210), (3.3, 4.15, 330))
    m = min(n, 6)

    def frames(idx):
        for i in idx:
            t = i / FPS
            a = t - HEIST_REVEAL
            fr = wall.copy()
            s = .88 + .12 * fx.ease_in_out(fx.prog(t, 1.2, 3.2))
            _add(fr, _glow(700, (120, 140, 220), .35), CX, CY)
            rot = sum(g * fx.ease_in_out(fx.prog(t, b, e - b)) for b, e, g in turns)
            tense = 4.5 < t < HEIST_REVEAL
            jx = 5 * math.sin(t * 70) if tense else 0
            if ok and a > 0:
                e = fx.ease_out(min(1, a / .6))
                d = ImageDraw.Draw(fr)
                d.ellipse((CX - 250, CY - 250, CX + 250, CY + 250), fill=(60, 36, 10), outline=INK, width=8)
                _add(fr, _glow(760, in_gold, .7 + .6 * e), CX, CY)
                q = max(4, int(560 * (1 - .9 * e)))
                x = door.resize((q, 560))
                fr.paste(x, (int(CX - 280 - q * .1), int(CY - 280)), x)
            else:
                _stamp(fr, door, CX + jx, CY, s)
                _stamp(fr, dial.rotate(rot, Image.BICUBIC), CX + jx, CY, s)
            d = ImageDraw.Draw(fr)
            for k in range(m):  # 도둑들
                side = -1 if k % 2 else 1
                tx = CX + side * (262 + 66 * (k // 2))
                e = fx.ease_out(fx.prog(t, .1 + k * .12, 1.2))
                x = tx + side * 420 * (1 - e)
                _thief(d, x, 612 - abs(9 * math.sin(t * 9 + k)) * (1 if t < 1.5 or (ok and a > 0) else .2), .98, a > 0 and not ok, k)
            if t < HEIST_REVEAL:
                for b, e, _ in turns:
                    if e < t < e + .3:
                        _stamp(fr, _w("철컥!", 72, WHITE), W * .80, 130, 1 + .25 * (1 - (t - e) / .3))
                if tense:
                    _stamp(fr, _w("…!", 110, GOLD), W * .80, 130, 1 + .08 * math.sin(t * 40))
            else:
                if ok:
                    for u, v, st, f in drops:
                        p = a - st
                        x, y = CX + u * 520 * p, CY + 40 - v * 620 * p + 760 * p * p
                        if p > 0 and y < H:
                            c = cs[(i // 2 + f) % 8]
                            fr.paste(c, (int(x), int(y)), c)
                    fr = ImageChops.screen(fr, _rays(CX, CY, t, in_gold, .5))
                    if gold:
                        fx.draw_confetti(fr, parts, a, H)
                else:
                    c = (255, 40, 50) if int(t * 6) % 2 else (50, 90, 255)
                    fr = ImageChops.screen(fr, _rays(W * (.2 if int(t * 6) % 2 else .8), 0, t * 6, c, .8))
                    fr = Image.blend(fr, Image.new("RGB", (W, H), c), .22)
                e = min(1, a / .2)
                _stamp(fr, lab, W / 2, H * .40, 2 - e, e)
                if a > .4:
                    _stamp(fr, sub, W / 2, H * .62, 1, min(1, (a - .4) / .2))
            _tag(fr, f"은행 털기 · {n}명")
            yield fr
    return encode(spread(frames, int((HEIST_REVEAL + 2.4) * FPS)))


# ---------------------------------------------------------------- 콤프 카드
METAL = (((214, 150, 100), (110, 62, 34)), ((226, 232, 242), (112, 122, 142)), ((255, 226, 130), (176, 116, 20)), ((196, 240, 240), (40, 110, 130)), ((196, 214, 255), (74, 50, 170)))


def comp_card(lv, tier, who, pot, pct, p, nxt) -> bytes:
    """등급 색 회원 카드. p 0~1 = 다음 등급까지"""
    w, h = 1200, 720
    a, b = METAL[lv]
    im = _v((34, 28, 56), (12, 10, 22), w, h)
    card = _v(a, b, 1100, 500)
    sh = Image.new("L", (1100, 500))
    sd = ImageDraw.Draw(sh)
    for x, q, v in ((180, 150, 70), (420, 50, 50), (820, 210, 46)):
        sd.polygon(((x, 0), (x + q, 0), (x + q - 260, 500), (x - 260, 500)), fill=v)
    card.paste((255, 255, 255), (0, 0), sh.filter(ImageFilter.GaussianBlur(8)))
    m = Image.new("L", (1100, 500))
    ImageDraw.Draw(m).rounded_rectangle((0, 0, 1099, 499), 44, fill=255)
    im.paste(card, (50, 40), m)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((50, 40, 1149, 539), 44, outline=(255, 250, 230), width=5)
    dark = (30, 20, 34)
    d.text((100, 104), "제주유흥도감 콤프", font=fx.ko(34), fill=dark, anchor="lm")
    d.text((1100, 112), tier, font=fx.ko(66), fill=(255, 255, 255), anchor="rm", stroke_width=5, stroke_fill=dark)
    d.rounded_rectangle((100, 168, 204, 244), 14, fill=(250, 220, 130), outline=dark, width=4)
    d.line((100, 206, 204, 206), fill=dark, width=3)
    d.line((152, 168, 152, 244), fill=dark, width=3)
    d.text((100, 306), "쌓인 콤프", font=fx.ko(32), fill=dark, anchor="lm")
    f = fx.ko(92)
    while d.textlength(pot, font=f) > 980:
        f = fx.ko(f.size - 4)
    d.text((98, 384), pot, font=f, fill=(255, 255, 255), anchor="lm", stroke_width=6, stroke_fill=dark)
    d.text((100, 486), f"{who}님", font=fx.ko(36), fill=dark, anchor="lm")
    d.text((1100, 486), f"적립 {pct}", font=fx.ko(44), fill=(255, 255, 255), anchor="rm", stroke_width=4, stroke_fill=dark)
    d.text((60, 590), f"다음 등급 {nxt}" if nxt else "최고 등급 달성!", font=fx.ko(32), fill=(240, 236, 250), anchor="lm")
    d.text((1140, 590), f"{int(p * 100)}%", font=fx.ko(32), fill=(255, 226, 130), anchor="rm")
    d.rounded_rectangle((60, 630, 1140, 666), 18, fill=(54, 46, 78))
    if p > 0:
        d.rounded_rectangle((60, 630, 60 + max(36, int(1080 * min(1, p))), 666), 18, fill=a)
    return _jpg(im)
