"""해녀 대박 슬롯 영상: 줄마다 칸 수가 다른 바닷속 판(터지고 쏟아짐, 배수 해녀), 실제 해산물 사진, 진주가 붙는 보너스, 공동 잭팟. 결과는 pearl.spin 에서 정해져 들어옴."""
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
from pearl import CELLS, CHANCES, COLS, LINES, NEED, PEARL, ROWS, SYMS, WILD

H = TH + fx.FOOT_H
CW, CH = 150, 134
GX, GY = (W - CW * COLS) // 2, 112
GH = CH * ROWS
HI, POP, FALL = 1.15, .28, .5   # 당첨 표시 · 터짐 · 쏟아짐
TILE = {"한치": ((214, 120, 130), (110, 40, 66)), "돌문어": ((196, 70, 40), (88, 22, 20)), WILD: ((255, 190, 40), (214, 66, 10)), "미역": ((44, 120, 84), (12, 54, 44)), "소라": ((176, 112, 60), (84, 44, 22)), "성게": ((108, 70, 150), (44, 22, 78)),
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


@functools.lru_cache(2)
def _face():
    """해녀 얼굴 (물질 그림에서 머리만)."""
    im = fx_work._diver(0).crop((286, 66, 392, 172)).resize((318, 318), Image.LANCZOS)
    m = Image.new("L", im.size)
    ImageDraw.Draw(m).ellipse((8, 8, 310, 310), fill=255)
    im.putalpha(ImageChops.multiply(im.getchannel("A"), m))
    return im


@functools.lru_cache(256)
def block(s, h, text=""):
    """높이 h 짜리 칸 하나. text = 진주 금액이나 해녀 배수."""
    a, b = TILE[s]
    w, hh = CW - 8, h - 6
    gold = s in ("왕전복", PEARL, WILD)
    im = fx.gradient_box(w, hh, a, b, min(16, hh // 4), (255, 226, 150) if gold else (214, 236, 246), 3).convert("RGBA")
    named = h >= 98 or bool(text)
    d = ImageDraw.Draw(im)
    fs = max(20, min(30, int(h * .26)))
    if s == WILD:
        p, side = _face(), True
    else:
        p, side = fx_work.photo(s), bool(text) and h < 98
        p = p.crop(p.getbbox())
    room = hh - 10 - (fs + 6 if named and not side else 0)
    k = min((w * (.5 if side else .84)) / p.width, room / p.height)
    p = p.resize((max(1, int(p.width * k)), max(1, int(p.height * k))), Image.LANCZOS)
    im.alpha_composite(p, (8 if side else (w - p.width) // 2, max(2, 5 + (room - p.height) // 2)))
    t = text or s
    if side:
        x0 = 8 + p.width + 2
        d.text(((x0 + w - 6) / 2, hh / 2), t, font=fx._fit(d, t, 46 if s == WILD else 27, w - x0 - 8), fill=(255, 246, 180), anchor="mm", stroke_width=4, stroke_fill=(90, 20, 10))
    elif named:
        d.text((w / 2, hh - fs / 2 - 7), t, font=fx._fit(d, t, fs, w - 12), fill=(255, 240, 170) if text else (255, 255, 255), anchor="mm", stroke_width=3, stroke_fill=(14, 12, 30))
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
    """때 계산: 릴 멈춤, 연쇄 하나하나, 진주 모으기 한 번 한 번, 결과."""
    free, t, segs, won, pearls = "spins" in res, 0.0, [], 0.0, 0
    if free:
        t = 1.5  # 시작 알림
    for r in res["spins"] if free else [res]:
        g = {"t0": t, "res": r, "stops": [], "steps": [], "won": won, "pearls": pearls}
        t, n = t + (.45 if free else .85), 0
        for c in range(LINES):
            if not free and n >= NEED - 2 and c >= 2:
                t += .8  # 진주가 많이 나왔으면 뜸 들임
            g["stops"].append(t)
            n += sum(1 for x in r["first"][c] if x["s"] == PEARL)
            t += .13 if free else .32
        t = g["stops"][-1] + (.35 if free else .45)
        for i, st in enumerate(r["steps"]):
            k = (.8 if free else 1) if i < (2 if free else 5) else .6 if free else .7  # 길게 이어지면 조금 빠르게
            g["steps"].append((t, k))
            t += (HI + POP + FALL) * k + .1
        if r["steps"] or free:
            t += .25
        last = r["steps"][-1]["after"] if r["steps"] else r["first"]
        won, pearls = won + r["base"], pearls + sum(1 for col in last for x in col if x["s"] == PEARL)
        segs.append(g)
    p = {"free": free, "segs": segs, "bonus": None, "rounds": [], "full": None}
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


@functools.lru_cache(512)
def _ink(text, size, fill, edge):
    f = fx.ko(size)
    w = int(f.getlength(text)) + 12
    im = Image.new("RGBA", (w, size + 22), edge + (0,))
    ImageDraw.Draw(im).text((w / 2, im.height / 2), text, font=f, fill=fill, anchor="mm", stroke_width=4, stroke_fill=edge)
    return im


def _line(fr, at, text, size, fill, edge, anchor):
    """테두리 있는 글 한 줄 (같은 글은 한 번만 그려 두고 붙임)"""
    im = _ink(text, size, fill, edge)
    fr.paste(im, (int(at[0] - (im.width - 6 if anchor[0] == "r" else 6)), int(at[1] - im.height / 2)), im)


def video(res, bet, pot, got, pay, top, footer, div=1) -> bytes:
    """res = pearl.spin() 또는 pearl.free_spins(). div = 건 돈이 1회 베팅의 몇 배인지. pot = 판 시작 때 보여 줄 잭팟, got = 이번에 탄 잭팟, pay = 받는 돈 전부."""
    p = _plan(res)
    amt = lambda m: X.short_amount(bet * round(m * 100) // (100 * div))
    end = p["res"] + 1.6
    good = pay > bet
    potim, title = _pot(X.short_amount(pot)), _w("해녀 프리스핀" if p["free"] else "해녀 대박 슬롯", 46, AQUA)
    final = _w(f"+{X.short_amount(pay)}" if pay else "다음 기회에…", 118 if pay else 84, GOLD if pay else WHITE)
    parts = fx.confetti(130, W, TH, 7)
    pre, posts = Image.new("RGBA", (W, fx.FOOT_H)), {}
    fx.draw_footer(pre, top)
    have0 = dict(res["vals"])
    got_at = {i: (p["bonus"] or 0) - 9 for i in have0}  # 진주가 붙은 때
    for (ts, d, _l), new in zip(p["rounds"], res["rounds"]):
        for i in new:
            got_at[i] = ts + d
            have0[i] = new[i]

    dims = {}

    def put(fr, cell, c, y, h, glow=0.0, dim=False, k=1.0, alpha=1.0, spin_=0):
        im = block(cell["s"], h, amt(cell["v"]) if cell["s"] == PEARL else f"x{cell['v']}" if cell["s"] == WILD else "")
        x = GX + CW * c + CW / 2
        if glow:
            _add(fr, _glow(int(h * 1.5 + 90) // 10 * 10, (255, 220, 110), round(glow, 1)), x, y)
        if dim:
            if id(im) not in dims:   # 어두운 그림도 한 번만 (원래 그림을 같이 들고 있어 번호가 안 겹침)
                q = ImageEnhance.Brightness(im.convert("RGB")).enhance(.4)
                q.putalpha(im.getchannel("A"))
                dims[id(im)] = (im, q)
            im = dims[id(im)][1]
        _stamp(fr, im, x, y, k, alpha)

    def base_board(fr, d, t, g):
        """줄마다 칸 수가 다른 기본 판."""
        cur = next(((j, ts, k) for j, (ts, k) in reversed(list(enumerate(g["steps"]))) if t >= ts), None)
        lay = Image.new("RGB", (W, GH))
        lay.paste(fr.crop((0, GY, W, GY + GH)))
        big = Image.new("RGB", (W, TH))  # 판 밖으로 나간 그림이 안 보이게 따로 그려서 붙임
        big.paste(lay, (0, GY))
        bd = ImageDraw.Draw(big)
        for c in range(LINES):
            st = g["stops"][c]
            if t < st:  # 도는 중
                off = int((1 - ((t * 9.5 + c * .37) % 8) / 8) * CH * 8) % (CH * 8)
                s = strip(c).crop((0, off, CW, off + GH))
                big.paste(s.convert("RGB"), (GX + CW * c, GY), s.getchannel("A"))
                continue
            h = GH // len(g["res"]["first"][c])
            top = GY + (GH - h * len(g["res"]["first"][c])) / 2
            yy = lambda r: top + h * r + h / 2
            if not cur:
                b = t - st
                for r, x in enumerate(g["res"]["first"][c]):
                    put(big, x, c, yy(r) + 22 * math.exp(-b * 11) * math.cos(b * 26), h, .8 * math.exp(-b * 3) if x["s"] in (PEARL, WILD) else 0)
                continue
            j, ts, k = cur
            step, u = g["res"]["steps"][j], (t - ts) / k
            if u < HI + POP:
                for r, x in enumerate(step["grid"][c]):
                    if x["id"] not in step["hit"]:
                        put(big, x, c, yy(r), h, dim=x["s"] != PEARL)
                    elif u < HI:
                        put(big, x, c, yy(r), h, .6 + .3 * math.sin(u * 14), k=1 + .05 * math.sin(u * 14))
                    else:
                        q = (u - HI) / POP
                        put(big, x, c, yy(r), h, 1 - q, k=1 + .5 * q, alpha=1 - q)
                        for z in range(7):
                            an, rr = z * .9 + r, 20 + 70 * q
                            px, py = GX + CW * c + CW / 2 + math.cos(an) * rr, yy(r) + math.sin(an) * rr
                            bd.ellipse((px - 6, py - 6, px + 6, py + 6), fill=(255, 236, 150), outline=(190, 236, 255))
            else:
                old = {x["id"]: r for r, x in enumerate(step["grid"][c])}
                fresh = sum(1 for x in step["after"][c] if x["id"] not in old)
                q = fx.back_out(min(1, (u - HI - POP) / FALL), 1.1)
                for r, x in enumerate(step["after"][c]):
                    r0 = old.get(x["id"], r - fresh)
                    put(big, x, c, yy(r0 + (r - r0) * q), h)
        fr.paste(big.crop((GX - 4, GY, GX + CW * LINES + 4, GY + GH)), (GX - 4, GY))
        for c in range(2, LINES):  # 진주가 많으면 테두리 번쩍
            if g["stops"][c] - g["stops"][c - 1] > .6 and g["stops"][c - 1] < t < g["stops"][c]:
                d.rounded_rectangle((GX + CW * c, GY - 4, GX + CW * (c + 1), GY + GH + 4), 14, outline=(255, int(150 + 100 * math.sin(t * 22)), 200), width=7)
        if cur and .4 < (t - cur[1]) / cur[2] < HI + POP:  # 당첨 설명
            u, w = (t - cur[1]) / cur[2] - .4, max(g["res"]["steps"][cur[0]]["wins"], key=lambda q: q[4])
            m = sum(q[4] for q in g["res"]["steps"][cur[0]]["wins"])
            e = fx.back_out(min(1, u / .25))
            _stamp(fr, _w(f"+{amt(m)}", 92 if m < 5 else 116, GOLD), W / 2, GY + GH * .44, e)
            _stamp(fr, _w(f"{w[0]} {w[1]}줄 · {w[2]}길" + (f" · 해녀 x{w[3]}" if w[3] > 1 else ""), 42, WHITE), W / 2, GY + GH * .66, e)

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
            if not hot:
                g = [q for q in p["segs"] if q["t0"] <= t][-1:] or p["segs"][:1]
                g = g[0]
                base_board(fr, d, t, g)
            else:
                for i in range(CELLS):
                    x, y = xy(i)
                    if i in got_at and t >= got_at[i]:
                        a = t - got_at[i]
                        _add(fr, _glow(230, (255, 120, 200), min(1, .35 + math.exp(-a * 3))), x, y)
                        _stamp(fr, pearl_tile(amt(have0[i])), x, y, 1 + .45 * math.exp(-a * 7) + .03 * math.sin(t * 6 + i))
                    elif cur:  # 빈칸만 다시 돎
                        off = int((1 - ((t * 9 + i * .61) % 8) / 8) * CH * 8) % (CH * 8)
                        s = strip(i % COLS).crop((5, off, CW - 5, off + CH - 10))
                        fr.paste(ImageEnhance.Brightness(s.convert("RGB")).enhance(.6), (int(x - CW / 2 + 5), int(y - CH / 2 + 5)), s.getchannel("A"))
                    else:
                        d.rounded_rectangle((x - CW / 2 + 8, y - CH / 2 + 8, x + CW / 2 - 8, y + CH / 2 - 8), 16, fill=(40, 16, 52), outline=(120, 60, 120), width=2)
            # 아래 안내
            yb = GY + CH * ROWS + 54
            if not hot:
                k = max([j for j, (ts, _) in enumerate(g["steps"]) if ts <= t], default=-1)
                won = sum(sum(w[4] for w in g["res"]["steps"][j]["wins"]) for j in range(k + 1))
                f34 = dict(size=32, edge=(20, 8, 40))
                if t < g["stops"][-1]:
                    w_ = int(random.Random(n // 2).choice((720, 1440, 2160, 960, 3600, 4320, 1800)))
                else:
                    w_ = g["res"]["ways"]
                _line(fr, (GX, yb), f"당첨 길 {w_:,}", fill=(190, 240, 255), anchor="lm", **f34)
                if p["free"]:
                    no = p["segs"].index(g) + 1
                    _stamp(fr, _w(f"{no} / {len(p['segs'])}번째" + (f" · {k + 1}연쇄!" if k > 0 else ""), 44, GOLD), W / 2, yb, 1 + .4 * math.exp(-max(0, t - g["t0"]) * 7))
                    _line(fr, (W - GX, yb - 18), f"당첨 {amt(g['won'] + won)}", size=28, fill=(255, 226, 120), anchor="rm", edge=(20, 8, 40))
                    done = [c for c in range(LINES) if t >= g["stops"][c]]
                    grid = g["res"]["steps"][k]["after"] if k >= 0 and t >= g["steps"][k][0] + (HI + POP + FALL) * g["steps"][k][1] else g["res"]["steps"][k]["grid"] if k >= 0 else g["res"]["first"]
                    np_ = g["pearls"] + sum(1 for c in done for x in grid[c] if x["s"] == PEARL)
                    _line(fr, (W - GX, yb + 20), f"모은 진주 {min(np_, CELLS)}개", size=28, fill=(255, 200, 230), anchor="rm", edge=(20, 8, 40))
                elif k >= 0:
                    _line(fr, (W - GX, yb), f"당첨 {amt(won)}", fill=(255, 226, 120), anchor="rm", **f34)
                    if k:
                        _stamp(fr, _w(f"{k + 1}연쇄!", 48, GOLD), W / 2, yb, 1 + .5 * math.exp(-(t - g["steps"][k][0]) * 8))
                else:
                    np_ = sum(1 for c in range(LINES) if t >= g["stops"][c] for x in g["res"]["first"][c] if x["s"] == PEARL)
                    _line(fr, (W - GX, yb), f"진주 {np_} / {NEED}", fill=(255, 200, 230), anchor="rm", **f34)
                if p["free"] and t < 1.5:  # 시작 알림
                    fr = Image.blend(fr, Image.new("RGB", (W, TH), (6, 40, 80)), .6 * min(1, (1.5 - t) / .2))
                    fr = ImageChops.screen(fr, _rays(W / 2, TH / 2, t * 2, (90, 210, 255), .7 * min(1, (1.5 - t) / .3)))
                    q = min(1, (1.5 - t) / .2)
                    _stamp(fr, _w(f"프리스핀 {len(p['segs'])}번!", 124, GOLD), W / 2, TH * .44, fx.back_out(min(1, .3 + t / .35)) + .02 * math.sin(t * 20), q)
                    _stamp(fr, _w("진주를 모아서 마지막에 한 방", 48, WHITE), W / 2, TH * .63, 1, q)
            else:
                n_have = sum(1 for i in got_at if t >= got_at[i])
                left = cur[2] - 1 if cur else CHANCES
                if not cur and p["rounds"] and t >= p["rounds"][0][0]:
                    k = max(j for j, r in enumerate(p["rounds"]) if r[0] <= t)
                    left = CHANCES if res["rounds"][k] else p["rounds"][k][2] - 1
                _line(fr, (GX, yb), f"진주 {n_have} / {CELLS}", size=36, fill=(255, 232, 150), anchor="lm", edge=(50, 6, 40))
                _line(fr, (W - GX - 140, yb), "남은 기회", size=30, fill=(255, 226, 240), anchor="rm", edge=(50, 6, 40))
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

    snd = [(0, "f_charge", .7), (.4, "f_crowd", .5)] if p["free"] else []
    for g in p["segs"]:
        snd += [(g["t0"], "spin", .5)] + [(q, "reel_stop", .8) for q in g["stops"]]
        for c in range(LINES):
            if any(x["s"] in (PEARL, WILD) for x in g["res"]["first"][c]):
                snd.append((g["stops"][c], "f_bell", .45))
        for (ts, k), st in zip(g["steps"], g["res"]["steps"]):
            snd += [(ts, "chips", .7), (ts + HI * k, "flip", .8), (ts + (HI + POP) * k, "deal", .7), (ts + (HI + POP + FALL * .7) * k, "reel_stop", .6)]
            if max(w[3] for w in st["wins"]) > 1:
                snd.append((ts + .1, "boom", .7))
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
