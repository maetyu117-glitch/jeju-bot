"""은행 털기 (가상 포인트): 1분 동안 같이 털 사람을 모음. 모일수록 성공 확률이 올라가고, 성공하면 건 돈의 2.2배, 실패하면 건 돈은 벌금."""
import asyncio
import html
import io
import logging
import random
import time

from telegram import InlineKeyboardButton, InlineKeyboardMarkup

import fast
import games as G

log = logging.getLogger("jejubot")
만 = 10**4
LOBBY, COOL, MAX = 60, 600, 10
STAKE, LOW, HIGH = 10 * 만, 만, 1000 * 만
CHANCE = {2: 30, 3: 36, 4: 40, 5: 44, 6: 47, 7: 50}   # 명수 → 성공 %, 8명부터 52
WIN, GOLD_P, GOLD = 220, 5, 500                       # 성공하면 건 돈의 %, 성공했을 때 황금 금고일 확률(%)과 그때 %
WORDS = ("은행털기", "은행강도", "금고털기", "한탕")
_wait = set()


def setup() -> None:
    G.db.executescript("""CREATE TABLE IF NOT EXISTS heist(id INTEGER PRIMARY KEY AUTOINCREMENT, chat_id INTEGER, by INTEGER, stake INTEGER, ts REAL, mid INTEGER DEFAULT 0, state TEXT DEFAULT 'open');
        CREATE TABLE IF NOT EXISTS heist_crew(hid INTEGER, user_id INTEGER, name TEXT, PRIMARY KEY(hid, user_id));""")
    G.db.commit()


def chance(n) -> int:
    return 0 if n < 2 else CHANCE.get(n, 52)


def _open(chat):
    return G.db.execute("SELECT id, by, stake, ts, mid FROM heist WHERE chat_id=? AND state='open'", (chat,)).fetchone()


def crew(i) -> list:
    return G.db.execute("SELECT user_id, name FROM heist_crew WHERE hid=? ORDER BY rowid", (i,)).fetchall()


def _names(rows) -> str:
    return ", ".join(f'<a href="tg://user?id={u}">{html.escape(n[:14])}</a>' for u, n in rows)


def join(i, chat, user) -> str:
    """참가비를 바로 냄 (await 없음) → 안 되면 이유"""
    r = G.db.execute("SELECT stake, state FROM heist WHERE id=? AND chat_id=?", (i, chat)).fetchone()
    if not r or r[1] != "open":
        return "이미 출발했어요 🏃"
    rows = crew(i)
    if any(u == user.id for u, _ in rows):
        return "이미 팀원이에요 😎"
    if len(rows) >= MAX:
        return f"{MAX}명이 꽉 찼어요"
    if G.balance(chat, user) < r[0]:
        return f"돈이 모자라요. {G.fmt(r[0])}이 있어야 해요 💸"
    G.db.execute("INSERT INTO heist_crew VALUES(?,?,?)", (i, user.id, user.full_name))
    G.change(chat, user.id, -r[0])
    return ""


def post(i):
    stake, by, ts = G.db.execute("SELECT stake, by, ts FROM heist WHERE id=?", (i,)).fetchone()
    rows = crew(i)
    n = len(rows)
    text = (f"🥷 <b>은행 털기, 같이 할 사람!</b>\n┣ 💰 준비물 값 <b>{G.fmt(stake)}</b>씩\n┣ 💎 성공하면 한 사람에 <b>{G.fmt(stake * WIN // 100)}</b> (가끔 황금 금고 {G.fmt(stake * GOLD // 100)})\n"
            f"┣ 🚨 실패하면 준비물 값은 벌금\n┗ 👥 {n}명: {_names(rows)}\n\n🎯 성공 확률 <b>{chance(n)}%</b>" + (" <i>(2명부터 출발)</i>" if n < 2 else "")
            + f"\n<i>모일수록 올라가요: " + " · ".join(f"{k}명 {v}%" for k, v in CHANCE.items()) + f" · 8명 52%\n{LOBBY}초 뒤 출발!</i>")
    b = lambda t, d, s: InlineKeyboardButton(t, callback_data=d, api_kwargs={"style": s})
    return text, InlineKeyboardMarkup([[b(f"🥷 나도 낀다! ({n}/{MAX})", f"hs:j:{i}", "success")], [b("✖️ 그만두기", f"hs:x:{i}", "danger")]])


def cancel(i) -> bool:
    """모두에게 돌려줌 (await 없음)"""
    c = G.db.execute("UPDATE heist SET state='off' WHERE id=? AND state='open'", (i,))
    if c.rowcount != 1:
        return False
    chat, stake = G.db.execute("SELECT chat_id, stake FROM heist WHERE id=?", (i,)).fetchone()
    for u, _ in crew(i):
        G.add_points(chat, u, stake)
    G.db.commit()
    return True


def settle(i, rng=random):
    """결과를 정하고 바로 지급 (await 없음) → (성공, 황금, 한 사람 몫)"""
    c = G.db.execute("UPDATE heist SET state='done' WHERE id=? AND state='open'", (i,))
    if c.rowcount != 1:
        return None
    chat, stake = G.db.execute("SELECT chat_id, stake FROM heist WHERE id=?", (i,)).fetchone()
    rows = crew(i)
    ok = rng.random() * 100 < chance(len(rows))
    gold = ok and rng.random() * 100 < GOLD_P
    amt = stake * (GOLD if gold else WIN) // 100 if ok else 0
    for u, _ in rows:
        G.add_points(chat, u, amt)
    G.db.commit()
    log.info("heist %s n=%s stake=%s ok=%s gold=%s", i, len(rows), stake, ok, gold)
    import mission
    for u, _ in rows:
        mission.hit(chat, u, "game")
    return ok, gold, amt


async def _edit(bot, chat, mid, text, kb=None) -> None:
    try:
        await bot.edit_message_text(G.prem_fn(text), chat, mid, parse_mode="HTML", reply_markup=kb)
    except Exception as e:
        if "not modified" not in str(e):
            log.warning("heist edit failed: %r", e)


async def go(bot, chat, i) -> None:
    mid, stake = G.db.execute("SELECT mid, stake FROM heist WHERE id=?", (i,)).fetchone()
    rows = crew(i)
    if len(rows) < 2:
        if cancel(i):
            await _edit(bot, chat, mid, "🥷 혼자서는 은행을 못 털어요… 준비물 값은 돌려드렸어요.")
        return
    r = settle(i)
    if not r:
        return
    ok, gold, amt = r
    who = _names(rows)
    text = (f"{'👑 <b>황금 금고가 열렸다!!</b>' if gold else '💰 <b>은행 털기 성공!</b>'}\n{who}\n한 사람에 <b>+{G.fmt(amt)}</b>" if ok
            else f"🚨 <b>경찰이다! 모두 잡혔어요…</b>\n{who}\n벌금 {G.fmt(stake)}씩")
    await _edit(bot, chat, mid, f"🥷 <b>{len(rows)}명 출발!</b> {who}\n은행으로 가는 중…")
    import fx_earn
    try:
        v = await asyncio.to_thread(fx_earn.heist, len(rows), ok, gold, G.fmt(amt) if ok else "")
        m = await fast.patient(lambda: bot.send_animation(chat, io.BytesIO(v), filename="heist.mp4", width=960, height=640, parse_mode="HTML",
                                                          caption=G.prem_fn(f"🥷 {len(rows)}명이 금고 앞에 도착! 성공 확률 <b>{chance(len(rows))}%</b>\n철컥… 철컥…")))
        G._reveal_save(chat, m.message_id, text, time.time() + fx_earn.HEIST_REVEAL + G.REVEAL_LAG)
        await G._reveal_caption(m, text, fx_earn.HEIST_REVEAL)
    except Exception as e:
        log.warning("heist video failed: %r", e)
        await fast.patient(lambda: bot.send_message(chat, G.prem_fn(text), parse_mode="HTML"))


async def on_button(update, context) -> None:
    q = update.callback_query
    _, a, i = q.data.split(":")
    i, u, chat = int(i), q.from_user, q.message.chat_id
    if a == "x":
        r = G.db.execute("SELECT by FROM heist WHERE id=? AND chat_id=?", (i, chat)).fetchone()
        if not r or u.id != r[0]:
            await q.answer("처음 모은 사람만 그만둘 수 있어요 🙅")
            return
        ok = cancel(i)
        await q.answer("준비물 값을 돌려드렸어요" if ok else "이미 출발했어요 🏃")
        if ok:
            await _edit(context.bot, chat, q.message.message_id, "🥷 은행 털기를 그만뒀어요. 준비물 값은 모두 돌려드렸어요.")
        return
    no = "" if u.is_bot else join(i, chat, u)
    await q.answer(no or "팀에 들어왔어요! 곧 출발해요 🥷")
    if no or i in _wait:
        return
    _wait.add(i)
    try:
        await asyncio.sleep(1.2)
    finally:
        _wait.discard(i)
    if G.db.execute("SELECT state FROM heist WHERE id=?", (i,)).fetchone()[0] == "open":
        await _edit(context.bot, chat, q.message.message_id, *post(i))


async def handle(msg, user, cmd) -> bool:
    s = "".join(cmd.split())
    w = next((w for w in WORDS if s.startswith(w)), None)
    if not w:
        return False
    chat, raw = msg.chat_id, s[len(w):]
    bal = G.balance(chat, user)
    stake = G.parse_amount(raw, min(bal, HIGH)) if raw else STAKE
    if not stake or not LOW <= stake <= HIGH:
        await G.say(msg, f"🥷 이렇게 써 주세요 <b>.은행털기</b> · <b>.은행털기 500000</b>\n<i>준비물 값 {G.fmt(LOW)}~{G.fmt(HIGH)}</i>")
        return True
    if _open(chat):
        await G.say(msg, "🥷 지금 모으는 팀이 있어요! 위 글에서 <b>나도 낀다</b>를 눌러 주세요.")
        return True
    last = G.db.execute("SELECT MAX(ts) FROM heist WHERE chat_id=? AND state='done'", (chat,)).fetchone()[0] or 0
    wait = last + LOBBY + COOL - time.time()
    if wait > 0:
        await G.say(msg, f"🚓 아직 경찰이 돌아다녀요. <b>{int(wait // 60) + 1}분</b> 뒤에 다시 털 수 있어요.")
        return True
    if bal < stake:
        await G.say(msg, f"💸 {G.mention(user)} 님, 준비물 값 <b>{G.fmt(stake)}</b>이 모자라요. (지갑 {G.fmt(bal)})")
        return True
    i = G.db.execute("INSERT INTO heist(chat_id, by, stake, ts) VALUES(?,?,?,?)", (chat, user.id, stake, time.time())).lastrowid
    join(i, chat, user)
    text, kb = post(i)
    m = await G.say(msg, text, reply_markup=kb)
    if m is not None:
        G.db.execute("UPDATE heist SET mid=? WHERE id=?", (m.message_id, i))
        G.db.commit()
    else:
        cancel(i)
    return True


async def tick(context) -> None:
    """1분이 지난 팀 출발 (봇이 다시 켜져도 이어짐)"""
    for i, chat in G.db.execute("SELECT id, chat_id FROM heist WHERE state='open' AND ts<?", (time.time() - LOBBY,)).fetchall():
        context.application.create_task(go(context.bot, chat, i))


KEYS = {w: (lambda m, u, w=w: handle(m, u, w)) for w in WORDS}
