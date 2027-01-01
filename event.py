"""이벤트 참여 명단: 방장이 .이벤트 제목 → 참여 버튼 → .명단 / .마감. 뽑는 것은 방장이 직접 함 (봇은 뽑지 않음)."""
import asyncio
import html
import logging
import time

from telegram import InlineKeyboardButton, InlineKeyboardMarkup

log = logging.getLogger("jejubot")
db = say = prem = None
OWNER = 0
SHOW = 80  # 이벤트 글에 보이는 이름 수 (전체는 .명단)
GAP = 2.0  # 여러 명이 한꺼번에 눌러도 글은 이 간격(초)으로만 고침
_waiting = set()


def setup(_db, _say, _prem, owner) -> None:
    global db, say, prem, OWNER
    db, say, prem, OWNER = _db, _say, _prem, owner
    db.executescript("""
    CREATE TABLE IF NOT EXISTS event(id INTEGER PRIMARY KEY AUTOINCREMENT, chat_id INTEGER, title TEXT, mid INTEGER, open INTEGER DEFAULT 1, ts REAL);
    CREATE TABLE IF NOT EXISTS event_join(event_id INTEGER, user_id INTEGER, name TEXT, ts REAL, PRIMARY KEY(event_id, user_id));
    """)


def _last(chat):
    r = db.execute("SELECT id, title, mid, open FROM event WHERE chat_id=? ORDER BY id DESC LIMIT 1", (chat,)).fetchone()
    return dict(zip(("id", "title", "mid", "open"), r)) if r else None


def _names(eid):
    return [(i, " ".join(n.split())[:20] or "이름 없음") for i, n in
            db.execute("SELECT user_id, name FROM event_join WHERE event_id=? ORDER BY rowid", (eid,)).fetchall()]


def _lines(chat, eid):
    gone = {r[0] for r in db.execute("SELECT user_id FROM left_ban WHERE chat_id=?", (chat,)).fetchall()}
    return [f'{k}. <a href="tg://user?id={i}">{html.escape(n)}</a>' + (" <i>(나감)</i>" if i in gone else "")
            for k, (i, n) in enumerate(_names(eid), 1)]


def _post(chat, e):
    rows = _lines(chat, e["id"])
    text = f"🎁 <b>{html.escape(e['title'])}</b>\n\n" + ("👇 버튼을 누르면 참여돼요 <i>(한 사람당 한 번 · 무료)</i>\n" if e["open"] else "🔒 <b>참여 마감</b>\n")
    text += f"\n🙋 <b>참여자 {len(rows)}명</b>\n" + ("\n".join(rows[:SHOW]) or "<i>아직 없어요. 첫 번째로 참여해 보세요!</i>")
    if len(rows) > SHOW:
        text += f"\n<i>… 외 {len(rows) - SHOW}명</i>"
    kb = InlineKeyboardMarkup([[InlineKeyboardButton(f"🙋 참여하기 ({len(rows)}명)", callback_data=f"ev:{e['id']}", api_kwargs={"style": "success"})]]) if e["open"] else None
    return text, kb


async def _refresh(bot, chat, eid) -> None:
    """이벤트 글의 명단을 지금 상태로 고침. 붐빌 때는 모아서 한 번에."""
    if eid in _waiting:
        return
    _waiting.add(eid)
    try:
        await asyncio.sleep(GAP)
    finally:
        _waiting.discard(eid)
    e = _last(chat)
    if e and e["id"] == eid and e["mid"]:
        await _edit(bot, chat, e)


async def _edit(bot, chat, e) -> None:
    text, kb = _post(chat, e)
    for _ in range(3):
        try:
            await bot.edit_message_text(prem(text), chat_id=chat, message_id=e["mid"], parse_mode="HTML", reply_markup=kb)
            return
        except Exception as x:
            wait = getattr(x, "retry_after", None)
            if wait is None:
                if "not modified" not in str(x):
                    log.warning("event edit failed: %r", x)
                return
            await asyncio.sleep(float(getattr(wait, "total_seconds", lambda: wait)()) + 1)


async def _send(msg, chat, e, bot) -> None:
    """이벤트 글을 맨 아래에 새로 올리고 예전 글은 지움."""
    text, kb = _post(chat, e)
    m = await bot.send_message(chat, prem(text), parse_mode="HTML", reply_markup=kb)
    db.execute("UPDATE event SET mid=? WHERE id=?", (m.message_id, e["id"]))
    db.commit()
    if e["mid"]:
        try:
            await bot.delete_message(chat, e["mid"])
        except Exception:
            pass


async def handle(msg, user, cmd, bot) -> bool:
    if "".join(cmd.split()) in ("마감취소", "명단다시", "다시명단", "이벤트다시", "이벤트재개", "명단열기", "다시열기"):   # 마감한 명단을 그대로 다시 엶
        e = _last(msg.chat_id)
        if user.id != OWNER:
            await say(msg, "🔒 이벤트는 방장만 열 수 있어요.")
        elif not e:
            await say(msg, "🎁 아직 연 이벤트가 없어요.")
        else:
            if not e["open"]:
                db.execute("UPDATE event SET open=1 WHERE id=?", (e["id"],))
                db.commit()
                log.info("event reopen %s", e["id"])
            await _send(msg, msg.chat_id, _last(msg.chat_id), bot)
        return True
    t = cmd.split(None, 1)
    if not t or t[0] not in ("이벤트", "명단", "참여명단", "마감", "이벤트마감"):
        return False
    chat, boss, e = msg.chat_id, user.id == OWNER, _last(msg.chat_id)
    what, rest = t[0], t[1].strip() if len(t) > 1 else ""
    if what == "이벤트":
        if not rest:
            if e and e["open"]:
                await _send(msg, chat, e, bot)
            else:
                await say(msg, "🎁 지금 열린 이벤트가 없어요." + ("\n<b>.이벤트 배민쿠폰 20만원</b> 처럼 제목을 붙이면 참여를 받아요." if boss else ""))
        elif not boss:
            await say(msg, "🔒 이벤트는 방장만 열 수 있어요.")
        elif e and e["open"]:
            await say(msg, f"⏳ 지금 <b>{html.escape(e['title'])}</b> 이벤트를 받는 중이에요. 먼저 <b>.마감</b> 을 해 주세요.")
        else:
            db.execute("INSERT INTO event(chat_id, title, ts) VALUES(?,?,?)", (chat, rest[:120], time.time()))
            db.commit()
            log.info("event open %s", rest[:40])
            await _send(msg, chat, _last(chat), bot)
        return True
    if not boss:
        await say(msg, "🔒 명단과 마감은 방장만 쓸 수 있어요.")
        return True
    if not e:
        await say(msg, "🎁 아직 연 이벤트가 없어요. <b>.이벤트 배민쿠폰 20만원</b> 처럼 시작해 주세요.")
        return True
    if "마감" in what:
        if not e["open"]:
            await say(msg, "🔒 이미 마감했어요. <b>.명단</b> 으로 참여자를 볼 수 있어요.")
            return True
        db.execute("UPDATE event SET open=0 WHERE id=?", (e["id"],))
        db.commit()
        e["open"] = 0
        log.info("event close %s", e["id"])
        if e["mid"]:
            await _edit(bot, chat, e)
    rows = _lines(chat, e["id"])
    head = f"📋 <b>{html.escape(e['title'])}</b>\n참여자 <b>{len(rows)}명</b> · {'받는 중' if e['open'] else '마감'}\n\n"
    for k in range(0, max(1, len(rows)), 90):
        await say(msg, (head if k == 0 else "") + ("\n".join(rows[k:k + 90]) or "<i>아직 참여자가 없어요.</i>"))
    return True


async def on_button(update, context) -> None:
    q = update.callback_query
    chat, u, eid = q.message.chat_id, q.from_user, int(q.data.split(":")[1])
    e = _last(chat)
    if not e or e["id"] != eid or not e["open"]:
        await q.answer("마감된 이벤트예요 🔒")
        return
    if u.is_bot:
        await q.answer()
        return
    new = db.execute("INSERT OR IGNORE INTO event_join VALUES(?,?,?,?)", (eid, u.id, u.full_name, time.time())).rowcount
    db.commit()
    no = [i for i, _ in _names(eid)].index(u.id) + 1
    await q.answer(f"참여 완료! {no}번이에요 🎉" if new else f"이미 참여했어요 ({no}번) 👍")
    if new:
        log.info("event join %s %s no=%s", eid, u.id, no)
        await _refresh(context.bot, chat, eid)
