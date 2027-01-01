"""일터 장비 그림 (전부 직접 그림): .장비 화면 한 장, 새 장비 사는 영상, 일할 때 구석에 보이는 표시."""
import functools
import io
import math

from PIL import Image, ImageChops, ImageDraw, ImageFilter

import fx
from fx_misc import GOLD, WHITE, _rays, _tag, _w
from fx_park import FPS, H, W, _add, _glow, encode, spread
from fx_power import _stamp

Q = 800
#        밝은 색, 어두운 색, 자루 밝은·어두운, 빛 (단계마다)
MAT = (((244, 204, 172), (206, 150, 116), (150, 120, 96), (96, 72, 54), (120, 120, 130)),
       ((250, 246, 236), (196, 188, 172), (150, 120, 96), (96, 72, 54), (200, 190, 170)),
       ((222, 170, 104), (138, 88, 42), (168, 120, 72), (98, 62, 32), (230, 170, 90)),
       ((226, 234, 244), (104, 122, 146), (70, 76, 92), (30, 34, 46), (150, 190, 255)),
       ((255, 236, 140), (206, 132, 20), (132, 70, 30), (74, 34, 14), (255, 196, 60)),
       ((120, 246, 226), (10, 112, 150), (246, 214, 120), (172, 112, 30), (40, 220, 220)),
       ((210, 250, 190), (36, 138, 84), (240, 246, 250), (140, 168, 176), (110, 240, 140)),
       ((255, 186, 120), (200, 40, 24), (70, 44, 48), (28, 16, 22), (255, 96, 40)),
       ((255, 206, 236), (190, 60, 150), (255, 240, 214), (196, 150, 110), (255, 120, 210)),
       ((196, 190, 255), (66, 44, 190), (220, 236, 255), (96, 110, 190), (130, 110, 255)),
       ((255, 255, 250), (255, 190, 90), (255, 226, 130), (200, 120, 30), (255, 236, 170)))


def _grad(c1, c2):
    g = Image.linear_gradient("L").resize((Q, Q)).rotate(28, Image.BILINEAR)
    return Image.composite(Image.new("RGB", (Q, Q), c2), Image.new("RGB", (Q, Q), c1), g)


def _part(im, draw, c1, c2, line=(26, 18, 34), w=15):
    """모양 하나: 어두운 테두리 + 색 번짐 + 윗면 빛"""
    m = Image.new("L", (Q, Q))
    draw(ImageDraw.Draw(m))
    edge = m.filter(ImageFilter.MaxFilter(w))
    im.paste(line, (0, 0), edge)
    im.paste(_grad(c1, c2), (0, 0), m)
    hi = ImageChops.subtract(m, ImageChops.offset(m, 12, 14)).filter(ImageFilter.GaussianBlur(3))
    im.paste((255, 255, 255), (0, 0), ImageChops.multiply(hi, m).point(lambda v: v * 6 // 10))


def _poly(*p):
    return lambda d: d.polygon(p, fill=255)


def _hand(c1, c2, cuff=None):
    im = Image.new("RGBA", (Q, Q))

    def body(d):
        d.rounded_rectangle((250, 330, 560, 640), 90, fill=255)
        for x, y in ((250, 170), (330, 110), (410, 120), (488, 180)):
            d.rounded_rectangle((x, y, x + 72, 480), 36, fill=255)
    _part(im, lambda d: d.line((585, 560, 690, 380), fill=255, width=84, joint="curve") or d.ellipse((648, 338, 732, 422), fill=255) or d.ellipse((540, 515, 630, 605), fill=255), c1, c2)
    _part(im, body, c1, c2)
    d = ImageDraw.Draw(im)
    for x in (326, 405, 485):
        d.line((x, 250, x, 440), fill=(60, 40, 40, 255), width=7)
    if cuff:  # 목장갑: 빨간 손바닥 + 손목 고무줄
        _part(im, lambda d: d.rounded_rectangle((285, 420, 525, 590), 70, fill=255), (236, 92, 76), (176, 36, 36), w=3)
        _part(im, lambda d: d.rounded_rectangle((268, 610, 542, 720), 24, fill=255), *cuff)
        for x in range(296, 530, 32):
            d.line((x, 626, x, 704), fill=(150, 140, 124, 255), width=6)
    return im


def _basket(m):
    im = Image.new("RGBA", (Q, Q))
    _part(im, lambda d: d.arc((190, 90, 610, 640), 180, 360, fill=255, width=40), m[2], m[3])
    _part(im, _poly((130, 370), (670, 370), (590, 710), (210, 710)), m[0], m[1])
    d = ImageDraw.Draw(im)
    for r in range(4):
        y = 420 + r * 72
        k = (y - 370) / 340
        x0, x1 = 138 + 80 * k, 662 - 80 * k
        n = 8
        for c in range(n):
            a, b = x0 + (x1 - x0) * c / n, x0 + (x1 - x0) * (c + 1) / n
            if (r + c) % 2:
                d.rounded_rectangle((a + 4, y - 22, b - 4, y + 34), 14, fill=(*m[1], 255), outline=(40, 26, 30, 255), width=5)
    _part(im, lambda d: d.rounded_rectangle((104, 340, 696, 404), 30, fill=255), m[0], m[1])
    return im


def _rod(m):
    im = Image.new("RGBA", (Q, Q))
    d = ImageDraw.Draw(im)
    d.line((704, 92, 716, 470), fill=(240, 246, 255, 255), width=6)
    _part(im, lambda d: d.ellipse((678, 440, 754, 530), fill=255), (255, 110, 90), (200, 30, 30), w=9)
    d.arc((690, 520, 750, 610), 0, 200, fill=(230, 236, 244, 255), width=9)
    _part(im, _poly((232, 548), (262, 578), (712, 96), (700, 84)), m[0], m[1], w=11)
    for k in (.25, .5, .75):
        x, y = 247 + 459 * k, 563 - 473 * k
        d.ellipse((x - 2, y + 6, x + 34, y + 42), outline=(*m[2], 255), width=8)
    _part(im, _poly((76, 690), (118, 732), (286, 560), (246, 522)), m[2], m[3])
    _part(im, lambda d: d.ellipse((216, 556, 372, 712), fill=255), m[0], m[1])
    _part(im, lambda d: d.ellipse((262, 602, 326, 666), fill=255), m[2], m[3], w=9)
    _part(im, lambda d: d.line((294, 634, 400, 690), fill=255, width=24), m[2], m[3], w=9)
    return im


def _mask(m):
    im = Image.new("RGBA", (Q, Q))
    _part(im, lambda d: d.arc((60, 190, 740, 640), 150, 390, fill=255, width=54), m[2], m[3])
    _part(im, lambda d: d.rounded_rectangle((120, 250, 680, 590), 130, fill=255), m[0], m[1])
    _part(im, lambda d: d.polygon(((340, 600), (400, 470), (460, 600)), fill=255), m[0], m[1], w=9)
    _part(im, lambda d: d.rounded_rectangle((168, 296, 632, 530), 96, fill=255), (190, 240, 255), (24, 96, 168), w=9)
    g = Image.new("L", (Q, Q))
    q = ImageDraw.Draw(g)
    q.polygon(((250, 310), (330, 310), (240, 516), (190, 490)), fill=170)
    q.polygon(((370, 310), (400, 310), (310, 520), (284, 520)), fill=120)
    im.paste((255, 255, 255), (0, 0), g)
    return im


def _hoe(m):
    im = Image.new("RGBA", (Q, Q))
    _part(im, lambda d: d.line(((330, 420), (430, 300), (520, 300)), fill=255, width=40, joint="curve"), m[1], m[1])
    _part(im, _poly((470, 210), (640, 190), (724, 330), (700, 560), (600, 420), (480, 356)), m[0], m[1])
    _part(im, lambda d: d.line((150, 640, 336, 414), fill=255, width=92) or d.ellipse((104, 594, 196, 686), fill=255), m[2], m[3])
    d = ImageDraw.Draw(im)
    for k in (.2, .45, .7):
        x, y = 150 + 186 * k, 640 - 226 * k
        d.line((x - 34, y - 28, x + 34, y + 28), fill=(*m[3], 255), width=9)
    return im


@functools.lru_cache(64)
def tool(g, kind, size=300):
    """kind: hand · 낚시 · 물질 · 귤따기 · 고사리"""
    m = MAT[g]
    im = (_hand(m[0], m[1], (m[0], m[1]) if g else None) if kind == "hand" else {"낚시": _rod, "물질": _mask, "귤따기": _basket, "고사리": _hoe}[kind](m))
    return im.resize((size, size), Image.LANCZOS)


def _icon(g, size):
    return tool(g, "hand" if g < 2 else "귤따기" if g == 2 else ("낚시", "물질", "고사리")[g % 3], size)


@functools.lru_cache(16)
def hero(g):
    """그 단계 장비 모음 560×470"""
    im = Image.new("RGBA", (560, 470))
    if g < 2:
        h = tool(g, "hand", 330)
        put = ((h.transpose(Image.FLIP_LEFT_RIGHT).rotate(10), 0, 70), (h.rotate(-10), 230, 70))
    elif g == 2:
        put = ((tool(g, "귤따기", 430), 65, 20),)
    else:
        put = ((tool(g, "낚시", 300), 0, -6), (tool(g, "고사리", 270), 290, 0), (tool(g, "물질", 270), 8, 214), (tool(g, "귤따기", 270), 284, 204))
    for p, x, y in put:
        b = Image.new("RGBA", im.size)
        b.paste(p, (x, y), p)
        sh = b.getchannel("A").filter(ImageFilter.GaussianBlur(9)).point(lambda v: v // 2)
        im.paste((0, 0, 0), (4, 12), sh)
        im.alpha_composite(b)
    return im


def perks(t) -> str:
    """('이름', 값, %, 쉬는 시간, 대박 배수) → 짧은 설명"""
    return f"+{t[2]}%" + (f" · {t[3] // 60}분{f' {t[3] % 60}초' if t[3] % 60 else ''}" if t[3] != 300 else "") + (f" · 대박 {t[4]:g}배" if t[4] > 1 else "")


def card(who, g, gear, price) -> bytes:
    """gear: 장비표, price: 값 → 글"""
    w, h, c = 1200, 940, MAT[g][4]
    im = fx.radial_bg(w, h, tuple(20 + v // 5 for v in c), (12, 10, 20), cx=300, cy=420).convert("RGB")
    im = ImageChops.screen(im, _rays(300, 400, .6, c, .30).resize((w, h)))
    gl = Image.new("RGB", (w, h))
    gl.paste(_glow(760, c, .55), (312 - 380, 400 - 380))
    im = ImageChops.screen(im, gl)
    d = ImageDraw.Draw(im)
    d.text((40, 52), f"{who}님의 장비", font=fx.ko(40), fill=(255, 248, 232), anchor="lm", stroke_width=4, stroke_fill=(10, 8, 16))
    d.text((w - 40, 52), "제주유흥도감", font=fx.ko(24), fill=(255, 226, 150), anchor="rm", stroke_width=2, stroke_fill=(10, 8, 16))
    q = hero(g)
    im.paste(q, (32, 150), q)
    n = _w(gear[g][0], 76, GOLD if g else WHITE, 540)
    _stamp(im, n, 312, 700)
    d = ImageDraw.Draw(im)
    for i, (a, b) in enumerate((("더 벌기", f"+{gear[g][2]}%"), ("쉬는 시간", f"{gear[g][3] // 60}:{gear[g][3] % 60:02d}"), ("대박 확률", f"{gear[g][4]:g}배"))):
        x = 46 + i * 180
        d.rounded_rectangle((x, 778, x + 168, 896), 20, fill=(22, 18, 34), outline=c, width=3)
        d.text((x + 84, 808), a, font=fx.ko(22), fill=(210, 204, 220), anchor="mm")
        d.text((x + 84, 856), b, font=fx.ko(38), fill=(255, 236, 160), anchor="mm")
    y0, step = 104, 74
    for i, t in enumerate(gear):
        y, now, nxt = y0 + i * step, i == g, i == g + 1
        d.rounded_rectangle((622, y, w - 32, y + step - 8), 16, fill=(58, 44, 22) if now else (30, 26, 44) if nxt else (22, 19, 32), outline=(255, 206, 90) if now else (150, 130, 220) if nxt else (48, 42, 64), width=4 if now else 2)
        ic = _icon(i, 60)
        im.paste(ic, (634, y + 3), ic if i <= g + 1 else ic.getchannel("A").point(lambda v: v * 5 // 10))
        col = (255, 255, 255) if i <= g + 1 else (168, 160, 184)
        d.text((706, y + 21), t[0], font=fx.ko(26), fill=(255, 226, 130) if now else col, anchor="lm")
        d.text((706, y + 48), perks(t), font=fx.ko(19), fill=(170, 236, 180) if i <= g + 1 else (126, 150, 134), anchor="lm")
        s, sc = ("사용 중", (255, 214, 110)) if now else ("완료", (130, 124, 150)) if i < g else (price(t[1]), (255, 240, 200) if nxt else (150, 142, 166))
        d.text((w - 50, y + 33), s, font=fx.ko(25), fill=sc, anchor="rm")
    out = io.BytesIO()
    im.save(out, "JPEG", quality=92)
    return out.getvalue()


def badge(fr, g, job, k=1.0):
    """일하는 영상 아래 구석(낚시는 오른쪽)에 지금 쓰는 장비 (맨손이면 없음)"""
    if g < 1 or k <= 0:
        return
    kind = "hand" if g == 1 else "귤따기" if g == 2 else job
    x = W - 84 if job == "낚시" else 84
    _add(fr, _glow(240, MAT[g][4], .5 * k), x, H - 84)
    _stamp(fr, tool(g, kind, 128), x, H - 84 + 40 * (1 - k), 1, k)


UP_REVEAL = 2.5


def upgrade(who, g, gear) -> bytes:
    """예전 장비가 떨리며 빛남 → 번쩍 → 새 장비"""
    c0, c1 = MAT[g - 1][4], MAT[g][4]
    bg = fx.radial_bg(W, H, (44, 38, 66), (10, 8, 18)).convert("RGB")
    old, new = hero(g - 1), hero(g)
    name, sub = _w(gear[g][0], 92, GOLD), _w(perks(gear[g]), 50, WHITE)
    parts, white = fx.confetti(90, W, H, 7), Image.new("RGB", (W, H), (255, 255, 255))

    def frames(idx):
        for i in idx:
            t = i / FPS if i else 4.4  # 첫 장면 = 표지
            fr, a = bg.copy(), t - UP_REVEAL
            if a < 0:
                k = (t / UP_REVEAL) ** 2
                fr = ImageChops.screen(fr, _rays(W / 2, H * .42, t * (1 + 3 * k), c1, .7 * k))
                _add(fr, _glow(760, c0 if k < .4 else c1, .3 + .8 * k), W / 2, H * .44)
                _stamp(fr, old, W / 2 + 12 * k * math.sin(t * 61), H * .46 + 9 * k * math.cos(t * 53), .9 + .12 * k)
            else:
                e = fx.back_out(min(1, a / .45))
                fr = ImageChops.screen(fr, _rays(W / 2, H * .42, t, c1, .6))
                _add(fr, _glow(860, c1, .75 + .1 * math.sin(t * 4)), W / 2, H * .40)
                _stamp(fr, new, W / 2, H * .39 + 7 * math.sin(a * 2.6), .35 + .60 * e)
                fx.draw_confetti(fr, parts, a, H)
                p = min(1, max(0, a - .35) / .18)
                if p:
                    _stamp(fr, name, W / 2, H * .80, 1.7 - .7 * p, p)
                if a > .8:
                    _stamp(fr, sub, W / 2, H * .925, 1, min(1, (a - .8) / .2))
                if a < .4:
                    fr = Image.blend(fr, white, 1 - a / .4)
            _tag(fr, f"{who}님의 새 장비")
            yield fr
    return encode(spread(frames, int(5.0 * FPS) + 1))
