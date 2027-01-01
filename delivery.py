"""배달 알바 (가상 포인트): 방이 북적일 때 주문이 뜨고, 먼저 잡은 사람이 길을 골라 배달. 길마다 성공 확률·배달비가 버튼에 적혀 있음."""
import asyncio
import datetime as dt
import html
import io
import logging
import random
import time

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, InputMediaAnimation

import fast
import games as G
import rain

log = logging.getLogger("jejubot")
KST = dt.timezone(dt.timedelta(hours=9))
만 = 10**4
GAP = (40 * 60, 80 * 60)   # 주문 사이 간격(초)
WAIT, PICK = 600, 120      # 아무도 안 잡으면 사라짐 · 길을 안 고르면 시내길로
FOODS = ("흑돼지 2인분", "고기국수 세 그릇", "갈치조림", "해물라면", "전복죽", "치킨 두 마리", "모둠회 한 접시", "한라봉 한 상자", "오메기떡", "딱새우 한 판", "한치물회", "족발 대자")
PLACES = ("함덕 해수욕장", "성산일출봉 앞", "협재 펜션", "서귀포 올레시장", "애월 카페거리", "중문 호텔", "우도 선착장", "용두암", "노형동 오피스텔", "월정리 민박", "한라산 입구", "동문시장")
#         이름, 성공 확률(%), 배달비 몇 배
ROUTES = (("🏙 시내길", 100, 1), ("🌊 해안도로", 60, 2), ("⛰ 한라산 지름길", 25, 5))
OOPS = ("", "파도에 음식이 젖었어요…", "노루를 피하다 음식을 쏟았어요…")
WORDS = ("배달", "배달알바", "배달하기", "배달왕", "배달순위")
OWNER = 0


def setup(owner) -> None:
    global OWNER
    OWNER = owner
    G.db.execute("CREATE TABLE IF NOT EXISTS delivery(id INTEGER PRIMARY KEY AUTOINCREMENT, chat_id INTEGER, mid INTEGER, ts REAL, food TEXT, place TEXT, pay INTEGER, "
                 "user_id INTEGER DEFAULT 0, name TEXT, took REAL DEFAULT 0, route INTEGER DEFAULT -1, got INTEGER DEFAULT 0, over INTEGER DEFAULT 0)")
    G.db.commit()


COLS = "id chat_id mid ts food place pay user_id name took route got over".split()


def order(i) -> dict:
    r = G.db.execute(f"SELECT {','.join(COLS)} FROM delivery WHERE id=?", (i,)).fetchone()
    return dict(zip(COLS, r)) if r else None


def _next(v=None):
    if v:
        G.db.execute("INSERT OR REPLACE INTO kv(k, v) VALUES('delivery_next', ?)", (str(v),))
        G.db.commit()
        return v
    r = G.db.execute("SELECT v FROM kv WHERE k='delivery_next'").fetchone()
    return float(r[0]) if r else 0


def post(o):
    head = f"🛵 <b>배달 주문!</b>\n┣ 🍱 {o['food']}\n┣ 📍 {o['place']}\n┗ 💰 배달비 <b>{G.fmt(o['pay'])}</b>\n\n"
    btn = lambda t, d, s=None: InlineKeyboardButton(t, callback_data=d, api_kwargs={"style": s} if s else None)
    if not o["user_id"]:
        if o["over"]:
            return head + "⌛ 아무도 안 잡아서 수빈이가 먹었어요 😋", None
        return head + "먼저 누르는 사람이 배달해요!", InlineKeyboardMarkup([[btn("🛵 내가 배달할게요!", f"dl:t:{o['id']}", "success")]])
    who = f'<a href="tg://user?id={o["user_id"]}">{html.escape(o["name"][:16])}</a>'
    if o["route"] < 0:
        return head + f"🙋 {who} 님이 잡았어요! <b>어느 길로 갈까요?</b> <i>({PICK // 60}분 안에)</i>", InlineKeyboardMarkup(
            [[btn(f"{n} · 성공 {p}% · {G.fmt(o['pay'] * m)}", f"dl:r:{o['id']}:{k}", "primary")] for k, (n, p, m) in enumerate(ROUTES)])
    n = ROUTES[o["route"]][0]
    return head + (f"✅ {who} 님이 {n}로 배달 완료! <b>+{G.fmt(o['got'])}</b>" if o["got"] else f"💥 {who} 님 {n}에서 {OOPS[o['route']]} 배달비 0원"), None


async def new(bot, chat) -> None:
    _next(time.time() + random.uniform(*GAP))
    i = G.db.execute("INSERT INTO delivery(chat_id, ts, food, place, pay) VALUES(?,?,?,?,?)",
                     (chat, time.time(), random.choice(FOODS), random.choice(PLACES), random.randint(3, 15) * 만)).lastrowid
    G.db.commit()
    text, kb = post(order(i))
    try:
        m = await fast.patient(lambda: bot.send_message(chat, G.prem_fn(text), parse_mode="HTML", reply_markup=kb))
        G.db.execute("UPDATE delivery SET mid=? WHERE id=?", (m.message_id, i))
    except Exception as e:
        log.warning("delivery post failed: %r", e)
        G.db.execute("UPDATE delivery SET over=1 WHERE id=?", (i,))
    G.db.commit()


def take(i, user) -> bool:
    """먼저 누른 사람만 (await 없음)"""
    c = G.db.execute("UPDATE delivery SET user_id=?, name=?, took=? WHERE id=? AND user_id=0 AND over=0", (user.id, user.full_name, time.time(), i))
    G.db.commit()
    return c.rowcount == 1


def finish(i, k, rng=random) -> dict:
    """길을 정하고 바로 정산 (await 없음 → 두 번 못 받음) → 주문, 이미 끝났으면 None"""
    o = order(i)
    if not o or not o["user_id"] or o["route"] >= 0:
        return None
    _, p, m = ROUTES[k]
    got = o["pay"] * m if rng.random() * 100 < p else 0
    G.db.execute("UPDATE delivery SET route=?, got=?, over=1 WHERE id=?", (k, got, i))
    from duel import _User
    G.balance(o["chat_id"], _User(o["user_id"], o["name"]))
    G.change(o["chat_id"], o["user_id"], got)
    log.info("delivery %s %s route=%s got=%s", i, o["user_id"], k, got)
    return order(i)


async def _edit(bot, o, text, kb=None) -> None:
    try:
        await bot.edit_message_text(G.prem_fn(text), o["chat_id"], o["mid"], parse_mode="HTML", reply_markup=kb)
    except Exception as e:
        log.warning("delivery edit failed: %r", e)


async def ride(bot, o) -> None:
    """달리는 영상 → 도착하면 결과 글"""
    import fx_earn
    text = post(o)[0]
    try:
        v = await asyncio.to_thread(fx_earn.ride, o["route"], o["food"], o["place"], G.fmt(o["got"]) if o["got"] else "")
        m = await bot.edit_message_media(InputMediaAnimation(io.BytesIO(v), caption=G.prem_fn(f"🛵 {html.escape(o['name'][:16])} 님이 {ROUTES[o['route']][0]}로 달리는 중…"), parse_mode="HTML",
                                                             filename="ride.mp4", width=960, height=640), o["chat_id"], o["mid"])
        G._reveal_save(o["chat_id"], o["mid"], text, time.time() + fx_earn.RIDE_REVEAL + G.REVEAL_LAG)
        await G._reveal_caption(m, text, fx_earn.RIDE_REVEAL)
    except Exception as e:
        log.warning("delivery video failed: %r", e)
        await _edit(bot, o, text)


async def on_button(update, context) -> None:
    q = update.callback_query
    a = q.data.split(":")
    i, u = int(a[2]), q.from_user
    o = order(i)
    if not o or o["chat_id"] != q.message.chat_id or u.is_bot:
        await q.answer()
        return
    if a[1] == "t":
        if not take(i, u):
            await q.answer("앗, 다른 분이 먼저 잡았어요 🛵")
            return
        await q.answer("주문을 잡았어요! 길을 골라 주세요 🛵")
        o = order(i)
        await _edit(context.bot, o, *post(o))
        return
    if u.id != o["user_id"]:
        await q.answer("주문을 잡은 분만 고를 수 있어요 🙅")
        return
    o = finish(i, int(a[3]))
    await q.answer("출발! 🛵" if o else "이미 배달이 끝났어요")
    if o:
        import mission
        mission.hit(o["chat_id"], u.id, "work")
        await ride(context.bot, o)


def board(chat) -> str:
    rows = G.db.execute("SELECT name, COUNT(*), SUM(got), user_id FROM delivery WHERE chat_id=? AND route>=0 GROUP BY user_id ORDER BY SUM(got) DESC LIMIT 10", (chat,)).fetchall()
    live = G.db.execute("SELECT 1 FROM delivery WHERE chat_id=? AND over=0 AND user_id=0", (chat,)).fetchone()
    return ("🛵 <b>배달 알바</b>\n방이 북적이면 한 시간에 한 번쯤 주문이 떠요. 먼저 누른 사람이 배달!\n"
            + "\n".join(f"┣ {n} · 성공 {p}% · 배달비 {m}배" for n, p, m in ROUTES) + ("\n\n🔔 <b>지금 기다리는 주문이 있어요!</b>" if live else "")
            + ("\n\n🏆 <b>배달왕</b>\n" + "\n".join(f"{('🥇', '🥈', '🥉')[k] if k < 3 else f'{k + 1}.'} {html.escape(n[:16])} · {G.fmt(s)} · {c}번" for k, (n, c, s, _) in enumerate(rows)) if rows else ""))


async def show(msg, user) -> None:
    await G.say(msg, board(msg.chat_id))


KEYS = {w: show for w in WORDS}


async def handle(msg, user, cmd) -> bool:
    t = cmd.split()
    if not t or t[0] not in WORDS:
        return False
    if len(t) > 1 and user.id == OWNER and t[1] in ("지금", "주문", "시작"):
        await new(msg.get_bot(), msg.chat_id)
    else:
        await show(msg, user)
    return True


async def tick(context) -> None:
    now, chat = time.time(), context.job.data
    for (i,) in G.db.execute("SELECT id FROM delivery WHERE chat_id=? AND over=0", (chat,)).fetchall():
        o = order(i)
        if not o["user_id"] and now - o["ts"] > WAIT:
            G.db.execute("UPDATE delivery SET over=1 WHERE id=? AND user_id=0", (i,))
            G.db.commit()
            await _edit(context.bot, order(i), *post(order(i)))
        elif o["user_id"] and now - o["took"] > PICK:
            o = finish(i, 0)
            if o:
                await ride(context.bot, o)
    if not _next():
        _next(now + random.uniform(10 * 60, 30 * 60))
    elif now >= _next() and 10 <= (dt.datetime.fromtimestamp(now, KST).hour - 3) % 24 + 3 <= 26 and rain.crowd(now) >= rain.CROWD:
        await new(context.bot, chat)
