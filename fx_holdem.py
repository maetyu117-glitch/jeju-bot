"""홀덤 테이블 그림 (사진 한 장)"""
import functools
import io
import os
import re

from PIL import Image, ImageDraw

import cards as C
import fx

W, H = 1200, 960
# 아래 가운데부터 시계 방향 자리 (가운데 x, 카드 윗줄 y, 칸 너비)
SLOT = [(600, 672, 320), (205, 672, 320), (132, 338, 244), (205, 40, 320), (600, 40, 320), (995, 40, 320), (1068, 338, 244), (995, 672, 320)]
USE = {1: [0], 2: [2, 6], 3: [0, 3, 5], 4: [1, 3, 5, 7], 5: [0, 2, 3, 5, 6], 6: [1, 2, 3, 5, 6, 7], 7: [0, 1, 2, 3, 5, 6, 7]}   # 4번(위 가운데)은 딜러 수빈이 자리
GOLD, WHITE, GRAY = (255, 214, 92), (255, 255, 255), (150, 158, 170)
TAG = {"폴드": (86, 90, 100), "올인": (206, 32, 48), "레이즈": (214, 120, 20), "베팅": (214, 120, 20), "콜": (30, 130, 74), "체크": (40, 104, 168)}


@functools.lru_cache(None)
def _bg():
    im = fx.radial_bg(W, H, (46, 30, 24), (12, 8, 10), seed=7).convert("RGB")
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((70, 110, W - 70, H - 110), 360, fill=(92, 54, 26), outline=(190, 140, 70), width=5)
    felt = fx.radial_bg(W, H, (22, 122, 80), (6, 58, 40), seed=3).convert("RGB")
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).rounded_rectangle((104, 144, W - 104, H - 144), 330, fill=255)
    im.paste(felt, (0, 0), mask)
    d.rounded_rectangle((150, 190, W - 150, H - 190), 290, outline=(70, 168, 120), width=3)
    r = 112    # 딜러 수빈이
    src = Image.open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "bot_avatar.jpg")).convert("RGB")
    s = min(src.size)
    src = src.crop((int(s * .13), 0, int(s * .85), int(s * .72))).resize((r * 2, r * 2), Image.LANCZOS)
    m = Image.new("L", (r * 8, r * 8), 0)
    ImageDraw.Draw(m).ellipse((0, 0, r * 8 - 1, r * 8 - 1), fill=255)
    ring = Image.new("L", (r * 8 + 64, r * 8 + 64), 0)
    ImageDraw.Draw(ring).ellipse((0, 0, r * 8 + 63, r * 8 + 63), fill=255)
    im.paste((236, 200, 110), (600 - r - 8, 14), ring.resize((r * 2 + 16, r * 2 + 16), Image.LANCZOS))
    im.paste(src, (600 - r, 22), m.resize((r * 2, r * 2), Image.LANCZOS))
    d.rounded_rectangle((494, 222, 706, 274), 26, fill=(120, 20, 40), outline=(236, 200, 110), width=3)
    d.text((600, 248), "딜러 수빈", font=fx.ko(34), fill=(255, 236, 190), anchor="mm")
    return im


@functools.lru_cache(120)
def _card(r, s, w, h):
    return C._card_face({11: "J", 12: "Q", 13: "K", 14: "A"}.get(r, str(r)), s, (w, h)).convert("RGBA")


@functools.lru_cache(52)
def _hole(r, s):
    """손패: 아래가 이름칸에 가려지므로 숫자와 무늬를 위쪽에 크게"""
    im = Image.new("RGBA", (92, 129), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, 91, 128), 10, fill=(252, 252, 249), outline=(120, 120, 120), width=2)
    col = (204, 24, 40) if s in "♥♦" else (18, 18, 22)
    d.text((46, 30), {11: "J", 12: "Q", 13: "K", 14: "A"}.get(r, str(r)), font=fx.font(fx.SANS, 50), fill=col, anchor="mm")
    k = Image.new("L", (400, 400), 0)
    ImageDraw.Draw(k).text((200, 200), s, font=fx.font("/System/Library/Fonts/Supplemental/Arial Unicode.ttf", 220), fill=255, anchor="mm")
    k = k.crop(k.getbbox())
    k = k.resize((round(k.width * 44 / k.height), 44), Image.LANCZOS)
    im.paste(Image.new("RGBA", k.size, col + (255,)), (46 - k.width // 2, 56), k)
    return im


@functools.lru_cache(4)
def _back(w, h):
    return C._card_back((w, h)).convert("RGBA")


@functools.lru_cache(4)
def _shade(w, h):
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, w - 1, h - 1), 12, fill=120)
    return m


def _text(d, xy, t, size, w, fill, **k):
    f = fx.ko(size)
    while size > 16 and d.textlength(t, font=f) > w:
        size -= 2
        f = fx.ko(size)
    d.text(xy, t, font=f, fill=fill, anchor="mm", **k)


def _pill(d, x, y, t, fill, size=32, fg=WHITE, top=290):
    f = fx.ko(size)
    while size > 18 and d.textlength(t, font=f) > top - 30:
        size -= 2
        f = fx.ko(size)
    w = d.textlength(t, font=f) / 2 + 20
    d.rounded_rectangle((x - w, y - 25, x + w, y + 25), 25, fill=fill)
    d.text((x, y), t, font=f, fill=fg, anchor="mm")


def _bubble(d, t):
    """수빈이 말풍선 (바닥 카드 아래)"""
    t = re.sub(r"[^가-힣ㄱ-ㅎㅏ-ㅣA-Za-z0-9 .,_+\-()!?~]", "", t).strip()   # 글꼴에 없는 이모지는 뺌
    f, size = fx.ko(34), 34
    while d.textlength(t, font=f) > 590 and size > 22:
        size -= 2
        f = fx.ko(size)
    w = d.textlength(t, font=f) / 2 + 30
    d.rounded_rectangle((600 - w, 550, 600 + w, 606), 28, fill=(255, 250, 240), outline=(236, 130, 160), width=3)
    d.text((600, 578), t, font=f, fill=(150, 24, 66), anchor="mm")


def table(st) -> bytes:
    im = _bg().copy()
    d = ImageDraw.Draw(im)
    import holdem
    lobby, done, run = st["phase"] in ("lobby", "cancel"), st["phase"] == "done", st["phase"] == "play" and st.get("run")
    wins = [p for p in st["ps"] if done and p["win"] and p["cards"] and len(st["board"]) == 5]
    gold = {tuple(c) for p in wins for c in holdem.used(p["cards"] + st["board"])}   # 이긴 족보 5장
    fresh = {1: (0, 1, 2), 2: (3,), 3: (4,)}.get(st["street"], ()) if run or st.get("said") == len(st["board"]) else ()
    odds = holdem.odds(st) if run else {}
    if lobby:
        _text(d, (600, 370), "텍사스 홀덤", 92, 640, GOLD)
        _text(d, (600, 450), f"참가비 {st['buyin']:,}원", 46, 640, WHITE)
        _text(d, (600, 508), "자리를 닫았어요" if st["phase"] == "cancel" else f"{len(st['ps'])}명 앉음 · 최대 7명", 36, 640, (176, 222, 196))
    else:
        _text(d, (600, 326), f"팟 {sum(p['put'] for p in st['ps']):,}원", 46, 620, GOLD)
        for i in range(5):
            x = 282 + i * 128
            if i < len(st["board"]):
                c, hit = st["board"][i], tuple(st["board"][i]) in gold
                y = 356 if hit else 368
                im.paste(_card(*c, 120, 168), (x, y), _card(*c, 120, 168))
                if hit:
                    d.rounded_rectangle((x - 4, y - 4, x + 123, y + 171), 14, outline=GOLD, width=7)
                elif gold:
                    im.paste((6, 40, 28), (x, y), _shade(120, 168))
                elif not done and i in fresh:   # 방금 깐 카드
                    d.rounded_rectangle((x - 4, y - 4, x + 123, y + 171), 14, outline=(120, 226, 255), width=5)
            else:
                d.rounded_rectangle((x, 368, x + 120, 536), 12, outline=(64, 150, 108), width=3)
    _bubble(d, holdem.dealer(st))
    for i, (p, s) in enumerate(zip(st["ps"], USE[max(1, len(st["ps"]))])):
        x, y, w = SLOT[s]
        on, win = st.get("turn", -1) == i, done and p["win"]
        if not lobby and not p["fold"]:
            for k in (0, 1):
                c = _hole(*p["cards"][k]) if (done or run) and p["cards"] else _back(92, 129)
                im.paste(c, (int(x - 96 + k * 100), y), c)
                if done and p["cards"] and tuple(p["cards"][k]) in gold:
                    d.rounded_rectangle((x - 99 + k * 100, y - 3, x - 2 + k * 100, y + 131), 12, outline=GOLD, width=6)
        top = y + 104
        box = (x - w / 2, top, x + w / 2, top + 96)
        d.rounded_rectangle(box, 22, fill=(92, 66, 8) if win else (16, 20, 30) if not p["fold"] else (34, 36, 42), outline=GOLD if on or win else (84, 92, 108), width=7 if on or win else 3)
        dim = GRAY if p["fold"] else WHITE
        _text(d, (x, top + 31), p["name"], 36, w - 30, dim)
        _text(d, (x, top + 69), f"{p['stack'] + (p.get('got', 0) if done else 0):,}", 32, w - 30, GRAY if p["fold"] else GOLD)
        if not lobby and i == st.get("btn"):
            bx, by = x + w / 2 - 12, top - 6
            d.ellipse((bx - 24, by - 24, bx + 24, by + 24), fill=WHITE, outline=(40, 40, 40), width=3)
            d.text((bx, by), "D", font=fx.ko(32), fill=(20, 20, 20), anchor="mm")
        if lobby:
            continue
        py = y - 32 if s in (0, 1, 7) else top + 124
        if done:
            t, c = (p["hand"] or ("폴드" if p["fold"] else "승리")), (196, 140, 12) if win else (70, 76, 90)
        else:
            t, c = p["last"], TAG.get(p["last"], (70, 76, 90))
            if p["bet"] and t != "폴드":
                t = f"{t} {p['bet']:,}".strip()
        if run and not p["fold"]:
            t, c = holdem.label(p["cards"] + st["board"]), (176, 40, 60)
            if p["id"] in odds:
                t = f"{t} · {odds[p['id']]}%"
                c = (24, 130, 80) if odds[p["id"]] == max(odds.values()) else (120, 50, 62)
        if t:
            _pill(d, x, py, t, c, top=w)
    out = io.BytesIO()
    im.save(out, "JPEG", quality=88)
    return out.getvalue()
