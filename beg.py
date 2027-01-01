"""구걸 (가상 포인트): .구걸 을 치면 지나가던 사람이 조금 주거나 그냥 지나감. 10분 동안 방 사람들이 버튼으로 적선할 수 있음 (적선은 준 사람 지갑에서 나감)."""
import asyncio
import html
import logging
import random
import time

from telegram import InlineKeyboardButton, InlineKeyboardMarkup

import fast
import games as G

log = logging.getLogger("jejubot")
만 = 10**4
WORDS = {"구걸", "구걸하기", "동냥", "동냥하기", "적선", "한푼만", "한푼줍쇼", "앵벌이"}
TOP = {"구걸왕", "구걸순위", "구걸랭킹", "거지왕", "기부왕", "적선왕"}
WAIT = 10 * 60          # 다음 구걸까지
OPEN = 10 * 60          # 적선 받는 시간
RICH = 10**8            # 이만큼 있으면 구걸 못 함
GIVE = (10 * 만, 100 * 만, 1000 * 만, 10**8, 10 * 10**8, 50 * 10**8)
#       확률(%), 최소, 최대, 말
LUCK = ((45, 0, 0, ("사람들이 못 본 척 지나갔어요… 🚶", "지나가던 아저씨가 \"일을 해, 일을!\" 하고 갔어요 😤", "비둘기가 깡통을 물고 날아갔어요 🕊", "수빈이가 \"나도 거지야\" 하고 옆에 앉았어요 💋",
                   "관광객이 사진만 찍고 갔어요 📸", "깡통에 귤껍질만 쌓였어요 🍊")),
        (35, 1, 10, ("귤 팔던 할머니가 쌈짓돈을 쥐여 줬어요 🍊", "편의점 알바생이 잔돈을 주고 갔어요 🪙", "지나가던 학생이 용돈을 나눠 줬어요 🎒")),
        (15, 30, 100, ("술 취한 사장님이 지갑을 열었어요 🍻", "관광객이 팁이라며 두둑이 줬어요 🧳", "물질 마친 해녀 삼춘이 한몫 떼어 줬어요 🤿")),
        (4, 300, 500, ("카지노에서 막 딴 손님이 칩을 던져 줬어요 🎰", "외제차 창문이 열리더니 돈다발이 나왔어요 🚗")),
        (1, 1000, 1000, ("재벌 회장님이 \"젊을 때 나 같다\"며 봉투를 줬어요!! 👑",)))
_wait = set()
_sure = {}


def setup() -> None:
    G.db.execute("CREATE TABLE IF NOT EXISTS beg(id INTEGER PRIMARY KEY, chat_id INTEGER, user_id INTEGER, name TEXT, ts REAL, got INTEGER, line TEXT)")
    G.db.execute("CREATE TABLE IF NOT EXISTS beg_give(bid INTEGER, user_id INTEGER, name TEXT, amt INTEGER, ts REAL)")
    G.db.commit()


def luck(rng=random):
    _, lo, hi, lines = rng.choices(LUCK, weights=[x[0] for x in LUCK])[0]
    return rng.randint(lo, hi) * 만, rng.choice(lines)


def _who(u, n):
    return f'<a href="tg://user?id={u}">{html.escape((n or "?")[:16])}</a>'


def post(bid):
    u, name, ts, got, line = G.db.execute("SELECT user_id, name, ts, got, line FROM beg WHERE id=?", (bid,)).fetchone()
    rows = G.db.execute("SELECT user_id, name, amt FROM beg_give WHERE bid=? ORDER BY rowid", (bid,)).fetchall()
    give = {}
    for a, n, m in rows:
        give[a] = (n, give.get(a, ("", 0))[1] + m)
    live = time.time() - ts < OPEN
    text = f"🥺 <b>한 푼만 줍쇼…</b>\n{_who(u, name)} 님이 길바닥에 앉았어요\n\n{line}\n" + (f"🪙 <b>+{G.fmt(got)}</b>" if got else "🪙 깡통에 <b>0원</b>")
    top = sorted(give.items(), key=lambda x: -x[1][1])
    text += "".join(f"\n💝 {_who(a, n)} 적선 <b>{G.fmt(m)}</b>" for a, (n, m) in top[:8]) + (f"\n… 외 {len(top) - 8}명" if len(top) > 8 else "")
    if give:
        text += f"\n\n💰 모두 <b>{G.fmt(got + sum(m for _, m in give.values()))}</b> 벌었어요!"
    text += "\n\n<i>불쌍하면 아래 버튼으로 적선해 주세요 (내 지갑에서 나가요)</i>" if live else "\n\n<i>구걸이 끝났어요</i>"
    b = lambda m, s: InlineKeyboardButton(f"💝 {m // 10**8}억원" if m >= 10**8 else f"💝 {m // 만:,}만원", callback_data=f"bg:{bid}:{m}", api_kwargs={"style": s})
    kb = InlineKeyboardMarkup([[b(m, s) for m, s in zip(row, ("success", "primary", "danger"))] for row in (GIVE[:3], GIVE[3:])]) if live else None
    return text, kb


async def show(m, bid) -> None:
    text, kb = post(bid)
    try:
        await fast.patient(lambda: m.edit_text(G.prem_fn(text), parse_mode="HTML", reply_markup=kb))
    except Exception as e:
        if "not modified" not in str(e):
            log.warning("beg edit failed: %r", e)


async def do(msg, user) -> None:
    chat, now = msg.chat_id, time.time()
    bal = G.balance(chat, user)
    last = G.db.execute("SELECT MAX(ts) FROM beg WHERE chat_id=? AND user_id=?", (chat, user.id)).fetchone()[0] or 0
    if bal >= RICH:
        await G.say(msg, f"🤨 {G.mention(user)} 님, 지갑에 <b>{G.fmt(bal)}</b>이나 있으면서 구걸이요?\n<i>{G.fmt(RICH)}보다 적을 때만 할 수 있어요</i>")
        return
    if now - last < WAIT:
        await G.say(msg, f"🥺 방금 구걸했잖아요… <b>{int((WAIT - now + last) // 60) + 1}분</b> 뒤에 다시 앉아 보세요")
        return
    got, line = luck()   # 여기부터 commit 까지 await 없음 → 두 번 못 받음
    bid = G.db.execute("INSERT INTO beg(chat_id, user_id, name, ts, got, line) VALUES(?,?,?,?,?,?)", (chat, user.id, user.full_name, now, got, line)).lastrowid
    G.change(chat, user.id, got)
    log.info("beg %s %s +%s", bid, user.id, got)
    text, kb = post(bid)
    m = await G.say(msg, text, reply_markup=kb)

    async def close():
        await asyncio.sleep(OPEN + 1)
        await show(m, bid)
    asyncio.ensure_future(close())


async def on_button(update, context) -> None:
    q = update.callback_query
    _, bid, amt = q.data.split(":")
    bid, amt, u, chat = int(bid), int(amt), q.from_user, q.message.chat_id
    r = G.db.execute("SELECT user_id, ts, name FROM beg WHERE id=?", (bid,)).fetchone()
    if not r or u.is_bot or amt not in GIVE:
        await q.answer()
        return
    if u.id == r[0]:
        await q.answer("내 깡통에 내 돈을 넣을 순 없어요 😅")
        return
    if time.time() - r[1] >= OPEN:
        await q.answer("벌써 자리를 떴어요 🚶")
        await show(q.message, bid)
        return
    bal = G.balance(chat, u)
    if bal < amt:
        await q.answer(f"지갑에 {G.fmt(bal)} 밖에 없어요. 같이 구걸할래요? 🥺", show_alert=True)
        return
    if amt >= 10**8:   # 큰돈은 실수로 눌러도 안 나가게 두 번 눌러야 나감
        key = (bid, u.id, amt)
        if time.time() - _sure.pop(key, 0) > 8:
            _sure[key] = time.time()
            await q.answer(f"💝 {G.fmt(amt)} 정말 줄까요? 8초 안에 한 번 더 누르면 나가요")
            return
    import jo
    jo.gift(chat, u.id, r[0], amt)   # 적선받은 돈은 송금처럼 셈
    G.add_points(chat, u.id, -amt)
    G.add_points(chat, r[0], amt)
    G.db.execute("INSERT INTO beg_give VALUES(?,?,?,?,?)", (bid, u.id, u.full_name, amt, time.time()))
    G.db.commit()
    log.info("beg give %s %s -> %s %s", bid, u.id, r[0], amt)
    await q.answer(f"💝 {(r[2] or '?')[:12]} 님에게 {G.fmt(amt)} 적선했어요!")
    if bid not in _wait:   # 몰려서 눌러도 글은 모아서 고침
        _wait.add(bid)
        try:
            await asyncio.sleep(1.5)
        finally:
            _wait.discard(bid)
        await show(q.message, bid)


async def top(msg, user) -> None:
    a = G.db.execute("SELECT b.user_id, MAX(b.name), SUM(b.got + COALESCE((SELECT SUM(g.amt) FROM beg_give g WHERE g.bid=b.id),0)) s, COUNT(*) FROM beg b WHERE chat_id=? GROUP BY 1 HAVING s>0 ORDER BY s DESC LIMIT 5", (msg.chat_id,)).fetchall()
    b = G.db.execute("SELECT g.user_id, MAX(g.name), SUM(g.amt) s FROM beg_give g JOIN beg b ON b.id=g.bid WHERE b.chat_id=? GROUP BY 1 ORDER BY s DESC LIMIT 5", (msg.chat_id,)).fetchall()
    if not a:
        await G.say(msg, "🥺 아직 구걸한 사람이 없어요. <b>.구걸</b> 로 첫 자리를 깔아 보세요!")
        return
    md = ("🥇", "🥈", "🥉", "🏅", "🏅")
    await G.say(msg, "🥺 <b>구걸왕</b>\n" + "\n".join(f"{md[i]} {_who(u, n)} · <b>{G.fmt(s)}</b> ({c}번)" for i, (u, n, s, c) in enumerate(a))
                + ("\n\n💝 <b>기부왕</b>\n" + "\n".join(f"{md[i]} {_who(u, n)} · <b>{G.fmt(s)}</b>" for i, (u, n, s) in enumerate(b)) if b else ""))


async def handle(msg, user, cmd) -> bool:
    w = "".join(cmd.split())
    if w in WORDS:
        await do(msg, user)
    elif w in TOP:
        await top(msg, user)
    else:
        return False
    return True
