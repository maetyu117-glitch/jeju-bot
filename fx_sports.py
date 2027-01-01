"""스포츠방 경기 결과 카드 (직접 그림, 구단 로고는 쓰지 않음)."""
from PIL import Image, ImageDraw, ImageFilter

import fx
from fx_earn import _jpg, _v

PILL = {"KBL": (240, 150, 40), "NBA": (250, 190, 50), "MLB": (80, 160, 240), "KBO": (80, 160, 240)}
PAL = ((214, 64, 64), (52, 108, 204), (36, 150, 96), (224, 140, 40), (130, 80, 190), (30, 140, 170))


def _col(s, name):
    try:
        c = tuple(int(s[i:i + 2], 16) for i in (0, 2, 4))
        return c if sum(c) < 640 else (150, 156, 172)
    except ValueError:
        return PAL[sum(map(ord, name)) % len(PAL)]


def _badge(d, x, y, name, c, r=34):
    d.ellipse((x - r, y - r, x + r, y + r), fill=c, outline=(20, 30, 60), width=3)
    w = name.split()[-1]
    d.text((x, y), w[:2] if w.isascii() else w[:1], font=fx.ko(32), fill=(255, 255, 255), anchor="mm")


def card(day, rows) -> bytes:
    """rows: (리그, 홈, 원정, 점수, 점수, 'RRGGBB,RRGGBB') 4개까지"""
    w, h = 1200, 250 + 190 * len(rows)
    im = _v((12, 30, 78), (34, 84, 168), w, h)
    sh = Image.new("L", (w, h))
    d = ImageDraw.Draw(sh)
    for x, q, v in ((560, 180, 34), (820, 70, 26), (1000, 260, 30)):
        d.polygon(((x, 0), (x + q, 0), (x + q - h // 2, h), (x - h // 2, h)), fill=v)
    im.paste((130, 180, 255), (0, 0), sh.filter(ImageFilter.GaussianBlur(6)))
    d = ImageDraw.Draw(im)
    d.text((56, 82), "제주유흥도감", font=fx.ko(50), fill=(255, 224, 130), anchor="lm", stroke_width=4, stroke_fill=(10, 18, 50))
    d.text((1144, 66), "경기 결과", font=fx.ko(56), fill=(255, 255, 255), anchor="rm")
    d.text((1144, 122), day, font=fx.ko(28), fill=(178, 202, 244), anchor="rm")
    y = 156
    for lg, home, away, hs, aws, col in rows:
        f = fx.ko(28)
        pw = d.textlength(lg, font=f) + 44
        c = PILL.get(lg, (120, 220, 150))
        d.rounded_rectangle((56, y, 56 + pw, y + 46), 23, fill=c)
        d.text((56 + pw / 2, y + 23), lg, font=f, fill=(20, 26, 50), anchor="mm")
        t = y + 58
        d.rounded_rectangle((56, t, 1144, t + 108), 24, fill=(246, 249, 255))
        a, b = (col.split(",") + ["", ""])[:2]
        _badge(d, 116, t + 54, home, _col(a, home))
        _badge(d, 1084, t + 54, away, _col(b, away))
        for n, x, an, win in ((home, 168, "lm", hs >= aws), (away, 1032, "rm", aws >= hs)):
            g = fx.ko(40)
            while d.textlength(n, font=g) > 280:
                g = fx.ko(g.size - 2)
            d.text((x, t + 54), n, font=g, fill=(18, 32, 76) if win else (126, 138, 166), anchor=an)
        for v, x, an, win in ((hs, 576, "rm", hs >= aws), (aws, 624, "lm", aws >= hs)):
            d.text((x, t + 54), str(v), font=fx.ko(58), fill=(18, 32, 76) if win else (126, 138, 166), anchor=an)
        d.text((600, t + 50), "-", font=fx.ko(46), fill=(90, 104, 140), anchor="mm")
        y += 190
    d.text((w / 2, h - 46), "전국 스포츠방 · 실시간 경기 소식", font=fx.ko(28), fill=(150, 184, 240), anchor="mm")
    return _jpg(im)
