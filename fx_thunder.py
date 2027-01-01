"""번개신전 영상: 노을 하늘 신전, 금테 보라 판, 떨어지는 그림, 연쇄 터짐, 번개 배수 구슬, 효과음. (오리지널 그림)"""
import math
import os
import random
import subprocess
import tempfile

from PIL import Image, ImageDraw, ImageFilter

import cards as C
import fx
import fx_bac as X
import thunder as T
from fx import GOLD, GOLD_D, SANS, SERIF, back_out, ease_in_out, ease_out, font, ko, prog

FPS = 12 if fx.SLOW else 20  # 내보낼 때 어차피 20장
W, TH = 960, 720
H = TH + fx.FOOT_H
CELL = 86
GX0, GY0 = 96, 166            # 판 왼쪽 위
GW, GH = CELL * T.COLS, CELL * T.ROWS
EMO = 70
_static = {}


# ---------------------------------------------------------------- 그림 재료
GEMS = {  # 낮은 그림은 직접 그린 보석: (모양, 밝은색, 어두운색)
    "🔷": ("circle", (140, 210, 255), (10, 60, 190)),
    "🔶": ("hexagon", (255, 220, 110), (210, 100, 10)),
    "🟩": ("emerald", (150, 255, 160), (10, 120, 50)),
    "🟥": ("heart", (255, 140, 160), (170, 10, 40)),
}


MEDAL = {"👑": (200, 40, 40), "🏺": (30, 110, 140), "💍": (140, 40, 150), "⏳": (40, 120, 70), "💎": (40, 60, 160)}


def _gem(kind, hi, lo, size):
    S = size * 4
    c = S / 2
    r = S * 0.44
    if kind == "rhombus":
        pts = [(c, c - r), (c + r * 0.8, c), (c, c + r), (c - r * 0.8, c)]
    elif kind == "hexagon":
        pts = [(c + r * math.cos(a), c + r * math.sin(a)) for a in [math.pi / 6 + i * math.pi / 3 for i in range(6)]]
    elif kind == "circle":
        pts = [(c + r * 0.92 * math.cos(a * math.pi / 8), c + r * 0.92 * math.sin(a * math.pi / 8)) for a in range(16)]
    elif kind == "emerald":
        w2, h2, k = r * 0.72, r * 0.95, r * 0.3
        pts = [(c - w2 + k, c - h2), (c + w2 - k, c - h2), (c + w2, c - h2 + k), (c + w2, c + h2 - k),
               (c + w2 - k, c + h2), (c - w2 + k, c + h2), (c - w2, c + h2 - k), (c - w2, c - h2 + k)]
    else:  # heart
        pts = []
        for i in range(24):
            tt = i / 24 * 2 * math.pi
            x = 16 * math.sin(tt) ** 3
            y = -(13 * math.cos(tt) - 5 * math.cos(2 * tt) - 2 * math.cos(3 * tt) - math.cos(4 * tt))
            pts.append((c + x * r / 17, c + y * r / 17 - r * 0.05))
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.polygon(pts, fill=(212, 170, 70))  # 금 테두리
    cx = sum(p[0] for p in pts) / len(pts)
    cy = sum(p[1] for p in pts) / len(pts)
    inner = [(cx + (x - cx) * 0.86, cy + (y - cy) * 0.86) for x, y in pts]
    core = [(cx + (x - cx) * 0.45, cy + (y - cy) * 0.45) for x, y in pts]
    n = len(inner)
    for i in range(n):  # 면마다 밝기를 달리해 깎인 보석처럼
        a, b = inner[i], inner[(i + 1) % n]
        ang = math.atan2((a[1] + b[1]) / 2 - cy, (a[0] + b[0]) / 2 - cx)
        k = 0.5 + 0.5 * math.cos(ang + 2.3)  # 왼쪽 위가 밝음
        col = tuple(int(lo[j] + (hi[j] - lo[j]) * k) for j in range(3))
        d.polygon([a, b, core[(i + 1) % n], core[i]], fill=col)
    d.polygon(core, fill=tuple(min(255, int(hi[j] * 0.85 + 40)) for j in range(3)))
    hx, hy = core[0]
    d.ellipse((cx - S * 0.12, cy - S * 0.16, cx - S * 0.02, cy - S * 0.08), fill=(255, 255, 255, 200))
    im = im.resize((size, size), Image.LANCZOS)
    return im


def _sym(s):
    key = ("s", s)
    if key not in _static:
        if s in GEMS:
            _static[key] = _gem(*GEMS[s], EMO)
        else:
            col = MEDAL.get(s, (120, 60, 160))
            S = EMO * 3
            m = Image.new("RGBA", (S, S), (0, 0, 0, 0))
            md = ImageDraw.Draw(m)
            md.ellipse((4, 4, S - 4, S - 4), fill=(230, 185, 80))
            for i in range(40):  # 안쪽 원형 그라데이션
                k = i / 40
                rr = (S / 2 - 16) * (1 - k)
                cc = tuple(int(col[j] * (0.55 + 0.6 * k)) if j < 3 else 255 for j in range(3))
                md.ellipse((S / 2 - rr, S / 2 - rr, S / 2 + rr, S / 2 + rr), fill=tuple(min(255, v) for v in cc))
            m = m.resize((EMO, EMO), Image.LANCZOS)
            e = C.emoji(s, int(EMO * 0.72))
            m.paste(e, ((EMO - e.width) // 2, (EMO - e.height) // 2), e)
            _static[key] = m
    return _static[key]


def _orb(v, size=78):
    key = ("orb", v, size)
    if key not in _static:
        S = size * 3
        im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        hue = ((60, 200, 90) if v < 10 else (60, 140, 255) if v < 25 else (170, 60, 255) if v < 100
               else (255, 140, 30) if v < 500 else (255, 40, 60) if v < 2000 else (255, 200, 40))
        d.ellipse((6, 6, S - 6, S - 6), fill=hue + (255,), outline=(255, 235, 160), width=S // 22)
        d.ellipse((S * .18, S * .12, S * .62, S * .45), fill=(255, 255, 255, 90))
        f = font(SANS, int(S * (0.42 if v < 100 else 0.34 if v < 1000 else 0.27)))
        d.text((S / 2, S / 2 + S * .03), f"x{v}", font=f, fill=(255, 255, 255), anchor="mm",
               stroke_width=S // 30, stroke_fill=(60, 0, 80))
        im = im.resize((size, size), Image.LANCZOS)
        glow = Image.new("RGBA", (size + 40, size + 40), (0, 0, 0, 0))
        ImageDraw.Draw(glow).ellipse((12, 12, size + 28, size + 28), fill=hue + (150,))
        glow = glow.filter(ImageFilter.GaussianBlur(9))
        glow.paste(im, (20, 20), im)
        _static[key] = glow
    return _static[key]


def _column(h):
    """대리석 기둥 + 위에 불 화로."""
    w = 86
    im = Image.new("RGBA", (w + 40, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for x in range(w):
        k = math.cos((x / w - 0.35) * math.pi * 0.9)
        c = int(150 + 95 * max(0, k))
        d.line((20 + x, 70, 20 + x, h), fill=(c, int(c * 0.93), int(c * 0.85), 255))
    for i in range(1, 6):  # 세로 홈
        x = 20 + i * w / 6
        d.line((x, 80, x, h), fill=(120, 105, 95, 160), width=2)
    d.rectangle((8, 60, w + 32, 82), fill=(235, 220, 195))
    d.rectangle((14, 82, w + 26, 92), fill=(200, 185, 160))
    d.polygon([(30, 60), (w + 10, 60), (w, 30), (40, 30)], fill=(150, 110, 60))  # 화로
    return im


def _bg():
    if "bg" in _static:
        return _static["bg"]
    bg = Image.new("RGBA", (W, TH))
    d = ImageDraw.Draw(bg)
    for y in range(TH):  # 노을 하늘: 보라 → 주황 → 금빛
        t = y / TH
        if t < 0.55:
            k = t / 0.55
            c = (int(70 + 160 * k), int(40 + 80 * k), int(110 - 20 * k))
        else:
            k = (t - 0.55) / 0.45
            c = (int(230 + 20 * k), int(120 + 90 * k), int(90 + 40 * k))
        d.line((0, y, W, y), fill=c + (255,))
    rng = random.Random(8)
    clouds = Image.new("RGBA", (W, TH), (0, 0, 0, 0))
    cd = ImageDraw.Draw(clouds)
    for _ in range(26):
        x, y = rng.uniform(-50, W + 50), rng.uniform(TH * 0.35, TH * 0.95)
        rx, ry = rng.uniform(60, 170), rng.uniform(18, 40)
        cd.ellipse((x - rx, y - ry, x + rx, y + ry), fill=(255, 230, 210, rng.randint(70, 130)))
    clouds = clouds.filter(ImageFilter.GaussianBlur(16))
    bg.paste(clouds, (0, 0), clouds)
    # 먼 신전 실루엣
    tem = Image.new("RGBA", (W, TH), (0, 0, 0, 0))
    td = ImageDraw.Draw(tem)
    td.polygon([(300, 150), (660, 150), (480, 96)], fill=(255, 230, 200, 110))
    td.rectangle((310, 150, 650, 166), fill=(255, 230, 200, 110))
    for i in range(9):
        x = 322 + i * 40
        td.rectangle((x, 166, x + 16, 300), fill=(255, 230, 200, 90))
    bg.paste(tem.filter(ImageFilter.GaussianBlur(2)), (0, 0), tem.filter(ImageFilter.GaussianBlur(2)))
    # 바닥 금빛 계단
    for i in range(6):
        y = TH - 70 + i * 12
        d.rectangle((0, y, W, y + 12), fill=(int(230 - i * 12), int(180 - i * 10), int(90 - i * 6)))
    # 왼쪽 기둥
    col = _column(TH - 90)
    bg.paste(col, (-36, 60), col)
    # 판
    frame = fx.gradient_box(GW + 36, GH + 36, (60, 18, 70), (28, 6, 36), radius=18, outline=GOLD, width=6)
    sh, pad = fx.shadow(frame, 18, (0, 14), 210)
    bg.paste(sh, (GX0 - 18 - pad, GY0 - 18 - pad), sh)
    d.rounded_rectangle((GX0 - 8, GY0 - 8, GX0 + GW + 8, GY0 + GH + 8), 10, outline=GOLD_D, width=2)
    for x in range(1, T.COLS):
        d.line((GX0 + x * CELL, GY0 + 4, GX0 + x * CELL, GY0 + GH - 4), fill=(90, 40, 100), width=1)
    # 제목
    plate = Image.new("RGBA", (600, 120), (0, 0, 0, 0))
    fx.glow_text(plate, (300, 48), "THUNDER TEMPLE", font(SERIF, 44), (255, 236, 170), glow=(200, 90, 0), radius=10,
                 stroke=2, stroke_fill=(120, 60, 0))
    fx.glow_text(plate, (300, 96), "번 개 신 전", ko(26), (255, 250, 230), glow=(120, 30, 120), radius=6)
    bg.paste(plate, (GX0 + GW // 2 - 300, 30), plate)
    # 오른쪽: 번개 신 (오리지널 실루엣) + 배수 판
    god = Image.new("RGBA", (260, 420), (0, 0, 0, 0))
    gd = ImageDraw.Draw(god)
    gd.ellipse((40, 20, 220, 400), fill=(255, 220, 140, 70))
    god = god.filter(ImageFilter.GaussianBlur(24))
    bolt = C.emoji("⚡", 190)
    god.paste(bolt, (35, 60), bolt)
    cloud = C.emoji("🌩", 120)
    god.paste(cloud, (70, 250), cloud)
    bg.paste(god, (690, 120), god)
    panel = fx.gradient_box(220, 120, (70, 20, 90), (30, 8, 40), radius=20, outline=GOLD, width=4)
    pd = ImageDraw.Draw(panel)
    pd.text((110, 28), "번개 배수", font=ko(22), fill=(255, 230, 170), anchor="mm")
    bg.paste(panel, (700, 520), panel)
    _static["bg"] = bg
    return bg


def _cell_xy(x, y):
    return GX0 + x * CELL + CELL / 2, GY0 + y * CELL + CELL / 2


def _glow(level):
    key = ("glow", level)
    if key not in _static:
        g = Image.new("RGBA", (CELL + 30, CELL + 30), (0, 0, 0, 0))
        ImageDraw.Draw(g).rounded_rectangle((10, 10, CELL + 20, CELL + 20), 16,
                                            fill=(255, 220, 90, int(170 * level / 10)))
        _static[key] = g.filter(ImageFilter.GaussianBlur(8))
    return _static[key]


def _cached(key, make):
    if key not in _static:
        if len(_static) > 4000:  # 메모리 보호
            for k in [k for k in _static if k[0] in ("mult", "box")]:
                del _static[k]
        _static[key] = make()
    return _static[key]


def _mult_img(text):
    def make():
        im = Image.new("RGBA", (260, 90), (0, 0, 0, 0))
        fx.glow_text(im, (130, 45), text, font(SANS, 40), (255, 235, 140), glow=(150, 40, 160), radius=8)
        return im
    return _cached(("mult", text), make)


def _box(w, h, c1, c2, r, text, fnt, color, ow=2):
    def make():
        b = fx.gradient_box(w, h, c1, c2, radius=r, outline=GOLD, width=ow)
        ImageDraw.Draw(b).text((w / 2, h / 2 + 1), text, font=fnt, fill=color, anchor="mm")
        return b
    return _cached(("box", w, h, c1, c2, text), make)


def _draw_cell(fr, c, cx, cy, scale=1.0, alpha=1.0, glow=0.0):
    if glow > 0:
        g = _glow(max(1, min(10, round(glow * 10))))
        fr.paste(g, (int(cx - g.width / 2), int(cy - g.height / 2)), g)
    img = _orb(c["v"]) if c["s"] == T.ORB else _sym(c["s"])
    fx.paste_center(fr, img, cx, cy, scale=max(0.05, scale), alpha=alpha)


def _fmt(n):
    import games
    return games.fmt(round(n))


# ---------------------------------------------------------------- 영상
def thunder_video(res, bet, footer_top, footer_res) -> bytes:
    steps = res["steps"][:14]
    t = 0.2
    t_drop = t
    t += 0.8 + 0.1 * T.COLS
    plan = []
    for st in steps:
        plan.append((t, st))
        t += 2.3
    orbs = [(x, y, c["v"]) for x, col in enumerate(res["final"]) for y, c in enumerate(col) if c["s"] == T.ORB]
    use_orbs = res["base"] > 0 and orbs
    t_orb = t
    if use_orbs:
        t += 0.75 * len(orbs) + 0.5
    t_res = t + 0.1
    total = res["total"]
    win = total > 0
    t_end = t_res + (2.6 if win else 1.5)
    if total >= 50:
        title, sub, cols = "MEGA WIN", f"x{total:,.1f}", ((255, 70, 60), (120, 10, 20))
    elif total >= 15:
        title, sub, cols = "BIG WIN", f"x{total:,.1f}", ((255, 150, 40), (140, 50, 0))
    elif win:
        title, sub, cols = "WIN", f"x{total:,.2f}", ((150, 70, 230), (60, 20, 120))
    else:
        title, sub, cols = "NO WIN", "다음 번개를 노려 보세요", ((90, 80, 110), (40, 30, 55))
    banner = fx.gradient_box(520, 126, cols[0], cols[1], radius=30, outline=GOLD, width=4)
    bd = ImageDraw.Draw(banner)
    bd.text((260, 48), title, font=font(SERIF, 48), fill=(255, 248, 230), anchor="mm")
    bd.text((260, 96), sub if not win else f"{sub}  ·  +{_fmt(total * bet)}", font=ko(24), fill=(255, 255, 255),
            anchor="mm")
    banner, _ = fx.shadow(banner, 14, (0, 12), 200)
    rng = random.Random()
    coins = [(rng.uniform(80, 880), rng.uniform(-500, -20), rng.uniform(380, 640), rng.uniform(0, 6.28))
             for _ in range(70 if total >= 15 else 30)] if win else []
    foot_pre = Image.new("RGBA", (W, fx.FOOT_H))
    fx.draw_footer(foot_pre, footer_top)
    foot_cache = {}
    win_so_far = []  # (시각, 누적 배수)
    acc = 0.0
    for st_t, st in plan:
        acc += sum(w[2] for w in st["wins"])
        win_so_far.append((st_t + 0.4, acc))

    def counter(now):
        v = 0.0
        for tt, a in win_so_far:
            if now >= tt:
                v = a
        return v

    def frames():
        for f in range(int(t_end * FPS)):
            now = f / FPS
            fr = _bg().copy()
            d = ImageDraw.Draw(fr)
            # 판 그리기
            cur = None
            for st_t, st in plan:
                if now >= st_t:
                    cur = (st_t, st)
            if cur is None:  # 처음 떨어지기
                for x, col in enumerate(res["first"]):
                    k = prog(now, t_drop + x * 0.1, 0.7)
                    for y, c in enumerate(col):
                        cx, cy = _cell_xy(x, y)
                        yy = cy - (1 - back_out(k, 1.2)) * (GH + 60) if k > 0 else None
                        if yy is not None:
                            _draw_cell(fr, c, cx, yy)
            else:
                st_t, st = cur
                u = now - st_t
                if u < 1.5:  # 당첨 그림 빛나고 터짐
                    for x, col in enumerate(st["grid"]):
                        for y, c in enumerate(col):
                            cx, cy = _cell_xy(x, y)
                            if (x, y) in st["hit"]:
                                if u < 1.1:
                                    _draw_cell(fr, c, cx, cy, 1 + 0.1 * abs(math.sin(u * 9)), 1, 0.6 + 0.4 * math.sin(u * 9))
                                else:
                                    k = (u - 1.1) / 0.4
                                    _draw_cell(fr, c, cx, cy, 1 + 0.6 * k, 1 - k, 1 - k)
                                    for a in range(6):  # 불꽃 조각
                                        ang = a * 1.047 + x
                                        r = 10 + 46 * k
                                        px, py = cx + math.cos(ang) * r, cy + math.sin(ang) * r
                                        d.ellipse((px - 4, py - 4, px + 4, py + 4), fill=(255, 230, 120))
                            else:
                                _draw_cell(fr, c, cx, cy)
                    if u < 1.3:  # 당첨 내용 띄우기
                        txt = "  ".join(f"{s}×{n}" for s, n, _ in st["wins"])
                        lab = f"+{_fmt(sum(w[2] for w in st['wins']) * bet)}"
                        a = min(1, u / 0.2)
                        box = _box(300, 44, (40, 10, 50), (15, 4, 20), 22, lab, ko(24), (255, 230, 130))
                        fx.paste_center(fr, box, GX0 + GW / 2, GY0 + GH / 2, alpha=a)
                else:  # 떨어져서 채워짐
                    k = prog(u, 1.5, 0.65)
                    struck = {(ox, oy) for i, (ox, oy, _) in enumerate(orbs) if use_orbs and now >= t_orb + i * 0.75}
                    for x, col in enumerate(st["after"]):
                        for y, c in enumerate(col):
                            if (x, y) in struck:
                                continue
                            cx, cy = _cell_xy(x, y)
                            y0 = st["from"].get(c["id"], y)
                            yy = GY0 + (y0 + (y - y0) * back_out(k, 1.1)) * CELL + CELL / 2
                            if yy > GY0 - CELL / 2:
                                _draw_cell(fr, c, cx, yy)
            # 판 위쪽 넘친 그림 가리기 (제목 영역 다시 덮기)
            top = _bg().crop((0, 0, W, GY0 - 10))
            fr.paste(top, (0, 0))
            # 번개 배수
            orb_sum = 0
            if use_orbs and now >= t_orb:
                for i, (x, y, v) in enumerate(orbs):
                    st = t_orb + i * 0.75
                    if now < st:
                        continue
                    k = prog(now, st, 0.6)
                    cx, cy = _cell_xy(x, y)
                    if k < 0.4:  # 번개 내리침
                        a = int(255 * (1 - k / 0.4))
                        pts = [(cx + rng.uniform(-18, 18), GY0 - 40 + j * (cy - GY0 + 40) / 6) for j in range(7)]
                        pts[-1] = (cx, cy)
                        d.line(pts, fill=(255, 255, 220), width=6)
                        fl = Image.new("RGBA", (W, TH), (255, 255, 255, int(a * 0.25)))
                        fr.paste(fl, (0, 0), fl)
                    tx, ty = 810, 600
                    ox, oy = cx + (tx - cx) * ease_in_out(k), cy + (ty - cy) * ease_in_out(k)
                    if k < 1:
                        fx.paste_center(fr, _orb(v), ox, oy, scale=1 + 0.3 * math.sin(k * math.pi))
                    else:
                        orb_sum += v
            show = orb_sum if not (use_orbs and now >= t_orb) else orb_sum
            if now >= t_res and use_orbs:
                show = res["orb_sum"]
            mt = f"x{show}" if show else "x0"
            fx.paste_center(fr, _mult_img(mt), 810, 600)
            # 누적 당첨
            cw = counter(now)
            wb = _box(300, 52, (40, 10, 50), (15, 4, 20), 26, f"당첨  {_fmt(cw * bet)}", ko(24), (255, 235, 170))
            fx.paste_center(fr, wb, GX0 + GW / 2, GY0 + GH + 50)
            if now >= t_res:
                k = prog(now, t_res, 0.45)
                if not win:
                    dim = Image.new("RGBA", (W, TH), (0, 0, 0, int(80 * k)))
                    fr.paste(dim, (0, 0), dim)
                fx.paste_center(fr, banner, GX0 + GW / 2, GY0 + GH / 2, scale=max(0.05, back_out(k)))
                tt = now - t_res
                for cx, cy, vy, ph in coins:
                    y = cy + vy * tt + 260 * tt * tt
                    if -40 < y < TH:
                        x = cx + math.sin(ph + tt * 3) * 18
                        wv = abs(math.cos(ph + tt * 9))
                        d.ellipse((x - 15 * wv - 1, y - 15, x + 15 * wv + 1, y + 15), fill=(255, 205, 60),
                                  outline=(170, 110, 10), width=2)
            out = Image.new("RGB", (W, H))
            out.paste(fr.convert("RGB"), (0, 0))
            if now < t_res:
                out.paste(foot_pre, (0, TH), foot_pre)
            else:
                kq = round(prog(now, t_res, 0.5) * 12) / 12
                if kq not in foot_cache:
                    fimg = Image.new("RGBA", (W, fx.FOOT_H))
                    fx.draw_footer(fimg, footer_top, footer_res, kq)
                    foot_cache[kq] = fimg
                out.paste(foot_cache[kq], (0, TH))
            yield out

    snd = [(t_drop + 0.6 + x * 0.1, "reel_stop", 0.5) for x in range(0, T.COLS, 2)]
    for st_t, st in plan:
        snd += [(st_t, "chips", 0.6), (st_t + 1.1, "flip", 0.7), (st_t + 1.6, "deal", 0.7), (st_t + 2.0, "reel_stop", 0.5)]
    if use_orbs:
        for i in range(len(orbs)):
            snd.append((t_orb + i * 0.75, *_bang(orbs[i][2])))
    if win:
        snd += [(t_res, "win", 0.7), (t_res + 0.2, "coins", 0.8 if total >= 15 else 0.5)]
    else:
        snd.append((t_res, "lose", 0.45))
    with tempfile.TemporaryDirectory() as td:
        wav, mp4 = os.path.join(td, "a.wav"), os.path.join(td, "v.mp4")
        X._mix(snd, t_end, wav)
        cmd = [fx.FFMPEG, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
               "-r", str(FPS), "-i", "-", "-i", wav, "-c:v", "libx264", "-preset", "veryfast", "-crf", "27",
               "-pix_fmt", "yuv420p", "-vf", f"scale=540:-2:flags=bilinear,tpad=stop_mode=clone:stop_duration={fx.HOLD},fps={fx.OUT_FPS}", "-c:a", "aac",
               "-b:a", "96k", "-movflags", "+faststart", mp4]
        p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        for fr in frames():
            p.stdin.write(fr.tobytes())
        p.stdin.close()
        p.wait(timeout=180)
        with open(mp4, "rb") as f:
            out = X.Video(f.read())
    out.reveal = t_res
    return out


# ================================================================ 프리스핀 구매 영상
BIG = 25  # 이만큼 큰 배수는 기를 모았다가 크게 내려침


def _orb_times(orbs, t, step):
    """[(기 모으기 시작, 내려치는 때, 날아가 붙는 때)] · 끝나는 시각"""
    out = []
    for _, _, v in orbs:
        c = 1.05 if v >= BIG else 0
        out.append((t, t + c, t + c + step * (1.5 if v >= BIG else 1)))
        t = out[-1][2] + (.35 if v >= BIG else 0)
    return out, t


def _bang(v):
    return ("z_mega", 1.0) if v >= BIG else ("z_thunder", .75) if v >= 10 else ("z_zap", .5)


def _encode(frames, snd, t_end, hold=5):
    with tempfile.TemporaryDirectory() as td:
        wav, mp4 = os.path.join(td, "a.wav"), os.path.join(td, "v.mp4")
        X._mix(snd, t_end, wav)
        cmd = [fx.FFMPEG, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
               "-r", str(FPS), "-i", "-", "-i", wav, "-c:v", "libx264", "-preset", "veryfast", "-crf", "28",
               "-pix_fmt", "yuv420p", "-vf", f"scale=540:-2:flags=bilinear,tpad=stop_mode=clone:stop_duration={hold},fps={fx.OUT_FPS}", "-c:a", "aac",
               "-b:a", "96k", "-movflags", "+faststart", mp4]
        p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        for fr in frames:
            p.stdin.write(fr.tobytes())
        p.stdin.close()
        p.wait(timeout=300)
        with open(mp4, "rb") as f:
            return X.Video(f.read())


def freespin_video(fs, base_bet, footer_top, footer_res) -> bytes:
    """프리스핀 15회: 떨어짐 → 당첨 금액 → 연쇄 → 번개가 하나씩 → 배수 곱하기. 꽝은 짧게, 당첨은 천천히, 마지막 판은 더 천천히."""
    HL, EX, FALL, ORB_T, GAP, MUL = 0.7, 0.2, 0.42, 0.7, 0.3, 1.2
    INTRO, last_i = 2.0, len(fs["spins"]) - 1
    STEP = HL + EX + FALL
    sched = []  # (시작, 스핀정보, 연쇄시각들, 번개, 번개시각, 끝, 떨어지는 시간, 줄 간격, 곱하는 시각)
    t = INTRO  # 처음 'FREE SPINS' 소개
    for n, sp in enumerate(fs["spins"]):
        r = sp["res"]
        st0 = t
        drop, gap = (.8, .2) if n == last_i else (.5, .08)
        t += (.7 if n == last_i else 0) + drop + gap * (T.COLS - 1) + .15
        steps_t = []
        for s in r["steps"][:6]:  # 프리스핀은 연쇄를 6번까지만 보여 줌 (당첨금은 전부 계산됨)
            steps_t.append((t, s))
            t += STEP
        orbs = [(x, y, c["v"]) for x, col in enumerate(r["final"]) for y, c in enumerate(col) if c["s"] == T.ORB]
        use = r["base"] > 0 and orbs
        t_orb = t
        ot, t = _orb_times(orbs, t, ORB_T) if use else ([], t)
        t_mul = t
        t += GAP + (MUL if sp["win"] > 0 else 0)
        sched.append((st0, sp, steps_t, orbs if use else [], t_orb, t, drop, gap, t_mul, ot))
    t_res = t + 0.5
    total = fs["total"]
    cost_mult = T.BUY_COST
    win = total > 0
    t_end = t_res + 2.6
    net_x = total / cost_mult
    if net_x >= 5:
        title, cols = "MEGA WIN", ((255, 70, 60), (120, 10, 20))
    elif net_x >= 1:
        title, cols = "BIG WIN", ((255, 150, 40), (140, 50, 0))
    else:
        title, cols = "TOTAL WIN", ((150, 70, 230), (60, 20, 120))
    banner = fx.gradient_box(560, 140, cols[0], cols[1], radius=30, outline=GOLD, width=4)
    bd = ImageDraw.Draw(banner)
    bd.text((280, 50), title, font=font(SERIF, 50), fill=(255, 248, 230), anchor="mm")
    bd.text((280, 106), f"프리스핀 15회 · +{_fmt(total * base_bet)}", font=ko(26), fill=(255, 255, 255), anchor="mm")
    banner, _ = fx.shadow(banner, 14, (0, 12), 200)
    intro = fx.gradient_box(560, 150, (150, 60, 220), (50, 10, 90), radius=30, outline=GOLD, width=5)
    idr = ImageDraw.Draw(intro)
    idr.text((280, 56), "FREE SPINS", font=font(SERIF, 56), fill=(255, 240, 190), anchor="mm")
    idr.text((280, 112), "15회 · 번개 배수가 계속 쌓여요!", font=ko(26), fill=(255, 255, 255), anchor="mm")
    intro, _ = fx.shadow(intro, 14, (0, 12), 200)
    rng = random.Random()
    coins = [(rng.uniform(80, 880), rng.uniform(-500, -20), rng.uniform(380, 640), rng.uniform(0, 6.28))
             for _ in range(70 if net_x >= 1 else 25)] if win else []
    foot_pre = Image.new("RGBA", (W, fx.FOOT_H))
    fx.draw_footer(foot_pre, footer_top)
    foot_cache = {}

    def frames():
        acc_win = 0.0
        for f in range(int(t_end * FPS)):
            now = f / FPS
            fr = _bg().copy()
            d = ImageDraw.Draw(fr)
            cur, shake = None, 0.0
            done_win, cur_mult, spin_no, label = 0.0, 0, 0, None
            for i, item in enumerate(sched):
                if now >= item[0]:
                    cur = item
                    spin_no = i + 1
                if now >= item[5]:
                    done_win += item[1]["win"]
                    cur_mult = item[1]["mult_after"]
            if cur is not None and now < t_res:
                st0, sp, steps_t, orbs, t_orb, t_fin, drop, gap, t_mul, ot = cur
                d0 = st0 + (.7 if spin_no - 1 == last_i else 0)
                r = sp["res"]
                cur_step = None
                for tt, s in steps_t:
                    if now >= tt:
                        cur_step = (tt, s)
                struck = {(ox, oy) for i, (ox, oy, _) in enumerate(orbs) if now >= ot[i][1]}
                if cur_step is None:
                    for x, col in enumerate(r["first"]):
                        k = prog(now, d0 + x * gap, drop)
                        for y, c in enumerate(col):
                            if k > 0:
                                cx, cy = _cell_xy(x, y)
                                _draw_cell(fr, c, cx, cy - (1 - back_out(k, 1.1)) * (GH + 60))
                else:
                    tt, s = cur_step
                    u = now - tt
                    if u < HL + EX:
                        label = f"+{_fmt(sum(w[2] for w in s['wins']) * base_bet)}"
                        for x, col in enumerate(s["grid"]):
                            for y, c in enumerate(col):
                                cx, cy = _cell_xy(x, y)
                                if (x, y) in s["hit"]:
                                    if u < HL:
                                        _draw_cell(fr, c, cx, cy, 1 + .1 * abs(math.sin(u * 9)), 1, .6 + .4 * math.sin(u * 9))
                                    else:
                                        k = (u - HL) / EX
                                        _draw_cell(fr, c, cx, cy, 1 + 0.5 * k, 1 - k, 1 - k)
                                else:
                                    _draw_cell(fr, c, cx, cy)
                    else:
                        k = prog(u, HL + EX, FALL)
                        for x, col in enumerate(s["after"]):
                            for y, c in enumerate(col):
                                if (x, y) in struck:
                                    continue
                                cx, _ = _cell_xy(x, y)
                                y0 = s["from"].get(c["id"], y)
                                yy = GY0 + (y0 + (y - y0) * back_out(k, 1.05)) * CELL + CELL / 2
                                if yy > GY0 - CELL / 2:
                                    _draw_cell(fr, c, cx, yy)
                for i, (x, y, v) in enumerate(orbs):  # 번개
                    c0, stt, fin = ot[i]
                    cx, cy = _cell_xy(x, y)
                    if c0 <= now < stt:  # 큰 배수: 어두워지며 기를 모음
                        q = (now - c0) / (stt - c0)
                        dim = Image.new("RGBA", (W, TH), (6, 0, 20, int(150 * q)))
                        fr.paste(dim, (0, 0), dim)
                        for a in range(3):
                            rr = 40 + 130 * (1 - (q * 2.2 + a / 3) % 1)
                            d.ellipse((cx - rr, cy - rr, cx + rr, cy + rr), outline=(255, 226, 120), width=3)
                        fx.paste_center(fr, _orb(v), cx + rng.uniform(-5, 5) * q, cy + rng.uniform(-5, 5) * q, scale=1 + .55 * q)
                        continue
                    if now < stt:
                        continue
                    k = prog(now, stt, fin - stt)
                    big = v >= BIG
                    if big and k < .55:  # 온 화면 번쩍 + 흔들림
                        shake = max(shake, 1 - k / .55)
                        for a in range(3):
                            pts = [(cx + rng.uniform(-60, 60), GY0 - 40 + j * (cy - GY0 + 40) / 7) for j in range(8)]
                            pts[-1] = (cx, cy)
                            d.line(pts, fill=(190, 170, 255), width=11)
                            d.line(pts, fill=(255, 255, 240), width=5)
                    if k < 0.45:
                        pts = [(cx + rng.uniform(-16, 16), GY0 - 40 + j * (cy - GY0 + 40) / 6) for j in range(7)]
                        pts[-1] = (cx, cy)
                        d.line(pts, fill=(255, 255, 220), width=6)
                    if k < 1:
                        ox, oy = cx + (810 - cx) * ease_in_out(k), cy + (600 - cy) * ease_in_out(k)
                        fx.paste_center(fr, _orb(v), ox, oy, scale=1 + (.9 if big else .25) * math.sin(k * math.pi))
                        cur_mult = sp["mult_before"] + sum(vv for j, (_, _, vv) in enumerate(orbs) if j < i)
                    else:
                        cur_mult = sp["mult_before"] + sum(vv for j, (_, _, vv) in enumerate(orbs) if j <= i)
                if sp["win"] > 0 and t_mul <= now < t_fin:  # 이번 판 당첨금 × 쌓인 배수
                    m = sp["mult_after"]
                    label = (f"{_fmt(r['base'] * base_bet)} x {m} = " if m > 1 and now < t_mul + .9 else "+") + _fmt(sp["win"] * base_bet)
                    done_win += sp["win"] * ease_in_out(prog(now, t_mul + .15, .7))
                if not orbs and now < t_fin:
                    cur_mult = sp["mult_before"] if sp["mult_before"] else cur_mult
            elif now >= t_res and sched:  # 마지막 판 그대로
                last = sched[-1][1]["res"]
                for x, col in enumerate(last["final"]):
                    for y, c in enumerate(col):
                        if c["s"] != T.ORB:
                            cx, cy = _cell_xy(x, y)
                            _draw_cell(fr, c, cx, cy)
            fr.paste(_bg().crop((0, 0, W, GY0 - 10)), (0, 0))
            if label:
                fx.paste_center(fr, _box(min(560, 90 + 17 * len(label)), 56, (120, 20, 60), (40, 6, 40), 26, label, ko(27), (255, 236, 140)), GX0 + GW / 2, GY0 + GH / 2)
            if cur is not None and spin_no - 1 == last_i and cur[0] <= now < cur[0] + 1.1:
                q = prog(now, cur[0], .3)
                fx.paste_center(fr, _box(380, 84, (200, 40, 60), (80, 8, 30), 30, "마지막 스핀!", ko(44), (255, 244, 200)), GX0 + GW / 2, GY0 + GH / 2, scale=max(.05, back_out(q)))
            # 남은 횟수
            sb = _box(240, 46, (120, 40, 180), (50, 10, 80), 23, f"FREE SPIN {min(spin_no, 15)}/15", font(SANS, 22),
                      (255, 240, 190))
            fx.paste_center(fr, sb, 810, 470)
            fx.paste_center(fr, _mult_img(f"x{cur_mult}"), 810, 600)
            wb = _box(300, 52, (40, 10, 50), (15, 4, 20), 26, f"총 당첨  {_fmt(done_win * base_bet)}", ko(23),
                      (255, 235, 170))
            fx.paste_center(fr, wb, GX0 + GW / 2, GY0 + GH + 50)
            if now < INTRO:  # 소개
                k = prog(now, 0.1, 0.4)
                fade = 1 - prog(now, INTRO - .3, 0.3)
                dim = Image.new("RGBA", (W, TH), (0, 0, 0, int(110 * fade)))
                fr.paste(dim, (0, 0), dim)
                fx.paste_center(fr, intro, GX0 + GW / 2, GY0 + GH / 2, scale=max(0.05, back_out(k)), alpha=fade)
            if now >= t_res:
                k = prog(now, t_res, 0.45)
                fx.paste_center(fr, banner, GX0 + GW / 2, GY0 + GH / 2, scale=max(0.05, back_out(k)))
                tt = now - t_res
                for cx, cy, vy, ph in coins:
                    y = cy + vy * tt + 260 * tt * tt
                    if -40 < y < TH:
                        x = cx + math.sin(ph + tt * 3) * 18
                        wv = abs(math.cos(ph + tt * 9))
                        d.ellipse((x - 15 * wv - 1, y - 15, x + 15 * wv + 1, y + 15), fill=(255, 205, 60),
                                  outline=(170, 110, 10), width=2)
            out = Image.new("RGB", (W, H))
            if shake > .02:
                fl = Image.new("RGBA", (W, TH), (255, 250, 235, int(200 * shake ** 2)))
                fr.paste(fl, (0, 0), fl)
                out.paste(fr.convert("RGB"), (int(rng.uniform(-16, 16) * shake), int(rng.uniform(-12, 12) * shake)))
            else:
                out.paste(fr.convert("RGB"), (0, 0))
            if now < t_res:
                out.paste(foot_pre, (0, TH), foot_pre)
            else:
                kq = round(prog(now, t_res, 0.5) * 12) / 12
                if kq not in foot_cache:
                    fimg = Image.new("RGBA", (W, fx.FOOT_H))
                    fx.draw_footer(fimg, footer_top, footer_res, kq)
                    foot_cache[kq] = fimg
                out.paste(foot_cache[kq], (0, TH))
            yield out

    snd = [(0.05, "z_thunder", 0.7), (0.3, "win", 0.4)] + [(a * 4.5, "z_pad", 0.16) for a in range(int(t_res / 4.5))]
    for n, (st0, sp, steps_t, orbs, t_orb, t_fin, drop, gap, t_mul, ot) in enumerate(sched):
        d0 = st0 + (.7 if n == last_i else 0)
        snd += [(d0 + drop * .8 + x * gap, "reel_stop", 0.45) for x in range(0, T.COLS, 1 if n == last_i else 2)]
        if n == last_i:
            snd += [(st0, "z_hit", 0.55)] + [(st0 + .6 + a * .8, "z_heart", .8) for a in range(3)]
        if sp["win"] > 0:
            m = sp["mult_after"]
            snd += [(t_mul + .15, "coins", 0.55)] + ([(t_mul, "z_hit", .5 if m < 10 else .65 if m < 50 else .85)] if m > 1 else [])
        for tt, _ in steps_t:
            snd += [(tt, "chips", 0.45), (tt + HL, "flip", 0.6), (tt + HL + EX + FALL * .7, "reel_stop", 0.4)]
        for (c0, stt, fin), (_, _, v) in zip(ot, orbs):
            snd += [(stt, *_bang(v)), (fin - .08, "chips", .4)] + ([(c0, "z_rise", .7)] if v >= BIG else [])
    snd += ([(t_res, "z_fan", 0.95), (t_res + .7, "coins", .6)] if net_x >= 1 else [(t_res, "win", .7), (t_res + 0.2, "coins", 0.6)]) if win else [(t_res, "lose", 0.5)]
    out = _encode(frames(), snd, t_end)
    out.reveal = t_res
    return out
