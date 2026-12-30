"""드래곤타이거 영상: 수빈 딜러가 용·호랑이 자리에 카드를 한 장씩 주고, 드래곤 → 타이거 차례로 천천히 쪼아서 비교."""
import math
import random

from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter

import cards as C
import fx
import fx_bac as X
from fx import GOLD, SERIF, back_out, ease_in_out, ease_out, font, ko, prog

W, TH = 960, 720
H = TH + fx.FOOT_H
CW, CH = 178, 250
COL = {"D": (226, 58, 66), "T": (250, 166, 44), "X": (60, 185, 95)}
NAME = {"D": "드래곤", "T": "타이거", "X": "타이"}
CX, CARD_X, FACE_X, CY = {"D": 246, "T": 714}, {"D": 336, "T": 624}, {"D": 140, "T": 820}, 366
TIE, DEALER, SHOE = (480, 546), (480, 88), (868, 66)
SQ = {"D": 3.0, "T": 4.8}   # 쪼는 시간(초): 드래곤, 타이거
_s = {}


def emoji(ch, size):
    key = (ch, size)
    if key not in _s:
        im = Image.new("RGBA", (220, 220), (0, 0, 0, 0))
        ImageDraw.Draw(im).text((110, 110), ch, font=C._font(C.FONT_EMOJI, 160), embedded_color=True, anchor="mm")
        im = im.crop(im.getbbox())
        _s[key] = im.resize((size, int(im.height * size / im.width)), Image.LANCZOS)
    return _s[key]


def _bg():
    if "bg" in _s:
        return _s["bg"]
    bg = fx.radial_bg(W, TH, (92, 22, 34), (22, 4, 12), cy=TH * .42, seed=7).convert("RGBA")
    lay = Image.new("RGBA", (W, TH), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    for i in range(36):  # 뒤에서 퍼지는 빛살
        a = math.pi * 2 * i / 36
        d.polygon(((480, 290), (480 + 900 * math.cos(a), 290 + 900 * math.sin(a)), (480 + 900 * math.cos(a + .085), 290 + 900 * math.sin(a + .085))), fill=(255, 190, 90, 13))
    for k in "DT":
        x, c = CX[k], COL[k]
        d.rounded_rectangle((x - 216, 180, x + 216, 596), 30, fill=c + (34,), outline=c + (220,), width=4)
        d.rounded_rectangle((x - 206, 190, x + 206, 586), 24, outline=(255, 220, 150, 70), width=2)
        d.text((FACE_X[k], 484), {"D": "DRAGON", "T": "TIGER"}[k], font=font(SERIF, 32), fill=c + (255,), anchor="mm")
        d.text((FACE_X[k], 518), NAME[k] + " x2", font=ko(22), fill=(255, 236, 200, 220), anchor="mm")
        d.rounded_rectangle((CARD_X[k] - CW / 2 - 6, CY - CH / 2 - 6, CARD_X[k] + CW / 2 + 6, CY + CH / 2 + 6), 18, outline=(255, 230, 180, 90), width=2)
    d.ellipse((DEALER[0] - 200, DEALER[1] - 190, DEALER[0] + 200, DEALER[1] + 84), fill=(0, 0, 0, 80))
    d.text((205, 66), "DRAGON", font=font(SERIF, 46), fill=(255, 214, 120, 255), anchor="mm")
    d.text((672, 66), "TIGER", font=font(SERIF, 46), fill=(255, 214, 120, 255), anchor="mm")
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
        fx.paste_center(bg, g, FACE_X[k], 356)
        fx.paste_center(bg, e, FACE_X[k], 356)
    dl = X._dealer_img()   # 수빈 딜러
    sh, pad = fx.shadow(dl, 10, (0, 8), 170)
    bg.paste(sh, (DEALER[0] - dl.width // 2 - pad, DEALER[1] - dl.height // 2 - pad), sh)
    plate = fx.gradient_box(170, 32, (60, 24, 24), (20, 6, 10), radius=14, outline=GOLD, width=2)
    ImageDraw.Draw(plate).text((85, 16), "DEALER · 수빈", font=ko(17), fill=(255, 230, 170), anchor="mm")
    bg.paste(plate, (DEALER[0] - 85, DEALER[1] + 58), plate)
    shoe = fx.gradient_box(130, 74, (70, 36, 22), (24, 12, 8), radius=14, outline=GOLD, width=2)
    peek = C._card_back((59, 83)).rotate(90, expand=True).crop((0, 0, 83, 36))
    shoe.paste(peek, (65 - peek.width // 2, 8), peek)
    bg.paste(shoe, (SHOE[0] - 65, SHOE[1] - 37), shoe)
    _s["bg"] = bg
    return bg


def _road(im, road, new=None):
    """지난 결과 점 (용·호·무)."""
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((30, 622, 930, 694), 18, fill=(18, 6, 12), outline=(150, 110, 60), width=2)
    last = (road + (new or ""))[-21:]
    if not last:
        d.text((480, 658), "첫 판이에요", font=ko(22), fill=(200, 180, 150), anchor="mm")
    for i, k in enumerate(last):
        x = 64 + i * 41.5
        d.ellipse((x - 17, 641, x + 17, 675), fill=COL[k], outline=(255, 255, 255) if new and i == len(last) - 1 else None, width=3)
        d.text((x, 657), {"D": "용", "T": "호", "X": "무"}[k], font=ko(19), fill=(255, 255, 255), anchor="mm")
    return im


def _squeeze(card, u):
    """바카라처럼 옆 → 아래 → 확 뒤집기"""
    im = X.squeeze_image(*card, u) if u < 1 else X._card(*card)
    return im.resize((max(2, int(im.width * CW / X.CARD_W)), CH), Image.LANCZOS)


def dt_video(dc, tc, win, pick, bet, top, res, road="") -> bytes:
    """dc·tc = (숫자, 무늬), win·pick = D/T/X, res = (글, 색, 이김)."""
    base = _road(_bg().copy(), road).convert("RGB")
    foot = Image.new("RGBA", (W, H))
    fx.draw_footer(foot, top)
    full = Image.new("RGB", (W, H))
    full.paste(base, (0, 0))
    full.paste(foot.crop((0, TH, W, H)).convert("RGB"), (0, TH))
    chip = X._stack(max(1, bet), 4)
    spot = {"D": (CARD_X["D"] - 10, 542), "T": (CARD_X["T"] + 10, 542), "X": (TIE[0], 440)}[pick]
    deal, cards = {"D": .75, "T": 1.05}, {"D": dc, "T": tc}
    sq = {"D": 1.75}
    sq["T"] = sq["D"] + SQ["D"] + .45
    t_res = sq["T"] + SQ["T"] + .15
    t_end = t_res + 2.6
    snd = [(.1, "v_nomore", .9), (.45, "chips", .7), (deal["D"] + .02, "deal", .8), (deal["T"] + .02, "deal", .8),
           (t_res + .1, "v_dragon" if win == "D" else "v_tiger" if win == "T" else "v_tie", .9), (t_res + .9, "win" if res[2] else "lose" if res[1][0] == 255 else "chips", .7)]
    for k in "DT":
        snd += [(sq[k] + u * SQ[k], "squeeze", .5) for u in (0, .2, .52, .70)] + [(sq[k] + X.SIDE_AT * SQ[k], "flip", .35), (sq[k] + SQ[k] * .92, "flip", 1)]
    glow = Image.new("L", (W, TH), 0)
    if win == "X":
        ImageDraw.Draw(glow).ellipse((TIE[0] - 54, TIE[1] - 54, TIE[0] + 54, TIE[1] + 54), outline=255, width=16)
    else:
        ImageDraw.Draw(glow).rounded_rectangle((CX[win] - 218, 178, CX[win] + 218, 598), 32, outline=255, width=16)
    glow = glow.filter(ImageFilter.GaussianBlur(11))
    after = Image.new("RGB", (W, H))
    after.paste(_road(_bg().copy(), road, win).convert("RGB"), (0, 0))
    if win != "X":  # 진 쪽은 어둡게
        lose = "T" if win == "D" else "D"
        box = (CX[lose] - 216, 180, CX[lose] + 216, 596)
        after.paste(ImageEnhance.Brightness(after.crop(box)).enhance(.45), box)
    parts = fx.confetti(90, W, TH, seed=random.random()) if res[2] else None
    ban = {"D": "드래곤 승!", "T": "타이거 승!", "X": "타이!"}[win]
    feet = {}

    def frames():
        for f in range(int(t_end * X.FPS)):
            now = f / X.FPS
            on = now >= t_res
            fr = (after if on else full).copy()
            u = ease_out(prog(now, .15, .35))
            if u > 0:
                fr.paste(chip, (int(spot[0] - chip.width / 2), int(TH + 60 + (spot[1] - TH - 60) * u - chip.height / 2)), chip)
            busy = next((k for k in "DT" if sq[k] <= now < sq[k] + SQ[k] + .25), None)   # 지금 쪼는 카드는 위에, 크게
            for k in sorted("DT", key=lambda k: k == busy):
                a = prog(now, deal[k], .38)
                if a <= 0:
                    continue
                e = ease_out(a)
                x, y = SHOE[0] + (CARD_X[k] - SHOE[0]) * e, SHOE[1] + (CY - SHOE[1]) * e
                b = prog(now, sq[k], SQ[k])
                im = _squeeze(cards[k], b) if b > 0 else C._card_back((CW, CH))
                z = 1 + .26 * ease_in_out(prog(now, sq[k] - .1, .35)) * (1 - ease_in_out(prog(now, sq[k] + SQ[k], .25)))
                if on and win != "X" and k != win:
                    im = Image.composite(ImageEnhance.Brightness(im.convert("RGB")).enhance(.45).convert("RGBA"), Image.new("RGBA", im.size, (0, 0, 0, 0)), im.getchannel("A"))
                elif on and k == win:
                    z = 1 + .1 * math.sin(min(1, (now - t_res) / .35) * math.pi)
                if abs(z - 1) > .004:
                    im = im.resize((max(2, int(im.width * z)), int(im.height * z)), Image.BILINEAR)
                if a < 1:
                    im = im.rotate((1 - e) * 60, expand=True, resample=Image.BILINEAR)
                if z > 1.05 and not on:   # 들린 카드 그림자
                    fr.paste((0, 0, 0), (int(x - im.width / 2 + 9), int(y - im.height / 2 + 16)), im.getchannel("A").point(lambda v: v * 2 // 5))
                fr.paste(im, (int(x - im.width / 2), int(y - im.height / 2)), im)
                s0, s1 = sq[k] + X.SIDE_AT * SQ[k], sq[k] + SQ[k]   # 노사이드·투사이드…
                if s0 <= now < s1 + .4:
                    fx.paste_center(fr, X.side_caption(X.SIDE_NAME[cards[k][0]]), CARD_X[k], CY - CH * .63 - 26, scale=max(.05, back_out(prog(now, s0, .3))), alpha=1 - prog(now, s1 + .1, .3))
            if on:
                p = now - t_res
                pulse = .6 + .4 * math.cos(p * 9)
                fr.paste(Image.new("RGB", (W, TH), (255, 224, 130)), (0, 0), glow.point(lambda v: int(v * pulse)))
                s = back_out(min(1, p / .35))
                if s > 0:
                    key = ("ban", ban)
                    if key not in _s:
                        t = Image.new("RGBA", (560, 150), (0, 0, 0, 0))
                        fx.glow_text(t, (280, 75), ban, ko(76), (255, 240, 190, 255), glow=COL[win], radius=14, stroke=5, stroke_fill=(50, 10, 14))
                        _s[key] = t
                    fx.paste_center(fr, _s[key], 480, 564, max(.05, s))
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
