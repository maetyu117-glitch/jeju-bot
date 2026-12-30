"""멤버끼리 1:1 대결: 상대 글에 답장으로 .대결 1조 → 상대가 수락 버튼 → 주사위(두 개 합) 또는 카드(높은 숫자)."""
import asyncio
import io
import json
import logging
import random
import re
import time
import uuid

from telegram import InlineKeyboardButton, InlineKeyboardMarkup

import games as G

log = logging.getLogger("jejubot")
WAIT = 120  # 수락을 기다리는 초
AMT = r"((?:[\d,]|경|조|억|만|천|백)+[Pp원]?|올인|전부)"
RANKS = ["2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K", "A"]
HOW = ("⚔️ <b>1:1 대결</b> · 겨룰 사람의 글에 <b>답장</b>으로 보내 주세요.\n"
       "🎲 <b>.대결 1조</b>  (주사위 두 개, 합이 큰 사람 승)\n"
       "🃏 <b>.대결 카드 1조</b>  (한 장씩, 높은 숫자 승 · A가 최고)\n"
       "<i>상대가 수락하면 시작하고, 이긴 사람이 상대가 건 금액을 가져가요. 비기면 승부가 날 때까지 다시 해요.</i>")


class _User:
    def __init__(self, uid, name):
        self.id, self.full_name = uid, name


def parse(text):
    """→ (게임, 금액 글) · 대결 명령이 아니면 None"""
    m = re.fullmatch(f"{AMT}?(주사위|카드)?(?:대결|맞짱|결투)(주사위|카드)?{AMT}?", "".join(text.split()))
    return (m[2] or m[3] or "주사위", m[1] or m[4]) if m else None


def roll(game):
    """양쪽 똑같은 확률. 비기면 다시. → (왼쪽, 오른쪽, 왼쪽이 이겼는지)"""
    rnd = random.SystemRandom()
    while True:
        if game == "카드":
            a, b = ([rnd.choice(RANKS), rnd.choice("♠♥♦♣")] for _ in range(2))
            x, y = RANKS.index(a[0]), RANKS.index(b[0])
        else:
            a, b = ([rnd.randint(1, 6), rnd.randint(1, 6)] for _ in range(2))
            x, y = sum(a), sum(b)
        if x != y:
            return a, b, x > y


def short(n):
    """1경 5,000조 처럼 짧은 금액."""
    if n < 10**4:
        return f"{n:,}P"
    out = []
    for u, v in (("경", 10**16), ("조", 10**12), ("억", 10**8), ("만", 10**4)):
        q, n = divmod(n, v)
        if q:
            out.append(f"{q:,}{u}")
    return " ".join(out[:2])


def _key(chat_id, did):
    return f"duel:{chat_id}:{did}"


def _load(chat_id, did):
    r = G.db.execute("SELECT v FROM kv WHERE k=?", (_key(chat_id, did),)).fetchone()
    return json.loads(r[0]) if r else None


def _drop(chat_id, did):
    G.db.execute("DELETE FROM kv WHERE k=?", (_key(chat_id, did),))
    G.db.commit()


async def _edit(message, text):
    try:
        await message.edit_text(G.prem_fn(text), parse_mode="HTML")
    except Exception as e:
        log.warning("duel edit failed: %r", e)


async def start(msg, user, game, tok) -> None:
    r = msg.reply_to_message
    foe = r.from_user if r else None
    if foe is None or not tok:
        await G.say(msg, HOW)
        return
    if foe.is_bot or foe.id == user.id:
        await G.say(msg, "⚔️ " + ("봇과는 대결할 수 없어요." if foe.is_bot else "자기 자신과는 대결할 수 없어요.") + " 다른 멤버의 글에 답장해 주세요.")
        return
    chat = msg.chat_id
    mine, his = G.balance(chat, user), G.balance(chat, foe)
    amt = min(mine, his) if tok in ("올인", "전부") else G.parse_amount(tok, mine)  # 올인 = 둘 다 걸 수 있는 최대
    if amt is None:
        await G.say(msg, "🤔 금액을 이해하지 못했어요. 예) <b>.대결 1조</b> · <b>.대결 카드 1경</b> · <b>.대결 올인</b>")
        return
    if amt <= 0 or amt > mine:
        await G.say(msg, f"💸 잔액이 부족해요. (지갑 {G.fmt(mine)})" if amt > 0 or mine <= 0 else f"💸 {G.mention(foe)} 님 지갑이 비어 있어요.")
        return
    if amt > his:
        await G.say(msg, f"💸 {G.mention(foe)} 님 지갑이 모자라요. (지갑 {G.fmt(his)})")
        return
    now = time.time()
    for k, v in G.db.execute("SELECT k, v FROM kv WHERE k LIKE ?", (f"duel:{chat}:%",)).fetchall():
        d = json.loads(v)
        if now - d["t"] > WAIT:
            G.db.execute("DELETE FROM kv WHERE k=?", (k,))
        elif d["a"] == user.id:
            G.db.commit()
            await G.say(msg, "⏳ 먼저 신청한 대결이 아직 기다리는 중이에요. 그 글의 <b>취소·거절</b>을 누르거나 끝난 뒤에 다시 신청해 주세요.")
            return
    did = uuid.uuid4().hex[:10]
    d = {"a": user.id, "b": foe.id, "an": user.full_name, "bn": foe.full_name, "amt": amt, "game": game, "t": now}
    G.db.execute("INSERT INTO kv(k, v) VALUES(?, ?)", (_key(chat, did), json.dumps(d, ensure_ascii=False)))
    G.db.commit()
    log.info("game duel ask %s→%s %s %s", user.id, foe.id, game, amt)
    icon, rule = ("🃏", "카드 한 장씩, 높은 숫자 승") if game == "카드" else ("🎲", "주사위 두 개, 합이 큰 사람 승")
    kb = InlineKeyboardMarkup([[InlineKeyboardButton("⚔️ 수락", callback_data=f"du:y:{did}", api_kwargs={"style": "success"}),
                                InlineKeyboardButton("🙅 취소·거절", callback_data=f"du:n:{did}", api_kwargs={"style": "danger"})]])
    try:
        sent = await G.say(msg, f"⚔️ <b>1:1 대결 신청!</b>\n{G.mention(user)} 🆚 {G.mention(foe)}\n{icon} {rule}\n"
                                f"💰 각자 <b>{G.fmt(amt)}</b>\n\n{G.mention(foe)} 님, 받아 주시겠어요? <i>({WAIT // 60}분 안에)</i>", reply_markup=kb)
    except Exception:
        _drop(chat, did)
        raise
    asyncio.ensure_future(_expire(sent, chat, did, d))


async def _expire(sent, chat, did, d):
    await asyncio.sleep(WAIT)
    if _load(chat, did):
        _drop(chat, did)
        await _edit(sent, f"⌛ {_m(d, 'a')} 님의 대결 신청이 시간이 지나 사라졌어요. (포인트는 그대로)")


def _m(d, side):
    return G.mention(_User(d[side], d[side + "n"]))


async def on_button(update, context) -> None:
    q = update.callback_query
    _, act, did = q.data.split(":")
    chat, uid = q.message.chat_id, q.from_user.id
    d = _load(chat, did)
    if not d or time.time() - d["t"] > WAIT + 5:
        await q.answer("이미 끝났거나 시간이 지난 대결이에요")
        if d:
            _drop(chat, did)
            await _edit(q.message, f"⌛ {_m(d, 'a')} 님의 대결 신청이 시간이 지나 사라졌어요. (포인트는 그대로)")
        return
    if act == "n":
        if uid not in (d["a"], d["b"]):
            await q.answer("대결하는 두 사람만 누를 수 있어요 🙅")
            return
        _drop(chat, did)
        await q.answer()
        await _edit(q.message, f"🙅 {_m(d, 'b')} 님이 대결을 거절했어요." if uid == d["b"] else f"↩️ {_m(d, 'a')} 님이 대결 신청을 취소했어요.")
        return
    if uid != d["b"]:
        await q.answer("상대가 수락해야 시작돼요 ⏳" if uid == d["a"] else "신청받은 사람만 수락할 수 있어요 🙅")
        return
    amt = d["amt"]
    a, b = G.balance(chat, _User(d["a"], d["an"])), G.balance(chat, q.from_user)
    if b < amt:
        await q.answer(f"지갑이 모자라요 (지금 {short(b)})", show_alert=True)
        return
    if a < amt:
        _drop(chat, did)
        await q.answer()
        await _edit(q.message, f"💸 {_m(d, 'a')} 님 지갑이 모자라서 대결이 취소됐어요. (포인트는 그대로)")
        return
    # 여기부터 commit 까지 기다림(await) 없이 한 번에: 두 번 눌러도 한 판만, 포인트도 한쪽만 바뀌는 일 없음
    ra, rb, won = roll(d["game"])
    win, lose = (d["a"], d["b"]) if won else (d["b"], d["a"])
    G.db.execute("DELETE FROM kv WHERE k=?", (_key(chat, did),))
    G.add_points(chat, lose, -amt)
    G.add_points(chat, win, amt)
    G.db.commit()
    log.info("game duel %s vs %s %s %s:%s win=%s amt=%s", d["a"], d["b"], d["game"], ra, rb, win, amt)
    import news9
    news9.note(chat, win, "duel", d["game"], amt, lose)
    await q.answer("대결 시작! ⚔️")
    asyncio.ensure_future(_edit(q.message, f"⚔️ {_m(d, 'a')} 🆚 {_m(d, 'b')}\n대결 성사! 각자 <b>{G.fmt(amt)}</b>"))
    await show(q.message, chat, d, ra, rb, won)


async def show(message, chat, d, ra, rb, won) -> None:
    amt, card = d["amt"], d["game"] == "카드"
    f = (lambda c: f"{c[1]}{c[0]}") if card else (lambda v: f"{sum(v)} ({v[0]}+{v[1]})")
    bal = {s: G.db.execute("SELECT points FROM wallet WHERE chat_id=? AND user_id=?", (chat, d[s])).fetchone()[0] for s in "ab"}
    head = f"{'🃏' if card else '🎲'} <b>[1:1 대결]</b> {_m(d, 'a')} 🆚 {_m(d, 'b')}"
    text = (f"{head}\n<b>{f(ra)}</b> : <b>{f(rb)}</b>\n🏆 {_m(d, 'a' if won else 'b')} 님 승리! <b>+{G.fmt(amt)}</b>\n"
            f"💰 {_m(d, 'a')} {G.fmt(bal['a'])}\n💰 {_m(d, 'b')} {G.fmt(bal['b'])}")
    try:
        import fx_duel, fx_misc, shop
        names, cap = (fx_misc.clean(d["an"]), fx_misc.clean(d["bn"])), G.prem_fn(f"{head}\n💰 각자 <b>{G.fmt(amt)}</b>\n⏳ 승부 중…")
        if card:
            vid = await shop.busy(lambda _m: asyncio.to_thread(fx_duel.video, d["game"], *names, ra, rb, won, short(amt)))(message)
            sent = await message.reply_animation(io.BytesIO(vid), filename="duel.mp4", width=960, height=640, parse_mode="HTML", caption=cap)
            reveal = fx_duel.REVEAL
        else:
            import fx_dice
            vid = await shop.busy(lambda _m: asyncio.to_thread(fx_dice.duel_video, *names, ra, rb, won, short(amt)))(message)
            sent = await message.reply_video(io.BytesIO(vid), filename="duel.mp4", width=720, height=528, parse_mode="HTML", caption=cap, supports_streaming=True)
            reveal = vid.reveal
    except Exception as e:
        log.warning("duel video failed: %r", e)
        await G.say(message, text)
        return
    G._reveal_save(chat, sent.message_id, text, time.time() + reveal + G.REVEAL_LAG)
    asyncio.ensure_future(G._reveal_caption(sent, text, reveal))
