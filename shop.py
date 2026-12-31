"""포인트 상점: 부동산(월세) · 자동차 · 명품관. 가상 포인트 전용."""
import asyncio
import functools
import hashlib
import html
import io
import json
import os
import random
import re
import time

from PIL import Image, ImageDraw, ImageFilter, ImageOps

import fx
import fx_dino
import fx_dock
import fx_park
import fast
from fast import Fast
import fx_misc
import fx_power
import fx_show
import games as G
import josa
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, InputMediaAnimation, InputMediaPhoto

RENT_PER_HOUR = 0.001   # 부동산 1시간 월세 = 산 값의 0.1%
RENT_MAX_H = 24         # 최대 24시간치까지만 쌓임 (안 걷으면 멈춤)
만, 억, 조, 해 = 10**4, 10**8, 10**12, 10**20

PHOTO_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "shop")
REGIONS = ("주거", "숙박", "땅", "랜드마크")  # 부동산 시세 묶음

# 진열대: (제목, 소제목, 부동산이면 True, [(이름, 그림글자, 정가, 한정 수량(0=무제한), 시세 묶음, 다른 이름들)])
SHELVES = {
    "분양": ("분양", "살아 보고 싶은 집", True, [
        ("원룸", "🏠", 1000 * 만, 0, "주거", ()), ("오피스텔", "🏢", 1 * 억, 0, "주거", ()),
        ("아파트", "🏢", 10 * 억, 0, "주거", ()), ("펜션", "🏖", 50 * 억, 0, "숙박", ()),
        ("펜트하우스", "✨", 300 * 억, 10, "주거", ("펜트",)), ("호텔", "🏨", 1000 * 억, 5, "숙박", ())]),
    "땅": ("땅", "씨앗부터 바다까지", True, [
        ("텃밭", "🌱", 500 * 만, 0, "땅", ()), ("감귤밭", "🌴", 5 * 억, 0, "땅", ("귤밭",)),
        ("목장", "🐴", 30 * 억, 0, "땅", ()), ("해변땅", "🏖", 300 * 억, 10, "땅", ("해변",))]),
    "랜드마크": ("랜드마크", "이 방에 몇 개뿐인 곳", True, [
        ("놀이공원", "🎡", 3000 * 억, 3, "랜드마크", ()), ("경기장", "⚽", 5000 * 억, 2, "랜드마크", ()),
        ("궁전", "🏰", 7000 * 억, 2, "랜드마크", ("성",)), ("랜드마크", "⭐", 1 * 조, 1, "랜드마크", ("타워",)),
        ("아일랜드", "🏝", 3 * 조, 1, "랜드마크", ("섬", "개인섬")),
        ("초고층빌딩", "🏢", 5 * 조, 3, "랜드마크", ("빌딩", "부르즈칼리파")), ("에펠탑", "✨", 10 * 조, 2, "랜드마크", ()),
        ("공항", "🛩", 20 * 조, 1, "랜드마크", ()), ("피라미드", "👑", 30 * 조, 1, "랜드마크", ())]),
    "우주": ("우주", "지구 밖까지 내 땅", True, [
        ("로켓", "🚀", 30 * 조, 3, "랜드마크", ()), ("우주정거장", "🛰", 50 * 조, 2, "랜드마크", ("정거장",)),
        ("달", "🌕", 70 * 조, 1, "랜드마크", ()), ("화성", "🔴", 80 * 조, 1, "랜드마크", ()),
        ("지구", "🌍", 90 * 조, 1, "랜드마크", ()),
        ("토성", "🌕", 92 * 조, 1, None, ()), ("태양", "☀️", 95 * 조, 1, None, ("해",)),
        ("안드로메다", "✨", 97 * 조, 1, None, ("은하", "안드로메다은하")), ("블랙홀", "🔥", 99 * 조, 1, None, ()),
        ("창조의기둥", "✨", 9999 * 조 // 100, 1, None, ())]),
    "신의영역": ("신의 영역", "그리스 로마 신화 · 신들의 보물", True, [  # 시세 영향 없이 값 고정 (1경~10경)
        ("파르테논신전", "👑", 100 * 조, 1, None, ("파르테논", "신전")), ("올림포스산", "✨", 200 * 조, 1, None, ()),
        ("포세이돈의바다", "💎", 300 * 조, 1, None, ("포세이돈",)), ("아테나의방패", "🏆", 500 * 조, 1, None, ("아테나",)),
        ("제우스의왕좌", "⚡", 1000 * 조, 1, None, ())]),
    "자동차": ("자동차", "오늘은 뭘 탈까", False, [
        ("경차", "🚗", 2000 * 만, 0, None, ()), ("SUV", "🚗", 2 * 억, 0, None, ("에스유비", "레인지로버")),
        ("벤츠", "🚗", 20 * 억, 0, None, ()), ("포르쉐", "🏎", 100 * 억, 0, None, ("포르셰",)),
        ("람보르기니", "🏎", 500 * 억, 10, None, ("람보",)), ("롤스로이스", "👑", 2000 * 억, 5, None, ("롤스",)),
        ("부가티", "🏎", 1 * 조, 2, None, ()),
        ("페라리", "🏎", 2 * 조, 3, None, ()), ("파가니", "🏎", 5 * 조, 1, None, ())]),
    "오토바이": ("오토바이", "차보다 비싼 두 바퀴", False, [
        ("할리데이비슨", "🏍", 6 * 조, 5, None, ("할리", "할리데이빗슨")), ("두카티", "🏍", 8 * 조, 5, None, ("파니갈레",)),
        ("가와사키", "🏍", 10 * 조, 3, None, ("닌자", "h2r", "가와사키h2r")), ("아구스타", "🏍", 20 * 조, 2, None, ("mv아구스타", "mv", "엠브이아구스타")),
        ("브로슈페리어", "👑", 50 * 조, 1, None, ("브로", "브러프슈페리어", "브로우슈페리어"))]),
    "가방": ("가방", "BAG COLLECTION", False, [
        ("구찌", "👜", 1 * 억, 0, None, ()), ("루이비통", "👜", 3 * 억, 0, None, ("루이비똥", "루이뷔통", "루이")),
        ("디올", "👜", 5 * 억, 0, None, ()), ("샤넬", "👜", 20 * 억, 0, None, ()),
        ("에르메스", "👜", 100 * 억, 10, None, ("버킨",))]),
    "시계보석": ("시계 · 보석", "WATCH & JEWELRY", False, [
        ("롤렉스", "💎", 10 * 억, 0, None, ("로렉스",)), ("파텍필립", "💎", 200 * 억, 5, None, ("파텍",)),
        ("다이아반지", "💍", 500 * 억, 5, None, ("다이아", "반지")), ("왕관", "👑", 3000 * 억, 1, None, ()),
        ("금괴", "💰", 5 * 조, 5, None, ("골드바",)), ("블루다이아", "💎", 20 * 조, 1, None, ("호프다이아",))]),
    "요트비행기": ("요트 · 비행기", "바다와 하늘", False, [
        ("요트", "🛥", 5000 * 억, 3, None, ()), ("비행기", "🛩", 2 * 조, 2, None, ("전용기",)),
        ("헬기", "🚁", 1 * 조, 3, None, ("헬리콥터",)), ("크루즈", "🛥", 10 * 조, 2, None, ("크루즈선",)),
        ("전투기", "🛩", 15 * 조, 2, None, ()), ("항공모함", "⚓", 50 * 조, 1, None, ("항모",))]),
    "공룡시대": ("공룡시대", "신보다 비싼 전설의 공룡들", True, [  # 해 단위 고정가 (정가 × PRICE_X)
        ("벨로시랩터", "🦖", 해 // 100, 3, None, ("랩터", "벨로키랍토르", "벨로시")), ("프테라노돈", "🦅", 2 * 해 // 100, 2, None, ("프테라", "익룡")),
        ("스테고사우루스", "🦕", 3 * 해 // 100, 2, None, ("스테고",)), ("트리케라톱스", "🦏", 5 * 해 // 100, 2, None, ("트리케라", "트리케라톱")),
        ("모사사우루스", "🌊", 10 * 해 // 100, 1, None, ("모사", "모사사")), ("스피노사우루스", "🐊", 20 * 해 // 100, 1, None, ("스피노",)),
        ("아르젠티노사우루스", "🦕", 50 * 해 // 100, 1, None, ("아르젠티노", "아르헨티노사우루스")),
        ("티라노사우루스", "🦖", 100 * 해 // 100, 1, None, ("티라노", "티렉스", "티라노사우르스"))]),
}
PRICE_MAX = 9999 * 조  # 시세가 움직이는 부동산은 올라도 이 값을 넘지 않음 (신의 영역·공룡시대는 고정가)
PRICE_X = 100  # 위 진열대 정가에 곱하는 배수 (2026-12-26 100배 인상). 월세도 같이 오름
ITEMS, ALIAS = {}, {}
for _sh, (_t, _s, _est, _its) in SHELVES.items():
    for _n, _e, _p, _lim, _rg, _al in _its:
        ITEMS[_n] = {"shelf": _sh, "cat": "부동산" if _est else "자동차" if _sh in ("자동차", "오토바이") else "명품관",
                     "estate": _est, "emoji": _e, "price": _p * PRICE_X, "limit": _lim, "region": _rg}
        for _a in (_n, *_al):
            ALIAS[_a.lower()] = _n
ORDER = list(ITEMS)
SELL = {"부동산": 95, "자동차": 80, "명품관": 80}  # 되팔 때 %
NAMES = {"부동산": "부동산", "자동차": "차고", "명품관": "진열장"}
CAT_ALIAS = {"부동산": "부동산", "내부동산": "부동산", "자동차": "자동차", "차": "자동차", "내차": "자동차", "내오토바이": "자동차", "내바이크": "자동차",
             "명품관": "명품관", "명품": "명품관", "내명품": "명품관"}
SHELF_ALIAS = {"오토바이": "오토바이", "바이크": "오토바이", "모터사이클": "오토바이", "시계보석": "시계보석", "요트비행기": "요트비행기", "분양": "분양", "땅": "땅", "랜드마크": "랜드마크", "우주": "우주", "신의영역": "신의영역", "신": "신의영역", "공룡시대": "공룡시대", "공룡": "공룡시대", "공룡들": "공룡시대", "쥬라기": "공룡시대", "가방": "가방", "시계": "시계보석", "보석": "시계보석",
               "요트": "요트비행기", "비행기": "요트비행기"}
_PORT, _BASE = (fx_dock.harbor, "항구", "정박", "🛥", ("항공모함", "크루즈", "요트")), (fx_dock.hangar, "격납고", "입고", "🛩", ("전투기", "비행기", "헬기"))
DOCKS = {"요트": _PORT, "크루즈": _PORT, "항공모함": _PORT, "비행기": _BASE, "헬기": _BASE, "전투기": _BASE}
DOCK_WORDS = {"정박": "요트", "항구": "요트", "내요트": "요트", "요트정박": "요트", "크루즈정박": "요트", "비행기격납고": "비행기", "비행기착륙": "비행기", "내크루즈": "요트", "내배": "요트", "내헬기": "비행기", "내전투기": "비행기", "격납고": "비행기", "착륙": "비행기", "착률": "비행기", "내비행기": "비행기", "입고": "비행기"}
SIDE_SYN = {"구입": "구매", "구매하기": "구매", "구입하기": "구매", "매입": "구매", "살래": "구매", "사줘": "구매", "판매하기": "판매", "매각": "판매", "팔래": "판매", "팔아": "판매"}
BUY_ALIAS = {"제우스": "제우스의왕좌", "올림포스": "올림포스산"}  # 이름만 치면 번개신전 게임이라 구매·판매·자랑에서만 씀
RANK_WORDS = ("재산순위", "재산랭킹", "자산순위", "자산랭킹", "부자순위", "부자랭킹", "명품순위", "명품랭킹", "부동산순위", "부동산랭킹", "품격랭킹")
STORE_WORDS = ("쇼핑", "상점", "샵", "쇼핑몰")
PARK_WORDS = ("주차", "주차하기", "차고", "내차고", "주차장")
ALL_WORDS = ("전부", "다", "전량", "올인")


def init(db):
    db.execute("CREATE TABLE IF NOT EXISTS assets(chat_id INTEGER, user_id INTEGER, item TEXT, qty INTEGER, "
               "rent_from REAL, PRIMARY KEY(chat_id, user_id, item))")
    db.commit()


def short(n: int) -> str:
    """12345678 → '1,234만', 3조 → '3조'"""
    if n < 만:
        return f"{n:,}P"
    out = []
    for unit, name in ((10**20, "해"), (10000 * 조, "경"), (조, "조"), (억, "억"), (만, "만")):
        if n >= unit:
            out.append(f"{n // unit:,}{name}")
            n %= unit
    return " ".join(out[:2])


def owned(chat, uid) -> dict:
    return {i: (q, t) for i, q, t in G.db.execute(
        "SELECT item, qty, rent_from FROM assets WHERE chat_id=? AND user_id=? AND qty>0", (chat, uid)) if i in ITEMS}


def _accrued(item, qty, since, now) -> int:
    if not ITEMS[item]["estate"]:
        return 0
    hours = max(0.0, min(RENT_MAX_H, (now - since) / 3600))
    return int(ITEMS[item]["price"] * qty * RENT_PER_HOUR * hours)


def market() -> tuple:
    """부동산 시세 지수(정가=100). 1시간마다 조금씩 움직이고 100 쪽으로 돌아옴. 반환: (지금, 직전)"""
    hour = int(time.time() // 3600)
    row = G.db.execute("SELECT v FROM kv WHERE k='estate_idx'").fetchone()
    st = json.loads(row[0]) if row else {"h": hour, "now": [100.0] * 4, "prev": [100.0] * 4}
    if st["h"] < hour or not row:
        for _ in range(min(200, hour - st["h"])):
            st["prev"] = st["now"]
            st["now"] = [round(max(70, min(140, v + random.gauss(0, 1.5) + (100 - v) * 0.05)), 1) for v in st["now"]]
        st["h"] = hour
        G.db.execute("INSERT INTO kv(k,v) VALUES('estate_idx',?) ON CONFLICT(k) DO UPDATE SET v=excluded.v", (json.dumps(st),))
        G.db.commit()
    return dict(zip(REGIONS, st["now"])), dict(zip(REGIONS, st["prev"]))


def price_of(name, mk=None) -> int:
    it = ITEMS[name]
    if not it["region"]:
        return it["price"]
    return min(PRICE_MAX, it["price"] * int(round((mk or market()[0])[it["region"]] * 10)) // 1000)


def restock(chat, name=None, qty=None) -> str:
    """재입고. name 이 없으면 품절된 것 전부, qty 가 없으면 원래 한정 수량만큼."""
    names = [name] if name else [n for n in ORDER if left_of(chat, n) == 0]
    if name and not ITEMS[name]["limit"]:
        return f"{ITEMS[name]['emoji']} <b>{name}</b> 은(는) 한정품이 아니라서 언제든 살 수 있어요."
    if not names:
        return "📦 지금 품절된 물건이 없어요. 하나만 더 넣으려면 <b>.재입고 요트 3</b> 처럼 써 주세요."
    out = []
    for n in names:
        k, add = f"stock:{chat}:{n}", qty or ITEMS[n]["limit"]
        r = G.db.execute("SELECT v FROM kv WHERE k=?", (k,)).fetchone()
        G.db.execute("INSERT OR REPLACE INTO kv(k, v) VALUES(?, ?)", (k, str((int(r[0]) if r else 0) + add)))
        out.append(f"{ITEMS[n]['emoji']} <b>{n}</b> +{add} (남은 {left_of(chat, n)}) · {short(price_of(n))}")
    G.db.commit()
    G._glog.info("shop restock %s", " / ".join(names))
    return "📦 <b>재입고!</b>\n" + "\n".join(out) + "\n\n<b>.쇼핑</b> 에서 바로 살 수 있어요"


def left_of(chat, name):
    """한정품 남은 수량. 무제한이면 None."""
    lim = ITEMS[name]["limit"]
    if not lim:
        return None
    r = G.db.execute("SELECT v FROM kv WHERE k=?", (f"stock:{chat}:{name}",)).fetchone()
    lim += int(r[0]) if r else 0  # 재입고한 수량
    sold = G.db.execute("SELECT COALESCE(SUM(qty),0) FROM assets WHERE chat_id=? AND item=?", (chat, name)).fetchone()[0]
    return max(0, lim - sold)


def rent_due(have, now=None) -> int:
    now = now or time.time()
    return sum(_accrued(i, q, t, now) for i, (q, t) in have.items())


def with_bonus(chat, uid, n) -> int:
    """레벨 혜택이 붙은 월세."""
    import salary
    return n * (100 + salary.rent_bonus(chat, uid)) // 100


def _collect(chat, uid) -> int:
    """쌓인 월세를 지갑에 넣고 시계를 다시 시작 (commit 은 부르는 쪽에서)."""
    now = time.time()
    due = with_bonus(chat, uid, rent_due(owned(chat, uid), now))
    if due > 0:
        G.add_points(chat, uid, due)
        G.db.execute("UPDATE assets SET rent_from=? WHERE chat_id=? AND user_id=?", (now, chat, uid))
    return due


# ---------------------------------------------------------------- 그림 (실제 사진 + 금색 장식)
GOLD, CREAM, DIM = (214, 178, 106), (250, 243, 228), (170, 160, 145)
_photos = {}


def _photo_of(name, w, h):
    key = (name, w, h)
    if key not in _photos:
        p = os.path.join(PHOTO_DIR, f"{name}.jpg")
        im = Image.open(p).convert("RGB") if os.path.exists(p) else Image.new("RGB", (w, h), (40, 36, 44))
        if im.width / im.height < 1.05:  # 세로로 긴 사진: 흐린 배경 위에 통째로 (잘리지 않게)
            bg = ImageOps.fit(im, (w, h), Image.LANCZOS).filter(ImageFilter.GaussianBlur(24))
            bg = Image.blend(bg, Image.new("RGB", (w, h), (12, 10, 14)), 0.35)
            fg = ImageOps.contain(im, (w, h), Image.LANCZOS)
            m = Image.new("L", fg.size, 0)
            ImageDraw.Draw(m).rectangle((26, 0, fg.width - 27, fg.height), fill=255)
            bg.paste(fg, ((w - fg.width) // 2, 0), m.filter(ImageFilter.GaussianBlur(12)))
            _photos[key] = bg
        else:
            _photos[key] = ImageOps.fit(im, (w, h), Image.LANCZOS, centering=(0.5, 0.5))
    return _photos[key]


def _fade(w, h, start=0.5, dark=215):
    """아래로 갈수록 어두워지는 막 (사진 위 글씨용)."""
    col = Image.new("L", (1, h))
    for y in range(h):
        k = max(0.0, (y / h - start) / (1 - start))
        col.putpixel((0, y), int(dark * min(1, k * 1.25)) if k else 0)
    ov = Image.new("RGBA", (w, h), (10, 8, 12, 0))
    ov.putalpha(col.resize((w, h)))
    return ov


def _tile(name, w, h, price, have=0, left=None, sub=None):
    ph = _photo_of(name, w, h).convert("RGBA")
    ph.alpha_composite(_fade(w, h, .66, 225) if name in fx_dino.DINOS else _fade(w, h))
    d = ImageDraw.Draw(ph)
    d.text((22, h - 76), name, font=fx.ko(34), fill=CREAM, anchor="lm")
    d.text((22, h - 34), short(price), font=fx.ko(28), fill=(244, 208, 130), anchor="lm")
    if sub:
        d.text((w - 20, h - 34), sub, font=fx.ko(20), fill=(190, 225, 195), anchor="rm")

    def pill(x, text, bg, fg, right=False):
        f = fx.ko(20)
        tw = d.textlength(text, font=f) + 26
        x = x - tw if right else x
        d.rounded_rectangle((x, 16, x + tw, 50), 17, fill=bg)
        d.text((x + tw / 2, 33), text, font=f, fill=fg, anchor="mm")
    if left is not None:
        pill(16, f"한정 · 남은 {left}" if left else "품절", (20, 16, 20) if left else (120, 30, 36), (244, 208, 130) if left else CREAM)
    if have:
        pill(w - 16, f"보유 {have:,}", GOLD, (40, 26, 6), right=True)
    mask = Image.new("L", (w * 2, h * 2), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, w * 2 - 1, h * 2 - 1), 36, fill=255)
    ph.putalpha(mask.resize((w, h), Image.LANCZOS))
    ImageDraw.Draw(ph).rounded_rectangle((1, 1, w - 2, h - 2), 18, outline=GOLD if have else (92, 78, 54), width=4 if have else 2)
    return ph


def board_png(title, sub, tiles, strip=None) -> bytes:
    """tiles: [(이름, 값, 보유, 남은수량, 덧글)]. 홀수면 마지막(가장 비싼 것)을 위에 크게."""
    W, P, GAP, TW, TH, HERO = 1080, 40, 20, 490, 300, 420
    tiles = list(tiles)
    hero = tiles.pop() if len(tiles) % 2 else None
    rows = (len(tiles) + 1) // 2
    H = 150 + (HERO + GAP if hero else 0) + rows * (TH + GAP) + (116 if strip else 0) + 24
    im = Image.new("RGB", (W, H), (16, 13, 17))
    if title == "신의 영역":
        bgp = os.path.join(PHOTO_DIR, "toon", "제우스의왕좌_bg.jpg")
        if os.path.exists(bgp):
            im = Image.blend(ImageOps.fit(Image.open(bgp).convert("RGB"), (W, H), Image.LANCZOS), im, 0.45)
    if title == "공룡시대":
        im = Image.blend(ImageOps.fit(fx_dino.sky(1080, 760, 640, "fire"), (W, H), Image.LANCZOS), im, 0.45)
    d = ImageDraw.Draw(im)
    d.text((P, 58), title, font=fx.ko(50), fill=CREAM, anchor="lm")
    d.text((P, 110), sub, font=fx.ko(23), fill=GOLD, anchor="lm")
    d.text((W - P, 58), "제주유흥도감", font=fx.ko(24), fill=DIM, anchor="rm")
    d.line((W - P - 150, 110, W - P, 110), fill=GOLD, width=2)
    y = 150
    if hero:
        t = _tile(hero[0], W - 2 * P, HERO, *hero[1:])
        im.paste(t, (P, y), t)
        y += HERO + GAP
    for i, tl in enumerate(tiles):
        t = _tile(tl[0], TW, TH, *tl[1:])
        im.paste(t, (P + (i % 2) * (TW + GAP), y + (i // 2) * (TH + GAP)), t)
    y += rows * (TH + GAP)
    if strip:
        cw = (W - 2 * P) / len(strip)
        d.line((P, y + 4, W - P, y + 4), fill=(70, 60, 44), width=1)
        for i, (n, v, df) in enumerate(strip):
            x = P + i * cw
            d.text((x, y + 32), f"{n} 시세", font=fx.ko(20), fill=DIM, anchor="lm")
            d.text((x, y + 74), f"{v:.1f}", font=fx.ko(34), fill=CREAM, anchor="lm")
            vw = d.textlength(f"{v:.1f}", font=fx.ko(34))
            c = (240, 96, 96) if df > 0 else (100, 160, 255) if df < 0 else DIM
            d.text((x + vw + 12, y + 77), f"{df:+.1f}", font=fx.ko(21), fill=c, anchor="lm")
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=88)
    return buf.getvalue()


def item_png(name, price, head) -> bytes:
    """물건 하나를 크게 (구매 확인·구매 자랑)."""
    W, H = 1080, 760
    im = _photo_of(name, W, H).convert("RGBA")
    im.alpha_composite(_fade(W, H, 0.58, 225))
    d = ImageDraw.Draw(im)
    d.rectangle((18, 18, W - 19, H - 19), outline=GOLD, width=3)
    d.text((56, H - 178), head, font=fx.ko(28), fill=GOLD, anchor="lm")
    d.text((56, H - 118), name, font=fx.ko(62), fill=CREAM, anchor="lm")
    d.text((W - 56, H - 112), short(price), font=fx.ko(42), fill=(244, 208, 130), anchor="rm")
    d.text((56, H - 58), "제주유흥도감", font=fx.ko(22), fill=DIM, anchor="lm")
    buf = io.BytesIO()
    im.convert("RGB").save(buf, "JPEG", quality=90)
    return buf.getvalue()


# ---------------------------------------------------------------- 화면(글 + 그림 + 버튼)
NOTE = "\n<i>브랜드 이름은 실제 회사와 관계없는 게임 속 이름 · 현금 아님</i>"
CREDIT_NOTE = "\n<i>사진 출처는 .사진출처</i>"
NAV_ESTATE = [("🏢 분양", "s.분양"), ("🌱 땅", "s.땅"), ("🏝 랜드마크", "s.랜드마크"), ("🚀 우주", "s.우주"), ("👑 신의 영역", "s.신의영역"), ("🦖 공룡시대", "s.공룡시대"), ("💵 월세 받기", "rent"), ("🏠 내 부동산", "m.부동산"), ("🏆 순위", "rank")]
NAV_LUX = [("👜 가방", "s.가방"), ("💍 시계·보석", "s.시계보석"), ("🛥 요트·항공", "s.요트비행기"), ("🚗 자동차", "s.자동차"), ("🏍 오토바이", "s.오토바이"), ("💎 내 진열장", "m.명품관"), ("🏆 순위", "rank")]
NAV_PARK = [("🏁 다시 주차", "park"), ("🚗 자동차 보기", "s.자동차"), ("🏍 오토바이", "s.오토바이"), ("💎 내 진열장", "m.명품관")]


def _dock_nav(names):
    got = {DOCKS[n][1] for n in names}
    return [b for p, b in (("항구", ("🛥 항구 정박", "dock.요트")), ("격납고", ("🛩 격납고", "dock.비행기"))) if p in got]


def _fleet(chat, uid, name, only=False):
    """같은 자리에 세울 것 전부: ((이름, 대수), …) 비싼 순"""
    have = owned(chat, uid)
    return tuple((n, have[n][0]) for n in ((name,) if only else DOCKS[name][4]) if have.get(n, (0,))[0])


def _dock_plan(who, fleet):
    fn, place, verb = DOCKS[fleet[0][0]][:3]
    foot = " · ".join(f"{n} {q:,}" if q > 1 else n for n, q in fleet) + f" {verb} 완료"
    return fn, (fleet, f"{who}님의 {place}", foot), (who, "dock", fleet)


_sale = {}  # (방, 사람) → 방금 판 것 [(이름, 개수, 받은 돈)]
_turn = {}  # (방, 메시지) → 마지막으로 누른 화면 번호: 늦게 온 영상이 새 화면을 덮지 않게
_confirm = {}  # (방, 메시지) → 살 물건: 확정 버튼은 한 번만 먹힘


def _premium() -> dict:
    try:
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "premium_map.json"), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


PREMIUM = _premium()


def _btn(text, data, act):
    """맨 앞 이모지가 프리미엄 목록에 있으면 버튼에도 프리미엄으로."""
    extra, (head, _, rest) = {}, text.partition(" ")
    if rest and head in PREMIUM:
        extra["icon_custom_emoji_id"], text = PREMIUM[head], rest
    if act in ("ok", "rent"):
        extra["style"] = "success"
    elif act in ("y1", "ya", "kh", "ka"):
        extra["style"] = "danger"
    return InlineKeyboardButton(text, callback_data=data, api_kwargs=extra or None)


FIT = {2: 9.85, 3: 6.05}  # 폰에서 한 줄에 2개·3개 놓을 때 잘리지 않는 글자 폭 (한글 한 글자 = 1)


def _wide(t) -> float:
    return sum(1.0 if "가" <= c <= "힣" else 1.4 if ord(c) > 0x2100 and c != "\ufe0f" else 0 if c == "\ufe0f" else 0.3 if c in " ,.·" else 0.55 for c in t)


def _pack(group, n):
    """버튼 줄 나누기: 폰에서 글자가 안 잘리고, 마지막에 하나만 덩그러니 남지 않게."""
    group, rows = list(group), []
    while group:
        k = min(n, len(group))
        while k > 1 and max(_wide(t) for t, _ in group[:k]) > FIT[k] or n == 3 and k == 3 and len(group) == 4:
            k -= 1
        rows.append(group[:k])
        group = group[k:]
    return rows


def nick(n) -> str:
    """버튼용 짧은 이름 (공룡은 이름이 길어 줄임)."""
    return n[:-4] if n in fx_dino.DINOS and n.endswith("사우루스") else n


def _tag(n: int) -> str:
    """버튼에 넣는 짧은 값: 2조 7,600억 → 2.76조 (정확한 값은 그림과 확인 화면에)"""
    for unit, name in ((해, "해"), (10000 * 조, "경"), (조, "조"), (억, "억"), (만, "만")):
        if n >= unit:
            v = n * 100 // unit / 100
            return f"{v:,.0f}{name}" if v >= 100 else f"{v:,.2f}".rstrip("0").rstrip(".") + name
    return f"{n:,}P"


def _kb(uid, buy=(), nav=()):
    return InlineKeyboardMarkup([[_btn(t, f"sh:{uid}:{a}", a) for t, a in row] for group, n in ((buy, 2), (nav, 3)) for row in _pack(group, n)])


class _Files(dict):
    """만든 영상의 텔레그램 파일 번호. DB 에도 적어서 재시작해도 다시 만들지 않음 (그림 코드가 바뀌면 새로 만듦)."""
    ver = None

    def _k(self, k):
        if _Files.ver is None:
            here, h = os.path.dirname(os.path.abspath(__file__)), hashlib.md5()
            for n in sorted(x for x in os.listdir(here) if x.startswith("fx") and x.endswith(".py")):
                with open(os.path.join(here, n), "rb") as fh:
                    h.update(fh.read())
            _Files.ver = h.hexdigest()[:8]
            G.db.execute("DELETE FROM kv WHERE k LIKE 'clip:%' AND k NOT LIKE ?", (f"clip:{_Files.ver}:%",))
        return f"clip:{_Files.ver}:{hashlib.md5(repr(k).encode()).hexdigest()}"

    def get(self, k, d=None):
        if k not in self:
            r = G.db.execute("SELECT v FROM kv WHERE k=?", (self._k(k),)).fetchone()
            if not r:
                return d
            dict.__setitem__(self, k, r[0])
        return self[k]

    def __setitem__(self, k, v):
        dict.__setitem__(self, k, v)
        G.db.execute("INSERT OR REPLACE INTO kv(k, v) VALUES(?, ?)", (self._k(k), v))
        G.db.commit()

    def pop(self, k, d=None):
        G.db.execute("DELETE FROM kv WHERE k=?", (self._k(k),))
        G.db.commit()
        return dict.pop(self, k, d)


def busy(fn):
    """영상을 만드는 동안 방 위쪽에 '동영상 보내는 중…' 표시."""
    @functools.wraps(fn)
    async def run(msg, *a, **k):
        async def show():
            try:
                while True:
                    await msg.get_bot().send_chat_action(msg.chat_id, "upload_video")
                    await asyncio.sleep(4.5)
            except Exception:
                pass
        t = asyncio.ensure_future(show())
        try:
            return await fn(msg, *a, **k)
        finally:
            t.cancel()
    return run


_parked, _park_at = _Files(), {}  # 만든 영상의 텔레그램 파일 번호 / 마지막으로 주차한 시각


@busy
async def park(msg, chat, user, only=None, note=None):
    """내 차가 차고로 들어와 주차하는 영상. 비싼 차부터 3대까지."""
    have = owned(chat, user.id)
    cars = sorted((n for n in have if ITEMS[n]["cat"] == "자동차"), key=lambda n: -ITEMS[n]["price"])
    if only:
        if only not in cars:
            await G.say(msg, f"🚗 {only} 은(는) 아직 차고에 없어요. <b>.자동차</b> 에서 골라 보세요!")
            return
        show = [only]
    else:
        show = [n for n in cars if n in fx_park.CARS][:3] or cars[:1]
    if show and show[0] not in fx_park.CARS:  # 옆모습 사진이 없는 오토바이는 자랑 영상으로
        await getattr(show_item, "__wrapped__", show_item)(msg, chat, user, show[0], note)
        return
    if not show:
        await G.say(msg, "🚗 아직 차가 없어요. <b>.자동차</b> 에서 한 대 골라 보세요!")
        return
    key = (chat, user.id, only)
    if time.time() - _park_at.get(key, 0) < 3:
        return
    _park_at[key] = time.time()
    who = user.full_name[:12]
    total = sum(ITEMS[n]["price"] * have[n][0] for n in cars)
    cap = note or (f"🏁 {G.mention(user)} 님의 <b>차고</b>\n" + " · ".join(f"{n} <b>{have[n][0]:,}</b>" for n in cars)
                   + f"\n평가액 <b>{short(total)}</b>")
    vk = (who, tuple(show))
    at = msg
    try:
        media = _parked.get(vk)
        if not media:
            at = Fast(msg, cap)
            media = io.BytesIO(await asyncio.to_thread(fx_park.video, show, f"{who}님의 차고", " · ".join(show) + " 주차 완료"))
        m = await at.reply_animation(media, filename="park.mp4", width=fx_park.W, height=fx_park.H,
                                      caption=G.prem_fn(cap), parse_mode="HTML", reply_markup=_kb(user.id, (), NAV_PARK))
        if m.animation:
            _parked[vk] = m.animation.file_id
    except Exception as e:
        _parked.pop(vk, None)
        G._glog.warning("park video failed: %r", e)
        await (at.fail(cap) if at is not msg else G.say(msg, cap))


@busy
async def dock(msg, chat, user, name, note=None, only=False):
    """배는 항구에, 비행기는 격납고에. 가진 것이 한 화면에 모두 들어옴. only = 그 물건만."""
    _, place, _, icon, kinds = DOCKS[name]
    fleet = _fleet(chat, user.id, name, only)
    if not fleet:
        await G.say(msg, f"{icon} {place}에 세울 {name if only else '·'.join(reversed(kinds))} 아직 없어요. <b>.요트비행기</b> 에서 골라 보세요!")
        return
    key = (chat, user.id, place, name if only else "")
    if time.time() - _park_at.get(key, 0) < 3:
        return
    _park_at[key] = time.time()
    fn, args, vk = _dock_plan(user.full_name[:12], fleet)
    cap = note or f"{icon} {G.mention(user)} 님의 <b>{place}</b>\n" + " · ".join(f"{n} <b>{q:,}</b>" for n, q in fleet) + f"\n평가액 <b>{short(sum(ITEMS[n]['price'] * q for n, q in fleet))}</b>"
    nav = [(f"{icon} 다시 보기", f"dock.{name}"), ("🛥 요트·항공", "s.요트비행기"), ("💎 내 진열장", "m.명품관")]
    at = msg
    try:
        media = _parked.get(vk)
        if not media:
            at = Fast(msg, cap)
            media = io.BytesIO(await asyncio.to_thread(fn, *args))
        m = await at.reply_animation(media, filename="dock.mp4", width=fx_park.W, height=fx_park.H,
                                      caption=G.prem_fn(cap), parse_mode="HTML", reply_markup=_kb(user.id, (), nav))
        if m.animation:
            _parked[vk] = m.animation.file_id
    except Exception as e:
        _parked.pop(vk, None)
        G._glog.warning("dock video failed: %r", e)
        await (at.fail(cap) if at is not msg else G.say(msg, cap))


_render_gate = None


def _video_plan(chat, user, name):
    """물건 → (만드는 함수, 인자, 저장 열쇠)"""
    who, qty = user.full_name[:12], owned(chat, user.id).get(name, (1, 0))[0]
    if ITEMS[name]["cat"] == "자동차" and name in fx_park.CARS:
        return fx_park.video, ([name], f"{who}님의 차고", f"{name} 주차 완료"), (who, (name,))
    if name in DOCKS:
        return _dock_plan(who, ((name, qty),))
    foot = "로켓 발사 성공" if name == "로켓" else f"{name} · {short(price_of(name))}"
    return fx_show.show, (name, f"{who}님의 {name}", foot), (who, "show", name, foot)


async def _make(plan):
    """영상 준비: 전에 보낸 것이면 파일 번호, 아니면 새로 만듦(동시에 2개까지)."""
    global _render_gate
    fn, args, vk = plan
    if _parked.get(vk):
        return _parked[vk]
    _render_gate = _render_gate or asyncio.Semaphore(2)
    async with _render_gate:
        return _parked.get(vk) or await asyncio.to_thread(fn, *args)


@busy
async def show_item(msg, chat, user, name, note=None):
    """가진 물건 하나를 영상으로. name=None 이면 가진 것 전부 이어서."""
    have = owned(chat, user.id)
    if name and name not in have:
        await G.say(msg, f"{ITEMS[name]['emoji']} 아직 {name} 주인이 아니에요. <b>.{name}</b> 을 쳐서 먼저 사 보세요!")
        return
    if not have:
        await G.say(msg, "🛍 아직 산 물건이 없어요. <b>.쇼핑</b> 에서 골라 보세요!")
        return
    key = (chat, user.id, name)
    if time.time() - _park_at.get(key, 0) < 3:
        return
    _park_at[key] = time.time()
    if name:
        plan = _video_plan(chat, user, name)
        cap = note or f"🎬 {G.mention(user)} 님의 <b>{name}</b> {have[name][0]:,}개 · <b>{short(price_of(name) * have[name][0])}</b>"
    else:
        names = sorted(have, key=lambda n: ITEMS[n]["price"])[-8:]
        total = short(sum(price_of(n) * q for n, (q, _) in have.items()))
        who = user.full_name[:12]
        plan = (fx_show.slides, (names, f"{who}님의 재산", f"물건 총 {total}"), (who, "slides", tuple(names), total))
        cap = f"🎬 {G.mention(user)} 님의 <b>재산 자랑</b>\n" + " · ".join(f"{n} {have[n][0]:,}" for n in reversed(names)) + f"\n물건 총 <b>{total}</b>"
    if name in fx_dino.DINOS:
        cap += "\n🦖 <b>.탑승</b> 으로 타 보기" + (" · 남의 글에 답장으로 <b>.포효</b>" if name == ROAR_ITEM else "")
    elif name in fx_dino.RIDES:
        cap += f"\n🏍 <b>.탑승 {name}</b> 으로 직접 몰아 보기"
    nav = [("🎬 전부 이어보기", "wall"), ("💸 팔기", "v"), ("🛍 상점", "store")]
    at = msg if _parked.get(plan[2]) else Fast(msg, cap)
    try:
        media = await _make(plan)
        m = await at.reply_animation(io.BytesIO(media) if isinstance(media, bytes) else media, filename="show.mp4", width=fx_park.W,
                                      height=fx_park.H, caption=G.prem_fn(cap), parse_mode="HTML", reply_markup=_kb(user.id, (), nav))
        if m.animation:
            _parked[plan[2]] = m.animation.file_id
    except Exception as e:
        _parked.pop(plan[2], None)
        G._glog.warning("show video failed: %r", e)
        await (at.fail(cap) if at is not msg else G.say(msg, cap))


OWNER_ID = int(os.environ.get("OWNER_ID", "0") or 0)  # 방장 (.env 에서)
POWER_ITEM = "제우스의왕좌"
POWER_WORDS = ("신의권능", "권능", "천벌", "신의심판")


@busy
async def power(msg, chat, user):
    """신의 권능 짤 (답장하면 그 사람에게 천벌). 재미용이라 포인트는 안 변함."""
    if POWER_ITEM not in owned(chat, user.id):  # 제우스의왕좌 주인 전용
        left = left_of(chat, POWER_ITEM) != 0
        await G.say(msg, f"⚡ {G.mention(user)} 님, <b>신의 권능</b>은 <b>{POWER_ITEM}</b> 주인만 쓸 수 있어요.\n"
                    + (f"{ITEMS[POWER_ITEM]['emoji']} <b>.{POWER_ITEM}</b> {short(price_of(POWER_ITEM))}을 사면 바로 쓸 수 있어요." if left
                       else "지금은 전부 주인이 있어요. 누가 팔면 살 수 있어요.")
                    + f"\n💰 내 지갑 {G.fmt(G.balance(chat, user))} · 구경은 <b>.신의영역</b>")
        return
    key = (chat, user.id, "power")
    if time.time() - _park_at.get(key, 0) < 3:
        return
    _park_at[key] = time.time()
    tg = _target(msg, user)
    hit = tg.id != user.id
    who, name = user.full_name[:12], tg.full_name[:12] if hit else None
    plan = (fx_power.video, (who, name), (who, "power", name))
    cap = f"⚡ <b>신의 권능</b>\n{G.mention(user)} 님이 {G.mention(tg)} 님에게 천벌을 내렸습니다!" if hit else f"⚡ <b>신의 권능</b>\n{G.mention(user)} 님 강림"
    await _perform(msg, plan, cap)


async def _perform(msg, plan, cap):
    """버튼 없는 영상 하나 올리기."""
    at = msg if _parked.get(plan[2]) else Fast(msg, cap)
    try:
        media = await _make(plan)
        m = await at.reply_animation(io.BytesIO(media) if isinstance(media, bytes) else media, filename="show.mp4", width=fx_park.W,
                                      height=fx_park.H, caption=G.prem_fn(cap), parse_mode="HTML")
        if m.animation:
            _parked[plan[2]] = m.animation.file_id
    except Exception as e:
        _parked.pop(plan[2], None)
        G._glog.warning("power video failed: %r", e)
        await (at.fail(cap) if at is not msg else G.say(msg, cap))


RIDE_WORDS = ("탑승", "공룡탑승", "공룡타기", "라이딩", "시승")
RIDABLE = (*fx_dino.DINOS, *fx_dino.RIDES)
ROAR_ITEM, ROAR_WORDS = "티라노사우루스", ("포효", "공룡포효", "티라노포효", "크아앙", "크아아앙")


async def ride(msg, chat, user, name=None):
    """내 공룡·오토바이·요트·비행기를 타는 1인칭 영상. 이름이 없으면 제일 비싼 것."""
    mine = sorted((n for n in owned(chat, user.id) if n in RIDABLE), key=lambda n: ITEMS[n]["price"])
    if name and name not in RIDABLE:
        await G.say(msg, "🏍 탑승은 오토바이·요트·비행기·헬기·전투기·공룡만 돼요.\n예) <b>.탑승 할리</b> · <b>.탑승 요트</b> · <b>.탑승 랩터</b>")
        return
    if not mine or name and name not in mine:
        want = name or "탈것"
        go = f"<b>.구매 {name}</b> 로" if name in fx_dino.RIDES else "<b>.공룡시대</b> 에서" if name else "<b>.오토바이</b> · <b>.요트비행기</b> · <b>.공룡시대</b> 에서"
        await G.say(msg, f"{ITEMS[name]['emoji'] if name else '🏍'} {G.mention(user)} 님, 아직 <b>{want}</b> 주인이 아니에요.\n{go} 사면 바로 탈 수 있어요.\n💰 내 지갑 {G.fmt(G.balance(chat, user))}")
        return
    name, who = name or mine[-1], user.full_name[:12]
    key = (chat, user.id, "ride", name)  # 같은 것만 연타 방지: 다른 탈것은 바로 이어서 탈 수 있음
    if time.time() - _park_at.get(key, 0) < 3:
        return
    _park_at[key] = time.time()
    how = {"프테라노돈": "타고 하늘을 납니다", "모사사우루스": "타고 바닷속을 누빕니다", "요트": "몰고 바다로 나갑니다", "비행기": "몰고 활주로에 내려앉습니다",
           "헬기": "몰고 산을 넘습니다", "전투기": "몰고 골짜기를 뒤집어 납니다"}.get(name, "타고 달립니다")
    await _perform(msg, (fx_dino.ride, (name, who), (who, "ride", name)), f"{ITEMS[name]['emoji']} {G.mention(user)} 님이 <b>{name}</b>{josa.add(name, '을')[len(name):]} {how}!")


async def roar(msg, chat, user):
    """티라노 주인 전용: 답장한 사람이 1인칭으로 쫓기다 꿀꺽. 재미용이라 포인트는 안 변함."""
    if ROAR_ITEM not in owned(chat, user.id):
        left = left_of(chat, ROAR_ITEM) != 0
        await G.say(msg, f"🦖 {G.mention(user)} 님, <b>포효</b>는 <b>{ROAR_ITEM}</b> 주인만 쓸 수 있어요.\n"
                    + (f"<b>.티라노</b> {short(price_of(ROAR_ITEM))}을 사면 바로 쓸 수 있어요." if left else "지금은 주인이 있어요. 팔면 살 수 있어요.")
                    + f"\n💰 내 지갑 {G.fmt(G.balance(chat, user))} · 구경은 <b>.공룡시대</b>")
        return
    key = (chat, user.id, "roar")
    if time.time() - _park_at.get(key, 0) < 3:
        return
    _park_at[key] = time.time()
    tg = _target(msg, user)
    hit = tg.id != user.id
    who, name = user.full_name[:12], tg.full_name[:12] if hit else None
    cap = f"🦖 <b>크아아앙!</b>\n{G.mention(user)} 님의 티라노가 {G.mention(tg)} 님을 꿀꺽!" if hit else f"🦖 <b>크아아앙!</b>\n{G.mention(user)} 님의 티라노가 나타났습니다"
    await _perform(msg, (fx_dino.roar, (who, name), (who, "roar", name)), cap)


def _strip():
    now, prev = market()
    return [(r, now[r], round(now[r] - prev[r], 1)) for r in REGIONS]


def _tiles(chat, names, have):
    mk = market()[0]
    return [(n, price_of(n, mk), have.get(n, (0, 0))[0], left_of(chat, n),
             f"월세 {short(int(ITEMS[n]['price'] * RENT_PER_HOUR))}/시간" if ITEMS[n]["estate"] else None) for n in names]


def view_shelf(chat, user, shelf):
    title, sub, est, items = SHELVES[shelf]
    bal, have = G.balance(chat, user), owned(chat, user.id)
    names = sorted((i[0] for i in items), key=lambda n: ITEMS[n]["price"])
    tiles = _tiles(chat, names, have)
    cat = ITEMS[names[0]]["cat"]
    cap = (f"{'🏠' if est else '🛍'} <b>{title}</b> · {G.mention(user)} 님\n💰 지갑 <b>{G.fmt(bal)}</b>\n"
           f"사고 싶은 것을 누르세요 · 되팔면 {'시세' if est else '정가'}의 {SELL[cat]}%" + ("" if est else NOTE) + CREDIT_NOTE)
    buy = [(f"{nick(n)} {_tag(p)}" if lf is None or lf else f"{nick(n)} 품절", f"b.{ORDER.index(n)}")
           for n, p, _, lf, _ in tiles]
    return (board_png, (title, sub, tiles, _strip() if est and shelf not in ("신의영역", "공룡시대") else None)), cap, _kb(user.id, buy, NAV_ESTATE if est else NAV_LUX)


def view_store(chat, user):
    """상점 첫 화면: 모든 진열대로 가는 버튼."""
    bal, have = G.balance(chat, user), owned(chat, user.id)
    tiles = _tiles(chat, ("에르메스", "롤렉스", "페라리", "지구", "롤스로이스"), have)
    cap = (f"🛍 <b>제주유흥도감 상점</b> · {G.mention(user)} 님\n💰 지갑 <b>{G.fmt(bal)}</b>\n"
           "아래에서 종류를 고른 뒤 사고 싶은 것을 누르세요\n글로 사기: <b>.구매 벤츠</b> · 팔기: <b>.판매 벤츠</b>" + NOTE + CREDIT_NOTE)
    nav = [("🚗 자동차", "s.자동차"), ("🏍 오토바이", "s.오토바이"), ("👜 가방", "s.가방"), ("💍 시계·보석", "s.시계보석"), ("🛥 요트·항공", "s.요트비행기"),
           ("🏢 집", "s.분양"), ("🌱 땅", "s.땅"), ("🏝 랜드마크", "s.랜드마크"), ("🚀 우주", "s.우주"), ("👑 신의 영역", "s.신의영역"), ("🦖 공룡시대", "s.공룡시대"), ("💵 월세 받기", "rent"), ("💸 팔기", "v"), ("🏆 순위", "rank")]
    return (board_png, ("상점", "포인트로 사는 자동차 · 명품 · 부동산", tiles, None)), cap, _kb(user.id, nav)


def view_mine(chat, user, cat, viewer=None):
    """내 부동산 / 내 진열장(명품) / 내 차고. 비었으면 진열대를 보여 줌."""
    viewer = viewer or user
    bal, allhave = G.balance(chat, user), owned(chat, user.id)
    have = {n: v for n, v in allhave.items() if ITEMS[n]["cat"] == cat}
    nav = NAV_ESTATE if cat == "부동산" else NAV_LUX
    if cat == "자동차" and have and viewer.id == user.id:
        nav = [("🏁 주차하기", "park")] + NAV_LUX
    if cat == "명품관" and viewer.id == user.id:
        nav = _dock_nav([n for n in DOCKS if n in have]) + NAV_LUX
    if have and viewer.id == user.id:
        nav = [("🎬 영상으로 자랑", "wall"), ("💸 팔기", "v")] + nav
    names = [n for n in ORDER if n in have]
    names.sort(key=lambda n: ITEMS[n]["price"])
    mk = market()[0]
    total = sum(price_of(n, mk) * have[n][0] for n in names)
    cap = f"{ {'부동산': '🏠', '자동차': '🚗', '명품관': '💎'}[cat] } {G.mention(user)} 님의 <b>{NAMES[cat]}</b>\n"
    if names:
        cap += " · ".join(f"{n} <b>{have[n][0]:,}</b>" for n in reversed(names)) + f"\n평가액 <b>{short(total)}</b>"
        if cat == "부동산":
            cap += f"\n💵 쌓인 월세 <b>{G.fmt(with_bonus(chat, user.id, rent_due(have)))}</b> (24시간치까지)"
        cap += f"\n💰 지갑 {G.fmt(bal)}\n<i>팔기: 아래 팔기 버튼 또는 .판매 {names[-1]}</i>"
        render = (board_png, (f"{user.full_name[:12]}님의 {NAMES[cat]}", f"평가액 {short(total)}", _tiles(chat, names, have),
                              _strip() if cat == "부동산" else None))
    else:
        cap += f"보유 <b>아직 없어요</b> · 아래에서 골라 보세요\n💰 지갑 {G.fmt(bal)}"
        show = {"부동산": ("아파트", "감귤밭", "펜트하우스", "랜드마크", "아일랜드"), "자동차": ("포르쉐", "람보르기니", "롤스로이스"),
                "명품관": ("샤넬", "롤렉스", "에르메스", "다이아반지", "비행기")}[cat]
        render = (board_png, ({"부동산": "부동산", "자동차": "자동차", "명품관": "명품관"}[cat], "아직 비어 있어요 · 대표 매물",
                              _tiles(chat, show, {}), _strip() if cat == "부동산" else None))
    return render, cap + (CREDIT_NOTE if cat == "부동산" else NOTE + CREDIT_NOTE), _kb(viewer.id, (), nav)


def view_confirm(chat, user, name):
    p, left, bal = price_of(name), left_of(chat, name), G.balance(chat, user)
    it = ITEMS[name]
    cap = f"🛒 {G.mention(user)} 님, <b>{name}</b> 살까요?\n💳 <b>{G.fmt(p)}</b>\n💰 지갑 {G.fmt(bal)}"
    if it["estate"]:
        cap += f"\n💵 월세 1시간 {G.fmt(int(it['price'] * RENT_PER_HOUR))}"
    if left is not None:
        cap += f"\n✨ 한정 {it['limit']}개 중 {left}개 남음"
    ok = bal >= p and left != 0
    if not ok:
        cap += "\n🚫 " + ("품절이에요" if left == 0 else "포인트가 부족해요")
    btn = ([("✅ 구매 확정", "ok")] if ok else []) + ([("🎬 내 것 영상 보기", f"w.{ORDER.index(name)}")] if name in owned(chat, user.id) else []) + [("↩️ 돌아가기", f"s.{it['shelf']}")]
    return (item_png, (name, p, "한정판" if it["limit"] else SHELVES[it["shelf"]][0])), cap, _kb(user.id, btn)


_rank_top = {}


def rank_text(chat) -> str:
    _rank_top.pop(chat, None)
    mk, tot, best = market()[0], {}, {}
    for uid, item, q in G.db.execute("SELECT user_id, item, qty FROM assets WHERE chat_id=? AND qty>0", (chat,)):
        if item in ITEMS:
            tot[uid] = tot.get(uid, 0) + price_of(item, mk) * q
            if uid not in best or ITEMS[item]["price"] > ITEMS[best[uid]]["price"]:
                best[uid] = item
    stock = {}
    G._tick_stocks()  # 지금 시세로
    for uid, qty, p in G.db.execute("SELECT h.user_id, h.qty, s.price FROM holdings h JOIN stocks s ON s.name=h.name WHERE h.chat_id=? AND h.qty>0", (chat,)):
        stock[uid] = stock.get(uid, 0) + qty * p
        tot[uid] = tot.get(uid, 0) + qty * p
    cash = {uid: int(p or 0) for uid, p in G.db.execute("SELECT user_id, points FROM wallet WHERE chat_id=?", (chat,))}
    for uid, p in cash.items():  # 지갑에 가진 돈까지 합쳐서
        tot[uid] = tot.get(uid, 0) + p
    if not any(tot.values()):
        return "🏆 아직 아무도 없어요. <b>.출석</b> 부터 시작해 보세요!"
    out, top = ["🏆 <b>재산 순위</b> <i>(지갑 + 물건 + 주식 전부)</i>"], []
    for i, (uid, v) in enumerate(sorted(tot.items(), key=lambda x: -x[1])[:10]):
        r = G.db.execute("SELECT name FROM wallet WHERE chat_id=? AND user_id=?", (chat, uid)).fetchone()
        nm = html.escape((r[0] if r else "") or "이름 없음")
        top.append((fx_misc.clean(r[0] if r else ""), short(v)))
        out.append(f"{('🥇', '🥈', '🥉')[i] if i < 3 else f'{i + 1}.'} {nm} <b>{short(v)}</b> · 💰 {short(cash.get(uid, 0))}" + (f" · 대표 {best[uid]}" if uid in best else "") + (f" · 📈 주식 {short(stock[uid])}" if uid in stock else ""))
    _rank_top[chat] = tuple(top[:3])
    return "\n".join(out)


# ---------------------------------------------------------------- 사고팔기 (중간에 await 없음 = 동시에 눌러도 안전)
def do_buy(chat, user, name, qty):
    """반환: (성공?, 글, 값)"""
    it, bal, p, left = ITEMS[name], G.balance(chat, user), price_of(name), left_of(chat, name)
    cost = p * qty
    if left is not None and qty > left:
        return False, f"🚫 {name} 은 한정품이라 " + (f"{left}개만 남았어요." if left else "품절이에요."), p
    if qty <= 0 or cost > bal:
        return False, f"💸 {it['emoji']} {name} 값은 <b>{short(p)}</b> 이에요." + (f" {qty:,}개면 {short(cost)}." if qty > 1 else "") + f"\n💰 지갑 {G.fmt(bal)}", p
    have = owned(chat, user.id).get(name, (0, 0))[0]
    got = _collect(chat, user.id)  # 새로 사기 전에 쌓인 월세 정산
    G.add_points(chat, user.id, -cost)
    G.db.execute("INSERT INTO assets VALUES(?,?,?,?,?) ON CONFLICT(chat_id,user_id,item) "
                 "DO UPDATE SET qty=qty+excluded.qty, rent_from=excluded.rent_from", (chat, user.id, name, qty, time.time()))
    G.db.commit()
    import news9
    news9.note(chat, user.id, "buy", name, cost)
    G._glog.info("shop buy %s %s x%d cost=%d", user.id, name, qty, cost)
    cap = f"🎊 {G.mention(user)} 님이 <b>{name}</b>" + (f" {qty:,}개" if qty > 1 else "") + f" 구매!\n💳 {G.fmt(cost)} · 보유 {have + qty:,}"
    if got:
        cap += f"\n💵 쌓여 있던 월세 +{G.fmt(got)}"
    if it["estate"]:
        cap += f"\n🏠 월세 1시간 {G.fmt(int(it['price'] * RENT_PER_HOUR) * qty)}"
    return True, cap + f"\n💰 지갑 <b>{G.fmt(G.balance(chat, user))}</b>", p


def do_sell(chat, user, name, qty) -> str:
    it = ITEMS[name]
    G.balance(chat, user)
    have = owned(chat, user.id).get(name, (0, 0))[0]
    if have <= 0 or qty <= 0 or qty > have:
        return f"📭 {name} 보유 {have:,}개라서 못 팔아요."
    got = _collect(chat, user.id)
    pct = SELL[it["cat"]]
    income = price_of(name) * qty * pct // 100
    G.add_points(chat, user.id, income)
    G.db.execute("UPDATE assets SET qty=qty-? WHERE chat_id=? AND user_id=? AND item=?", (qty, chat, user.id, name))
    G.db.execute("DELETE FROM assets WHERE qty<=0")
    G.db.commit()
    _sale[(chat, user.id)] = [(name, qty, income)]
    G._glog.info("shop sell %s %s x%d income=%d", user.id, name, qty, income)
    return (f"🤝 {G.mention(user)} 님이 {it['emoji']} <b>{name}</b> {qty:,}개 판매\n💵 +{G.fmt(income)} "
            f"({'지금 시세' if it['estate'] else '정가'}의 {pct}%)" + (f"\n🏠 쌓여 있던 월세 +{G.fmt(got)}" if got else "")
            + f"\n💰 지갑 <b>{G.fmt(G.balance(chat, user))}</b>")


# ---------------------------------------------------------------- 팔기 버튼 (확인을 한 번 거침)
_sellc = {}  # (방, 메시지) → 팔 것("*"=전부, "주식:이름"): 확정 버튼은 한 번만 먹힘


def sell_value(name, qty, mk=None) -> int:
    return price_of(name, mk) * qty * SELL[ITEMS[name]["cat"]] // 100


def view_sell(chat, user, head=None):
    bal, have, mk = G.balance(chat, user), owned(chat, user.id), market()[0]
    names = sorted(have, key=lambda n: -ITEMS[n]["price"])
    cap = (head + "\n\n" if head else "") + f"💸 {G.mention(user)} 님, "
    if not names:
        cap += "이제 팔 물건이 없어요." if head else "아직 팔 물건이 없어요."
        cap += f"\n💰 지갑 {G.fmt(bal)}"
        _, _, kb = view_store(chat, user)
        return (board_png, ("팔기", "팔 물건이 없어요 · 대표 매물", _tiles(chat, ("포르쉐", "롤렉스"), {}), None)), cap, kb
    total = sum(sell_value(n, have[n][0], mk) for n in names)
    cap += f"무엇을 팔까요?\n버튼에 적힌 값이 받는 포인트예요 (전부 <b>{short(total)}</b>)\n💰 지갑 {G.fmt(bal)}"
    tiles = [(n, sell_value(n, have[n][0], mk), have[n][0], None, None) for n in reversed(names[:9])]
    btn = [(f"{nick(n)}{f' {have[n][0]:,}개' if have[n][0] > 1 else ''} {_tag(sell_value(n, have[n][0], mk))}", f"x.{ORDER.index(n)}") for n in names]
    if len(names) > 1:
        btn.append(("💸 전부 팔기", "x.all"))
    return (board_png, ("팔기", f"전부 팔면 {short(total)}", tiles, None)), cap, _kb(user.id, btn, [("↩️ 상점", "store")])


def view_sell_confirm(chat, user, name):
    """name='*' 이면 가진 것 전부."""
    have, mk = owned(chat, user.id), market()[0]
    if name == "*":
        names = sorted(have, key=lambda n: -ITEMS[n]["price"])
        total = sum(sell_value(n, have[n][0], mk) for n in names)
        cap = (f"⚠️ {G.mention(user)} 님, 부동산·자동차·명품을 <b>전부</b> 팔까요?\n" + " · ".join(f"{n} {have[n][0]:,}" for n in names)
               + f"\n💵 받는 포인트 <b>{G.fmt(total)}</b>\n<i>주식은 안 팔려요 · 되돌릴 수 없어요</i>")
        tiles = [(n, sell_value(n, have[n][0], mk), have[n][0], None, None) for n in reversed(names[:9])]
        return (board_png, ("전부 팔기", f"받는 포인트 {short(total)}", tiles, None)), cap, _kb(user.id, [("✅ 전부 팔기", "ya"), ("↩️ 안 팔래요", "v")])
    qty, one = have[name][0], sell_value(name, 1, mk)
    cap = (f"⚠️ {G.mention(user)} 님, <b>{name}</b> 팔까요? (보유 {qty:,}개)\n💵 1개 <b>{G.fmt(one)}</b>"
           + (f"\n💵 {qty:,}개 전부 <b>{G.fmt(sell_value(name, qty, mk))}</b>" if qty > 1 else "")
           + f"\n<i>{'지금 시세' if ITEMS[name]['estate'] else '정가'}의 {SELL[ITEMS[name]['cat']]}% · 되돌릴 수 없어요</i>")
    btn = [("✅ 1개 팔기", "y1")] + ([(f"✅ {qty:,}개 전부 팔기", "ya")] if qty > 1 else []) + [("↩️ 안 팔래요", "v")]
    return (item_png, (name, one, "되파는 값 (1개)")), cap, _kb(user.id, btn)


def do_sell_all(chat, user) -> str:
    before, have = G.balance(chat, user), owned(chat, user.id)
    if not have:
        return "📭 팔 물건이 없어요."
    items = []
    for n, (q, _) in have.items():
        if do_sell(chat, user, n, q).startswith("🤝"):
            items += _sale[(chat, user.id)]
    _sale[(chat, user.id)] = items
    bal = G.balance(chat, user)
    return (f"🤝 {G.mention(user)} 님이 <b>전부 판매</b>\n" + " · ".join(f"{n} {q:,}" for n, (q, _) in have.items())
            + f"\n💵 +{G.fmt(bal - before)}\n💰 지갑 <b>{G.fmt(bal)}</b>")


def stock_kb(chat, user):
    """내주식 아래 종목별 팔기 버튼."""
    names = list(G.STOCK_START)
    rows = [r[0] for r in G.db.execute("SELECT name FROM holdings WHERE chat_id=? AND user_id=? AND qty>0", (chat, user.id))]
    return _kb(user.id, [(f"💸 {n} 팔기", f"k.{names.index(n)}") for n in rows if n in names])


async def _stock_button(q, act, key) -> None:
    user, msg, chat = q.from_user, q.message, q.message.chat_id
    if act in ("ka", "kh"):
        name = _sellc.pop(key, "")
        if not name.startswith("주식:"):
            await q.answer("이미 처리됐어요. 다시 골라 주세요.")
            return
        name = name[3:]
        row = G.db.execute("SELECT qty FROM holdings WHERE chat_id=? AND user_id=? AND name=?", (chat, user.id, name)).fetchone()
        have = row[0] if row else 0
        await q.answer("파는 중 💸")
        await G.do_trade(msg, user, "매도", name, str(have if act == "ka" else have // 2))
        text, kb = G.portfolio_view(chat, user)
    elif act == "k":
        _sellc.pop(key, None)
        await q.answer()
        text, kb = G.portfolio_view(chat, user)
    else:
        i, names = act[2:], list(G.STOCK_START)
        name = names[int(i)] if i.isdigit() and int(i) < len(names) else ""
        G._tick_stocks()
        row = G.db.execute("SELECT h.qty, h.cost, s.price FROM holdings h JOIN stocks s ON s.name=h.name "
                           "WHERE h.chat_id=? AND h.user_id=? AND h.name=?", (chat, user.id, name)).fetchone()
        if not row:
            await q.answer("이미 다 팔았어요.")
            return
        await q.answer()
        n, c, p = row
        _sellc[key] = "주식:" + name
        text = (f"⚠️ {G.mention(user)} 님, <b>{name}</b> 팔까요?\n보유 {n:,}주 × {G.fmt(p)} = <b>{G.fmt(n * p)}</b> {G._pct(n * p, c)}\n"
                "<i>5분마다 값이 바뀌어요 · 누르는 순간의 시세로 팔려요</i>")
        kb = _kb(user.id, [("✅ 전부 팔기", "ka")] + ([("✅ 절반만 팔기", "kh")] if n > 1 else []) + [("↩️ 안 팔래요", "k")])
    try:
        await q.edit_message_text(G.prem_fn(text), parse_mode="HTML", reply_markup=kb)
    except Exception as e:
        if "not modified" not in str(e):
            G._glog.warning("stock edit failed: %r", e)


async def sale_show(msg, chat, user, text, items):
    """판매 영상. items = [(이름, 개수, 받은 돈)]"""
    who, total = fx_misc.clean(user.full_name), sum(x[2] for x in items)
    best = max(items, key=lambda x: x[2])
    foot = f"{best[0]} {best[1]:,}개 판매" if len(items) == 1 else f"{best[0]} 등 {len(items)}종 판매"
    await G.clip(msg, ("sale", who, foot, total), fx_misc.money, (f"{who}님의 판매", total, foot, best[0], "SOLD"), text)


async def rent_show(msg, chat, user):
    have = [n for n in owned(chat, user.id) if ITEMS[n]["estate"]]
    before = G.balance(chat, user)
    text = do_rent(chat, user)
    got = G.balance(chat, user) - before
    if got <= 0:
        await G.say(msg, text)
        return
    who, best = fx_misc.clean(user.full_name), max(have, key=lambda n: ITEMS[n]["price"])
    await G.clip(msg, ("rent", who, got), fx_misc.money, (f"{who}님의 월세", got, "월세 들어왔습니다", best), text)


async def rank_show(msg, chat):
    text = rank_text(chat)
    top = _rank_top.get(chat)
    if top:
        await G.clip(msg, ("rank3d", top), fx_misc.podium, ("재산 랭킹", top), text)
    else:
        await G.say(msg, text)


def do_rent(chat, user) -> str:
    G.balance(chat, user)
    have = {i: v for i, v in owned(chat, user.id).items() if ITEMS[i]["estate"]}
    if not have:
        return "🏠 부동산이 있어야 월세가 들어와요. 먼저 하나 골라 보세요!"
    got = _collect(chat, user.id)
    G.db.commit()
    hourly = sum(int(ITEMS[i]["price"] * RENT_PER_HOUR) * q for i, (q, _) in have.items())
    import salary
    up, hourly = salary.rent_bonus(chat, user.id), with_bonus(chat, user.id, hourly)
    more = f" (레벨 혜택 +{up}% 포함)" if up else ""
    if not got:
        return f"⏳ 아직 쌓인 월세가 없어요. (1시간에 {G.fmt(hourly)}{more})"
    return (f"💵 {G.mention(user)} 님 월세 <b>+{G.fmt(got)}</b>\n1시간마다 {G.fmt(hourly)}{more} · 최대 24시간치까지 쌓여요\n"
            f"💰 지갑 <b>{G.fmt(G.balance(chat, user))}</b>")


def assets_text(chat, who) -> str:
    bal, have, mk = G.balance(chat, who), owned(chat, who.id), market()[0]
    G._tick_stocks()
    stock = sum(q * p for q, p in G.db.execute("SELECT h.qty, s.price FROM holdings h JOIN stocks s ON s.name=h.name "
                         "WHERE h.chat_id=? AND h.user_id=?", (chat, who.id)))
    out, total = [f"👑 <b>{G.mention(who)} 님 재산</b>", f"💰 지갑 <b>{G.fmt(bal)}</b>"], bal + stock
    if stock:
        out.append(f"📈 주식 <b>{G.fmt(stock)}</b>")
    for cat, icon in (("부동산", "🏠"), ("자동차", "🚗"), ("명품관", "💎")):
        mine = [(i, have[i][0]) for i in ORDER if i in have and ITEMS[i]["cat"] == cat]
        if mine:
            v = sum(price_of(i, mk) * q for i, q in mine)
            total += v
            out.append(f"{icon} {'명품' if cat == '명품관' else cat} <b>{short(v)}</b>\n     " + " · ".join(f"{i} {q:,}" for i, q in mine))
    return "\n".join(out) + f"\n\n총 재산 <b>{G.fmt(total)}</b>"


def credits_text(work=False) -> str:
    try:
        with open(os.path.join(PHOTO_DIR, "credits.json"), encoding="utf-8") as f:
            cr = json.load(f)
    except OSError:
        return "사진 출처 파일이 없어요."
    head = "상점 사진 출처</b> (위키미디어 공용 · 크기 조절 · 일부 배경 바꿈 · 신의 영역은 만화풍으로 고침 · 공룡은 배경을 새로 그리고 움직이게 고침 · 공룡 1인칭 영상은 사진들을 합쳐 움직이게 고침 · 탈것 1인칭 영상은 자르고 빠르기·색을 고침, 원본과 같은 조건)"
    if work:
        import fx_work
        cr = fx_work.credits()
        head = "일터 사진 출처</b> (위키미디어 공용·플리커 · 배경 지우고 크기·밝기 조절)"
    return (f"📷 <b>{head}\n<blockquote expandable>"
            + "\n".join(f'{n}: <a href="{html.escape(c["page"])}">{html.escape(c["author"] or "작가 미상")}</a> · {html.escape(c["lic"])}'
                        for n, c in cr.items()) + "</blockquote>")


# ---------------------------------------------------------------- 명령 · 버튼
def _target(msg, user):
    r = msg.reply_to_message
    return r.from_user if r and r.from_user and not r.from_user.is_bot else user


async def _send(msg, view):
    (fn, args), cap, kb = view
    at = Fast(msg, "🛍 여는 중…")
    try:
        img = await asyncio.to_thread(fn, *args)
        return await at.reply_photo(img, caption=G.prem_fn(cap), parse_mode="HTML", reply_markup=kb)
    except Exception as e:
        G._glog.warning("shop photo failed: %r", e)
        await at.fail(cap)


async def on_button(update, context) -> None:
    q = update.callback_query
    try:
        _, uid, act = q.data.split(":", 2)
    except ValueError:
        await q.answer()
        return
    user, msg = q.from_user, q.message
    chat, key = msg.chat_id, (msg.chat_id, msg.message_id)
    if str(user.id) != uid:
        await q.answer("다른 분 화면이에요. .부동산 이나 .명품관 을 직접 쳐 보세요!", show_alert=True)
        return
    if act in ("k", "ka", "kh") or act.startswith("k."):
        await _stock_button(q, act, key)
        return
    sold = None
    if act in ("y1", "ya"):
        name = _sellc.pop(key, None)
        if not name or name.startswith("주식:"):
            await q.answer("이미 처리됐어요. 다시 골라 주세요.")
            return
        sold = do_sell_all(chat, user) if name == "*" else do_sell(chat, user, name, owned(chat, user.id).get(name, (0, 0))[0] if act == "ya" else 1)
        sale = list(_sale.get((chat, user.id), []))
        await q.answer("판매 완료 💸" if sold.startswith("🤝") else "팔 물건이 없어요")
        view = view_sell(chat, user, sold)
    elif act == "ok":
        name = _confirm.pop(key, None)
        if not name:
            await q.answer("이미 처리됐어요. 다시 골라 주세요.")
            return
        ok, cap, p = do_buy(chat, user, name, 1)
        await q.answer("구매 완료! 🎊" if ok else "살 수 없어요", show_alert=False)
        view = (item_png, (name, p, "구매 완료" if ok else "구매 실패")), cap, _kb(user.id, (), NAV_ESTATE if ITEMS[name]["estate"] else ([("🏁 주차하기", "park")] if ok and ITEMS[name]["cat"] == "자동차" else _dock_nav([name]) if ok and name in DOCKS else []) + NAV_LUX)
    elif act == "rent":
        await q.answer("💵")
        await rent_show(msg, chat, user)
        return
    elif act == "park":
        await q.answer("차고 문 여는 중 🚗")
        await park(msg, chat, user)
        return
    elif act.startswith("dock.") and act[5:] in DOCKS:
        await q.answer("잠시만요 · 들어오는 중 " + DOCKS[act[5:]][3])
        await dock(msg, chat, user, act[5:])
        return
    elif act == "wall" or (act.startswith("w.") and act[2:].isdigit() and int(act[2:]) < len(ORDER)):
        await q.answer("영상 만드는 중 🎬")
        await show_item(msg, chat, user, None if act == "wall" else ORDER[int(act[2:])])
        return
    elif act == "rank":
        await q.answer()
        await rank_show(msg, chat)
        return
    else:
        await q.answer()
        k, _, v = act.partition(".")
        _confirm.pop(key, None)
        _sellc.pop(key, None)
        if k == "store":
            view = view_store(chat, user)
        elif k == "v":
            view = view_sell(chat, user)
        elif k == "x":
            have = owned(chat, user.id)
            name = "*" if v == "all" else ORDER[int(v)] if v.isdigit() and int(v) < len(ORDER) else ""
            if (name == "*" and have) or name in have:
                view = view_sell_confirm(chat, user, name)
                _sellc[key] = name
            else:
                view = view_sell(chat, user)
        elif k == "s" and v in SHELVES:
            view = view_shelf(chat, user, v)
        elif k == "m" and v in NAMES:
            view = view_mine(chat, user, v)
        elif k == "b" and v.isdigit() and int(v) < len(ORDER):
            view = view_confirm(chat, user, ORDER[int(v)])
            _confirm[key] = ORDER[int(v)]
        else:
            return
    (fn, args), cap, kb = view
    turn = _turn[key] = _turn.get(key, 0) + 1
    img = await asyncio.to_thread(fn, *args)
    async def show():  # 도배 제한으로 기다리는 사이 다른 버튼을 눌렀으면 새 화면에 맡김
        if _turn.get(key) == turn:
            await q.edit_message_media(InputMediaPhoto(img, caption=G.prem_fn(cap), parse_mode="HTML"), reply_markup=kb)
    try:
        await fast.patient(show)
    except Exception as e:
        if "not modified" in str(e):
            return
        G._glog.warning("shop edit failed: %r", e)
        if act == "ok":  # 샀는데 화면만 못 바꾼 경우 결과는 꼭 알림
            await G.say(msg, cap)
        elif sold:
            await G.say(msg, sold)
        return
    if sold and sold.startswith("🤝") and sale:
        await sale_show(msg, chat, user, sold, sale)
    if act != "ok" or not ok:
        return
    plan = _video_plan(chat, user, name)  # 산 직후: 사진이 영상으로 바뀜
    try:
        media = await _make(plan)
        if _turn.get(key) != turn:  # 그새 다른 화면으로 넘어감
            return
        r = await q.edit_message_media(InputMediaAnimation(io.BytesIO(media) if isinstance(media, bytes) else media, caption=G.prem_fn(cap), parse_mode="HTML",
                                                           width=fx_park.W, height=fx_park.H, filename="show.mp4"), reply_markup=kb)
        if getattr(r, "animation", None):
            _parked[plan[2]] = r.animation.file_id
    except Exception as e:  # 구매 결과 사진은 이미 보이므로 영상만 포기
        _parked.pop(plan[2], None)
        G._glog.warning("shop video failed: %r", e)


async def handle(msg, user, t) -> bool:
    """상점 명령이면 처리하고 True. t = 띄어 쓴 단어 목록."""
    t = [SIDE_SYN.get(x, x) for x in (["신의영역"] + t[2:] if t[:2] == ["신의", "영역"] else ["공룡시대"] + t[2:] if t[:2] == ["공룡", "시대"] else t)]
    if len(t) == 2 and ("".join(t) in RANK_WORDS or "".join(t) in DOCK_WORDS):   # '재산 순위', '요트 정박'
        t = ["".join(t)]
    w, chat = t[0], msg.chat_id
    dk = DOCK_WORDS.get(w) if len(t) == 1 else ALIAS.get(t[1].lower()) if len(t) == 2 and w in PARK_WORDS + ("정박", "항구", "착륙", "격납고", "입고") else None
    if dk in DOCKS:
        await dock(msg, chat, _target(msg, user) if len(t) == 1 else user, dk, only=len(t) == 2)
        return True
    if w in PARK_WORDS and len(t) <= 2:
        only = ALIAS.get(t[1].lower()) if len(t) == 2 else None
        if len(t) == 1 or (only and ITEMS[only]["cat"] == "자동차"):
            await park(msg, chat, _target(msg, user) if len(t) == 1 else user, only)
        else:
            await G.say(msg, "🚗 차 이름을 확인해 주세요. 예) <b>.주차 롤스로이스</b>")
        return True
    if len(t) == 1:
        if w in STORE_WORDS:
            await _send(msg, view_store(chat, user))
            return True
        if w in CAT_ALIAS:
            await _send(msg, view_mine(chat, _target(msg, user), CAT_ALIAS[w], user))
            return True
        if w in SHELF_ALIAS:
            await _send(msg, view_shelf(chat, user, SHELF_ALIAS[w]))
            return True
        if w in ("월세", "월세받기"):
            await rent_show(msg, chat, user)
            return True
        if w in RANK_WORDS:
            await rank_show(msg, chat)
            return True
        text = (assets_text(chat, _target(msg, user)) if w in ("재산", "내재산", "자산", "내자산") else
                credits_text() if w == "사진출처" else None)
        if text:
            await G.say(msg, text)
            if w == "사진출처":
                await G.say(msg, credits_text(True))
            return True
    if w in ("재입고", "입고하기", "재고추가"):
        if user.id != OWNER_ID:
            await G.say(msg, "📦 재입고는 방장만 할 수 있어요.")
            return True
        rest = t[1:]
        m = re.fullmatch(r"(\d{1,4})(개|대|채)?", rest[-1]) if rest else None
        q, rest = (int(m[1]), rest[:-1]) if m else (None, rest)
        word = "".join(rest)
        only = ALIAS.get(word.lower()) or BUY_ALIAS.get(word)
        if word and not only or q == 0 or q and not only:
            await G.say(msg, "📦 이렇게 써 주세요.\n<b>.재입고</b> 품절된 것 전부 · <b>.재입고 요트</b> · <b>.재입고 요트 3</b>")
            return True
        await G.say(msg, restock(chat, only, q))
        return True
    if "".join(t) in POWER_WORDS:
        await power(msg, chat, user)
        return True
    if "".join(t) in ROAR_WORDS:
        await roar(msg, chat, user)
        return True
    if len(t) <= 2 and ("".join(t) in RIDE_WORDS or w in RIDE_WORDS or t[-1] == "탑승"):
        word = "" if "".join(t) in RIDE_WORDS else t[1] if w in RIDE_WORDS else w
        name = ALIAS.get(word.lower())
        if word and not name:
            await G.say(msg, "🏍 이름을 확인해 주세요. 예) <b>.탑승 할리</b> · <b>.탑승 요트</b> · <b>.탑승 랩터</b> · 그냥 <b>.탑승</b> 도 돼요")
        else:
            await ride(msg, chat, user, name)
        return True
    if w in ("자랑", "영상", "보기", "컬렉션") and len(t) <= 3 or t in (["발사"], ["로켓", "발사"], ["로켓발사"]):
        word = "로켓" if "발사" in "".join(t) else "".join(t[1:])
        only = ALIAS.get(word.lower()) or BUY_ALIAS.get(word)
        if word and not only:
            if w != "자랑":
                return False
            await G.say(msg, "🎬 그런 물건은 없어요. 이름을 정확히 써 주세요.\n예) <b>.자랑 로켓</b> · 전부 보려면 <b>.자랑</b> · 내 물건 목록은 <b>.내재산</b>")
            return True
        await show_item(msg, chat, user if word else _target(msg, user), only)
        return True
    if t == ["매도"]:
        await G.do_portfolio(msg, user)
        return True
    if w in ("판매", "팔기") and (len(t) == 1 or (len(t) == 2 and t[1] in ALL_WORDS)):
        await _send(msg, view_sell(chat, user))
        return True
    if len(t) == 1 and w.lower() in ALIAS:  # '.경기장' 처럼 이름만 치면 구매 확인 화면
        name = ALIAS[w.lower()]
        m = await _send(msg, view_confirm(chat, user, name))
        if m:
            _confirm[(m.chat_id, m.message_id)] = name
        return True
    if w in CAT_ALIAS:
        t = t[1:]
    side = next((x for x in t if x in ("구매", "판매", "사기", "팔기")), None)
    if not side:
        return False
    rest = [x for x in t if x != side]
    side = {"사기": "구매", "팔기": "판매"}.get(side, side)
    qty_tok = rest.pop() if len(rest) > 1 and (rest[-1] in ALL_WORDS or re.fullmatch(r"\d{1,6}(개|채|대)?", rest[-1])) else None
    name = (ALIAS.get("".join(rest).lower()) or BUY_ALIAS.get("".join(rest)))
    if name:
        if side == "판매":
            have = owned(chat, user.id).get(name, (0, 0))[0]
            text = do_sell(chat, user, name, have if qty_tok in ALL_WORDS else int(re.sub(r"\D", "", qty_tok or "1")))
            if text.startswith("🤝"):
                await sale_show(msg, chat, user, text, _sale[(chat, user.id)])
            else:
                await G.say(msg, text)
            return True
        if qty_tok in ALL_WORDS:
            left = left_of(chat, name)
            qty = max(1, G.balance(chat, user) // price_of(name))
            qty = min(qty, left) if left else qty
        else:
            qty = int(re.sub(r"\D", "", qty_tok or "1"))
        ok, cap, p = do_buy(chat, user, name, qty)
        if ok:
            if ITEMS[name]["cat"] == "자동차":
                _park_at.pop((chat, user.id, name), None)
                await park(msg, chat, user, name, cap)
                return True
            if name in DOCKS:
                _park_at.pop((chat, user.id, DOCKS[name][1], ""), None)
                await dock(msg, chat, user, name, cap)
                return True
            _park_at.pop((chat, user.id, name), None)
            await show_item(msg, chat, user, name, cap)
        else:
            await G.say(msg, cap)
        return True
    if t[0] in ("구매", "판매", "사기", "팔기"):
        await G.say(msg, "🛍 물건 이름을 확인해 주세요. 예) <b>.구매 롤렉스</b>\n<b>.부동산</b> · <b>.자동차</b> · <b>.명품관</b> 에서 볼 수 있어요.")
        return True
    return False  # '.번개 구매 100만' 같은 게임 명령은 그대로 넘김
