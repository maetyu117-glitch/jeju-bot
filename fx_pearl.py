"""해녀 대박 슬롯 영상: 바닷속 5×3 판, 실제 해산물 사진, 진주가 붙는 보너스, 공동 잭팟. 결과는 pearl.spin 에서 정해져 들어옴."""
import functools
import math
import random

from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter

import fx
import fx_bac as X
import fx_work
from fx_misc import GOLD, WHITE, _rays, _w
from fx_park import FPS, H as TH, W, _add, _glow, spread
from fx_power import _stamp
from pearl import CELLS, CHANCES, COLS, NEED, PEARL, ROWS, SYMS

H = TH + fx.FOOT_H
CW, CH = 150, 134
GX, GY = (W - CW * COLS) // 2, 112
TILE = {"미역": ((44, 120, 84), (12, 54, 44)), "소라": ((176, 112, 60), (84, 44, 22)), "성게": ((108, 70, 150), (44, 22, 78)),
        "해삼": ((150, 64, 66), (70, 20, 30)), "전복": ((40, 128, 160), (10, 54, 88)), "왕전복": ((255, 206, 92), (176, 96, 14)), PEARL: ((255, 176, 214), (150, 40, 116))}
AQUA = ((236, 255, 255), (110, 222, 250), (20, 120, 190))


def xy(i):
    return GX + CW * (i // ROWS) + CW / 2, GY + CH * (i % ROWS) + CH / 2


@functools.lru_cache(16)
def tile(s, name=True):
    a, b = TILE[s]
    im = fx.gradient_box(CW - 10, CH - 10, a, b, 18, (255, 226, 150) if s in ("왕전복", PEARL) else (214, 236, 246), 3).convert("RGBA")
    p = fx_work.photo(s)
    if p:
        k = .235 if name else .25
        p = p.resize((int(p.width * k), int(p.height * k)), Image.LANCZOS)
        im.alpha_composite(p, ((im.width - p.width) // 2, 8 if name else 4))
    if name:
        ImageDraw.Draw(im).text((im.width / 2, im.height - 19), s, font=fx.ko(23), fill=(255, 255, 255), anchor="mm", stroke_width=3, stroke_fill=(14, 12, 30))
    return im


@functools.lru_cache(64)
def pearl_tile(text):
    im = tile(PEARL, False).copy()
    d = ImageDraw.Draw(im)
    d.text((im.width / 2, im.height - 21), text, font=fx._fit(d, text, 27, im.width - 14), fill=(255, 240, 170), anchor="mm", stroke_width=3, stroke_fill=(70, 8, 50))
    return im


@functools.lru_cache(8)
def strip(seed):
    """돌아가는 릴: 흐린 그림 8칸."""
    r = random.Random(seed)
    im = Image.new("RGBA", (CW, CH * 8))
    pick = [r.choice(SYMS + (PEARL,)) for _ in range(8)]
    for j, s in enumerate(pick):
        im.alpha_composite(tile(s), (5, CH * j + 5))
    im = im.resize((CW, CH * 2), Image.BILINEAR).filter(ImageFilter.GaussianBlur(1.5)).resize((CW, CH * 8), Image.BILINEAR)
    out = Image.new("RGBA", (CW, CH * 12))
    out.paste(im, (0, 0))
    out.paste(im.crop((0, 0, CW, CH * 4)), (0, CH * 8))
    return out


@functools.lru_cache(2)
def _bg(hot):
    sea = fx_work._sea().crop((0, TH - 60, W, TH * 2 - 60))
    fr = ImageEnhance.Brightness(sea).enhance(.62)
    if hot:
        fr = Image.blend(fr, Image.new("RGB", (W, TH), (120, 24, 96)), .42)
    fr.paste(fr.resize((W, 1)).resize((W, 100)), (0, 0))  # 제목 자리는 물고기 없이
    d = ImageDraw.Draw(fr)
    x0, y0, x1, y1 = GX - 14, GY - 12, GX + CW * COLS + 14, GY + CH * ROWS + 12
    for k, c in ((0, (96, 52, 10)), (4, (255, 220, 130)), (9, (170, 104, 26))):
        d.rounded_rectangle((x0 + k - 6, y0 + k - 6, x1 - k + 6, y1 - k + 6), 26, fill=c)
    d.rounded_rectangle((x0 + 6, y0 + 6, x1 - 6, y1 - 6), 18, fill=(8, 20, 44))
    for c in range(COLS):
        d.rounded_rectangle((GX + CW * c + 2, GY, GX + CW * (c + 1) - 2, GY + CH * ROWS), 12, fill=(16, 38, 74))
    return fr


@functools.lru_cache(8)
def _pot(text):
    im = fx.gradient_box(430, 66, (120, 16, 60), (50, 4, 30), 33, (255, 220, 130), 4).convert("RGBA")
    d = ImageDraw.Draw(im)
    d.text((26, 33), "공동 잭팟", font=fx.ko(23), fill=(255, 214, 226), anchor="lm")
    d.text((404, 33), text, font=fx._fit(d, text, 36, 260), fill=(255, 228, 120), anchor="rm", stroke_width=2, stroke_fill=(60, 10, 10))
    return im


def _plan(res):
    """때 계산: 릴 멈춤, 당첨 표시, 진주 모으기 한 번 한 번, 결과."""
    stops, t, n = [], .85, 0
    for c in range(COLS):
        if c and n >= NEED - 2 and c >= 2:
            t += .8  # 진주가 많이 나왔으면 뜸 들임
        stops.append(t)
        n += sum(1 for i in range(c * ROWS, c * ROWS + ROWS) if res["grid"][i] == PEARL)
        t += .32
    t = stops[-1] + .45
    p = {"stops": stops, "win": None, "bonus": None, "rounds": [], "full": None}
    if res["win"]:
        p["win"] = t
        t += 1.5
    if res["bonus"]:
        p["bonus"] = t
        t += 1.5
        left = CHANCES
        for new in res["rounds"]:
            d = 1.15 if left == 1 else .8
            p["rounds"].append((t, d, left))
            left = CHANCES if new else left - 1
            t += d + (.45 if new else .1)
        if res["full"]:
            p["full"] = t
            t += 2.2
        p["collect"] = t
        t += 1.3
    p["res"] = t
    return p


def video(res, bet, pot, got, pay, top, footer) -> bytes:
    """pot = 판 시작 때 보여 줄 잭팟, got = 이번에 탄 잭팟, pay = 받는 돈 전부."""
    p, grid = _plan(res), res["grid"]
    amt = lambda m: X.short_amount(bet * round(m * 100) // 100)
    end = p["res"] + 1.6
    good = pay > bet
    potim, title = _pot(X.short_amount(pot)), _w("해녀 대박 슬롯", 46, AQUA)
    final = _w(f"+{X.short_amount(pay)}" if pay else "다음 기회에…", 118 if pay else 84, GOLD if pay else WHITE)
    parts = fx.confetti(130, W, TH, 7)
    pre, posts = Image.new("RGBA", (W, fx.FOOT_H)), {}
    fx.draw_footer(pre, top)
    have0 = dict(res["vals"])
    got_at = {i: p["stops"][i // ROWS] for i in have0}  # 진주가 붙은 때
    for (ts, d, _l), new in zip(p["rounds"], res["rounds"]):
        for i in new:
            got_at[i] = ts + d
            have0[i] = new[i]

    def frames(idx):
        for n in idx:
            t = n / FPS
            hot = p["bonus"] is not None and t >= p["bonus"]
            fr = _bg(hot).copy()
            d = ImageDraw.Draw(fr)
            for q in range(14):  # 거품
                u = (t * .22 + q / 14) % 1
                bx, r = (q * 211) % W + 14 * math.sin(t * 2 + q), 4 + q % 5 * 2
                by = TH - (TH + 40) * u
                if by < GY - 24 or by > GY + CH * ROWS + 24 or bx < GX - 30 or bx > W - GX + 30:
                    d.ellipse((bx - r, by - r, bx + r, by + r), outline=(190, 236, 255), width=2)
            _stamp(fr, title, 222, 54)
            _stamp(fr, potim, W - 260, 54, 1 + (.05 * math.sin(t * 14) if p["full"] and t > p["full"] else 0))
            cur = next(((ts, dd, l, nw) for (ts, dd, l), nw in zip(p["rounds"], res["rounds"]) if ts <= t < ts + dd), None)
            for c in range(COLS):
                st = p["stops"][c]
                if t < st:  # 도는 중
                    off = int((1 - ((t * 9.5 + c * .37) % 8) / 8) * CH * 8) % (CH * 8)
                    s = strip(c).crop((0, off, CW, off + CH * ROWS))
                    fr.paste(s.convert("RGB"), (GX + CW * c, GY), s.getchannel("A"))
                    if c and st - p["stops"][c - 1] > .6 and t > p["stops"][c - 1]:
                        g = int(150 + 100 * math.sin(t * 22))
                        d.rounded_rectangle((GX + CW * c, GY - 4, GX + CW * (c + 1), GY + CH * ROWS + 4), 14, outline=(255, g, 200), width=7)
                    continue
                b = t - st
                dy = 20 * math.exp(-b * 11) * math.cos(b * 26)
                for i in range(c * ROWS, c * ROWS + ROWS):
                    x, y = xy(i)
                    if i in got_at and t >= got_at[i]:
                        a = t - got_at[i]
                        k = 1 + .45 * math.exp(-a * 7) + (.03 * math.sin(t * 6 + i) if hot else 0)
                        _add(fr, _glow(230, (255, 120, 200), min(1, .35 + math.exp(-a * 3))), x, y)
                        _stamp(fr, pearl_tile(amt(have0[i])), x, y + (dy if i in res["vals"] else 0), k)
                    elif hot:  # 진주 모으기: 빈칸만 다시 돎
                        if cur:
                            off = int((1 - ((t * 9 + i * .61) % 8) / 8) * CH * 8) % (CH * 8)
                            s = strip(i % COLS).crop((5, off, CW - 5, off + CH - 10))
                            fr.paste(ImageEnhance.Brightness(s.convert("RGB")).enhance(.6), (int(x - CW / 2 + 5), int(y - CH / 2 + 5)), s.getchannel("A"))
                        else:
                            d.rounded_rectangle((x - CW / 2 + 8, y - CH / 2 + 8, x + CW / 2 - 8, y + CH / 2 - 8), 16, fill=(40, 16, 52), outline=(120, 60, 120), width=2)
                    else:
                        hit = p["win"] and t >= p["win"] and grid[i] == res["win"][0]
                        if hit:
                            _add(fr, _glow(240, (255, 220, 110), .6 + .4 * math.sin(t * 12)), x, y)
                        im = tile(grid[i])
                        if p["win"] and t >= p["win"] and not hit and not hot:
                            im = ImageEnhance.Brightness(im.convert("RGB")).enhance(.42).convert("RGBA")
                            im.putalpha(tile(grid[i]).getchannel("A"))
                        _stamp(fr, im, x, y + dy, 1 + (.06 * math.sin(t * 12) if hit else 0))
            # 아래 안내
            yb = GY + CH * ROWS + 54
            if not hot:
                np_ = sum(1 for i in res["vals"] if t >= got_at[i])
                if p["win"] and t >= p["win"] and t < p["res"]:
                    s, k, m = res["win"]
                    _stamp(fr, _w(f"{s} {k}개  +{amt(m)}", 46, GOLD), W / 2, yb, fx.back_out(min(1, (t - p["win"]) / .3)))
                elif t < p["res"]:
                    tx = f"진주 {np_}개 · {NEED - np_}개 더!" if 0 < np_ < NEED and t < p["stops"][-1] else f"진주 {np_}개" if np_ else f"진주 {NEED}개면 진주 모으기!"
                    d.text((W / 2, yb), tx, font=fx.ko(34), fill=(255, 226, 240), anchor="mm", stroke_width=4, stroke_fill=(30, 8, 40))
            else:
                n_have = sum(1 for i in got_at if t >= got_at[i])
                left = cur[2] - 1 if cur else CHANCES
                if not cur and p["rounds"] and t >= p["rounds"][0][0]:
                    k = max(j for j, r in enumerate(p["rounds"]) if r[0] <= t)
                    left = CHANCES if res["rounds"][k] else p["rounds"][k][2] - 1
                d.text((GX, yb), f"진주 {n_have} / {CELLS}", font=fx.ko(36), fill=(255, 232, 150), anchor="lm", stroke_width=4, stroke_fill=(50, 6, 40))
                d.text((W - GX - 140, yb), "남은 기회", font=fx.ko(30), fill=(255, 226, 240), anchor="rm", stroke_width=4, stroke_fill=(50, 6, 40))
                for j in range(CHANCES):
                    x = W - GX - 108 + j * 44
                    d.ellipse((x - 16, yb - 16, x + 16, yb + 16), fill=(255, 120, 190) if j < left else (60, 26, 60), outline=(255, 232, 246), width=3)
                if t < p["bonus"] + 1.4:  # 시작 알림
                    a = t - p["bonus"]
                    fr = Image.blend(fr, Image.new("RGB", (W, TH), (50, 4, 44)), .55 * min(1, a / .2) * min(1, (1.4 - a) / .2))
                    fr = ImageChops.screen(fr, _rays(W / 2, TH / 2, t * 2, (255, 110, 190), .6 * min(1, (1.4 - a) / .3)))
                    _stamp(fr, _w("진주 모으기!", 124, GOLD), W / 2, TH * .46, fx.back_out(min(1, a / .35)) + .02 * math.sin(t * 20), min(1, (1.4 - a) / .2))
                    _stamp(fr, _w(f"{CELLS}칸 다 채우면 공동 잭팟", 46, WHITE), W / 2, TH * .64, 1, min(1, a / .4) * min(1, (1.4 - a) / .2))
                if p["full"] and p["full"] <= t < p["collect"]:
                    a = t - p["full"]
                    fr = ImageChops.screen(fr, _rays(W / 2, TH / 2, t * 3, (255, 200, 70), 1.1))
                    fx.draw_confetti(fr, parts, a, TH)
                    _stamp(fr, _w("공동 잭팟!!", 150, GOLD), W / 2, TH * .44, fx.back_out(min(1, a / .3)) + .03 * math.sin(t * 24))
                    _stamp(fr, _w(f"+{X.short_amount(got)}", 84, WHITE), W / 2, TH * .66, 1, min(1, a / .5))
                elif t >= p["collect"] and t < p["res"]:  # 금액 모으기
                    u = fx.ease_out(min(1, (t - p["collect"]) / 1.0))
                    fr = Image.blend(fr, Image.new("RGB", (W, TH), (20, 4, 30)), .45 * min(1, u * 3))
                    for i in got_at:
                        x, y = xy(i)
                        q = fx.ease_in_out(min(1, max(0, (t - p["collect"]) * 1.6 - i * .03)))
                        if q < 1:
                            _add(fr, _glow(110, (255, 200, 110), 1), x + (W / 2 - x) * q, y + (TH * .45 - y) * q)
                    _stamp(fr, _w.__wrapped__(f"+{X.short_amount(int(pay * u))}", 112, GOLD), W / 2, TH * .45)
            if t >= p["res"]:
                a = t - p["res"]
                fr = Image.blend(fr, Image.new("RGB", (W, TH), (8, 10, 30)), .5 * min(1, a / .2))
                if good:
                    fr = ImageChops.screen(fr, _rays(W / 2, TH * .47, t, (255, 196, 70), min(1, a * 4) * .8))
                    fx.draw_confetti(fr, parts, a, TH)
                _stamp(fr, final, W / 2, TH * .47, fx.back_out(min(1, a / .3)) if a > .02 else .3)
            out = Image.new("RGB", (W, H))
            out.paste(fr, (0, 0))
            k = min(1, max(0, (t - p["res"]) / .5))
            if k <= 0:
                out.paste(pre, (0, TH))
            else:
                k = round(k * 10) / 10
                if k not in posts:
                    im = Image.new("RGBA", (W, fx.FOOT_H))
                    fx.draw_footer(im, top, footer, k)
                    posts[k] = im
                out.paste(posts[k], (0, TH))
            yield out

    snd = [(0, "spin", .5)] + [(s, "reel_stop", .8) for s in p["stops"]]
    for i in res["vals"]:
        snd.append((got_at[i], "flip", .7))
    if p["win"]:
        snd.append((p["win"], "chips", .8))
    if p["bonus"]:
        snd += [(p["bonus"], "f_charge", .8), (p["bonus"] + .5, "f_crowd", .5)]
        for (ts, dd, l), new in zip(p["rounds"], res["rounds"]):
            snd.append((ts, "squeeze" if l == 1 else "deal", .6))
            snd.append((ts + dd, "f_bell" if new else "reel_stop", .7))
        if p["full"]:
            snd += [(p["full"], "boom", 1), (p["full"], "f_roar", .8), (p["full"] + .3, "coins", .9)]
        snd.append((p["collect"], "coins", .8))
    snd.append((p["res"], "win" if good else "lose", .7 if good else .45))
    v = X._encode(spread(frames, int(end * FPS) + 1), snd, end, H, width=640)
    v.reveal = p["res"]
    return v
