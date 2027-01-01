"""채팅왕: 하루·일주일 동안 채팅을 많이 한 사람에게 상품. 매일 밤 12시, 매주 월요일 0시에 발표. 상품은 방장이 직접 보냄."""
import asyncio
import datetime as dt
import html
import io
import json
import logging
import time

import games as G

log = logging.getLogger("jejubot")
KST = dt.timezone(dt.timedelta(hours=9))
OWNER = 0
PRIZE = {"d": ["배민쿠폰"], "w": ["배민쿠폰"]}  # 1등부터 순서대로 (.채팅왕 상품 으로 바꿈)
START = dt.date(2027, 1, 1)                # 이날 0시부터 진짜로 셈. 그 전에는 연습 순위만 보여 주고 발표·상품 없음
COOL = 5                                   # 같은 사람 글은 이 초에 한 번만 셈
MEDAL = ("🥇", "🥈", "🥉")
KIND = {"d": "하루", "w": "일주일"}
WORDS = ("채팅왕", "수다왕", "채팅랭킹", "채팅순위")
_seen = {}                                 # (방, 사람) → (시각, 글)


def today():
    return dt.datetime.now(KST).date()


def monday(day):
    return day - dt.timedelta(days=day.weekday())


def setup(owner, chat=0) -> None:
    global OWNER
    OWNER = owner
    G.db.executescript("""
    CREATE TABLE IF NOT EXISTS talk(day TEXT, chat_id INTEGER, user_id INTEGER, name TEXT, n INTEGER, PRIMARY KEY(day, chat_id, user_id));
    CREATE TABLE IF NOT EXISTS talk_king(kind TEXT, start TEXT, chat_id INTEGER, no INTEGER, user_id INTEGER, name TEXT, n INTEGER, prize INTEGER,
        PRIMARY KEY(kind, start, chat_id, no));
    """)
    G.db.execute("DELETE FROM talk WHERE day<?", ((today() - dt.timedelta(days=40)).isoformat(),))
    if chat and not _kv(f"talk_done:d:{chat}"):  # 처음 켤 때: 이미 센 이번 주 채팅을 옮겨 오고, 지난 기간은 시상하지 않음
        rows = G.db.execute("SELECT date(hour*3600+32400,'unixepoch'), user_id, sum(n) FROM daychat WHERE chat_id=? GROUP BY 1, 2", (chat,)).fetchall()
        for day, uid, n in rows:
            nm = (G.db.execute("SELECT name FROM users WHERE chat_id=? AND user_id=?", (chat, uid)).fetchone() or ["이름 없음"])[0]
            G.db.execute("INSERT OR IGNORE INTO talk VALUES(?,?,?,?,?)", (day, chat, uid, nm, n))
        _kv_set(f"talk_done:d:{chat}", (today() - dt.timedelta(days=1)).isoformat())
        _kv_set(f"talk_done:w:{chat}", (monday(today()) - dt.timedelta(days=7)).isoformat())
    G.db.commit()


def _kv(k):
    r = G.db.execute("SELECT v FROM kv WHERE k=?", (k,)).fetchone()
    return r[0] if r else None


def _kv_set(k, v):
    G.db.execute("INSERT OR REPLACE INTO kv(k, v) VALUES(?, ?)", (k, v))


def prizes(chat):
    return {**PRIZE, **json.loads(_kv(f"talk_prize:{chat}") or "{}")}


def _gift(items):
    return "🎁 1등 <b>" + html.escape(items[0]) + "</b>" if len(items) == 1 else " · ".join(f"{MEDAL[i]} <b>{html.escape(x)}</b>" for i, x in enumerate(items))


def on_chat(msg, user) -> None:
    """명령이 아닌 채팅 한 번. 한 글자, 같은 말 반복, 연달아 치기는 안 셈."""
    text = (msg.text or msg.caption or "").strip()
    if user.is_bot or (msg.text and len(text) < 2):
        return
    key, now = (msg.chat_id, user.id), time.time()
    at, prev = _seen.get(key, (0, None))
    if now - at < COOL or (text and text == prev):
        return
    _seen[key] = (now, text)
    G.db.execute("INSERT INTO talk VALUES(?,?,?,?,1) ON CONFLICT(day, chat_id, user_id) DO UPDATE SET n=n+1, name=excluded.name",
                 (today().isoformat(), msg.chat_id, user.id, user.full_name))
    G.db.commit()
    import mission
    mission.hit(msg.chat_id, user.id, "chat")


def ranking(chat, kind, start):
    """[(사람, 이름, 채팅 수)] 많은 순. 방장은 상을 주는 쪽이라 뺌."""
    end = start + dt.timedelta(days=1 if kind == "d" else 7)
    if today() >= START:
        start = max(start, START)  # 연습 때 친 채팅은 빼고 셈
    return G.db.execute("SELECT user_id, max(name), sum(n) s FROM talk WHERE chat_id=? AND day>=? AND day<? AND user_id<>? GROUP BY user_id ORDER BY s DESC, min(rowid)",
                        (chat, start.isoformat(), end.isoformat(), OWNER)).fetchall()


def _nm(name):
    """안 보이는 글자로만 된 이름은 '이름 없음'."""
    return name[:20] if name and any(ord(c) > 32 and not 0xFE00 <= ord(c) <= 0xFE0F and c.isprintable() and not c.isspace() and c not in "\u3164\u115f\u1160\u2800" for c in name) else "이름 없음"


def _who(uid, name):
    return f'<a href="tg://user?id={uid}">{html.escape(_nm(name))}</a>'


def _left(kind):
    now = dt.datetime.now(KST)
    end = (today() if kind == "d" else monday(today()) + dt.timedelta(days=6)) + dt.timedelta(days=1)
    s = int((dt.datetime.combine(end, dt.time(), KST) - now).total_seconds())
    return f"{s // 86400}일 {s % 86400 // 3600}시간" if s >= 86400 else f"{s // 3600}시간 {s % 3600 // 60}분" if s >= 3600 else f"{s // 60 + 1}분"


def board(chat, uid, kind, top):
    rows = ranking(chat, kind, today() if kind == "d" else monday(today()))
    p = prizes(chat)[kind]
    out = [f"{'☀️ <b>오늘' if kind == 'd' else '📅 <b>이번 주'} 채팅왕</b>" + (f" · {_left(kind)} 남음" if today() >= START else " <i>(연습)</i>"), _gift(p)]
    out += [f"{MEDAL[i] if i < 3 else f'{i + 1}.'} {html.escape(_nm(n))} · <b>{c:,}번</b>" for i, (_, n, c) in enumerate(rows[:top])] or ["아직 아무도 없어요. 지금 떠들면 1등!"]
    me = next((i for i, r in enumerate(rows) if r[0] == uid), None)
    if me is not None and me >= top:
        out.append(f"… 나는 <b>{me + 1}등</b> · {rows[me][2]:,}번")
    return "\n".join(out)


def _top(rows):
    """시상대에 세울 1~3등 (이름, 채팅 수)."""
    import fx_misc
    return tuple((fx_misc.clean(_nm(r[1])) or "이름 없음", f"채팅 {r[2]:,}번") for r in rows[:3])


HOW = ("<i>매일 밤 12시, 매주 월요일 0시에 발표하고, 상품은 방장이 1:1로 보내 드려요.\n"
       "한 글자, 같은 말 반복, 5초 안에 연달아 친 글, 명령어는 안 세요.</i>")


async def handle(msg, user, cmd) -> bool:
    t = cmd.split()
    if not t or t[0] not in WORDS:
        return False
    chat, rest = msg.chat_id, t[1:]
    kind = {"하루": "d", "오늘": "d", "일일": "d", "일주일": "w", "주간": "w", "이번주": "w", "한주": "w"}.get(rest[0] if rest and rest[0] not in ("상금", "상품") else rest[1] if len(rest) > 1 else "")
    if rest and ("상금" in rest[:2] or "상품" in rest[:2]):
        if user.id != OWNER:
            await G.say(msg, "🔒 채팅왕 상품은 방장만 바꿀 수 있어요.")
            return True
        skip = ("상금", "상품", "하루", "오늘", "일일", "일주일", "주간", "이번주", "한주")
        val = " ".join([x for x in rest[:2] if x not in skip] + rest[2:])
        items = [x.strip() for x in val.split("/") if x.strip()]
        if not kind or not items or len(items) > 3 or any(len(x) > 40 or G.parse_amount(x.replace(" ", ""), 0) for x in items):
            await G.say(msg, "🎁 상품을 이렇게 써 주세요\n<b>.채팅왕 상품 하루 배민쿠폰 2만원</b>  (1등만)\n"
                             "<b>.채팅왕 상품 일주일 배민쿠폰 5만원 / 배민쿠폰 3만원 / 배민쿠폰 1만원</b>  (1·2·3등)")
            return True
        _kv_set(f"talk_prize:{chat}", json.dumps({**prizes(chat), kind: items}, ensure_ascii=False))
        G.db.commit()
        await G.say(msg, f"🎁 <b>{KIND[kind]} 채팅왕</b> 상품을 바꿨어요\n{_gift(items)}")
        return True
    soon = "" if today() >= START else f"🗓 <b>{START.month}월 {START.day}일 0시에 시작해요!</b>\n<i>지금은 연습이라 발표와 상품이 없고, 시작할 때 0번부터 새로 세요.</i>\n\n"
    text = soon + ("👑 " + board(chat, user.id, kind, 10) if kind else
            "👑 <b>제주유흥도감 채팅왕</b>\n\n" + board(chat, user.id, "d", 5) + "\n\n" + board(chat, user.id, "w", 5)) + "\n\n" + HOW
    k = kind or "d"
    top = _top(ranking(chat, k, today() if k == "d" else monday(today())))
    if top:
        import fx_misc
        await G.clip(msg, ("talk3d", k, top), fx_misc.podium, ("오늘의 채팅왕" if k == "d" else "이번 주 채팅왕", top), text)
    else:
        await G.say(msg, text)
    return True


async def _here(bot, chat, uid) -> bool:
    try:
        m = await bot.get_chat_member(chat, uid)
        return m.status not in ("left", "kicked")
    except Exception as e:
        log.warning("talk member check failed: %r", e)
        return True


async def close(bot, chat, kind, start) -> None:
    """한 기간을 마감. 당첨자와 '마감함' 표시를 한 번에 저장해서 두 번 발표하지 않음."""
    win = []
    for uid, name, n in ranking(chat, kind, start):
        if len(win) == 3:
            break
        if await _here(bot, chat, uid):
            win.append((uid, name, n))
    key, p = f"talk_done:{kind}:{chat}", prizes(chat)[kind]
    if (_kv(key) or "") >= start.isoformat():
        return
    try:  # 여기부터 commit 까지 기다림(await) 없음
        for i, (uid, name, n) in enumerate(win):
            G.db.execute("INSERT INTO talk_king VALUES(?,?,?,?,?,?,?,?)", (kind, start.isoformat(), chat, i + 1, uid, name, n, p[i] if i < len(p) else ""))
        _kv_set(key, start.isoformat())
        if win:
            _kv_set(f"talk_say:{kind}:{chat}:{start.isoformat()}", "0")
        G.db.commit()
    except Exception:
        G.db.rollback()
        raise
    log.info("game talk king %s %s winners=%s", kind, start, [(w[0], w[2]) for w in win])


async def announce(bot, chat, kind, start) -> None:
    import fx_misc
    rows = G.db.execute("SELECT user_id, name, n, prize FROM talk_king WHERE kind=? AND start=? AND chat_id=? ORDER BY no", (kind, start.isoformat(), chat)).fetchall()
    end = start + dt.timedelta(days=6)
    first = max(start, START) if end >= START else start
    when = f"{start.month}월 {start.day}일" if kind == "d" else f"{first.month}월 {first.day}일 ~ {end.month}월 {end.day}일"
    text = f"👑 <b>{KIND[kind]} 채팅왕 발표!</b> <i>({when})</i>\n\n" + "\n".join(
        f"{MEDAL[i]} {_who(u, nm)} · {n:,}번" + (f" · 🎁 <b>{html.escape(str(a))}</b>" if a else "") for i, (u, nm, n, a) in enumerate(rows))
    text += f"\n\n축하드려요! 상품은 방장이 1:1로 보내 드려요 🎁\n{'오늘' if kind == 'd' else '이번 주'}도 새로 시작! 순위는 <b>.채팅왕</b>"
    try:
        vid = await asyncio.to_thread(fx_misc.podium, f"{KIND[kind]} 채팅왕", _top(rows))
    except Exception as e:
        log.warning("talk video failed: %r", e)
        vid = None
    if vid:
        await bot.send_animation(chat, io.BytesIO(vid), filename="king.mp4", width=960, height=640, caption=G.prem_fn(text), parse_mode="HTML")
    else:
        await bot.send_message(chat, G.prem_fn(text), parse_mode="HTML")
    try:  # 방장에게 보낼 사람 알림
        await bot.send_message(OWNER, G.prem_fn(f"🎁 <b>{KIND[kind]} 채팅왕 상품 보낼 분</b> ({when})\n" + "\n".join(
            f"{MEDAL[i]} {_who(u, nm)} · {html.escape(str(a))} · {n:,}번 <i>(번호 {u})</i>" for i, (u, nm, n, a) in enumerate(rows) if a)), parse_mode="HTML")
    except Exception as e:
        log.warning("talk owner notice failed: %r", e)


async def job(context) -> None:
    """30초마다: 날짜가 바뀌었으면 마감. 밤 12시에 꺼져 있었으면 켜진 뒤 바로."""
    chat, bot = context.job.data, context.bot
    day = today()
    for kind, last in (("d", day - dt.timedelta(days=1)), ("w", monday(day) - dt.timedelta(days=7))):
        if last + dt.timedelta(days=0 if kind == "d" else 6) < START:
            continue  # 시작 전 기간은 발표 없음
        if (_kv(f"talk_done:{kind}:{chat}") or "") < last.isoformat():
            await close(bot, chat, kind, last)
    for k, v in G.db.execute("SELECT k, v FROM kv WHERE k LIKE ? ORDER BY k", (f"talk_say:%:{chat}:%",)).fetchall():
        _, kind, _, start = k.split(":")
        try:
            await announce(bot, chat, kind, dt.date.fromisoformat(start))
            ok = True
        except Exception as e:
            log.warning("talk announce failed: %r", e)
            ok = type(e).__name__ == "TimedOut" or int(v) >= 4  # 시간 초과는 올라갔을 수 있어 다시 안 보냄
        if ok:
            G.db.execute("DELETE FROM kv WHERE k=?", (k,))
        else:
            _kv_set(k, str(int(v) + 1))
        G.db.commit()
