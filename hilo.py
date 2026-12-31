"""하이로우: .하이로우 1조 → 다음 카드가 높을지 낮을지 버튼으로. 맞힐 때마다 배수가 곱해지고 아무 때나 받기.
A 가 가장 낮고 K 가 가장 높음. 같은 숫자도 맞힌 것으로 침 (A 에서 하이, K 에서 로우만 예외). 어느 쪽을 골라도 돌려받는 비율은 97%."""
import asyncio
import io
import json
import logging
import math
import random
import time

from PIL import Image, ImageDraw, ImageFilter
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, InputMediaAnimation

import cards as C
import fx
import fx_bac as X
import games as G
from fx import GOLD, SERIF, back_out, ease_in_out, ease_out, font, ko, prog

log = logging.getLogger("jejubot")
RANKS = ["A", "2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K"]
WORDS = ("하이로우", "하이로", "하로", "업다운")
RTP, TIMEOUT, MAX_MULT = .97, 120, 10000.0
W, TH = 960, 560
H = TH + fx.FOOT_H
CW, CH = 190, 267
_locks, _s = {}, {}


# ---------------------------------------------------------------- 규칙
def wins(rank, act) -> list:
    """이 카드에서 h(하이)·l(로우) 를 골랐을 때 맞는 숫자들."""
    if act == "h":
        return list(range(rank, 14)) if rank > 1 else list(range(2, 14))
    return list(range(1, rank + 1)) if rank < 13 else list(range(1, 13))


def odds(rank, act) -> float:
    return math.floor(RTP * 13 / len(wins(rank, act)) * 100) / 100


def draw():
    return [random.randint(1, 13), random.choice("♠♥♦♣")]


def payout(st) -> int:
    return int(st["bet"]) * int(round(st["mult"] * 10000)) // 10000


# ---------------------------------------------------------------- 그림
def _bg(title=True):
    if ("bg", title) in _s:
        return _s["bg", title]
    bg = fx.radial_bg(W, TH, (30, 60, 128), (6, 10, 34), cy=TH * .5, seed=4).convert("RGBA")
    lay = Image.new("RGBA", (W, TH), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    if title:  # 결과 장면에서는 이 자리에 결과 글이 뜸
        d.text((480, 46), "HIGH  LOW", font=font(SERIF, 44), fill=(255, 214, 120, 255), anchor="mm")
        d.line((90, 46, 320, 46), fill=GOLD + (200,), width=2)
        d.line((640, 46, 870, 46), fill=GOLD + (200,), width=2)
    for x, c, up in ((160, (50, 200, 110), True), (800, (236, 72, 84), False)):
        d.rounded_rectangle((x - 126, 96, x + 126, 372), 26, fill=c + (36,), outline=c + (220,), width=4)
        y = 176
        d.polygon(((x, y - 48), (x + 52, y + 8), (x + 22, y + 8), (x + 22, y + 48), (x - 22, y + 48), (x - 22, y + 8), (x - 52, y + 8)) if up else
                  ((x, y + 48), (x + 52, y - 8), (x + 22, y - 8), (x + 22, y - 48), (x - 22, y - 48), (x - 22, y - 8), (x - 52, y - 8)), fill=c + (255,))
    bg.paste(lay, (0, 0), lay)
    ImageDraw.Draw(bg).rounded_rectangle((4, 4, W - 5, TH - 5), 26, outline=GOLD, width=4)
    _s["bg", title] = bg
    return bg


def _face(c, size=(CW, CH)):
    return C._card_face(RANKS[c[0] - 1], c[1], size)


def _board(st, cards, mult, open_=True, foot=None, k=1.0):
    """카드 말고 다 그린 판."""
    im = Image.new("RGB", (W, H))
    top = _bg(not foot).copy()
    d = ImageDraw.Draw(top)
    r = cards[-1][0]
    for x, act in ((160, "h"), (800, "l")):
        if open_:
            word = ("높음" if r == 1 else "같음" if r == 13 else "높거나 같음") if act == "h" else ("낮음" if r == 13 else "같음" if r == 1 else "낮거나 같음")
            d.text((x, 268), word, font=ko(27), fill=(255, 255, 255), anchor="mm")
            d.text((x, 322), f"x{odds(r, act):.2f}", font=ko(46), fill=(255, 226, 130), anchor="mm")
        else:
            d.text((x, 290), "하이" if act == "h" else "로우", font=ko(40), fill=(200, 205, 220), anchor="mm")
    d.rounded_rectangle((30, 410, 930, 536), 18, fill=(8, 12, 32), outline=(90, 110, 170), width=2)  # 지나온 카드
    for i, c in enumerate(cards[-11:]):
        m = _face(c, (68, 96))
        top.paste(m, (52 + i * 78, 425), m)
    im.paste(top.convert("RGB"), (0, 0))
    ft = Image.new("RGBA", (W, H))
    line = f"{st['name'][:10]} · 베팅 {X.short_amount(st['bet'])} · 지금 x{mult:,.2f} = {X.short_amount(int(st['bet'] * mult))}" if not foot else f"{st['name'][:10]} · 하이로우 · 베팅 {G.fmt(st['bet'])}"
    fx.draw_footer(ft, line, foot, k)
    im.paste(ft.crop((0, TH, W, H)).convert("RGB"), (0, TH))
    return im


def _turn(face, u):
    im = C._card_back((CW, CH)) if u < .5 else face
    return im.resize((max(3, int(CW * abs(math.cos(math.pi * u)))), int(CH * (1 + .07 * math.sin(math.pi * u)))), Image.BILINEAR)


def video(st, prev_mult=None, end=None) -> bytes:
    """새 카드가 날아와 뒤집힘. end = (배너, 색, (아래 글, 색, 이김)) 이면 끝난 판. 받기(새 카드 없음)는 prev_mult 가 None 이고 카드가 2장 이상."""
    cs = st["cards"]
    fresh = not (end and prev_mult is None)
    before = _board(st, cs[:-1] or cs, prev_mult or st["mult"], False) if fresh else None
    after = _board(st, cs, st["mult"], not end, end[2] if end else None)
    if len(cs) == 1 and fresh:  # 첫 카드는 아래 줄에서도 뒤집힌 뒤에 보이게
        d = ImageDraw.Draw(before)
        d.rounded_rectangle((44, 418, 130, 528), 8, fill=(8, 12, 32))
    face, old = _face(cs[-1]), _face(cs[-2]) if len(cs) > 1 else None
    t_flip = .4 if fresh else 0
    t_res = t_flip + .42 if fresh else .1
    t_end = t_res + (1.6 if end else .35)
    parts = fx.confetti(90, W, TH, seed=random.random()) if end and end[2][2] else None
    ban = None
    if end:
        ban = Image.new("RGBA", (760, 150), (0, 0, 0, 0))
        fx.glow_text(ban, (380, 75), end[0], ko(62), (255, 244, 205, 255), glow=end[1], radius=14, stroke=5, stroke_fill=(16, 10, 30))

    def frames():
        for f in range(int(t_end * fx.FPS) + 1):
            now = f / fx.FPS
            on = now >= t_res or not fresh
            fr = (after if on else before).copy()
            if fresh and old and now < t_flip:
                fr.paste(old, (480 - CW // 2, 234 - CH // 2), old)
            a = ease_out(prog(now, .05, .33)) if fresh else 1
            im = _turn(face, ease_in_out(prog(now, t_flip, .4))) if fresh else face
            if a < 1:
                im = im.rotate((1 - a) * -160, expand=True, resample=Image.BILINEAR)
            x, y = 1040 + (480 - 1040) * a, -120 + (234 + 120) * a
            if a > 0:
                fr.paste(im, (int(x - im.width / 2), int(y - im.height / 2)), im)
            if on and end:
                p = now - t_res
                fx.paste_center(fr, ban, 480, 50, max(.05, back_out(prog(now, t_res, .3))))
                if parts:
                    fx.draw_confetti(fr, parts, p, TH)
            yield fr
    v = X.Video(fx.encode(frames(), W, H, hold=30))
    v.reveal = t_res
    return v


# ---------------------------------------------------------------- 진행
_key = lambda gid: f"hilo:{gid}"


def _save(gid, st):
    G.db.execute("INSERT OR REPLACE INTO kv(k, v) VALUES(?,?)", (_key(gid), json.dumps(st)))
    G.db.commit()


def _load(gid):
    r = G.db.execute("SELECT v FROM kv WHERE k=?", (_key(gid),)).fetchone()
    return json.loads(r[0]) if r else None


def _all():
    return [(k.split(":", 1)[1], json.loads(v)) for k, v in G.db.execute("SELECT k, v FROM kv WHERE k LIKE 'hilo:%'").fetchall()]


def _kb(gid, st):
    n = st["n"]
    rows = [[InlineKeyboardButton("⬆️ 하이", callback_data=f"hl:h:{gid}:{n}", api_kwargs={"style": "success"}),
             InlineKeyboardButton("⬇️ 로우", callback_data=f"hl:l:{gid}:{n}", api_kwargs={"style": "danger"})]]
    if n:
        rows.append([InlineKeyboardButton("💰 받기", callback_data=f"hl:c:{gid}:{n}", api_kwargs={"style": "primary"})])
    return InlineKeyboardMarkup(rows)


def _cap(st):
    return f"🎴 <b>하이로우</b> · {st['who']} · 베팅 <b>{G.fmt(st['bet'])}</b>\n다음 카드가 높을까, 낮을까? 맞힐수록 배수가 쌓여요!"


def _settle(gid, st, paid, why) -> str:
    """판을 지우고 돈을 넣음 (await 없음 → 두 번 안 나감) → 결과 글"""
    G.db.execute("DELETE FROM kv WHERE k=?", (_key(gid),))
    bal, net = G.change(st["chat"], st["uid"], paid), paid - st["bet"]
    if st["n"] or not paid:
        import news9
        news9.note(st["chat"], st["uid"], "game", "하이로우", net, bet=st["bet"])
    log.info("hilo end %s %s n=%d mult=%.2f net=%+d", st["uid"], why, st["n"], st["mult"], net)
    import wins
    path = " → ".join(c[1] + RANKS[c[0] - 1] for c in st["cards"][-8:])
    head = (f"🎉 <b>{st['n']}번 연속 성공!</b> x{st['mult']:,.2f}\n<b>+{G.fmt(net)}</b>" if paid and st["n"] else
            "↩️ 한 번도 안 골라서 베팅을 돌려드렸어요." if paid else (f"💀 <b>{st['n']}번 맞히고 실패</b>" if st["n"] else "💀 <b>첫 판에 실패</b>") + f"\n-{G.fmt(-net)}")
    return f"🎴 <b>하이로우</b> · {st['who']}\n{path}\n\n{head}\n💰 지갑 <b>{G.fmt(bal)}</b>" + wins.line(st["chat"], st["uid"], "하이로우")


async def start(msg, user, amt_tok) -> None:
    chat = msg.chat_id
    bal = G.balance(chat, user)
    bet = G.parse_amount(amt_tok, bal)
    if bet is None:
        await G.say(msg, "🤔 금액을 이해하지 못했어요. 예) <b>.하이로우 100000</b>")
        return
    k = (chat, user.id)
    if time.time() - G._last_play.get(k, 0) < G.PLAY_COOLDOWN:
        return
    G._last_play[k] = time.time()
    if any(s["chat"] == chat and s["uid"] == user.id for _, s in _all()):
        await G.say(msg, f"🎴 아직 안 끝난 하이로우가 있어요. 그 판에서 <b>받기</b>를 누르거나 {TIMEOUT // 60}분 기다리면 자동으로 정리돼요.")
        return
    if bet <= 0:
        await G.say(msg, "💸 걸 금액이 없어요! <b>.돈받기</b>로 충전하세요.")
        return
    if bet > bal:
        await G.say(msg, f"💸 잔액이 부족해요. (지갑 {G.fmt(bal)})")
        return
    G.change(chat, user.id, -bet)
    gid = f"{random.getrandbits(40):x}"
    import fx_misc
    st = {"chat": chat, "uid": user.id, "name": fx_misc.clean(user.full_name) or "손님", "who": G.mention(user), "bet": bet, "mult": 1.0, "n": 0,
          "cards": [draw()], "t": time.time(), "mid": 0}
    _save(gid, st)
    from fast import Fast
    at = Fast(msg, f"🎴 <b>하이로우</b> · {G.mention(user)} · 베팅 <b>{G.fmt(bet)}</b>\n🂠 카드 섞는 중…")
    try:
        vid = await asyncio.to_thread(video, st)
        sent = await at.reply_animation(io.BytesIO(vid), filename="hilo.mp4", width=W, height=H, caption=G.prem_fn(_cap(st)), parse_mode="HTML",
                                         reply_markup=_kb(gid, st), read_timeout=60, write_timeout=60)
    except Exception as e:  # 못 보냈으면 돈 돌려줌
        log.warning("hilo start failed: %r", e)
        if _load(gid):
            G.db.execute("DELETE FROM kv WHERE k=?", (_key(gid),))
            G.change(chat, user.id, bet)
        await at.fail("⚠️ 하이로우 판을 못 열었어요. 베팅은 돌려드렸어요. 다시 해 주세요!")
        return
    now = _load(gid)  # 보내는 사이에 이미 눌렀을 수도 있음
    if now:
        now["mid"] = sent.message_id
        _save(gid, now)
    log.info("hilo start %s gid=%s bet=%s", user.id, gid, bet)


async def on_button(update, context) -> None:
    q = update.callback_query
    try:
        _, act, gid, n = q.data.split(":")
    except ValueError:
        await q.answer()
        return
    lock = _locks.setdefault(gid, asyncio.Lock())
    async with lock:
        st = _load(gid)
        if not st:
            _locks.pop(gid, None)
            await q.answer("끝난 게임이에요")
            return
        if q.from_user.id != st["uid"]:
            await q.answer("본인 게임만 누를 수 있어요 🙅")
            return
        if int(n) != st["n"]:  # 두 번 누른 것
            await q.answer()
            return
        st["t"], st["mid"] = time.time(), q.message.message_id
        if act == "c":
            if not st["n"]:
                await q.answer("한 번은 골라야 받을 수 있어요")
                return
            await _end(q.message, gid, st, payout(st), "cash")
            await _ack(q)
            return
        prev, cur = st["mult"], st["cards"][-1][0]
        new = draw()
        st["cards"] = st["cards"][-11:] + [new]
        if new[0] not in wins(cur, act):
            await _end(q.message, gid, st, 0, "lose", prev)
            await _ack(q)
            return
        st["mult"], st["n"] = min(MAX_MULT, math.floor(prev * odds(cur, act) * 100 + 1e-6) / 100), st["n"] + 1
        if st["mult"] >= MAX_MULT or payout(st) >= G.WALLET_MAX:  # 더 올라갈 곳이 없으면 바로 받기
            await _end(q.message, gid, st, payout(st), "max", prev)
            await _ack(q)
            return
        _save(gid, st)
        await _ack(q)
        try:
            vid = await asyncio.to_thread(video, st, prev)
            await q.message.edit_media(InputMediaAnimation(io.BytesIO(vid), filename="hilo.mp4", width=W, height=H, caption=G.prem_fn(_cap(st)), parse_mode="HTML"),
                                       reply_markup=_kb(gid, st))
        except Exception as e:  # 영상이 안 되면 글로라도 이어감
            log.warning("hilo step failed: %r", e)
            c = st["cards"][-1]
            try:
                await q.message.edit_caption(G.prem_fn(_cap(st) + f"\n\n지금 카드 <b>{c[1]}{RANKS[c[0] - 1]}</b> · x{st['mult']:,.2f}"), parse_mode="HTML", reply_markup=_kb(gid, st))
            except Exception as e2:
                log.warning("hilo caption failed: %r", e2)


async def _ack(q) -> None:
    try:
        await q.answer()
    except Exception:  # 늦은 버튼이어도 판은 그대로 진행
        pass


async def _end(message, gid, st, paid, why, prev=None) -> None:
    text, net = _settle(gid, st, paid, why), paid - st["bet"]
    if paid:
        end = (f"x{st['mult']:,.2f} 받기!", (40, 150, 80), (f"{st['n']}번 연속 성공  +{G.fmt(net)}", (255, 215, 90), True))
    else:
        end = ("실패!", (180, 30, 40), (f"패배  -{G.fmt(-net)}", (255, 110, 110), False))
    try:
        vid = await asyncio.to_thread(video, st, prev, end)
        await message.edit_media(InputMediaAnimation(io.BytesIO(vid), filename="hilo.mp4", width=W, height=H,
                                                     caption=G.prem_fn(f"🎴 <b>하이로우</b> · {st['who']} · 베팅 <b>{G.fmt(st['bet'])}</b>"), parse_mode="HTML"))
        G._reveal_save(message.chat_id, message.message_id, text, time.time() + vid.reveal + G.REVEAL_LAG)
        asyncio.ensure_future(G._reveal_caption(message, text, vid.reveal))
    except Exception as e:
        log.warning("hilo final failed: %r", e)
        await G.say(message, text)


async def tick(context) -> None:
    """오래 안 누른 판 정리: 맞힌 게 있으면 그 배수로 지급, 없으면 베팅을 돌려줌 (봇이 다시 켜져도 이어짐)."""
    for gid, st in _all():
        if time.time() - st["t"] < TIMEOUT or _locks.setdefault(gid, asyncio.Lock()).locked():
            continue
        text = "⏰ 시간이 지나 자동으로 정리했어요.\n" + _settle(gid, st, payout(st), "timeout")
        _locks.pop(gid, None)
        if st["mid"]:
            try:
                await context.bot.edit_message_caption(chat_id=st["chat"], message_id=st["mid"], caption=G.prem_fn(text), parse_mode="HTML")
            except Exception as e:
                log.warning("hilo timeout edit failed: %r", e)


async def handle(msg, user, text) -> bool:
    import re
    m = re.fullmatch(f"(?:{'|'.join(WORDS)})\\s*(\\S*)", text)
    if not m:
        return False
    await start(msg, user, m[1] or None)
    return True
