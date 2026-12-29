"""바카라 카드 딜링 GIF 만들기 (Pillow)."""
import io
from PIL import Image, ImageDraw, ImageFont

W, H = 640, 340
CW, CH = 88, 124          # 카드 크기 (실제 트럼프 비율)
FELT = (14, 92, 58)
FELT_DARK = (9, 66, 42)
GOLD = (232, 196, 102)
RED = (205, 30, 45)
BLACK = (25, 25, 30)
FONT_SYM = "/System/Library/Fonts/Supplemental/Arial Unicode.ttf"
FONT_BOLD = "/System/Library/Fonts/Supplemental/Arial Bold.ttf"
FONT_KO = "/System/Library/Fonts/AppleSDGothicNeo.ttc"


def _font(path, size, index=0):
    try:
        return ImageFont.truetype(path, size, index=index)
    except OSError:
        return ImageFont.load_default()


F_RANK = _font(FONT_BOLD, 26)
F_SUIT_BIG = _font(FONT_SYM, 40)
F_SUIT_SMALL = _font(FONT_SYM, 18)
F_LABEL = _font(FONT_BOLD, 22)
F_SCORE = _font(FONT_BOLD, 34)
F_RESULT = _font(FONT_KO, 34, index=6)  # 굵은 한글

SUIT_COLOR = {"♠": BLACK, "♣": BLACK, "♥": RED, "♦": RED}


SC = 4  # 4배로 그리고 줄여서 매끈하게
# 숫자 카드 무늬 자리 (x: 0=왼 .5=가운데 1=오른, y: 0=위 1=아래)
PIP_LAYOUT = {
    2: [(.5, 0), (.5, 1)],
    3: [(.5, 0), (.5, .5), (.5, 1)],
    4: [(0, 0), (1, 0), (0, 1), (1, 1)],
    5: [(0, 0), (1, 0), (.5, .5), (0, 1), (1, 1)],
    6: [(0, 0), (1, 0), (0, .5), (1, .5), (0, 1), (1, 1)],
    7: [(0, 0), (1, 0), (.5, .25), (0, .5), (1, .5), (0, 1), (1, 1)],
    8: [(0, 0), (1, 0), (.5, .25), (0, .5), (1, .5), (.5, .75), (0, 1), (1, 1)],
    9: [(0, 0), (1, 0), (0, 1 / 3), (1, 1 / 3), (.5, .5), (0, 2 / 3), (1, 2 / 3), (0, 1), (1, 1)],
    10: [(0, 0), (1, 0), (.5, 1 / 6), (0, 1 / 3), (1, 1 / 3), (0, 2 / 3), (1, 2 / 3), (.5, 5 / 6), (0, 1), (1, 1)],
}
COURT = {"K": "🤴", "Q": "👸", "J": "💂"}
_face_cache: dict = {}


def _suit_img(suit: str, size: int) -> Image.Image:
    """무늬 하나를 투명 이미지로 (가운데 정렬)."""
    f = _font(FONT_SYM, size)
    im = Image.new("RGBA", (size * 2, size * 2), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((size, size), suit, font=f, fill=SUIT_COLOR[suit], anchor="mm")
    return im.crop(im.getbbox())


def _paste_c(dst, src, cx, cy, flip=False):
    if flip:
        src = src.rotate(180)
    dst.paste(src, (int(cx - src.width / 2), int(cy - src.height / 2)), src)


def _card_face(rank: str, suit: str, out_size=None) -> Image.Image:
    key = (rank, suit, out_size)
    if key in _face_cache:
        return _face_cache[key]
    w, h = CW * SC, CH * SC
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, w - 1, h - 1), 9 * SC, fill=(252, 252, 249), outline=(170, 170, 165), width=2 * SC)
    col = SUIT_COLOR[suit]
    # 모서리 표시 (왼쪽 위 + 오른쪽 아래 거꾸로)
    corner = Image.new("RGBA", (20 * SC, 38 * SC), (0, 0, 0, 0))
    cd = ImageDraw.Draw(corner)
    cd.text((10 * SC, 10 * SC), rank, font=_font(FONT_BOLD, (13 if rank == "10" else 16) * SC), fill=col, anchor="mm")
    _paste_c(corner, _suit_img(suit, 11 * SC), 10 * SC, 27 * SC)
    im.paste(corner, (1 * SC, 2 * SC), corner)
    cr = corner.rotate(180)
    im.paste(cr, (w - cr.width - 1 * SC, h - cr.height - 2 * SC), cr)
    # 가운데
    x0, x1 = 31 * SC, w - 31 * SC
    y0, y1 = 14 * SC, h - 14 * SC
    if rank == "A":
        big = _suit_img(suit, 64 * SC)
        _paste_c(im, big, w / 2, h / 2)
    elif rank in COURT:
        fx0, fy0, fx1, fy1 = 21 * SC, 10 * SC, w - 21 * SC, h - 10 * SC
        d.rectangle((fx0, fy0, fx1, fy1), outline=col, width=2 * SC)
        d.rectangle((fx0 + 3 * SC, fy0 + 3 * SC, fx1 - 3 * SC, fy1 - 3 * SC),
                    fill=(255, 244, 214) if col == RED else (232, 240, 255))
        mid = (fy0 + fy1) / 2
        d.line((fx0 + 3 * SC, mid, fx1 - 3 * SC, mid), fill=col, width=1 * SC)
        half_h = int(mid - fy0 - 6 * SC)
        fig = Image.new("RGBA", (180, 180), (0, 0, 0, 0))
        ImageDraw.Draw(fig).text((10, 10), COURT[rank], font=_font(FONT_EMOJI, 160), embedded_color=True)
        fig = fig.crop(fig.getbbox())
        fig.thumbnail((int(fx1 - fx0 - 14 * SC), half_h), Image.LANCZOS)
        _paste_c(im, fig, w / 2, fy0 + 3 * SC + half_h / 2 + 2 * SC)
        _paste_c(im, fig, w / 2, fy1 - 3 * SC - half_h / 2 - 2 * SC, flip=True)
        sm = _suit_img(suit, 10 * SC)
        _paste_c(im, sm, fx0 + 9 * SC, fy0 + 10 * SC)
        _paste_c(im, sm, fx1 - 9 * SC, fy1 - 10 * SC, flip=True)
    else:
        n = int(rank)
        pip = _suit_img(suit, 19 * SC)
        for px, py in PIP_LAYOUT[n]:
            cx = x0 + (x1 - x0) * px
            cy = y0 + 6 * SC + (y1 - y0 - 12 * SC) * py
            _paste_c(im, pip, cx, cy, flip=py > .5)
    out = im.resize(out_size or (CW, CH), Image.LANCZOS)
    _face_cache[key] = out
    return out


def _card_back(out_size=None) -> Image.Image:
    w, h = CW * SC, CH * SC
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, w - 1, h - 1), 9 * SC, fill=(252, 252, 249), outline=(170, 170, 165), width=2 * SC)
    m = 7 * SC
    d.rounded_rectangle((m, m, w - m, h - m), 5 * SC, fill=(160, 22, 40))
    step = 9 * SC
    for i in range(-h, w + h, step):  # 대각선 격자 무늬
        d.line((m + i, m, m + i + h, m + h), fill=(196, 50, 70), width=SC)
        d.line((m + i, m, m + i - h, m + h), fill=(196, 50, 70), width=SC)
    d.rounded_rectangle((m, m, w - m, h - m), 5 * SC, outline=(250, 240, 220), width=2 * SC)
    im2 = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle((m, m, w - m, h - m), 5 * SC, fill=255)
    im2.paste(im, (0, 0))
    base = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(base).rounded_rectangle((0, 0, w - 1, h - 1), 9 * SC, fill=(252, 252, 249),
                                           outline=(170, 170, 165), width=2 * SC)
    base.paste(im2, (0, 0), mask)
    bd = ImageDraw.Draw(base)
    bd.ellipse((w / 2 - 16 * SC, h / 2 - 16 * SC, w / 2 + 16 * SC, h / 2 + 16 * SC), fill=(250, 240, 220),
               outline=GOLD, width=2 * SC)
    bd.text((w / 2, h / 2), "J", font=_font(FONT_BOLD, 22 * SC), fill=(160, 22, 40), anchor="mm")
    return base.resize(out_size or (CW, CH), Image.LANCZOS)


BACK = None


def _table(p_vis, b_vis, p_score, b_score, result=None):
    im = Image.new("RGB", (W, H), FELT)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((8, 8, W - 9, H - 9), 22, outline=GOLD, width=3)
    d.line((W // 2, 30, W // 2, 252), fill=FELT_DARK, width=3)
    d.text((W // 4, 32), "PLAYER", font=F_LABEL, fill=(120, 180, 255), anchor="mm")
    d.text((3 * W // 4, 32), "BANKER", font=F_LABEL, fill=(255, 120, 120), anchor="mm")
    for side, cards, score in ((0, p_vis, p_score), (1, b_vis, b_score)):
        cx = W // 4 + side * W // 2
        n = len(cards)
        total = n * CW + (n - 1) * 8 if n else 0
        x0 = cx - total // 2
        for i, c in enumerate(cards):
            face = BACK if c is None else _card_face(*c)
            im.paste(face, (x0 + i * (CW + 8), 60), face)
        if score is not None:
            d.ellipse((cx - 26, 192, cx + 26, 244), fill=FELT_DARK, outline=GOLD, width=2)
            d.text((cx, 218), str(score), font=F_SCORE, fill=(255, 255, 255), anchor="mm")
    if result:
        text, color = result
        d.rounded_rectangle((W // 2 - 150, 262, W // 2 + 150, 316), 16, fill=color, outline=GOLD, width=2)
        d.text((W // 2, 289), text, font=F_RESULT, fill=(255, 255, 255), anchor="mm")
    return im


def baccarat_gif(p_cards, b_cards, p_vals, b_vals, winner: str) -> bytes:
    """p_cards/b_cards: [(rank, suit), ...], p_vals/b_vals: 카드별 점수, winner: 플/뱅/타이."""
    global BACK
    if BACK is None:
        BACK = _card_back()
    frames, durs = [], []

    def add(pv, bv, ps, bs, res=None, dur=450):
        frames.append(_table(pv, bv, ps, bs, res))
        durs.append(dur)

    def score(vals):
        return sum(vals) % 10

    pv, bv = [], []
    add([], [], None, None, dur=300)
    # 1) 뒷면으로 2장씩 깔기: P B P B
    for i in range(2):
        pv.append(None); add(list(pv), list(bv), None, None, dur=250)
        bv.append(None); add(list(pv), list(bv), None, None, dur=250)
    # 2) 플레이어 공개 → 뱅커 공개
    for i in range(2):
        pv[i] = p_cards[i]; add(list(pv), list(bv), None, None, dur=380)
    add(list(pv), list(bv), score(p_vals[:2]), None, dur=500)
    for i in range(2):
        bv[i] = b_cards[i]; add(list(pv), list(bv), score(p_vals[:2]), None, dur=380)
    add(list(pv), list(bv), score(p_vals[:2]), score(b_vals[:2]), dur=700)
    # 3) 세 번째 카드
    if len(p_cards) > 2:
        pv.append(None); add(list(pv), list(bv), score(p_vals[:2]), score(b_vals[:2]), dur=350)
        pv[2] = p_cards[2]; add(list(pv), list(bv), score(p_vals), score(b_vals[:2]), dur=600)
    if len(b_cards) > 2:
        bv.append(None); add(list(pv), list(bv), score(p_vals), score(b_vals[:2]), dur=350)
        bv[2] = b_cards[2]; add(list(pv), list(bv), score(p_vals), score(b_vals), dur=600)
    res = {"플": ("PLAYER 승", (30, 90, 200)), "뱅": ("BANKER 승", (190, 30, 45)),
           "타이": ("TIE 타이", (120, 90, 20))}[winner]
    res = ({"플": "플레이어 승", "뱅": "뱅커 승", "타이": "타이"}[winner], res[1])
    add(list(pv), list(bv), score(p_vals), score(b_vals), res, dur=4000)

    pal = [f.convert("P", palette=Image.ADAPTIVE, colors=128) for f in frames]
    buf = io.BytesIO()
    pal[0].save(buf, "GIF", save_all=True, append_images=pal[1:], duration=durs, loop=1, optimize=True)
    return buf.getvalue()


# ================================================================ 공통: 컬러 이모지
import math
import random

FONT_EMOJI = "/System/Library/Fonts/Apple Color Emoji.ttc"
_emoji_cache: dict = {}


def emoji(ch: str, size: int, flip: bool = False) -> Image.Image:
    key = (ch, size, flip)
    if key not in _emoji_cache:
        if ch == "7":
            im = Image.new("RGBA", (size, size), (0, 0, 0, 0))
            d = ImageDraw.Draw(im)
            f = _font(FONT_BOLD, int(size * 0.95))
            d.text((size // 2, size // 2), "7", font=f, fill=(220, 20, 40), anchor="mm",
                   stroke_width=max(2, size // 18), stroke_fill=GOLD)
        else:
            big = Image.new("RGBA", (180, 180), (0, 0, 0, 0))
            ImageDraw.Draw(big).text((10, 10), ch, font=_font(FONT_EMOJI, 160), embedded_color=True)
            bbox = big.getbbox() or (0, 0, 180, 180)
            im = big.crop(bbox)
            im.thumbnail((size, size), Image.LANCZOS)
            pad = Image.new("RGBA", (size, size), (0, 0, 0, 0))
            pad.paste(im, ((size - im.width) // 2, (size - im.height) // 2), im)
            im = pad
        if flip:
            im = im.transpose(Image.FLIP_LEFT_RIGHT)
        _emoji_cache[key] = im
    return _emoji_cache[key]


def _save_gif(frames, durs, colors=160) -> bytes:
    pal = [f.convert("P", palette=Image.ADAPTIVE, colors=colors) for f in frames]
    buf = io.BytesIO()
    pal[0].save(buf, "GIF", save_all=True, append_images=pal[1:], duration=durs, loop=1, optimize=True)
    return buf.getvalue()


def _banner(d, cx, y, text, color, w=300):
    d.rounded_rectangle((cx - w // 2, y, cx + w // 2, y + 54), 16, fill=color, outline=GOLD, width=2)
    d.text((cx, y + 27), text, font=F_RESULT, fill=(255, 255, 255), anchor="mm")


# ================================================================ 룰렛
WHEEL = [0, 32, 15, 19, 4, 21, 2, 25, 17, 34, 6, 27, 13, 36, 11, 30, 8, 23, 10,
         5, 24, 16, 33, 1, 20, 14, 31, 9, 22, 18, 29, 7, 28, 12, 35, 3, 26]
ROULETTE_RED = {1, 3, 5, 7, 9, 12, 14, 16, 18, 19, 21, 23, 25, 27, 30, 32, 34, 36}
_wheel_img = None
RW = 300  # 휠 지름


def _pocket_color(n):
    return (20, 140, 60) if n == 0 else (200, 25, 40) if n in ROULETTE_RED else (25, 25, 30)


def _make_wheel():
    S = RW * 2  # 2배로 그리고 줄여서 매끈하게
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    c = S // 2
    d.ellipse((0, 0, S - 1, S - 1), fill=(110, 70, 30))
    d.ellipse((14, 14, S - 15, S - 15), fill=GOLD)
    step = 360 / 37
    r_out, r_in = c - 22, int(c * 0.58)
    for i, n in enumerate(WHEEL):
        a0 = -90 + (i - 0.5) * step
        d.pieslice((c - r_out, c - r_out, c + r_out, c + r_out), a0, a0 + step,
                   fill=_pocket_color(n), outline=GOLD, width=2)
    f = _font(FONT_BOLD, 34)
    for i, n in enumerate(WHEEL):
        ang = math.radians(-90 + i * step)
        rr = (r_out + r_in) / 2 + 30
        t = Image.new("RGBA", (70, 50), (0, 0, 0, 0))
        ImageDraw.Draw(t).text((35, 25), str(n), font=f, fill=(255, 255, 255), anchor="mm")
        t = t.rotate(-(i * step), resample=Image.BICUBIC, expand=True)
        x, y = c + rr * math.cos(ang), c + rr * math.sin(ang)
        im.paste(t, (int(x - t.width / 2), int(y - t.height / 2)), t)
    d.ellipse((c - r_in, c - r_in, c + r_in, c + r_in), fill=(90, 55, 25), outline=GOLD, width=4)
    d.ellipse((c - r_in * 0.55, c - r_in * 0.55, c + r_in * 0.55, c + r_in * 0.55), fill=(140, 95, 40))
    for k in range(4):
        a = math.radians(k * 90)
        d.line((c, c, c + r_in * 0.8 * math.cos(a), c + r_in * 0.8 * math.sin(a)), fill=GOLD, width=10)
    d.ellipse((c - 26, c - 26, c + 26, c + 26), fill=GOLD)
    return im.resize((RW, RW), Image.LANCZOS)


def roulette_gif(result: int) -> bytes:
    global _wheel_img
    if _wheel_img is None:
        _wheel_img = _make_wheel()
    Wd, Hd = 380, 430
    step = 360 / 37
    final = WHEEL.index(result) * step + 360 * 4
    n = 22
    frames, durs = [], []
    for k in range(n + 1):
        t = k / n
        ease = 1 - (1 - t) ** 3
        rot = final * ease
        im = Image.new("RGB", (Wd, Hd), FELT)
        d = ImageDraw.Draw(im)
        d.rounded_rectangle((6, 6, Wd - 7, Hd - 7), 22, outline=GOLD, width=3)
        w = _wheel_img.rotate(rot, resample=Image.BICUBIC)
        ox, oy = (Wd - RW) // 2, 40
        im.paste(w, (ox, oy), w)
        # 위쪽 화살표 + 공
        cx = Wd // 2
        d.polygon([(cx - 16, 18), (cx + 16, 18), (cx, 46)], fill=(255, 255, 255), outline=GOLD)
        if k == n:
            d.ellipse((cx - 9, oy + 26, cx + 9, oy + 44), fill=(255, 255, 255), outline=(150, 150, 150))
            col = {(20, 140, 60): "초록", (200, 25, 40): "빨강", (25, 25, 30): "검정"}[_pocket_color(result)]
            _banner(d, cx, Hd - 76, f"{result}  {col}", _pocket_color(result) if result else (20, 140, 60), 240)
        frames.append(im)
        durs.append(int(60 + 260 * t ** 2.5))
    durs[-1] = 4000
    return _save_gif(frames, durs, colors=64)


# ================================================================ 슬롯
SLOT_SYMS = ["🍒", "🍋", "🍊", "🍉", "⭐", "💎", "7"]
SYM = 96


def slot_gif(result: list) -> bytes:
    """result: 화면에 쓰는 기호 3개 (7️⃣는 '7')."""
    Wd, Hd = 460, 300
    res = ["7" if r.startswith("7") else r for r in result]
    stops = [12, 18, 24]
    frames, durs = [], []
    rng = random.Random()
    strips = [[rng.choice(SLOT_SYMS) for _ in range(40)] for _ in range(3)]
    for k in range(stops[-1] + 1):
        im = Image.new("RGB", (Wd, Hd), (60, 10, 80))
        d = ImageDraw.Draw(im)
        d.rounded_rectangle((6, 6, Wd - 7, Hd - 7), 24, fill=(90, 20, 110), outline=GOLD, width=4)
        d.text((Wd // 2, 32), "JEJU SLOT", font=F_LABEL, fill=GOLD, anchor="mm")
        for r in range(3):
            x0 = 40 + r * 132
            win = (x0, 64, x0 + 116, 214)
            d.rounded_rectangle(win, 14, fill=(250, 248, 240), outline=GOLD, width=3)
            cx, cy = x0 + 58, 139
            if k >= stops[r]:
                sym = emoji(res[r], SYM)
                im.paste(sym, (cx - SYM // 2, cy - SYM // 2), sym)
            else:
                off = (k * 37 + r * 19) % SYM  # 위에서 아래로 흐르는 느낌
                for j, dy in enumerate((-SYM, 0)):
                    s = emoji(strips[r][(k + j + r) % 40], SYM).copy()
                    s.putalpha(s.getchannel("A").point(lambda a: a * 0.75))
                    y = cy - SYM // 2 + dy + off
                    top, bot = 68, 210
                    crop_t, crop_b = max(0, top - y), max(0, y + SYM - bot)
                    if crop_t + crop_b < SYM:
                        part = s.crop((0, crop_t, SYM, SYM - crop_b))
                        im.paste(part, (cx - SYM // 2, y + crop_t), part)
        d.line((30, 139, 46, 139), fill=GOLD, width=4)
        d.line((Wd - 46, 139, Wd - 30, 139), fill=GOLD, width=4)
        if k == stops[-1]:
            if res[0] == res[1] == res[2]:
                txt, col = ("JACKPOT!!" if res[0] == "7" else "트리플!"), (200, 30, 50)
            elif len(set(res)) == 2:
                txt, col = "더블!", (30, 120, 60)
            else:
                txt, col = "꽝", (70, 70, 80)
            _banner(d, Wd // 2, 228, txt, col, 220)
        frames.append(im)
        durs.append(90)
    for s in stops[:-1]:
        durs[s] = 250
    durs[-1] = 4000
    return _save_gif(frames, durs)


# ================================================================ 경마
def horse_gif(order: list, pick: int) -> bytes:
    """order: 도착 순서 [1등 말번호, 2등, ...], pick: 건 말."""
    Wd, Hd = 560, 380
    lane_h = 52
    top = 50
    start_x, finish_x = 50, Wd - 70
    rank = {h: i for i, h in enumerate(order)}
    n_frames = 18  # 1등이 결승선에 닿는 순간 멈춤
    rng = random.Random()
    # 말마다 도착 프레임을 등수대로 정하고, 매 프레임 진행량은 들쭉날쭉하게
    paths = {}
    for h in range(1, 6):
        fin = 18 + rank[h] * 2.2
        incs = [rng.uniform(0.4, 1.6) for _ in range(40)]
        pos, acc = [], 0.0
        tot = sum(incs[:int(fin)]) + incs[int(fin)] * (fin - int(fin))
        for k in range(n_frames + 1):
            pos.append(min(1.0, acc / tot))
            if k < n_frames:
                acc += incs[k]
        paths[h] = pos
    horse = emoji("🏇", 46, flip=True)
    frames, durs = [], []
    for k in range(n_frames + 1):
        im = Image.new("RGB", (Wd, Hd), (40, 120, 50))
        d = ImageDraw.Draw(im)
        d.text((Wd // 2, 24), "JEJU DERBY", font=F_LABEL, fill=GOLD, anchor="mm")
        for i in range(5):
            y = top + i * lane_h
            d.rectangle((20, y, Wd - 20, y + lane_h - 4), fill=(150, 105, 60) if i % 2 == 0 else (165, 118, 70))
            h = i + 1
            col = (255, 230, 120) if h == pick else (255, 255, 255)
            d.text((34, y + lane_h // 2 - 2), str(h), font=F_LABEL, fill=col, anchor="mm")
        for x in range(finish_x, finish_x + 12, 6):  # 체크무늬 결승선
            for yy in range(top, top + 5 * lane_h - 4, 6):
                if ((x - finish_x) // 6 + (yy - top) // 6) % 2 == 0:
                    d.rectangle((x, yy, x + 5, yy + 5), fill=(255, 255, 255))
                else:
                    d.rectangle((x, yy, x + 5, yy + 5), fill=(20, 20, 20))
        for h in range(1, 6):
            y = top + (h - 1) * lane_h
            x = start_x + (finish_x - start_x - 30) * paths[h][k]
            im.paste(horse, (int(x), y + 1), horse)
        if k == n_frames:
            _banner(d, Wd // 2, Hd - 66, f"{order[0]}번 말 우승!", (200, 30, 50) if order[0] == pick else (60, 60, 70), 280)
        frames.append(im)
        durs.append(110)
    durs[0] = 500
    durs[-1] = 4000
    return _save_gif(frames, durs)


# ================================================================ 주사위
PIPS = {1: [(1, 1)], 2: [(0, 0), (2, 2)], 3: [(0, 0), (1, 1), (2, 2)], 4: [(0, 0), (0, 2), (2, 0), (2, 2)],
        5: [(0, 0), (0, 2), (1, 1), (2, 0), (2, 2)], 6: [(0, 0), (0, 2), (1, 0), (1, 2), (2, 0), (2, 2)]}
DIE = 120


def _die_face(n: int, body=(250, 250, 247), pip=(25, 25, 30)) -> Image.Image:
    S = DIE * 2
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((8, 14, S - 8, S - 2), 40, fill=(0, 0, 0, 90))  # 그림자
    d.rounded_rectangle((4, 4, S - 12, S - 12), 40, fill=body, outline=(190, 190, 185), width=4)
    col = (210, 25, 40) if n == 1 else pip
    r = 30 if n == 1 else 21
    for row, cx in PIPS[n]:
        x = 4 + (S - 16) * (cx + 1) / 4
        y = 4 + (S - 16) * (row + 1) / 4
        d.ellipse((x - r, y - r, x + r, y + r), fill=col)
    return im.resize((DIE, DIE), Image.LANCZOS)


def dice_gif(me: int, bot: int, labels=("나", "수빈이"), result_text=None, result_color=None) -> bytes:
    Wd, Hd = 460, 300
    rng = random.Random()
    n = 14
    frames, durs = [], []
    for k in range(n + 1):
        im = Image.new("RGB", (Wd, Hd), FELT)
        d = ImageDraw.Draw(im)
        d.rounded_rectangle((6, 6, Wd - 7, Hd - 7), 22, outline=GOLD, width=3)
        for i, (val, lab) in enumerate(zip((me, bot), labels)):
            cx = Wd // 4 + i * Wd // 2
            d.text((cx, 34), lab, font=F_RESULT, fill=(255, 255, 255), anchor="mm")
            if k < n:
                face = _die_face(rng.randint(1, 6))
                ang = rng.uniform(-35, 35) * (1 - k / n)
                face = face.rotate(ang, resample=Image.BICUBIC, expand=True)
                hop = int(abs(math.sin(k * 1.3 + i)) * 26 * (1 - k / n))
            else:
                face = _die_face(val)
                hop = 0
            im.paste(face, (cx - face.width // 2, 128 - face.height // 2 - hop), face)
            if k == n:
                d.text((cx, 208), str(val), font=F_SCORE, fill=GOLD, anchor="mm")
        if k == n and result_text:
            _banner(d, Wd // 2, Hd - 64, result_text, result_color or (60, 60, 70), 220)
        frames.append(im)
        durs.append(int(70 + 18 * k))
    durs[-1] = 4000
    return _save_gif(frames, durs)


# ================================================================ 사다리
def ladder_gif(start: str, lines: int, end: str) -> bytes:
    """start: 좌/우, lines: 3/4, end: 홀/짝 (왼쪽 아래 홀, 오른쪽 아래 짝)."""
    Wd, Hd = 420, 480
    L, R = 120, Wd - 120
    top, bot = 92, 340
    ys = [top + (bot - top) * (i + 1) / (lines + 1) for i in range(lines)]
    # 지나가는 길 (점 목록)
    x = L if start == "좌" else R
    pts = [(x, top - 30)]
    for y in ys:
        pts.append((x, y))
        x = R if x == L else L
        pts.append((x, y))
    pts.append((x, bot + 8))
    seg = [math.dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1)]
    total = sum(seg)
    n = 26
    blue, red = (70, 150, 255), (255, 90, 90)
    trail = (255, 220, 90)
    frames, durs = [], []
    f_side = _font(FONT_KO, 30, index=6)
    for k in range(n + 1):
        im = Image.new("RGB", (Wd, Hd), (35, 35, 60))
        d = ImageDraw.Draw(im)
        d.rounded_rectangle((6, 6, Wd - 7, Hd - 7), 22, outline=GOLD, width=3)
        for xx, lab, col in ((L, "좌", blue), (R, "우", red)):
            d.ellipse((xx - 26, top - 70, xx + 26, top - 18), fill=col)
            d.text((xx, top - 44), lab, font=f_side, fill=(255, 255, 255), anchor="mm")
            d.line((xx, top - 18, xx, bot + 18), fill=(200, 200, 215), width=8)
        for y in ys:
            d.line((L, y, R, y), fill=(200, 200, 215), width=8)
        for xx, lab, col in ((L, "홀", blue), (R, "짝", red)):
            hit = k == n and lab == end
            d.rounded_rectangle((xx - 34, bot + 22, xx + 34, bot + 70), 12,
                                fill=col if hit else (70, 70, 95), outline=GOLD if hit else (120, 120, 140), width=3)
            d.text((xx, bot + 46), lab, font=f_side, fill=(255, 255, 255), anchor="mm")
        # 지나간 길 그리기
        dist = total * (k / n)
        acc, path = 0.0, [pts[0]]
        for i, sl in enumerate(seg):
            if acc + sl <= dist:
                path.append(pts[i + 1])
                acc += sl
            else:
                r = (dist - acc) / sl if sl else 0
                path.append((pts[i][0] + (pts[i + 1][0] - pts[i][0]) * r, pts[i][1] + (pts[i + 1][1] - pts[i][1]) * r))
                break
        if len(path) > 1:
            d.line(path, fill=trail, width=10, joint="curve")
        hx, hy = path[-1]
        d.ellipse((hx - 13, hy - 13, hx + 13, hy + 13), fill=(255, 255, 255), outline=trail, width=4)
        if k == n:
            d.text((Wd // 2, Hd - 42), f"{start} · {lines}줄 · {end}", font=F_RESULT, fill=GOLD, anchor="mm")
        frames.append(im)
        durs.append(80)
    durs[0] = 400
    durs[-1] = 4000
    return _save_gif(frames, durs)


# ================================================================ 가위바위보
RPS_EMOJI = {"가위": "✌️", "바위": "✊", "보": "🖐️"}


def rps_gif(me: str, bot: str, result_text: str, result_color) -> bytes:
    Wd, Hd = 460, 300
    frames, durs = [], []
    chant = ["가위!", "바위!", "보!"]
    fist = emoji("✊", 110)
    for k in range(7):
        im = Image.new("RGB", (Wd, Hd), (30, 60, 110))
        d = ImageDraw.Draw(im)
        d.rounded_rectangle((6, 6, Wd - 7, Hd - 7), 22, outline=GOLD, width=3)
        d.text((Wd // 4, 34), "나", font=F_RESULT, fill=(255, 255, 255), anchor="mm")
        d.text((3 * Wd // 4, 34), "수빈이", font=F_RESULT, fill=(255, 255, 255), anchor="mm")
        if k < 6:  # 주먹 흔들기
            bob = -24 if k % 2 == 0 else 8
            im.paste(fist, (Wd // 4 - 55, 95 + bob), fist)
            f2 = fist.transpose(Image.FLIP_LEFT_RIGHT)
            im.paste(f2, (3 * Wd // 4 - 55, 95 + bob), f2)
            d.text((Wd // 2, 150), chant[min(k // 2, 2)], font=F_RESULT, fill=GOLD, anchor="mm")
            durs.append(180)
        else:
            a = emoji(RPS_EMOJI[me], 110)
            b = emoji(RPS_EMOJI[bot], 110, flip=True)
            im.paste(a, (Wd // 4 - 55, 62), a)
            im.paste(b, (3 * Wd // 4 - 55, 62), b)
            d.text((Wd // 4, 200), me, font=F_RESULT, fill=GOLD, anchor="mm")
            d.text((3 * Wd // 4, 200), bot, font=F_RESULT, fill=GOLD, anchor="mm")
            d.text((Wd // 2, 140), "VS", font=F_SCORE, fill=(255, 255, 255), anchor="mm")
            _banner(d, Wd // 2, Hd - 62, result_text, result_color, 220)
            durs.append(4000)
        frames.append(im)
    return _save_gif(frames, durs)


# ================================================================ 홀짝
def oddeven_gif(d1: int, d2: int, res: str, result_text: str, result_color) -> bytes:
    Wd, Hd = 460, 300
    rng = random.Random()
    n = 14
    frames, durs = [], []
    for k in range(n + 1):
        im = Image.new("RGB", (Wd, Hd), FELT)
        d = ImageDraw.Draw(im)
        d.rounded_rectangle((6, 6, Wd - 7, Hd - 7), 22, outline=GOLD, width=3)
        d.text((Wd // 2, 32), "홀  ·  짝", font=F_RESULT, fill=(255, 255, 255), anchor="mm")
        for i, val in enumerate((d1, d2)):
            cx = Wd // 2 - 80 + i * 160
            if k < n:
                face = _die_face(rng.randint(1, 6)).rotate(rng.uniform(-35, 35) * (1 - k / n),
                                                            resample=Image.BICUBIC, expand=True)
                hop = int(abs(math.sin(k * 1.3 + i)) * 26 * (1 - k / n))
            else:
                face, hop = _die_face(val), 0
            im.paste(face, (cx - face.width // 2, 120 - face.height // 2 - hop), face)
        if k == n:
            col = (30, 90, 200) if res == "홀" else (190, 30, 45)
            d.text((Wd // 2, 120), "+", font=F_SCORE, fill=(255, 255, 255), anchor="mm")
            d.text((Wd // 2, 200), f"{d1} + {d2} = {d1 + d2}  →  {res}", font=F_RESULT, fill=GOLD, anchor="mm")
            _banner(d, Wd // 2, Hd - 62, result_text, result_color, 220)
        frames.append(im)
        durs.append(int(70 + 18 * k))
    durs[-1] = 4000
    return _save_gif(frames, durs)


# ================================================================ 움짤 아래 베팅 정보 띠
def add_bet_footer(gif: bytes, top_text: str, result_text: str, result_color) -> bytes:
    """모든 장면 아래에 베팅 정보 띠를 붙이고, 마지막 장면에는 승패와 포인트를 보여줌."""
    src = Image.open(io.BytesIO(gif))
    frames, durs = [], []
    fh = 86
    f_top = _font(FONT_KO, 24, index=6)
    f_res = _font(FONT_KO, 30, index=6)
    n = src.n_frames
    for i in range(n):
        src.seek(i)
        fr = src.convert("RGB")
        w, h = fr.size
        im = Image.new("RGB", (w, h + fh), (22, 22, 28))
        im.paste(fr, (0, 0))
        d = ImageDraw.Draw(im)
        d.line((0, h, w, h), fill=GOLD, width=3)
        if i < n - 1:
            d.text((w // 2, h + fh // 2), top_text, font=f_top, fill=(235, 235, 235), anchor="mm")
        else:
            d.text((w // 2, h + 24), top_text, font=f_top, fill=(190, 190, 190), anchor="mm")
            d.text((w // 2, h + 60), result_text, font=f_res, fill=result_color, anchor="mm")
        frames.append(im)
        durs.append(src.info.get("duration", 100))
    return _save_gif(frames, durs, colors=128)
