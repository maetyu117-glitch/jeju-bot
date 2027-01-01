"""고급 바카라 영상: 딜러, 카드 슈, 쪼기(스퀴즈), 칩, 그림장(본매·빅로드), 카메라, 효과음·딜러 음성."""
import math
import os
import random
import subprocess
import tempfile
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import cards as C
import fx
from fx import GOLD, GOLD_D, SANS, SERIF, back_out, ease_in_out, ease_out, font, ko, prog

BASE = Path(__file__).parent
SFX = BASE / "assets" / "sfx"
FPS = 12 if fx.SLOW else 20  # fx_park 과 같아야 함
W, TH = 960, 720          # 테이블 영역
FOOT_H = 104
H = TH + FOOT_H
CARD_W, CARD_H = 118, 166
P_COL, B_COL, T_COL = (70, 140, 255), (235, 70, 80), (60, 185, 95)
ZONE_Y0, ZONE_Y1 = 196, 522
CARD_Y = 352
BADGE_Y = 478
DEALER = (480, 92)
SHOE = (870, 64)

_static = {}


class Video(bytes):
    reveal = 0.0


# ---------------------------------------------------------------- 재료
def _dealer_img():
    if "dealer" in _static:
        return _static["dealer"]
    r = 66
    try:
        src = Image.open(BASE / "assets" / "bot_avatar.jpg").convert("RGB")
        s = min(src.size)
        face = src.crop((int(s * 0.16), int(s * 0.02), int(s * 0.84), int(s * 0.70))).resize((r * 2, r * 2), Image.LANCZOS)
    except Exception:
        face = Image.new("RGB", (r * 2, r * 2), (60, 60, 70))
    mask = Image.new("L", (r * 8, r * 8), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, r * 8 - 1, r * 8 - 1), fill=255)
    mask = mask.resize((r * 2, r * 2), Image.LANCZOS)
    out = Image.new("RGBA", (r * 2 + 16, r * 2 + 16), (0, 0, 0, 0))
    d = ImageDraw.Draw(out)
    d.ellipse((0, 0, r * 2 + 15, r * 2 + 15), fill=GOLD_D)
    d.ellipse((3, 3, r * 2 + 12, r * 2 + 12), fill=GOLD)
    out.paste(face, (8, 8), mask)
    _static["dealer"] = out
    return out


def _chip(color, size=58):
    key = ("chip", color, size)
    if key in _static:
        return _static[key]
    S = size * 4
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse((0, 0, S - 1, S - 1), fill=color)
    for k in range(8):  # 가장자리 흰 줄무늬
        a0 = k * 45 - 9
        d.pieslice((0, 0, S - 1, S - 1), a0, a0 + 18, fill=(250, 250, 250))
    d.ellipse((S * 0.14, S * 0.14, S * 0.86, S * 0.86), fill=color)
    d.ellipse((S * 0.2, S * 0.2, S * 0.8, S * 0.8), outline=(255, 255, 255, 200), width=S // 40)
    d.ellipse((S * 0.3, S * 0.3, S * 0.7, S * 0.7), fill=tuple(min(255, int(c * 1.15)) for c in color))
    im = im.resize((size, size), Image.LANCZOS)
    _static[key] = im
    return im


def _chip_color(amount):
    if amount < 10_000:
        return (235, 235, 235)
    if amount < 1_000_000:
        return (205, 40, 50)
    if amount < 1_000_000:
        return (30, 140, 70)
    if amount < 100_000_000:
        return (25, 25, 30)
    return (120, 50, 170)


def short_amount(n):
    return f"{int(n):,}"


def _tag(amount):
    """금액표 (길이에 맞춰 넓어지고, 아주 큰 돈은 글자를 줄임)."""
    key = ("tag", amount)
    if key not in _static:
        txt, size = short_amount(amount), 20
        measure = ImageDraw.Draw(Image.new("L", (1, 1))).textlength
        while size > 12 and measure(txt, font=ko(size)) > 158:
            size -= 1
        w = int(measure(txt, font=ko(size))) + 24
        im = Image.new("RGBA", (w, 30), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        d.rounded_rectangle((1, 1, w - 2, 28), 12, fill=(0, 0, 0, 215), outline=GOLD, width=2)
        d.text((w / 2, 15), txt, font=ko(size), fill=(255, 235, 170), anchor="mm")
        _static[key] = im
    return _static[key]


def _stack(amount, n=None, tag=True):
    """칩 더미 + 금액 표시."""
    key = ("stack", amount, n, tag)
    if key in _static:
        return _static[key]
    n = n or max(3, min(9, int(math.log10(max(10, amount))) - 1))
    chip = _chip(_chip_color(amount))
    h = chip.height + (n - 1) * 7 + 34
    label = _tag(amount)
    wide = max(chip.width + 40, label.width) if tag else chip.width + 40   # 금액표가 잘리지 않게 그림을 넓힘
    left = (wide - chip.width) // 2
    im = Image.new("RGBA", (wide, h), (0, 0, 0, 0))
    sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse((left - 4, h - chip.height + 6, left + chip.width + 4, h + 4), fill=(0, 0, 0, 120))
    sh = sh.filter(ImageFilter.GaussianBlur(5))
    im.paste(sh, (0, 0), sh)
    for i in range(n):
        im.paste(chip, (left, h - chip.height - i * 7), chip)
    if tag:
        im.paste(label, ((wide - label.width) // 2, 0), label)
    _static[key] = im
    return im


def _card(rank, suit):
    return C._card_face(rank, suit, (CARD_W, CARD_H))


def _back():
    if "back" not in _static:
        _static["back"] = C._card_back((CARD_W, CARD_H))
    return _static["back"]


def _card_shadow():
    if "cshadow" not in _static:
        a = Image.new("RGBA", (CARD_W + 60, CARD_H + 60), (0, 0, 0, 0))
        ImageDraw.Draw(a).rounded_rectangle((30, 30, 30 + CARD_W, 30 + CARD_H), 12, fill=(0, 0, 0, 150))
        _static["cshadow"] = a.filter(ImageFilter.GaussianBlur(9))
    return _static["cshadow"]


def _place_card(fr, img, x, y, rot=0.0, lift=0.0):
    """그림자 + 카드 (회전·들림)."""
    sh = _card_shadow()
    if img.size != (CARD_W, CARD_H):
        sh = sh.resize((img.width + 60, img.height + 60), Image.BILINEAR)
    if rot:
        sh = sh.rotate(rot, resample=Image.BILINEAR, expand=True)
        img = img.rotate(rot, resample=Image.BICUBIC, expand=True)
    off = 8 + lift * 26
    fr.paste(sh, (int(x - sh.width / 2 + off * 0.4), int(y - sh.height / 2 + off)), sh)
    fr.paste(img, (int(x - img.width / 2), int(y - img.height / 2 - lift * 18)), img)


# ---------------------------------------------------------------- 쪼기(스퀴즈)
SIDE_NAME = {"A": "노사이드", "2": "노사이드", "3": "노사이드", "4": "투사이드", "5": "투사이드",
             "6": "쓰리사이드", "7": "쓰리사이드", "8": "쓰리사이드", "9": "포사이드", "10": "포사이드",
             "J": "그림!", "Q": "그림!", "K": "그림!"}
_grids = None


def _blank_face(rank, suit):
    """쪼는 동안 쓰는 앞면: 모서리 숫자를 손가락으로 가린 것처럼 지움 (숫자는 마지막에 공개)."""
    key = ("blank", rank, suit)
    if key not in _static:
        f = _card(rank, suit).copy()
        d = ImageDraw.Draw(f)
        sx, sy = CARD_W / 88, CARD_H / 124
        paper = (252, 252, 249, 255)
        d.rectangle((1.5 * sx, 2 * sy, 21 * sx, 41 * sy), fill=paper)
        d.rectangle((CARD_W - 21 * sx, CARD_H - 41 * sy, CARD_W - 1.5 * sx, CARD_H - 2 * sy), fill=paper)
        _static[key] = f
    return _static[key]


def _peel(face, a, b):
    """a: 오른쪽 긴 변에서 들춘 폭(0~1), b: 아래 짧은 변에서 들춘 높이(0~1)."""
    global _grids
    back = _back()
    w, h = back.size
    if _grids is None:
        yy, xx = np.mgrid[0:h, 0:w]
        _grids = ((w - 1 - xx) / w, (h - 1 - yy) / h)
    gx, gy = _grids
    out = np.array(back).copy()
    f = np.array(face)
    show = (gx < a) | (gy < b)
    out[show] = f[show]
    opaque = out[..., 3] > 0
    for g, v, width in ((gx, a, 0.075), (gy, b, 0.055)):
        if v <= 0:
            continue
        band = (g >= v) & (g < v + width) & ~show & opaque  # 접혀 올라온 종이(뒷면 흰 테두리)
        k = (g[band] - v) / width
        out[band, :3] = np.stack([240 - k * 50, 236 - k * 50, 228 - k * 50], axis=1).astype(np.uint8)
        edge = (g >= v + width - 0.006) & (g < v + width + 0.004) & ~show & opaque
        out[edge, :3] = (95, 85, 80)
        shade = (g >= v + width) & (g < v + width + 0.05) & ~show & opaque  # 접힌 곳 그림자
        out[shade, :3] = (out[shade, :3] * 0.72).astype(np.uint8)
    return Image.fromarray(out)


def _stepped(u, keys):
    for (t0, v0), (t1, v1) in zip(keys, keys[1:]):
        if u <= t1:
            return v0 + (v1 - v0) * ease_in_out((u - t0) / max(1e-6, t1 - t0))
    return keys[-1][1]


SIDE_KEYS = [(0, 0), (0.07, 0.10), (0.13, 0.11), (0.22, 0.24), (0.27, 0.25), (0.36, 0.40), (1, 0.40)]
END_KEYS = [(0, 0), (0.52, 0), (0.60, 0.14), (0.66, 0.15), (0.75, 0.33), (0.80, 0.34), (0.87, 0.50), (1, 0.50)]
SIDE_AT = 0.36   # 사이드 자막이 뜨는 때
FLIP_AT = 0.89   # 이때부터 확 뒤집음


def squeeze_image(rank, suit, u):
    """u: 쪼기 진행 0~1. 옆면 → (멈칫, 사이드 판정) → 아래쪽 → 전체 공개."""
    if u >= FLIP_AT:
        k = (u - FLIP_AT) / (1 - FLIP_AT)
        img = _peel(_blank_face(rank, suit), 0.40, 0.50) if k < 0.5 else _card(rank, suit)
        sx = abs(math.cos(math.pi * k))
        return img.resize((max(2, int(img.width * sx)), img.height), Image.BILINEAR)
    return _peel(_blank_face(rank, suit), _stepped(u, SIDE_KEYS), _stepped(u, END_KEYS))


def side_caption(text):
    key = ("cap", text)
    if key not in _static:
        f = ko(30)
        tw = int(ImageDraw.Draw(Image.new("RGBA", (1, 1))).textlength(text, font=f))
        box = fx.gradient_box(tw + 48, 54, (60, 40, 10), (20, 12, 2), radius=27, outline=GOLD, width=3)
        fx.glow_text(box, (box.width // 2, 28), text, f, (255, 225, 120), glow=(140, 90, 0), radius=5)
        _static[key], _ = fx.shadow(box, 8, (0, 6), 170)
    return _static[key]


# ---------------------------------------------------------------- 그림장
CELL = 22
ROWS = 6
COLS = 20


def _big_road_cells(hist):
    """빅로드: 같은 결과는 아래로, 바뀌면 옆 줄. 6칸 넘으면 오른쪽으로 꼬리. 타이는 마지막 칸에 사선."""
    cells, occupied = [], set()
    start_col, col, row, last = -1, 0, 0, None
    for r in hist:
        if r == "T":
            if cells:
                c, rr, k, tc = cells[-1]
                cells[-1] = (c, rr, k, tc + 1)
            continue
        if r != last:
            start_col += 1
            col, row, last = start_col, 0, r
        elif row + 1 < ROWS and (col, row + 1) not in occupied:
            row += 1
        else:
            col += 1
        cells.append((col, row, r, 0))
        occupied.add((col, row))
    return cells


def _road_image(hist, highlight=False, label=""):
    im = Image.new("RGBA", (W, 166), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    colmap = {"P": P_COL, "B": B_COL, "T": T_COL}
    panels = ((24, "본매"), (492, "빅로드"))
    for x0, title in panels:
        d.rounded_rectangle((x0, 0, x0 + COLS * CELL + 4, 18 + ROWS * CELL + 6), 10, fill=(8, 18, 14, 215),
                            outline=(236, 200, 110, 120), width=2)
        d.text((x0 + 10, 10), title, font=ko(14), fill=(236, 210, 150), anchor="lm")
        if label and title == "본매":
            d.text((x0 + COLS * CELL - 6, 10), label, font=ko(14), fill=(255, 226, 130), anchor="rm")
        gy = 20
        for c in range(COLS + 1):
            d.line((x0 + 2 + c * CELL, gy, x0 + 2 + c * CELL, gy + ROWS * CELL), fill=(255, 255, 255, 28))
        for r in range(ROWS + 1):
            d.line((x0 + 2, gy + r * CELL, x0 + 2 + COLS * CELL, gy + r * CELL), fill=(255, 255, 255, 28))
    last_bead = last_big = None
    # 본매
    bead = hist[-COLS * ROWS:]
    start = 0 if len(hist) <= COLS * ROWS else (len(bead) // ROWS)  # 단순화
    for i, r in enumerate(bead):
        c, rr = divmod(i, ROWS)
        if c >= COLS:
            break
        cx, cy = 24 + 2 + c * CELL + CELL / 2, 20 + rr * CELL + CELL / 2
        d.ellipse((cx - 9, cy - 9, cx + 9, cy + 9), fill=colmap[r])
        d.text((cx, cy), {"P": "P", "B": "B", "T": "T"}[r], font=fx.font(SANS, 11), fill=(255, 255, 255), anchor="mm")
        last_bead = (cx, cy)
    # 빅로드
    cells = _big_road_cells(hist)
    if cells:
        maxc = max(c for c, *_ in cells)
        shift = max(0, maxc - COLS + 1)
        for c, rr, k, tc in cells:
            c -= shift
            if c < 0:
                continue
            cx, cy = 492 + 2 + c * CELL + CELL / 2, 20 + rr * CELL + CELL / 2
            d.ellipse((cx - 8, cy - 8, cx + 8, cy + 8), outline=colmap[k], width=3)
            if tc:
                d.line((cx - 7, cy + 7, cx + 7, cy - 7), fill=T_COL, width=3)
            last_big = (cx, cy)
    return im, last_bead, last_big


# ---------------------------------------------------------------- 배경
def _table_bg(table=""):
    """table="8" = 8바카라 (보라색 판, 배당이 다름)"""
    if "bg" + table in _static:
        return _static["bg" + table]
    bg = fx.radial_bg(W, TH, *(((92, 34, 128), (20, 6, 44)) if table else ((24, 124, 78), (3, 36, 22))), cy=TH * 0.42, seed=5).convert("RGBA")
    d = ImageDraw.Draw(bg)
    d.rounded_rectangle((-60, -60, W + 60, TH + 6), 80, outline=(64, 36, 16), width=58)
    d.rounded_rectangle((6, -20, W - 7, TH - 6), 50, outline=GOLD, width=3)
    lay = Image.new("RGBA", (W, TH), (0, 0, 0, 0))
    ld = ImageDraw.Draw(lay)
    # 딜러 자리 반원
    ld.ellipse((DEALER[0] - 230, DEALER[1] - 200, DEALER[0] + 230, DEALER[1] + 110), fill=(0, 0, 0, 70))
    ld.text((40, 44), "JEJU", font=font(SERIF, 26), fill=(236, 200, 110, 220), anchor="lm")
    ld.text((40, 74), "8 BACCARAT" if table else "BACCARAT", font=font(SERIF, 20), fill=(236, 200, 110, 170), anchor="lm")
    for i, (lab, col, pay) in enumerate((("PLAYER", P_COL, "PAYS 1.48 : 1" if table else "PAYS 1 : 1"), ("BANKER", B_COL, "PAYS 0.62 : 1" if table else "PAYS 0.95 : 1"))):
        cx = 240 + i * 480
        ld.rounded_rectangle((cx - 214, ZONE_Y0, cx + 214, ZONE_Y1), 28, fill=col + (22,), outline=col + (170,), width=3)
        ld.text((cx, ZONE_Y0 + 28), lab, font=font(SERIF, 32), fill=col + (240,), anchor="mm")
        ld.text((cx, ZONE_Y0 + 56), pay, font=font(SANS, 14), fill=(236, 220, 180, 150), anchor="mm")
    ld.ellipse((480 - 50, 452 - 50, 480 + 50, 452 + 50), fill=T_COL + (30,), outline=T_COL + (180,), width=3)
    ld.text((480, 440), "TIE", font=font(SERIF, 24), fill=T_COL + (240,), anchor="mm")
    ld.text((480, 468), "9 : 1" if table else "8 : 1", font=font(SANS, 14), fill=(236, 220, 180, 170), anchor="mm")
    bg.paste(lay, (0, 0), lay)
    # 딜러
    dl = _dealer_img()
    sh, pad = fx.shadow(dl, 10, (0, 8), 170)
    bg.paste(sh, (DEALER[0] - dl.width // 2 - pad, DEALER[1] - dl.height // 2 - pad), sh)
    plate = fx.gradient_box(170, 32, (40, 30, 20), (15, 10, 6), radius=14, outline=GOLD, width=2)
    ImageDraw.Draw(plate).text((85, 16), "DEALER · 수빈", font=ko(17), fill=(255, 230, 170), anchor="mm")
    bg.paste(plate, (DEALER[0] - 85, DEALER[1] + 60), plate)
    # 카드 슈
    shoe = fx.gradient_box(130, 74, (70, 36, 22), (24, 12, 8), radius=14, outline=GOLD_D, width=2)
    peek = C._card_back((CARD_W // 2, CARD_H // 2)).rotate(90, expand=True).crop((0, 0, CARD_H // 2, 36))
    shoe.paste(peek, (65 - peek.width // 2, 8), peek)
    sh, pad = fx.shadow(shoe, 8, (0, 6), 160)
    bg.paste(sh, (SHOE[0] - 65 - pad, SHOE[1] - 37 - pad), sh)
    if table:
        ld = ImageDraw.Draw(bg)
        ld.text((40, 104), "뱅커 첫 장은 항상 8", font=ko(18), fill=(255, 214, 240), anchor="lm")
        for cx, t in ((240, "PAIR 11 : 1"), (720, "8 PAIR 10 : 1")):
            ld.rounded_rectangle((cx - 204, ZONE_Y0 + 12, cx - 92, ZONE_Y0 + 42), 12, outline=(255, 220, 130), width=2, fill=(50, 14, 78))
            ld.text((cx - 148, ZONE_Y0 + 27), t, font=font(SANS, 13), fill=(255, 226, 150), anchor="mm")
    _static["bg" + table] = bg
    return bg


def _zone_glow(side):
    key = ("glow", side)
    if key not in _static:
        g = Image.new("RGBA", (W, TH), (0, 0, 0, 0))
        if side == "T":
            ImageDraw.Draw(g).ellipse((480 - 56, 452 - 56, 480 + 56, 452 + 56), outline=T_COL + (255,), width=12)
        else:
            cx = 240 if side == "P" else 720
            col = P_COL if side == "P" else B_COL
            ImageDraw.Draw(g).rounded_rectangle((cx - 218, ZONE_Y0 - 4, cx + 218, ZONE_Y1 + 4), 30,
                                                outline=col + (255,), width=12)
        _static[key] = g.filter(ImageFilter.GaussianBlur(12))
    return _static[key]


# ---------------------------------------------------------------- 소리
def _wav(name):
    key = ("wav", name)
    if key not in _static:
        with wave.open(str(SFX / f"{name}.wav")) as w:
            _static[key] = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32767
    return _static[key]


def _mix(events, dur, path):
    sr = 44100
    track = np.zeros(int(sr * dur) + sr, dtype=np.float32)
    for t0, name, vol in events:
        try:
            s = _wav(name) * vol
        except Exception:
            continue
        i = int(t0 * sr)
        if i >= len(track):
            continue
        n = min(len(s), len(track) - i)
        track[i:i + n] += s[:n]
    track = track[:int(sr * dur)]
    peak = np.abs(track).max()
    if peak > 0.95:
        track *= 0.95 / peak
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((track * 32767).astype(np.int16).tobytes())


# ---------------------------------------------------------------- 영상
def baccarat_video(p_cards, b_cards, p_vals, b_vals, winner, footer_top, footer_res,
                   pick="플", bet=1000, payout=0, road=(), shoe=None, table="") -> bytes:
    """winner: 플/뱅/타이, pick: 건 곳, payout: 돌려받는 총액(원금 포함, 0이면 짐), road: 이전 결과 'P','B','T' 목록."""
    bg = _table_bg(table)
    win_key = {"플": "P", "뱅": "B", "타이": "T"}[winner]
    pick_key = {"플": "P", "뱅": "B", "타이": "T"}.get(pick, "P")
    road = list(road)[-120:]
    lab = lambda n: f"{shoe[0]}번째 슈 · {n}/{shoe[1]}" if shoe else ""
    road_before, _, _ = _road_image(road, label=lab(len(road)))
    road_after, nb, nbig = _road_image(road + [win_key], label=lab(len(road) + 1))

    # 카드 자리
    slot = {}
    for side, cs in ((0, p_cards), (1, b_cards)):
        cx = 240 + side * 480
        n, gap = len(cs), CARD_W + 14
        for i in range(n):
            if n == 2:
                slot[(side, i)] = (cx - gap / 2 + i * gap, CARD_Y)
            elif i < 2:
                slot[(side, i)] = (cx - 150 + i * gap, CARD_Y)
            else:
                slot[(side, i)] = (cx + 122, CARD_Y)
    spot = {"P": (240 + 165, BADGE_Y - 4), "B": (720 + 165, BADGE_Y - 4), "T": (480, 452)}[pick_key]
    if pick in ("플페어", "뱅페어"):
        spot = ((240 if pick == "플페어" else 720) - 165, BADGE_Y - 4)

    # 시간표
    ev_snd = [(0.25, "v_nomore", 0.9)]
    t_chip = 0.15
    ev_snd.append((t_chip + 0.42, "chips", 0.7))
    deal_t, flip_t, sq_t = {}, {}, {}
    t = 0.7
    for i in range(2):
        for side in (0, 1):
            if table and (side, i) == (1, 0):  # 8바카라: 뱅커 첫 장 8은 처음부터 펼쳐져 있음
                deal_t[(side, i)] = -1
                continue
            deal_t[(side, i)] = t
            ev_snd.append((t + 0.05, "deal", 0.8))
            t += 0.2
    t += 0.25
    SQ = 2.4
    score_t = {}
    for side in (0, 1):
        if table and side:
            flip_t[(side, 0)] = -1
        else:
            flip_t[(side, 0)] = t
            ev_snd.append((t + 0.12, "flip", 0.9))
            t += 0.35
        sq_t[(side, 1)] = t
        ev_snd += [(t + u * SQ, "squeeze", 0.5) for u in (0.0, 0.52)] + [(t + SIDE_AT * SQ, "flip", 0.35)]
        t += SQ
        ev_snd.append((t - 0.12, "flip", 0.9))
        score_t[side] = [t]
        t += 0.3
    for side, cs in ((0, p_cards), (1, b_cards)):
        if len(cs) > 2:
            deal_t[(side, 2)] = t
            ev_snd.append((t + 0.05, "deal", 0.8))
            t += 0.4
            sq_t[(side, 2)] = t
            ev_snd += [(t + u * SQ, "squeeze", 0.5) for u in (0.0, 0.52)] + [(t + SIDE_AT * SQ, "flip", 0.35)]
            t += SQ
            ev_snd.append((t - 0.12, "flip", 0.9))
            score_t[side].append(t)
            t += 0.3
    t_res = t + 0.15
    won = payout > bet
    push = payout == bet
    ev_snd += [(t_res, "boom", 0.9), (t_res + 0.2, {"P": "v_player", "B": "v_banker", "T": "v_tie"}[win_key], 1.0)]
    t_pay = t_res + 1.0
    if won:
        ev_snd += [(t_res + 0.35, "win", 0.6), (t_pay + 0.4, "chips", 0.8), (t_pay + 1.3, "chips", 0.6)]
    elif push:
        ev_snd += [(t_pay + 0.5, "chips", 0.6)]
    else:
        ev_snd += [(t_res + 0.35, "lose", 0.5), (t_pay + 0.5, "chips", 0.6)]
    t_end = t_pay + 1.9

    # 미리 만든 그림들
    banner_txt = {"P": "PLAYER WINS", "B": "BANKER WINS", "T": "TIE"}[win_key]
    banner_ko = {"P": "플레이어 승", "B": "뱅커 승", "T": "타이"}[win_key]
    bcol = {"P": ((70, 130, 245), (18, 45, 130)), "B": ((235, 65, 75), (115, 12, 22)),
            "T": ((70, 190, 100), (15, 80, 35))}[win_key]
    banner = fx.gradient_box(560, 128, bcol[0], bcol[1], radius=30, outline=GOLD, width=4)
    bd = ImageDraw.Draw(banner)
    bd.text((280, 46), banner_txt, font=font(SERIF, 44), fill=(255, 246, 225), anchor="mm")
    bd.text((280, 96), banner_ko, font=ko(30), fill=(255, 255, 255), anchor="mm")
    banner, bpad = fx.shadow(banner, 14, (0, 12), 200)
    stack_bet, tag_bet = _stack(bet, tag=False), _tag(bet)
    stack_win, tag_win = (_stack(payout - bet, tag=False), _tag(payout - bet)) if won else (None, None)
    inside = lambda x, im: max(im.width / 2 + 28, min(W - im.width / 2 - 28, x))   # 화면 밖으로 안 나가게
    foot_pre = Image.new("RGBA", (W, FOOT_H))
    fx.draw_footer(foot_pre, footer_top)
    parts = fx.confetti(110, W, TH, seed=random.random()) if won else None
    p_scores = [sum(p_vals[:2]) % 10, sum(p_vals) % 10]
    b_scores = [sum(b_vals[:2]) % 10, sum(b_vals) % 10]

    def camera(now):
        s, fxp, fyp, shx, shy = 1.0 + 0.03 * ease_in_out(now / max(1, t_res)), W / 2, TH / 2, 0, 0
        for (side, i), st in sq_t.items():  # 쪼는 동안 카드로 다가감
            k = prog(now, st - 0.25, 0.35) * (1 - prog(now, st + SQ + 0.05, 0.35))
            if k > 0:
                x, y = slot[(side, i)]
                kk = ease_in_out(k)
                s = s + 0.32 * kk
                fxp = fxp + (x - fxp) * kk
                fyp = fyp + (y - fyp) * kk
        if now >= t_res:  # 결과 순간 흔들림
            k = 1 - prog(now, t_res, 0.35)
            shx, shy = math.sin(now * 90) * 9 * k, math.cos(now * 77) * 7 * k
        return s, fxp, fyp, shx, shy

    def table_frame(now):
        fr = bg.copy()
        if now >= t_res:
            g = _zone_glow(win_key)
            k = ease_out(prog(now, t_res, 0.4)) * (0.7 + 0.3 * math.sin((now - t_res) * 6))
            g2 = g.copy()
            g2.putalpha(g.getchannel("A").point(lambda v: int(v * k)))
            fr.paste(g2, (0, 0), g2)
        # 그림장
        rimg = road_after if now >= t_res + 0.35 else road_before
        fr.paste(rimg, (0, 548), rimg)
        if now >= t_res + 0.35:
            k = prog(now, t_res + 0.35, 1.6)
            if k < 1:
                rr = 11 + 10 * math.sin(k * math.pi * 4) ** 2
                dd = ImageDraw.Draw(fr)
                for pt in (nb, nbig):
                    if pt:
                        dd.ellipse((pt[0] - rr, pt[1] + 548 - rr, pt[0] + rr, pt[1] + 548 + rr), outline=(255, 240, 150), width=3)
        # 칩 (내 베팅)
        cs_x, cs_y = spot
        tag = None   # 금액표는 카드에 가리지 않게 칩 아래에, 카드를 다 그린 뒤에 붙임
        if now >= t_chip:
            k = ease_out(prog(now, t_chip, 0.5))
            x = 480 + (cs_x - 480) * k
            y = TH + 60 + (cs_y - TH - 60) * k
            if now >= t_pay:
                if won or push:
                    k2 = ease_in_out(prog(now, t_pay + 0.9 if won else t_pay + 0.3, 0.6))
                    x, y = x + (480 - x) * k2, y + (TH + 80 - y) * k2
                else:
                    k2 = ease_in_out(prog(now, t_pay + 0.3, 0.6))
                    x, y = x + (DEALER[0] - x) * k2, y + (DEALER[1] + 40 - y) * k2
            fx.paste_center(fr, stack_bet, x, y - stack_bet.height / 2 + 30)
            tag = (tag_bet, x, y)
            if won and now >= t_pay:  # 딜러가 상금 칩을 밀어 줌
                k3 = ease_out(prog(now, t_pay, 0.5))
                wx = DEALER[0] + (cs_x + (-56 if cs_x > W * .8 else 56) - DEALER[0]) * k3
                wy = DEALER[1] + 40 + (cs_y - DEALER[1] - 40) * k3
                k4 = ease_in_out(prog(now, t_pay + 0.9, 0.6))
                wx, wy = wx + (480 - wx) * k4, wy + (TH + 80 - wy) * k4
                fx.paste_center(fr, stack_win, wx, wy - stack_win.height / 2 + 30)
                tag = (tag_win, wx, wy)
        # 카드
        for (side, i), (tx, ty) in slot.items():
            st = deal_t[(side, i)]
            if now < st:
                continue
            k = ease_out(prog(now, st, 0.45))
            x = SHOE[0] + (tx - SHOE[0]) * k
            y = SHOE[1] + (ty - SHOE[1]) * k
            rot = (1 - k) * 40 + (90 if i == 2 else 0) * k
            face = _card(*(p_cards if side == 0 else b_cards)[i])
            lift = 0.0
            if (side, i) in flip_t:
                ft = prog(now, flip_t[(side, i)], 0.32)
                if ft <= 0:
                    img = _back()
                else:
                    img = _back() if ft < 0.5 else face
                    sx = abs(math.cos(math.pi * ft))
                    lift = math.sin(math.pi * ft) * 0.6
                    img = img.resize((max(2, int(img.width * sx)), img.height), Image.BILINEAR)
            else:
                sq = prog(now, sq_t[(side, i)], SQ)
                rank, suit = (p_cards if side == 0 else b_cards)[i]
                if sq <= 0:
                    img = _back()
                elif sq >= 1:
                    img = face
                else:
                    img = squeeze_image(rank, suit, sq)
                    lift = 0.25
            _place_card(fr, img, x, y, rot, lift)
            if table and (side, i) == (1, 0) and now < t_res:  # 항상 8 테두리
                gl = int(150 + 90 * math.sin(now * 5))
                ImageDraw.Draw(fr).rounded_rectangle((x - CARD_W / 2 - 6, y - CARD_H / 2 - 6, x + CARD_W / 2 + 6, y + CARD_H / 2 + 6), 14, outline=(255, gl, 90), width=5)
            if (side, i) in sq_t:  # 사이드 자막 (투사이드·쓰리사이드…)
                st2 = sq_t[(side, i)] + SIDE_AT * SQ
                end2 = sq_t[(side, i)] + SQ + 0.5
                if st2 <= now < end2:
                    rank, suit = (p_cards if side == 0 else b_cards)[i]
                    pop = back_out(prog(now, st2, 0.3))
                    fade = 1 - prog(now, end2 - 0.3, 0.3)
                    cy = y - (CARD_W if i == 2 else CARD_H) / 2 - 30
                    fx.paste_center(fr, side_caption(SIDE_NAME[rank]), x, cy, scale=max(0.05, pop), alpha=fade)
        if tag:
            fx.paste_center(fr, tag[0], inside(tag[1], tag[0]), tag[2] + 24)
        # 점수
        for side in (0, 1):
            ts = score_t[side]
            if now >= ts[0]:
                idx = 1 if len(ts) > 1 and now >= ts[1] else 0
                sc = (p_scores if side == 0 else b_scores)[idx]
                pop = back_out(prog(now, ts[idx], 0.35))
                badge = Image.new("RGBA", (86, 86), (0, 0, 0, 0))
                bdd = ImageDraw.Draw(badge)
                col = P_COL if side == 0 else B_COL
                bdd.ellipse((2, 2, 83, 83), fill=(8, 22, 16, 240), outline=col, width=5)
                bdd.text((43, 45), str(sc), font=font(SANS, 46), fill=(255, 255, 255), anchor="mm")
                fx.paste_center(fr, badge, 240 + side * 480 - 60, BADGE_Y, scale=max(0.05, pop))
        # 결과 배너 (화면 살짝 어둡게)
        if t_res <= now:
            k = prog(now, t_res, 0.4)
            fade = 1 - prog(now, t_pay - 0.1, 0.4)
            if fade > 0:
                dim = Image.new("RGBA", (W, TH), (0, 0, 0, int(95 * ease_out(k) * fade)))
                fr.paste(dim, (0, 0), dim)
                fx.paste_center(fr, banner, W / 2, 330, scale=max(0.05, back_out(k)) * (0.85 + 0.15 * fade),
                                alpha=fade)
        if parts and now >= t_res:
            fx.draw_confetti(fr, parts, now - t_res, TH)
        return fr

    foot_cache = {}

    def frames():
        n = int(t_end * FPS)
        for f in range(n):
            now = f / FPS
            tab = table_frame(now)
            s, cx, cy, shx, shy = camera(now)
            if s > 1.001 or shx or shy:
                cw, chh = W / s, TH / s
                x0 = min(max(cx - cw / 2, 0), W - cw) + shx
                y0 = min(max(cy - chh / 2, 0), TH - chh) + shy
                tab = tab.resize((W, TH), Image.BICUBIC, box=(x0, y0, x0 + cw, y0 + chh))
            out = Image.new("RGB", (W, H))
            out.paste(tab.convert("RGB"), (0, 0))
            if now < t_res:
                out.paste(foot_pre, (0, TH), foot_pre)
            else:
                kq = round(prog(now, t_res, 0.5) * 12) / 12
                if kq not in foot_cache:
                    fimg = Image.new("RGBA", (W, FOOT_H))
                    fx.draw_footer(fimg, footer_top, footer_res, kq)
                    foot_cache[kq] = fimg
                out.paste(foot_cache[kq], (0, TH))
            yield out

    out = _encode(frames(), ev_snd, t_end, H)
    out.reveal = t_res  # 결과가 화면에 뜨는 시각(초) - 설명글을 이때 맞춰 바꿈
    return out


def _encode(frames, ev_snd, dur, h, width=540):
    with tempfile.TemporaryDirectory() as td:
        wav_path = os.path.join(td, "a.wav")
        mp4_path = os.path.join(td, "v.mp4")
        _mix(ev_snd, dur, wav_path)
        cmd = [fx.FFMPEG, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{h}",
               "-r", str(FPS), "-i", "-", "-i", wav_path, "-c:v", "libx264", "-preset", "veryfast", "-crf", "27", "-tune", "animation",
               "-pix_fmt", "yuv420p", "-vf", f"tpad=stop_mode=clone:stop_duration={fx.HOLD},scale={width}:-2,fps={fx.OUT_FPS}", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", mp4_path]
        p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        for fr in frames:
            p.stdin.write(fr.tobytes())
        p.stdin.close()
        p.wait(timeout=120)
        with open(mp4_path, "rb") as f:
            return Video(f.read())


# ================================================================ 새 슈 (60판마다)
def shoe_video(road, no, table="") -> bytes:
    """no번째 슈가 끝남 → 카드 섞기(리플) → 슈에 넣기 → 새 슈 시작. road: 끝난 슈의 그림장."""
    bg = _table_bg(table)
    full, empty = _road_image(list(road), label=f"{no}번째 슈 · {len(road)}판 끝")[0], _road_image([], label=f"{no + 1}번째 슈 · 0/{len(road)}")[0]
    back = _back()
    N, CX, CY = 22, 480, 400
    T1, RIF, T2, FLY = 1.1, 1.0, 3.4, 1.0  # 섞기 시작, 한 번 섞는 시간, 넣기 시작, 넣는 시간
    T3 = T2 + FLY + .15
    END = T3 + 2.0
    snd = [(.1, "chips", .4)] + [(T1 + r * RIF + .15 + i * .035, "flip", .22) for r in (0, 1) for i in range(0, N, 2)]
    snd += [(T2 + i * .1, "deal", .6) for i in range(8)] + [(T3, "boom", .9), (T3 + .1, "win", .5)]

    def ribbon(title, sub, top, bot):
        b = fx.gradient_box(600, 132, top, bot, radius=30, outline=GOLD, width=4)
        d = ImageDraw.Draw(b)
        d.text((300, 48), title, font=font(SERIF, 46), fill=(255, 246, 225), anchor="mm")
        d.text((300, 100), sub, font=ko(30), fill=(255, 255, 255), anchor="mm")
        return fx.shadow(b, 14, (0, 12), 200)[0]
    b1, b2 = ribbon("SHOE END", f"{no}번째 슈 끝", (90, 78, 60), (34, 28, 20)), ribbon("NEW SHOE", f"{no + 1}번째 슈 시작", (214, 158, 46), (110, 62, 8))
    parts = fx.confetti(90, W, TH, seed=no)
    foot = Image.new("RGBA", (W, FOOT_H))
    fx.draw_footer(foot, f"{no}번째 슈 · 플레이어 {road.count('P')} · 뱅커 {road.count('B')} · 타이 {road.count('T')}")
    foot2 = Image.new("RGBA", (W, FOOT_H))
    fx.draw_footer(foot2, f"{no}번째 슈 · 플레이어 {road.count('P')} · 뱅커 {road.count('B')} · 타이 {road.count('T')}", (f"{no + 1}번째 슈 시작!", (255, 215, 90), True), 1)

    def frames():
        for f in range(int(END * FPS)):
            now = f / FPS
            fr = bg.copy()
            k = ease_in_out(prog(now, T2, .7))  # 그림장이 아래로 빠지고 빈 그림장이 올라옴
            r, y = (full, 548 + 190 * k * 2) if k < .5 else (empty, 548 + 190 * (1 - k) * 2)
            fr.paste(r, (0, int(y)), r)
            if now >= T1 - .4:
                show = ease_out(prog(now, T1 - .4, .35))
                for i in range(N):
                    side = -1 if i % 2 else 1
                    x, yy, rot = CX, CY - i * 1.6, 0
                    if now < T2:
                        rnd = min(1, max(0, int((now - T1) / RIF)))
                        q = (now - T1 - rnd * RIF) / RIF
                        out = ease_in_out(prog(q, -.05, .2)) * (1 - ease_in_out(prog(q, .25 + i / N * .5, .16)))
                        x += side * 150 * out
                        yy -= math.sin(out * math.pi) * 34
                        rot = -side * 13 * out
                        yy += (1 - show) * 420
                        _place_card(fr, back, x, yy, rot, .2 * out)
                    else:
                        q = ease_in_out(prog(now, T2 + (N - 1 - i) * .028, .42))
                        if q >= 1:
                            continue
                        _place_card(fr, back, x + (SHOE[0] - x) * q, yy + (SHOE[1] - yy) * q - math.sin(q * math.pi) * 70, 90 * q, .5 * math.sin(q * math.pi))
            if now < T1:
                fx.paste_center(fr, b1, W / 2, 330, scale=max(.05, back_out(prog(now, .05, .35))), alpha=1 - prog(now, T1 - .35, .3))
            if now >= T3:
                fr.paste(Image.new("RGBA", (W, TH), (255, 226, 150, int(150 * (1 - prog(now, T3, .35))))), (0, 0), Image.new("L", (W, TH), int(150 * (1 - prog(now, T3, .35)))))
                fx.paste_center(fr, b2, W / 2, 360, scale=max(.05, back_out(prog(now, T3, .4))))
                fx.draw_confetti(fr, parts, now - T3, TH)
            out_ = Image.new("RGB", (W, H))
            out_.paste(fr.convert("RGB"), (0, 0))
            ft = foot2 if now >= T3 else foot
            out_.paste(ft.convert("RGB"), (0, TH))
            yield out_
    return _encode(frames(), snd, END, H)


# ================================================================ .그림장 (본매·빅로드 큰 그림)
def road_board(hist, no=1, table="") -> bytes:
    """바카라 그림장 한 장: 위 통계, 본매(최근 60판), 빅로드."""
    import io
    BW, C = 1000, 34
    NC = 27  # 보이는 칸 수
    hist = list(hist)
    big = _big_road_cells(hist)
    big_cols = (max(c for c, _, _, _ in big) + 1) if big else 0
    shift = max(0, big_cols - NC)
    bead = hist[-NC * ROWS:] if len(hist) > NC * ROWS else hist
    Hh = 120 + 2 * (ROWS * C + 56) + 30
    im = Image.new("RGB", (BW, Hh), (10, 30, 22))
    d = ImageDraw.Draw(im)
    for y in range(Hh):  # 펠트 그라데이션
        k = y / Hh
        d.line((0, y, BW, y), fill=(int(70 - 30 * k), int(24 - 10 * k), int(100 - 40 * k)) if table else (int(14 + 10 * k), int(70 - 30 * k), int(44 - 18 * k)))
    d.rectangle((6, 6, BW - 7, Hh - 7), outline=(236, 200, 110), width=3)
    p, b, t = hist.count("P"), hist.count("B"), hist.count("T")
    n = max(1, len(hist))
    d.text((30, 40), f"{table + ' ' if table else ''}BACCARAT  그림장  ·  {no}번째 슈", font=ko(34), fill=(255, 232, 170), anchor="lm")
    # 연속
    streak_k, streak_n = None, 0
    for r in reversed([h for h in hist if h != "T"]):
        if streak_k in (None, r):
            streak_k, streak_n = r, streak_n + 1
        else:
            break
    stats = [("플레이어", p, P_COL), ("뱅커", b, B_COL), ("타이", t, T_COL)]
    x = 30
    for name, v, col in stats:
        d.rounded_rectangle((x, 78, x + 190, 112), 17, fill=col)
        d.text((x + 95, 95), f"{name} {v}  ({v * 100 // n}%)", font=ko(19), fill=(255, 255, 255), anchor="mm")
        x += 205
    if streak_k:
        nm = {"P": "플레이어", "B": "뱅커"}[streak_k]
        d.text((BW - 30, 95), f"총 {len(hist)}판 · {nm} {streak_n}연속", font=ko(20), fill=(255, 235, 180), anchor="rm")
    colmap = {"P": P_COL, "B": B_COL, "T": T_COL}

    def grid(y0, title):
        x0 = 30
        d.text((x0, y0 + 16), title, font=ko(20), fill=(236, 210, 150), anchor="lm")
        gy = y0 + 36
        d.rounded_rectangle((x0 - 4, gy - 4, x0 + NC * C + 4, gy + ROWS * C + 4), 8, fill=(250, 250, 245))
        for c in range(NC + 1):
            d.line((x0 + c * C, gy, x0 + c * C, gy + ROWS * C), fill=(205, 205, 200))
        for r in range(ROWS + 1):
            d.line((x0, gy + r * C, x0 + NC * C, gy + r * C), fill=(205, 205, 200))
        return x0, gy

    # 본매
    x0, gy = grid(120, "본매 (최근 판)")
    for i, r in enumerate(bead):
        c, rr = divmod(i, ROWS)
        cx, cy = x0 + c * C + C / 2, gy + rr * C + C / 2
        d.ellipse((cx - 14, cy - 14, cx + 14, cy + 14), fill=colmap[r])
        d.text((cx, cy), {"P": "플", "B": "뱅", "T": "타"}[r], font=ko(14), fill=(255, 255, 255), anchor="mm")
    if bead:
        i = len(bead) - 1
        c, rr = divmod(i, ROWS)
        cx, cy = x0 + c * C + C / 2, gy + rr * C + C / 2
        d.ellipse((cx - 17, cy - 17, cx + 17, cy + 17), outline=(255, 200, 0), width=3)
    # 빅로드
    x0, gy = grid(120 + ROWS * C + 56, "빅로드")
    for c, rr, k, tc in big:
        c -= shift
        if c < 0:
            continue
        cx, cy = x0 + c * C + C / 2, gy + rr * C + C / 2
        d.ellipse((cx - 13, cy - 13, cx + 13, cy + 13), outline=colmap[k], width=4)
        if tc:
            d.line((cx - 12, cy + 12, cx + 12, cy - 12), fill=T_COL, width=3)
            if tc > 1:
                d.text((cx, cy), str(tc), font=fx.font(SANS, 13), fill=T_COL, anchor="mm")
    if not hist:
        d.text((BW / 2, Hh / 2), "아직 기록이 없어요", font=ko(26), fill=(255, 255, 255), anchor="mm")
    buf = io.BytesIO()
    im.save(buf, "PNG", optimize=True)
    return buf.getvalue()
