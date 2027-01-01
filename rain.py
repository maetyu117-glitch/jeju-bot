"""수빈이 돈벼락 (가상 포인트): 예고 없이 수빈이가 돈을 뿌리고, 먼저 줍는 사람들이 나눠 가짐. 몫은 랜덤, 기회는 모두 같음."""
import asyncio
import datetime as dt
import html
import io
import logging
import random
import re
import time

from telegram import InlineKeyboardButton, InlineKeyboardMarkup

import fast
import games as G

log = logging.getLogger("jejubot")
KST = dt.timezone(dt.timedelta(hours=9))
만, 억 = 10**4, 10**8
TOTAL, SLOTS, OPEN = 100 * 만, 10, 300     # 저절로 뿌릴 때 총액 · 줍는 사람 수 · 마감(초)
PER_DAY, HOURS, CROWD = 2, (13, 25), 3      # 하루 몇 번 · 오후 1시~새벽 1시 · 최근 20분에 떠든 사람 수
OWNER = 0
WORDS = ("돈벼락", "돈뿌리기", "수빈이돈벼락", "돈비")
_wait = set()


def setup(owner) -> None:
    global OWNER
    OWNER = owner
    G.db.executescript("""CREATE TABLE IF NOT EXISTS rain(id INTEGER PRIMARY KEY AUTOINCREMENT, chat_id INTEGER, ts REAL, parts TEXT, auto INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS rain_pick(rid INTEGER, user_id INTEGER, name TEXT, amt INTEGER, PRIMARY KEY(rid, user_id));""")
    G.db.commit()


def split(total, n, rng=random) -> list:
    """총액을 n명 몫으로 랜덤하게 (합이 정확히 총액, 천 원 단위)"""
    w = [rng.uniform(.3, 1) ** 2 for _ in range(n)]
    p = [max(1, int(total * x / sum(w)) // 1000 * 1000 or int(total * x / sum(w))) for x in w]
    p[0] += total - sum(p)
    rng.shuffle(p)
    return p


def crowd(now=None) -> int:
    """최근 20분에 떠든 사람 수"""
    import talk
    now = now or time.time()
    return sum(now - t < 1200 for t, _ in talk._seen.values())


def plan(day) -> list:
    """그날 언제 뿌릴지 (시각, 초). 날짜마다 다르고 아무에게도 안 알림"""
    k = f"rain_plan:{day}"
    r = G.db.execute("SELECT v FROM kv WHERE k=?", (k,)).fetchone()
    if r:
        return [float(x) for x in r[0].split(",") if x]
    base = dt.datetime.combine(day, dt.time(), KST).timestamp()
    ts = sorted(float(int(base + random.SystemRandom().uniform(HOURS[0], HOURS[1]) * 3600)) for _ in range(PER_DAY))
    G.db.execute("DELETE FROM kv WHERE k LIKE 'rain_plan:%' AND k<?", (f"rain_plan:{day - dt.timedelta(days=2)}",))
    G.db.execute("INSERT INTO kv(k, v) VALUES(?,?)", (k, ",".join(f"{t:.0f}" for t in ts)))
    G.db.commit()
    return ts


def due(now, chat) -> bool:
    """지금 뿌릴 때인지: 정해 둔 시각이 지났고, 사람이 있고, 그 시각 뒤로 아직 안 뿌렸으면. 3시간 넘게 조용하면 그 회차는 넘어감"""
    d = dt.datetime.fromtimestamp(now, KST).date()
    last = G.db.execute("SELECT MAX(ts) FROM rain WHERE chat_id=? AND auto=1", (chat,)).fetchone()[0] or 0
    return any(last < t <= now < t + 3 * 3600 for x in (d, d - dt.timedelta(days=1)) for t in plan(x)) and crowd(now) >= CROWD


def post(rid):
    ts, parts = G.db.execute("SELECT ts, parts FROM rain WHERE id=?", (rid,)).fetchone()
    parts = [int(x) for x in parts.split(",")]
    rows = G.db.execute("SELECT user_id, name, amt FROM rain_pick WHERE rid=? ORDER BY rowid", (rid,)).fetchall()
    left = len(parts) - len(rows)
    live = left > 0 and time.time() - ts < OPEN
    text = f"💸 <b>수빈이 돈벼락!!</b> 총 <b>{G.fmt(sum(parts))}</b>\n" + (f"자기들~ 수빈이가 용돈 뿌린다! 먼저 줍는 <b>{len(parts)}명</b>이 가져가 💋" if live else "🔒 <b>다 주웠어요!</b>" if not left else "🔒 <b>줍기 끝!</b> 남은 돈은 수빈이가 챙겼어요")
    best = max((a for *_, a in rows), default=0)
    text += "".join(f'\n{"👑" if a == best and not live else "┣"} <a href="tg://user?id={u}">{html.escape(n[:16])}</a> +{G.fmt(a)}' for u, n, a in rows)
    kb = InlineKeyboardMarkup([[InlineKeyboardButton(f"💸 줍기! (남은 돈봉투 {left})", callback_data=f"rn:{rid}", api_kwargs={"style": "success"})]]) if live else None
    return text, kb


async def drop(bot, chat, total=TOTAL, slots=SLOTS, auto=0) -> None:
    import fx_earn
    rid = G.db.execute("INSERT INTO rain(chat_id, ts, parts, auto) VALUES(?,?,?,?)", (chat, time.time(), ",".join(map(str, split(total, slots))), auto)).lastrowid
    G.db.commit()  # 먼저 적어 둠 → 두 번 안 뿌림
    log.info("rain %s total=%s slots=%s auto=%s", rid, total, slots, auto)
    try:
        v = await asyncio.to_thread(fx_earn.rain)
    except Exception as e:
        log.warning("rain video failed: %r", e)
        v = None
    G.db.execute("UPDATE rain SET ts=? WHERE id=?", (time.time(), rid))
    G.db.commit()
    text, kb = post(rid)
    if v:
        m = await fast.patient(lambda: bot.send_animation(chat, io.BytesIO(v), filename="rain.mp4", width=960, height=640, caption=G.prem_fn(text), parse_mode="HTML", reply_markup=kb))
    else:
        m = await fast.patient(lambda: bot.send_message(chat, G.prem_fn(text), parse_mode="HTML", reply_markup=kb))

    async def close():
        await asyncio.sleep(OPEN + 1)
        await show(m, rid)
    asyncio.ensure_future(close())


async def show(m, rid) -> None:
    text, kb = post(rid)
    try:
        await (m.edit_text if m.text else m.edit_caption)(G.prem_fn(text), parse_mode="HTML", reply_markup=kb)
    except Exception as e:
        if "not modified" not in str(e):
            log.warning("rain edit failed: %r", e)


async def on_button(update, context) -> None:
    q = update.callback_query
    rid, u, chat = int(q.data.split(":")[1]), q.from_user, q.message.chat_id
    r = G.db.execute("SELECT ts, parts FROM rain WHERE id=? AND chat_id=?", (rid, chat)).fetchone()
    if not r or u.is_bot:
        await q.answer()
        return
    parts = [int(x) for x in r[1].split(",")]
    had = G.db.execute("SELECT amt FROM rain_pick WHERE rid=? AND user_id=?", (rid, u.id)).fetchone()
    if had:
        await q.answer(f"이미 {G.fmt(had[0])} 주웠어요 👍")
        return
    n = G.db.execute("SELECT COUNT(*) FROM rain_pick WHERE rid=?", (rid,)).fetchone()[0]
    if n >= len(parts) or time.time() - r[0] >= OPEN:
        await q.answer("한발 늦었어요… 다음 돈벼락을 기다려요 💸")
        await show(q.message, rid)
        return
    G.balance(chat, u)  # 여기부터 commit 까지 await 없음 → 몫이 안 겹침
    G.db.execute("INSERT INTO rain_pick VALUES(?,?,?,?)", (rid, u.id, u.full_name, parts[n]))
    G.change(chat, u.id, parts[n])
    log.info("rain pick %s %s %s", rid, u.id, parts[n])
    await q.answer(f"💸 {G.fmt(parts[n])} 주웠어요!", show_alert=True)
    if rid not in _wait:  # 한꺼번에 눌러도 글은 모아서 고침
        _wait.add(rid)
        try:
            await asyncio.sleep(1.5)
        finally:
            _wait.discard(rid)
        await show(q.message, rid)


async def handle(msg, user, cmd) -> bool:
    t = cmd.split()
    if not t or t[0] not in WORDS:
        return False
    if user.id != OWNER:
        await G.say(msg, f"💸 <b>수빈이 돈벼락</b>\n하루 {PER_DAY}번, 아무도 모르는 시간에 수빈이가 <b>{G.fmt(TOTAL)}</b>을 뿌려요.\n먼저 줍는 {SLOTS}명이 가져가요. 방에 사람이 많을 때만 내려와요!")
        return True
    raw = " ".join(t[1:])
    m = re.search(r"(\d{1,2})\s*명", raw)
    slots = int(m[1]) if m else SLOTS
    amt = "".join((raw[:m.start()] + raw[m.end():]).split()) if m else "".join(raw.split())
    total = G.parse_amount(amt, 0) if amt else TOTAL
    if not total or not 1 <= slots <= 30 or not slots * 1000 <= total <= 10 * 억:
        await G.say(msg, "💸 이렇게 써 주세요\n<b>.돈벼락</b> · <b>.돈벼락 3000000 15명</b>  (1,000,000,000원, 30명까지)")
        return True
    await drop(msg.get_bot(), msg.chat_id, total, slots)
    return True


async def tick(context) -> None:
    if due(time.time(), context.job.data):
        await drop(context.bot, context.job.data, auto=1)


KEYS = {w: (lambda m, u, w=w: handle(m, u, w)) for w in WORDS}
