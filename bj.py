"""블랙잭: .블랙잭 1000 → 버튼으로 히트/스탠드/더블. 딜러는 소프트 17에서 멈춤, 블랙잭 3:2."""
import asyncio
import io
import json
import logging
import math
import random
import time

from PIL import Image, ImageDraw, ImageFilter
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, InputMediaAnimation, InputMediaPhoto

import farm
import fx
import fx_bac as X
import games as G
from fx import GOLD, SANS, SERIF, back_out, ease_out, font, ko, prog

log = logging.getLogger("jejubot")
RANKS = ["A", "2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K"]
SUITS = ["♠", "♥", "♦", "♣"]
TIMEOUT = 90  # 이 시간 동안 안 누르면 자동 스탠드
W, TH = 960, 640
H = TH + fx.FOOT_H
DEALER_Y, PLAYER_Y = 205, 455
_locks: dict = {}


# ---------------------------------------------------------------- 규칙
def draw_card():
    return [random.choice(RANKS), random.choice(SUITS)]


def total(cards):
    t, aces = 0, 0
    for r, _ in cards:
        if r == "A":
            t, aces = t + 11, aces + 1
        elif r in ("J", "Q", "K"):
            t += 10
        else:
            t += int(r)
    while t > 21 and aces:
        t, aces = t - 10, aces - 1
    return t, aces > 0  # (점수, 소프트인지)


def is_bj(cards):
    return len(cards) == 2 and total(cards)[0] == 21


def label(cards):
    t, soft = total(cards)
    if is_bj(cards):
        return "BJ"
    return f"{t - 10}/{t}" if soft and t < 21 else str(t)


# ---------------------------------------------------------------- 그림
_static = {}


def _bg():
    if "bg" in _static:
        return _static["bg"]
    bg = fx.radial_bg(W, TH, (22, 112, 70), (3, 34, 20), cy=TH * 0.45, seed=9).convert("RGBA")
    d = ImageDraw.Draw(bg)
    d.rounded_rectangle((-60, -60, W + 60, TH + 6), 80, outline=(64, 36, 16), width=58)
    d.rounded_rectangle((6, -20, W - 7, TH - 6), 50, outline=GOLD, width=3)
    lay = Image.new("RGBA", (W, TH), (0, 0, 0, 0))
    ld = ImageDraw.Draw(lay)
    ld.arc((W / 2 - 520, 40, W / 2 + 520, 760), 200, 340, fill=(236, 200, 110, 170), width=3)
    ld.text((W / 2, 318), "BLACKJACK PAYS 3 TO 2", font=font(SERIF, 28), fill=(236, 200, 110, 215), anchor="mm")
    ld.text((W / 2, 347), "Dealer must stand on all 17s", font=font(SERIF, 15), fill=(236, 220, 180, 160), anchor="mm")
    ld.text((40, 44), "JEJU", font=font(SERIF, 26), fill=(236, 200, 110, 220), anchor="lm")
    ld.text((40, 74), "BLACKJACK", font=font(SERIF, 18), fill=(236, 200, 110, 170), anchor="lm")
    bg.paste(lay, (0, 0), lay)
    dl = X._dealer_img().resize((96, 96), Image.LANCZOS)
    sh, pad = fx.shadow(dl, 8, (0, 6), 170)
    bg.paste(sh, (W - 140 - pad, 26 - pad), sh)
    plate = fx.gradient_box(140, 28, (40, 30, 20), (15, 10, 6), radius=12, outline=GOLD, width=2)
    ImageDraw.Draw(plate).text((70, 14), "DEALER · 수빈", font=ko(15), fill=(255, 230, 170), anchor="mm")
    bg.paste(plate, (W - 162, 122), plate)
    _static["bg"] = bg
    return bg


def _badge(text, col):
    key = ("badge", text, col)
    if key not in _static:
        f = font(SANS, 30)
        tw = int(ImageDraw.Draw(Image.new("RGBA", (1, 1))).textlength(text, font=f))
        w = max(64, tw + 30)
        b = Image.new("RGBA", (w, 50), (0, 0, 0, 0))
        d = ImageDraw.Draw(b)
        d.rounded_rectangle((1, 1, w - 2, 48), 24, fill=(8, 20, 14, 235), outline=col, width=4)
        d.text((w / 2, 26), text, font=f, fill=(255, 255, 255), anchor="mm")
        _static[key] = b
    return _static[key]


def _hand_xy(n, i, y):
    gap = 98 if n <= 4 else max(50, 360 // (n - 1))
    x0 = W / 2 - gap * (n - 1) / 2
    return x0 + i * gap, y


def _draw_hand(fr, cards, y, hidden=False, appear=None):
    """appear: [(진행 0~1)] 카드별 날아오는 정도 (None 이면 다 놓임)."""
    n = len(cards)
    for i, c in enumerate(cards):
        tx, ty = _hand_xy(n, i, y)
        k = 1.0 if appear is None else appear[i]
        if k <= 0:
            continue
        kk = ease_out(k)
        x = X.SHOE[0] + (tx - X.SHOE[0]) * kk if False else (W - 120) + (tx - (W - 120)) * kk
        yy = 60 + (ty - 60) * kk
        img = X._back() if (hidden and i == 1) else X._card(*c)
        X._place_card(fr, img, x, yy, (1 - kk) * 35, 0)


def _banner(text, sub, cols):
    key = ("ban", text, sub)
    if key not in _static:
        b = fx.gradient_box(500, 116, cols[0], cols[1], radius=28, outline=GOLD, width=4)
        d = ImageDraw.Draw(b)
        d.text((250, 42), text, font=font(SERIF, 40), fill=(255, 246, 225), anchor="mm")
        d.text((250, 88), sub, font=ko(26), fill=(255, 255, 255), anchor="mm")
        _static[key], _ = fx.shadow(b, 12, (0, 10), 200)
    return _static[key]


RESULT_STYLE = {
    "bj": ("BLACKJACK!", "블랙잭 · x2.5", ((240, 190, 60), (130, 80, 10))),
    "win": ("YOU WIN", "승리", ((60, 170, 90), (15, 80, 35))),
    "dbust": ("DEALER BUST", "딜러 버스트 · 승리", ((60, 170, 90), (15, 80, 35))),
    "push": ("PUSH", "무승부 · 원금 반환", ((120, 120, 130), (50, 50, 60))),
    "lose": ("DEALER WINS", "패배", ((200, 55, 65), (100, 12, 22))),
    "bust": ("BUST", "버스트 · 패배", ((200, 55, 65), (100, 12, 22))),
}


HAND_RES = {"bj": ("BLACKJACK", (255, 210, 80)), "win": ("WIN", (120, 230, 140)), "dbust": ("WIN", (120, 230, 140)),
            "push": ("PUSH", (210, 210, 210)), "lose": ("LOSE", (255, 120, 120)), "bust": ("BUST", (255, 120, 120))}
CARD_VAL = {"J": 10, "Q": 10, "K": 10, "A": 11}


def normalize(st):
    """예전 한 손 저장 형식도 읽게."""
    if "hands" not in st:
        st["hands"] = [{"c": st.pop("p"), "bet": st.get("bet", st["base"]), "dbl": st.pop("doubled", False), "done": False}]
        st["cur"] = 0
    return st


def hand_bet_total(st):
    return sum(h["bet"] for h in st["hands"])


def _hand_layout(n):
    spacing = {1: 0, 2: 400, 3: 290, 4: 222}[n]
    xs = [W / 2 + (i - (n - 1) / 2) * spacing for i in range(n)]
    scale = {1: 1.0, 2: 0.86}.get(n, 0.78)
    return xs, scale


FLY, FLIP = 0.40, 0.20  # 카드가 날아오는 시간, 뒤집히는 시간
SHOE = (W - 120, 60)


def _fly(now, start):
    """0~1 날아오는 중 · 1~2 뒤집는 중 · 2 놓임"""
    return prog(now, start, FLY) + prog(now, start + FLY, FLIP)


def _cards_at(fr, cards, cx, y, scale, hidden=False, appear=None, gap=None):
    """appear: 카드별 _fly 값. 새 카드가 오면 먼저 깔린 카드가 자리를 비켜 줌."""
    n = len(cards)
    fixed = gap

    def spots(m):
        g = fixed or (98 if m <= 4 else max(50, 360 // (m - 1)))
        return [cx - g * (m - 1) / 2 + i * g for i in range(m)]
    new, old = spots(n), None
    if appear is not None and n > 2 and appear[-1] < 1:
        old, sl = spots(n - 1), ease_out(min(1.0, appear[-1] * 1.4))
    pos = []
    for i, c in enumerate(cards):
        tx = new[i] if old is None or i >= n - 1 else old[i] + (new[i] - old[i]) * sl
        pos.append(tx)
        k = 2.0 if appear is None else appear[i]
        if k <= 0:
            continue
        back = hidden and i == 1
        img = X._card(*c) if k >= 1.5 and not back else X._back()
        if scale != 1.0:
            img = img.resize((int(img.width * scale), int(img.height * scale)), Image.LANCZOS)
        if k < 1:  # 슈욱: 휘어 날아오며 돌고, 뒤에 잔상이 남음
            for j, a in ((3, 0.16), (2, 0.28), (1, 0.45), (0, 1.0)):
                kk = ease_out(max(0.0, k - j * 0.07))
                x = SHOE[0] + (tx - SHOE[0]) * kk
                yy = SHOE[1] + (y - SHOE[1]) * kk - 70 * math.sin(math.pi * kk)
                g = img
                if a < 1:
                    if k - j * 0.07 <= 0:
                        continue
                    g = img.copy()
                    g.putalpha(img.getchannel("A").point(lambda v, a=a: int(v * a)))
                    g = g.rotate((1 - kk) * 300, Image.BILINEAR, expand=True)
                    fr.paste(g, (int(x - g.width / 2), int(yy - g.height / 2)), g)
                else:
                    X._place_card(fr, g, x, yy, (1 - kk) * 300, 1 - kk)
        elif k < 2 and not back:  # 도착해서 뒤집힘
            w = max(0.04, abs(math.cos(math.pi * (k - 1))))
            X._place_card(fr, img.resize((max(2, int(img.width * w)), img.height), Image.BILINEAR), tx, y, 0, math.sin(math.pi * (k - 1)) * 0.4)
        else:
            X._place_card(fr, img, tx, y, 0, 0)
    return pos


def _frame(st, hidden, appear_d=None, t_res=None, footer_res=None, k_res=0.0, hand_res=None, banner=None, appear_h=None):
    st = normalize(st)
    fr = _bg().copy()
    d = ImageDraw.Draw(fr)
    d.text((W / 2, DEALER_Y - 118), "DEALER", font=font(SERIF, 20), fill=(236, 220, 180), anchor="mm")
    pos = _cards_at(fr, st["d"], W / 2, DEALER_Y, 1.0, hidden, appear_d)
    dv = [c for i, c in enumerate(st["d"]) if (appear_d is None or appear_d[i] >= 1.5)]
    if hidden:
        dv = dv[:1]
    if dv:
        fx.paste_center(fr, _badge(label(dv), (235, 80, 90)), pos[-1] + 110, DEALER_Y)
    hands = st["hands"]
    n = len(hands)
    xs, scale = _hand_layout(n)
    playing = t_res is None and footer_res is None and hidden
    py = PLAYER_Y if n == 1 else 440
    for i, h in enumerate(hands):
        cx = xs[i]
        gap = 98 if n == 1 else (44 if n == 2 else 30)
        if playing and n > 1 and i == st["cur"]:  # 지금 하는 손 빛내기
            wdt = (118 * scale + gap * (len(h["c"]) - 1)) / 2 + 22
            gl = Image.new("RGBA", (W, TH), (0, 0, 0, 0))
            ImageDraw.Draw(gl).rounded_rectangle((cx - wdt, py - 95 * scale - 14, cx + wdt, py + 95 * scale + 14),
                                                 22, outline=GOLD + (255,), width=8)
            gl = gl.filter(ImageFilter.GaussianBlur(7))
            fr.paste(gl, (0, 0), gl)
        ap = appear_h.get(i) if appear_h else None
        cpos = _cards_at(fr, h["c"], cx, py, scale, gap=gap if n > 1 else None, appear=ap)
        seen = h["c"] if ap is None else [c for c, k in zip(h["c"], ap) if k >= 1.5]  # 뒤집힌 카드만 점수에 셈
        if not seen:
            continue
        t = total(seen)[0]
        col = (90, 160, 255) if t <= 21 else (235, 80, 90)
        txt = (label(seen) if n == 1 or len(seen) != 2 or t != 21 else "21") if t <= 21 else str(t)
        if n == 1:
            fx.paste_center(fr, _badge(txt, col), cpos[-1] + 110, PLAYER_Y)
        else:
            fx.paste_center(fr, _badge(txt, col), cx, py + 83 * scale + 30)
            if hand_res and k_res > 0:  # 손마다 결과
                word, rc = HAND_RES[hand_res[i]]
                fx.glow_text(fr, (cx, py + 83 * scale + 66), word, font(SERIF, 24), rc, glow=(0, 0, 0), radius=6)
            else:
                tag = (f"{G.fmt(h['bet'])}") + (" · DOUBLE" if h.get("dbl") else "")
                d.text((cx, py + 83 * scale + 64), tag, font=ko(16), fill=(255, 230, 160), anchor="mm")
    if n == 1:
        fx.paste_center(fr, X._stack(hands[0]["bet"]), 150, PLAYER_Y + 20)
        if hands[0].get("dbl"):
            d.text((150, PLAYER_Y + 92), "DOUBLE", font=font(SERIF, 18), fill=GOLD, anchor="mm")
        d.text((W / 2, PLAYER_Y + 118), st["name"][:12], font=ko(20), fill=(236, 220, 180), anchor="mm")
    if banner is not None and k_res > 0:
        dim = Image.new("RGBA", (W, TH), (0, 0, 0, int(80 * ease_out(k_res))))
        fr.paste(dim, (0, 0), dim)
        txt, sub, cols = banner
        fx.paste_center(fr, _banner(txt, sub, cols), W / 2, 330, scale=max(0.05, back_out(k_res)))
    out = Image.new("RGBA", (W, H))
    out.paste(fr, (0, 0))
    foot = Image.new("RGBA", (W, fx.FOOT_H))
    top = f"{st['name'][:10]} · 블랙잭 · 베팅 {G.fmt(hand_bet_total(st))}"
    if footer_res:
        fx.draw_footer(foot, top, footer_res, k_res)
    else:
        extra = f"   ·   {st['cur'] + 1}번째 손" if n > 1 else "   ·   히트 / 스탠드 / 더블"
        fx.draw_footer(foot, top + extra)
    out.paste(foot, (0, TH))
    return out


def still_png(st, hidden=True) -> bytes:
    buf = io.BytesIO()
    _frame(st, hidden).convert("RGB").save(buf, "JPEG", quality=92)
    return buf.getvalue()


def deal_video(st, new=None) -> bytes:
    """카드가 한 장씩 날아와 깔림. new = 새로 받은 [(손 번호, 몇 번째 카드)], None 이면 첫 네 장."""
    first = new is None
    seq = [(0, 0), ("d", 0), (0, 1), ("d", 1)] if first else new
    start = {c: 0.15 + i * 0.38 for i, c in enumerate(seq)}
    end = max(start.values()) + FLY + FLIP + 0.15 if start else 0.3  # 새 카드 없이 다음 손으로만 넘어갈 때

    def frames():
        for f in range(int(end * fx.FPS) + 1):
            now = f / fx.FPS
            ah = {i: [_fly(now, start[(i, j)]) if (i, j) in start else 2.0 for j in range(len(h["c"]))] for i, h in enumerate(st["hands"])}
            yield _frame(st, True, appear_d=[_fly(now, start[("d", j)]) for j in range(2)] if first else None, appear_h=ah)
    return fx.encode(frames(), W, H, hold=40)


def final_video(st, banner, hand_res, footer_res, n_dealer_before, new=None) -> bytes:
    """(방금 받은 카드 날아옴 →) 구멍 카드 뒤집기 → 딜러 추가 카드 → 결과 배너."""
    nd = len(st["d"])
    came = {c: 0.15 + i * 0.38 for i, c in enumerate(new or [])}
    t = 0.3 + (max(came.values()) + FLY + FLIP + 0.1 if came else 0)
    flip_t = t
    t += 0.6
    draw_t = []
    for _ in range(nd - n_dealer_before):
        draw_t.append(t)
        t += 0.75
    t_res = t + 0.1
    t_end = t_res + 2.4
    parts = fx.confetti(90, W, TH, seed=random.random()) if footer_res[2] else None

    def frames():
        for f in range(int(t_end * fx.FPS)):
            now = f / fx.FPS
            appear = [2.0, 1 + prog(now, flip_t, 0.35)] + [2.0] * (n_dealer_before - 2) + [_fly(now, s) for s in draw_t]
            ah = {i: [_fly(now, came[(i, j)]) if (i, j) in came else 2.0 for j in range(len(h["c"]))] for i, h in enumerate(st["hands"])} if came else None
            on = now >= t_res
            k_res = prog(now, t_res, 0.45) if on else 0
            fr = _frame(st, False, appear_d=appear, t_res="x" if on else None, footer_res=footer_res if on else None,
                        k_res=k_res, hand_res=hand_res if on else None, banner=banner if on else None, appear_h=ah)
            if parts and on:
                fx.draw_confetti(fr, parts, now - t_res, TH)
            yield fr

    v = X.Video(fx.encode(frames(), W, H, hold=25))
    v.reveal = t_res + 0.3  # 결과가 보이는 시각
    return v


# ---------------------------------------------------------------- 상태 저장
def _key(chat_id, mid):
    return f"bj:{chat_id}:{mid}"


def _save(chat_id, mid, st):
    G.db.execute("INSERT OR REPLACE INTO kv(k, v) VALUES(?, ?)", (_key(chat_id, mid), json.dumps(st, ensure_ascii=False)))
    G.db.commit()


def _load(chat_id, mid):
    row = G.db.execute("SELECT v FROM kv WHERE k=?", (_key(chat_id, mid),)).fetchone()
    return normalize(json.loads(row[0])) if row else None


def _drop(chat_id, mid):
    G.db.execute("DELETE FROM kv WHERE k=?", (_key(chat_id, mid),))
    G.db.commit()


def _val(card):
    return CARD_VAL.get(card[0]) or int(card[0])


def can_split(st, bal):
    h = st["hands"][st["cur"]]
    return (len(h["c"]) == 2 and _val(h["c"][0]) == _val(h["c"][1]) and len(st["hands"]) < 4
            and bal >= h["bet"] and not h.get("aces"))


def can_double(st, bal):
    h = st["hands"][st["cur"]]
    return len(h["c"]) == 2 and bal >= h["bet"] and not h.get("aces")


def _kb(mid, st, bal):
    h = st["hands"][st["cur"]]
    if len(st["hands"]) == 1 and is_bj(h["c"]):  # 내 블랙잭: 직접 눌러서 공개
        return InlineKeyboardMarkup([[InlineKeyboardButton("🎉 블랙잭! 오픈", callback_data=f"bj:s:{mid}")]])
    row = [InlineKeyboardButton("👆 히트", callback_data=f"bj:h:{mid}"),
           InlineKeyboardButton("✋ 스탠드", callback_data=f"bj:s:{mid}")]
    if can_double(st, bal):
        row.append(InlineKeyboardButton("💰 더블", callback_data=f"bj:d:{mid}"))
    rows = [row]
    if can_split(st, bal):
        rows.append([InlineKeyboardButton("✂️ 스플릿 (나누기)", callback_data=f"bj:p:{mid}")])
    return InlineKeyboardMarkup(rows)


def _caption(st):
    n = len(st["hands"])
    h = st["hands"][st["cur"]]
    head = f"🃏 <b>블랙잭</b> · {st['name']} · 베팅 <b>{G.fmt(hand_bet_total(st))}</b>"
    if n > 1:
        return head + f"\n✂️ 스플릿 {n}손 · 지금 <b>{st['cur'] + 1}번째 손</b>"
    return head  # 점수는 카드가 뒤집힌 뒤 그림에서 보이게


# ---------------------------------------------------------------- 진행
async def start(msg, user, amt_tok) -> None:
    chat_id = msg.chat_id
    bal = G.balance(chat_id, user)
    bet = G.parse_amount(amt_tok, bal)
    if bet is None:
        await G.say(msg, "🤔 금액을 이해하지 못했어요. 예) <b>.블랙잭 10000</b>")
        return
    k = (chat_id, user.id)
    if time.time() - G._last_play.get(k, 0) < G.PLAY_COOLDOWN:
        return
    G._last_play[k] = time.time()
    if bet <= 0:
        await G.say(msg, "💸 걸 금액이 없어요! <b>.돈받기</b>로 충전하세요.")
        return
    if bet > bal:
        await G.say(msg, f"💸 잔고가 부족해요. 지금 <b>{G.fmt(bal)}</b>")
        return
    G.change(chat_id, user.id, -bet)
    st = {"uid": user.id, "name": user.full_name or "손님", "base": bet, "cur": 0,
          "hands": [{"c": [draw_card(), draw_card()], "bet": bet, "dbl": False, "done": False}],
          "d": [draw_card(), draw_card()], "t": time.time()}
    mid = f"{random.getrandbits(40):x}"  # 게임 번호 (버튼을 사진과 함께 한 번에 보내려고)
    _save(chat_id, mid, st)
    from fast import Fast
    at = Fast(msg, f"🃏 <b>블랙잭</b> · {G.mention(user)} · 베팅 <b>{G.fmt(bet)}</b>\n🂠 카드 나누는 중…")
    try:
        vid = await asyncio.to_thread(farm.run, "bj", "deal_video", st)
        sent = await at.reply_animation(io.BytesIO(vid), filename="blackjack.mp4", width=W, height=H, caption=G.prem_fn(
            f"🃏 <b>블랙잭</b> · {G.mention(user)} · 베팅 <b>{G.fmt(bet)}</b>"), parse_mode="HTML",
            reply_markup=_kb(mid, st, G.balance(chat_id, user)), read_timeout=60, write_timeout=60)
    except Exception as e:  # 못 보냈으면 돈 돌려줌
        log.warning("bj start failed: %r", e)
        _drop(chat_id, mid)
        G.change(chat_id, user.id, bet)
        await at.fail("⚠️ 블랙잭 판을 못 열었어요. 베팅은 돌려드렸어요. 다시 해 주세요!")
        return
    log.info("bj start %s mid=%s bet=%s", user.id, mid, bet)
    _arm(sent, chat_id, mid)


def _arm(message, chat_id, mid):
    asyncio.get_running_loop().call_later(TIMEOUT, lambda: asyncio.ensure_future(_timeout(message, chat_id, mid)))


async def _timeout(message, chat_id, mid):
    st = _load(chat_id, mid)
    if st and time.time() - st.get("t", 0) >= TIMEOUT - 1:
        async with _locks.setdefault(mid, asyncio.Lock()):
            st = _load(chat_id, mid)
            if st:
                await finish(message, chat_id, mid, st)


def _advance(st):
    """지금 손이 끝났으면 다음 안 끝난 손으로. 다 끝났으면 False."""
    while st["cur"] < len(st["hands"]) and st["hands"][st["cur"]]["done"]:
        st["cur"] += 1
    if st["cur"] >= len(st["hands"]):
        st["cur"] = len(st["hands"]) - 1
        return False
    return True


async def on_button(update, context) -> None:
    q = update.callback_query
    try:
        _, act, mid = q.data.split(":")
    except ValueError:
        await q.answer()
        return
    chat_id = q.message.chat_id
    async with _locks.setdefault(mid, asyncio.Lock()):
        st = _load(chat_id, mid)
        if not st:
            await q.answer("끝난 게임이에요")
            return
        if q.from_user.id != st["uid"]:
            await q.answer("본인 게임만 누를 수 있어요 🙅", show_alert=False)
            return
        st["t"] = time.time()
        h = st["hands"][st["cur"]]
        log.info("bj tap %s %s mid=%s cards=%d", st["uid"], act, mid, len(h["c"]))
        bal = G.balance(chat_id, q.from_user)
        if len(st["hands"]) == 1 and is_bj(h["c"]) and act != "s":
            act = "s"  # 블랙잭 손은 오픈만
        new = []  # 방금 받은 카드 [(손, 몇 번째)]
        if act == "h":
            h["c"].append(draw_card())
            new = [(st["cur"], len(h["c"]) - 1)]
            if total(h["c"])[0] >= 21:
                h["done"] = True
        elif act == "s":
            h["done"] = True
        elif act == "d":
            if not can_double(st, bal):
                await q.answer("더블은 첫 두 장일 때, 베팅만큼 잔고가 더 있어야 돼요", show_alert=True)
                return
            G.change(chat_id, st["uid"], -h["bet"])
            h["bet"] *= 2
            h["dbl"] = True
            h["c"].append(draw_card())
            new = [(st["cur"], len(h["c"]) - 1)]
            h["done"] = True
        elif act == "p":
            if not can_split(st, bal):
                await q.answer("스플릿할 수 없어요")
                return
            G.change(chat_id, st["uid"], -h["bet"])
            second = h["c"].pop()
            nh = {"c": [second], "bet": h["bet"], "dbl": False, "done": False}
            st["hands"].insert(st["cur"] + 1, nh)
            h["c"].append(draw_card())
            nh["c"].append(draw_card())
            new = [(st["cur"], 1), (st["cur"] + 1, 1)]
            if h["c"][0][0] == "A":  # 에이스 스플릿은 한 장씩만
                for x in (h, nh):
                    x["aces"] = True
                    x["done"] = True
            for x in (h, nh):
                if total(x["c"])[0] >= 21:
                    x["done"] = True
        await q.answer()
        if not _advance(st):
            await finish(q.message, chat_id, mid, st, new=new)
            return
        _save(chat_id, mid, st)
        kb = _kb(mid, st, G.balance(chat_id, q.from_user))
        cap = G.prem_fn(_caption(st))
        try:
            media = InputMediaAnimation(io.BytesIO(await asyncio.to_thread(farm.run, "bj", "deal_video", st, new)), filename="blackjack.mp4", width=W, height=H, caption=cap, parse_mode="HTML")
            await q.message.edit_media(media, reply_markup=kb)
        except Exception as e:  # 영상이 안 되면 사진으로라도 판을 이어감
            log.warning("bj deal video failed: %r", e)
            await q.message.edit_media(InputMediaPhoto(io.BytesIO(await asyncio.to_thread(still_png, st, True)), caption=cap, parse_mode="HTML"), reply_markup=kb)
        _arm(q.message, chat_id, mid)


async def finish(message, chat_id, mid, st, early=False, new=None) -> None:
    _drop(chat_id, mid)
    st = normalize(st)
    hands = st["hands"]
    single = len(hands) == 1
    n_before = len(st["d"])
    d_bj = is_bj(st["d"])
    p_bj = single and is_bj(hands[0]["c"])
    alive = [h for h in hands if total(h["c"])[0] <= 21]
    if alive and not p_bj and not d_bj:  # 딜러는 17 이상(소프트 17 포함)에서 멈춤
        while total(st["d"])[0] < 17:
            st["d"].append(draw_card())
    dt_ = total(st["d"])[0]
    results, pay_total, bet_total = [], 0, 0
    for h in hands:
        pt, bet = total(h["c"])[0], h["bet"]
        bet_total += bet
        if p_bj and d_bj:
            res, pay = "push", bet
        elif p_bj:
            res, pay = "bj", int(bet * 2.5)
        elif d_bj:  # 딜러 블랙잭: 처음 건 금액만 잃고 더블·스플릿으로 더 건 돈은 돌려줌
            res, pay = "lose", 0
        elif pt > 21:
            res, pay = "bust", 0
        elif dt_ > 21:
            res, pay = "dbust", bet * 2
        elif pt > dt_:
            res, pay = "win", bet * 2
        elif pt == dt_:
            res, pay = "push", bet
        else:
            res, pay = "lose", 0
        results.append(res)
        pay_total += pay
    if d_bj and not p_bj:
        pay_total = bet_total - st["base"]
    if pay_total:
        G.change(chat_id, st["uid"], pay_total)
    net = pay_total - bet_total
    if single:
        res = results[0]
        banner = RESULT_STYLE[res]
        word = {"bj": "블랙잭", "win": "승리", "dbust": "딜러 버스트", "push": "무승부", "lose": "딜러 승", "bust": "버스트"}[res]
    else:
        wins = sum(r in ("win", "dbust") for r in results)
        word = f"{len(hands)}손 중 {wins}승"
        if net > 0:
            banner = ("YOU WIN", f"스플릿 {word}", RESULT_STYLE["win"][2])
        elif net == 0:
            banner = ("PUSH", f"스플릿 {word} · 본전", RESULT_STYLE["push"][2])
        else:
            banner = ("DEALER WINS", f"스플릿 {word}", RESULT_STYLE["lose"][2])
    if net > 0:
        fr = (f"{word} · 승리  +{G.fmt(net)}", (255, 215, 90), True)
    elif net == 0:
        fr = (f"{word}  ±0P", (200, 200, 200), False)
    else:
        fr = (f"{word} · 패배  -{G.fmt(-net)}", (255, 110, 110), False)
    bal = G.db.execute("SELECT points FROM wallet WHERE chat_id=? AND user_id=?", (chat_id, st["uid"])).fetchone()
    dl = label(st["d"]) if dt_ <= 21 else str(dt_)
    if single:
        pt = total(hands[0]["c"])[0]
        line = f"나 <b>{label(hands[0]['c']) if pt <= 21 else pt}</b> vs 딜러 <b>{dl}</b> → <b>{fr[0]}</b>"
    else:
        parts = [f"{i + 1}손 {total(h['c'])[0]} {HAND_RES[r][0]}" for i, (h, r) in enumerate(zip(hands, results))]
        line = f"딜러 <b>{dl}</b> · " + " · ".join(parts) + f"\n→ <b>{fr[0]}</b>"
    cap = f"🃏 <b>블랙잭</b> · {st['name']}\n{line}\n💰 잔고 {G.fmt(bal[0] if bal else 0)}"
    if d_bj and not p_bj:
        cap = "😈 딜러 블랙잭! (더블·스플릿으로 더 건 돈은 돌려드려요)\n" + cap
    import news9
    news9.note(chat_id, st["uid"], "game", "블랙잭", net, bet=bet_total)
    import wins
    cap += wins.line(chat_id, st["uid"], "블랙잭")
    log.info("bj end %s: %s net=%s early=%s", st["uid"], results, net, early)
    try:
        video = await asyncio.to_thread(farm.run, "bj", "final_video", st, banner, results, fr, n_before, new)
        wait = f"🃏 <b>블랙잭</b> · {st['name']} · 베팅 <b>{G.fmt(bet_total)}</b>\n🂠 카드 여는 중…"  # 결과 글은 영상에서 결과가 나온 뒤에
        await message.edit_media(InputMediaAnimation(io.BytesIO(video), filename="blackjack.mp4", width=W, height=H,
                                                     caption=G.prem_fn(wait), parse_mode="HTML"))
        G._reveal_save(message.chat_id, message.message_id, cap, time.time() + video.reveal + G.REVEAL_LAG)
        asyncio.ensure_future(G._reveal_caption(message, cap, video.reveal))
    except Exception as e:
        log.warning("bj final failed: %r", e)
        try:
            await message.edit_caption(G.prem_fn(cap), parse_mode="HTML")
        except Exception:
            await G.say(message, cap)
