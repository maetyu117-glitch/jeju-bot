"""드래곤타이거 영상: 용·호랑이 자리에 카드 한 장씩, 차례로 뒤집어 비교. 짧고 빠르게 (약 5초)."""
import math
import random

from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter

import cards as C
import fx
import fx_bac as X
from fx import GOLD, SANS, SERIF, back_out, ease_in_out, ease_out, font, ko, prog

W, TH = 960, 640
H = TH + fx.FOOT_H
CW, CH = 178, 250
COL = {"D": (226, 58, 66), "T": (250, 166, 44), "X": (60, 185, 95)}
NAME = {"D": "드래곤", "T": "타이거", "X": "타이"}
CX, CARD_X, FACE_X, CY = {"D": 246, "T": 714}, {"D": 336, "T": 624}, {"D": 140, "T": 820}, 290
TIE = (480, 470)
_s = {}


def emoji(ch, size):
    key = (ch, size)
    if key not in _s:
        im = Image.new("RGBA", (220, 220), (0, 0, 0, 0))
        ImageDraw.Draw(im).text((110, 110), ch, font=C._font(C.FONT_EMOJI, 160), embedded_color=True, anchor="mm")
        im = im.crop(im.getbbox())
        _s[key] = im.resize((size, int(im.height * size / im.width)), Image.LANCZOS)
    return _s[key]


def _bg(title=True):
    if ("bg", title) in _s:
        return _s["bg", title]
    bg = fx.radial_bg(W, TH, (92, 22, 34), (22, 4, 12), cy=TH * .42, seed=7).convert("RGBA")
    lay = Image.new("RGBA", (W, TH), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    for i in range(36):  # 뒤에서 퍼지는 빛살
        a = math.pi * 2 * i / 36
        d.polygon(((480, 290), (480 + 900 * math.cos(a), 290 + 900 * math.sin(a)), (480 + 900 * math.cos(a + .085), 290 + 900 * math.sin(a + .085))), fill=(255, 190, 90, 13))
    for k in "DT":
        x, c = CX[k], COL[k]
        d.rounded_rectangle((x - 216, 104, x + 216, 520), 30, fill=c + (34,), outline=c + (220,), width=4)
        d.rounded_rectangle((x - 206, 114, x + 206, 510), 24, outline=(255, 220, 150, 70), width=2)
        d.text((FACE_X[k], 408), {"D": "DRAGON", "T": "TIGER"}[k], font=font(SERIF, 32), fill=c + (255,), anchor="mm")
        d.text((FACE_X[k], 442), NAME[k] + " x2", font=ko(22), fill=(255, 236, 200, 220), anchor="mm")
        d.rounded_rectangle((CARD_X[k] - CW / 2 - 6, CY - CH / 2 - 6, CARD_X[k] + CW / 2 + 6, CY + CH / 2 + 6), 18, outline=(255, 230, 180, 90), width=2)
    if title:  # 결과 장면에서는 이 자리에 승리 글이 뜸
        d.text((480, 52), "DRAGON  TIGER", font=font(SERIF, 46), fill=(255, 214, 120, 255), anchor="mm")
        d.line((60, 52, 250, 52), fill=GOLD + (200,), width=2)
        d.line((710, 52, 900, 52), fill=GOLD + (200,), width=2)
    bg.paste(lay, (0, 0), lay)
    d = ImageDraw.Draw(bg)
    d.ellipse((TIE[0] - 46, TIE[1] - 46, TIE[0] + 46, TIE[1] + 46), fill=(14, 60, 34), outline=COL["X"], width=4)
    d.text((TIE[0], TIE[1] - 9), "TIE", font=font(SERIF, 26), fill=(150, 240, 170), anchor="mm")
    d.text((TIE[0], TIE[1] + 18), "x12", font=ko(19), fill=(255, 236, 200), anchor="mm")
    d.rounded_rectangle((4, 4, W - 5, TH - 5), 26, outline=GOLD, width=4)
    for k, ch in (("D", "🐉"), ("T", "🐯")):
        e = emoji(ch, 172)
        g = Image.new("RGBA", (300, 300), (0, 0, 0, 0))
        ImageDraw.Draw(g).ellipse((50, 50, 250, 250), fill=COL[k] + (150,))
        g = g.filter(ImageFilter.GaussianBlur(26))
        fx.paste_center(bg, g, FACE_X[k], 280)
        fx.paste_center(bg, e, FACE_X[k], 280)
    _s["bg", title] = bg
    return bg


def _road(im, road, new=None):
    """지난 결과 점 (용·호·무)."""
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((30, 540, 930, 612), 18, fill=(18, 6, 12), outline=(150, 110, 60), width=2)
    last = (road + (new or ""))[-21:]
    if not last:
        d.text((480, 576), "첫 판이에요", font=ko(22), fill=(200, 180, 150), anchor="mm")
    for i, k in enumerate(last):
        x = 64 + i * 41.5
        d.ellipse((x - 17, 559, x + 17, 593), fill=COL[k], outline=(255, 255, 255) if new and i == len(last) - 1 else None, width=3)
        d.text((x, 575), {"D": "용", "T": "호", "X": "무"}[k], font=ko(19), fill=(255, 255, 255), anchor="mm")
    return im


def _turn(face, u):
    """0 뒷면 → 1 앞면 (가로로 접혔다 펴짐)."""
    back = C._card_back((CW, CH))
    im = back if u < .5 else face
    w = max(3, int(CW * abs(math.cos(math.pi * u))))
    return im.resize((w, int(CH * (1 + .07 * math.sin(math.pi * u)))), Image.BILINEAR)


def dt_video(dc, tc, win, pick, bet, top, res, road="") -> bytes:
    """dc·tc = (숫자, 무늬), win·pick = D/T/X, res = (글, 색, 이김)."""
    faces = {"D": C._card_face(*dc, (CW, CH)), "T": C._card_face(*tc, (CW, CH))}
    base = _road(_bg().copy(), road).convert("RGB")
    foot = Image.new("RGBA", (W, H))
    fx.draw_footer(foot, top)
    full = Image.new("RGB", (W, H))
    full.paste(base, (0, 0))
    full.paste(foot.crop((0, TH, W, H)).convert("RGB"), (0, TH))
    chip = X._stack(max(1, bet), 4)
    spot = {"D": (CARD_X["D"] - 10, 466), "T": (CARD_X["T"] + 10, 466), "X": (TIE[0], 376)}[pick]
    deal, flip = {"D": .45, "T": .7}, {"D": 1.25, "T": 2.0}
    t_res, FL = 2.75, {"D": .4, "T": .6}
    t_end = t_res + 2.2
    snd = [(.32, "chips", .7), (deal["D"] + .02, "deal", .8), (deal["T"] + .02, "deal", .8), (flip["D"] + .1, "flip", .9), (flip["T"] + .2, "flip", 1),
           (t_res, "win" if res[2] else "lose" if res[1][0] == 255 else "chips", .8)]
    glow = Image.new("L", (W, TH), 0)
    if win == "X":
        ImageDraw.Draw(glow).ellipse((TIE[0] - 54, TIE[1] - 54, TIE[0] + 54, TIE[1] + 54), outline=255, width=16)
    else:
        ImageDraw.Draw(glow).rounded_rectangle((CX[win] - 218, 102, CX[win] + 218, 522), 32, outline=255, width=16)
    glow = glow.filter(ImageFilter.GaussianBlur(11))
    after = Image.new("RGB", (W, H))
    after.paste(_road(_bg(False).copy(), road, win).convert("RGB"), (0, 0))
    if win != "X":  # 진 쪽은 어둡게
        lose = "T" if win == "D" else "D"
        box = (CX[lose] - 216, 104, CX[lose] + 216, 520)
        after.paste(ImageEnhance.Brightness(after.crop(box)).enhance(.45), box)
    parts = fx.confetti(90, W, TH, seed=random.random()) if res[2] else None
    ban = {"D": "드래곤 승!", "T": "타이거 승!", "X": "타이!"}[win]
    feet = {}

    def frames():
        for f in range(int(t_end * X.FPS)):
            now = f / X.FPS
            on = now >= t_res
            fr = (after if on else full).copy()
            u = ease_out(prog(now, .1, .3))
            if u > 0:
                fr.paste(chip, (int(spot[0] - chip.width / 2), int(TH + 60 + (spot[1] - TH - 60) * u - chip.height / 2)), chip)
            for k in "DT":
                a = prog(now, deal[k], .32)
                if a <= 0:
                    continue
                e = ease_out(a)
                x, y = 480 + (CARD_X[k] - 480) * e, -150 + (CY + 150) * e
                b = prog(now, flip[k], FL[k])
                im = _turn(faces[k], ease_in_out(b))
                if on and win != "X" and k != win:
                    im = Image.composite(ImageEnhance.Brightness(im.convert("RGB")).enhance(.45).convert("RGBA"), Image.new("RGBA", im.size, (0, 0, 0, 0)), im.getchannel("A"))
                elif on and k == win:
                    s = 1 + .1 * math.sin(min(1, (now - t_res) / .35) * math.pi)
                    im = im.resize((int(im.width * s), int(im.height * s)), Image.BILINEAR)
                if a < 1:
                    im = im.rotate((1 - e) * (200 if k == "D" else -200), expand=True, resample=Image.BILINEAR)
                fr.paste(im, (int(x - im.width / 2), int(y - im.height / 2)), im)
            if on:
                p = now - t_res
                pulse = .6 + .4 * math.cos(p * 9)
                fr.paste(Image.new("RGB", (W, TH), (255, 224, 130)), (0, 0), glow.point(lambda v: int(v * pulse)))
                s = back_out(min(1, p / .35))
                if s > 0:
                    key = ("ban", ban)
                    if key not in _s:
                        t = Image.new("RGBA", (560, 150), (0, 0, 0, 0))
                        fx.glow_text(t, (280, 75), ban, ko(66), (255, 240, 190, 255), glow=COL[win], radius=14, stroke=5, stroke_fill=(50, 10, 14))
                        _s[key] = t
                    fx.paste_center(fr, _s[key], 480, 54, max(.05, s))
                if parts:
                    fx.draw_confetti(fr, parts, p, TH)
                kq = round(prog(now, t_res, .45) * 12) / 12
                if kq not in feet:
                    im = Image.new("RGBA", (W, H))
                    fx.draw_footer(im, top, res, max(kq, .01))
                    feet[kq] = im.crop((0, TH, W, H)).convert("RGB")
                fr.paste(feet[kq], (0, TH))
            yield fr
    out = X._encode(frames(), snd, t_end, H, width=640)
    out.reveal = t_res
    return out
