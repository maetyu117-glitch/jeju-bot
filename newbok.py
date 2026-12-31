"""새해 세뱃돈 (가상 포인트): 1월 1일 하루, 한 사람 한 번 .세배 → 수빈이가 복주머니를 던짐. 확률은 .세뱃돈 확률 에 공개, 누구에게나 같음."""
import datetime as dt
import html
import logging
import random

import fx_bok
import games as G

log = logging.getLogger("jejubot")
KST = dt.timezone(dt.timedelta(hours=9))
경, 해 = 10**16, 10**20
DAY = dt.date(2027, 1, 1)
# (금액, 1,000번에 몇 번, 등급 0~4)
PRIZES = ((100 * 경, 400, 0), (300 * 경, 300, 1), (1000 * 경, 180, 1), (3000 * 경, 80, 2), (해, 30, 2), (10 * 해, 9, 3), (100 * 해, 1, 4))
GO = ("세배", "세뱃돈", "새배", "새뱃돈", "세배돈", "새배돈", "복주머니", "새해복")
KING = ("세뱃돈순위", "세뱃돈랭킹", "세뱃돈왕", "세배순위", "세배왕")
RULE = ("세뱃돈확률", "세배확률", "세뱃돈이벤트", "세배이벤트", "복주머니확률")
WORDS = set(GO) | set(KING) | set(RULE)
OWNER = 0
rng = random.SystemRandom()


def setup(owner=0) -> None:
    global OWNER
    OWNER = owner
    G.db.execute("CREATE TABLE IF NOT EXISTS newbok(chat_id INTEGER, user_id INTEGER, day TEXT, nth INTEGER, prize INTEGER, PRIMARY KEY(chat_id, user_id, day))")
    G.db.commit()


def today() -> dt.date:
    return dt.datetime.now(KST).date()


def _short(n):
    from duel import short
    return short(n)


def draw() -> int:
    n = rng.randrange(1000)
    for i, (_, w, _) in enumerate(PRIZES):
        n -= w
        if n < 0:
            return i


def had(chat, uid, day):
    """오늘 받은 것 (번호) 또는 None"""
    r = G.db.execute("SELECT prize FROM newbok WHERE chat_id=? AND user_id=? AND day=?", (chat, uid, day.isoformat())).fetchone()
    return r[0] if r else None


def take(chat, user, day):
    """세뱃돈 주기 → (번호, 몇 번째) · 이미 받았으면 None (await 없음 → 두 번 못 받음)"""
    if had(chat, user.id, day) is not None:
        return None
    G.balance(chat, user)
    i = draw()
    nth = G.db.execute("SELECT COUNT(*) FROM newbok WHERE chat_id=? AND day=?", (chat, day.isoformat())).fetchone()[0] + 1
    G.db.execute("INSERT INTO newbok VALUES(?,?,?,?,?)", (chat, user.id, day.isoformat(), nth, i))
    G.change(chat, user.id, PRIZES[i][0])
    log.info("newbok %s nth=%d +%d", user.id, nth, PRIZES[i][0])
    return i, nth


def closed(day) -> str:
    if day < DAY:
        return f"🧧 <b>세뱃돈</b>은 <b>{DAY.month}월 {DAY.day}일 0시</b>부터 하루만 열려요!\n그때 <b>.세배</b> 한 번 하면 복주머니를 던져 드릴게요 🙇"
    return "🧧 세뱃돈은 1월 1일 하루만 드렸어요. 새해 복 많이 받아요!"


def rules() -> str:
    return (f"🧧 <b>새해 세뱃돈</b> · {DAY.month}월 {DAY.day}일 하루만\n<b>.세배</b> 하면 수빈이가 복주머니를 던져요. 한 사람 한 번!\n\n"
            + "\n".join(f"{'┗' if i == len(PRIZES) - 1 else '┣'} <b>{_short(a)}</b> · {w / 10:g}%" for i, (a, w, _) in enumerate(PRIZES))
            + "\n\n<i>확률은 누구에게나 똑같아요. 방 포인트 전용이에요.</i>\n👑 <b>.세뱃돈순위</b>")


def king(chat, day) -> str:
    rows = G.db.execute("SELECT prize, (SELECT name FROM users u WHERE u.chat_id=n.chat_id AND u.user_id=n.user_id) FROM newbok n WHERE chat_id=? AND day=? ORDER BY prize DESC, nth LIMIT 10", (chat, DAY.isoformat())).fetchall()
    if not rows:
        return closed(day) if day != DAY else "👑 아직 세배한 분이 없어요. 첫 번째로 <b>.세배</b> 해 보세요!"
    n = G.db.execute("SELECT COUNT(*) FROM newbok WHERE chat_id=? AND day=?", (chat, DAY.isoformat())).fetchone()[0]
    return (f"👑 <b>세뱃돈 순위</b> · {n}명 세배\n" + "\n".join(f"{('🥇', '🥈', '🥉')[i] if i < 3 else f'{i + 1}.'} <b>{html.escape((w or '회원')[:14])}</b> · {_short(PRIZES[p][0])}" for i, (p, w) in enumerate(rows))
            + "\n\n<i>금액이 같으면 먼저 세배한 분이 위예요.</i>")


async def go(msg, user) -> None:
    chat, day = msg.chat_id, today()
    trial = day < DAY and user.id == OWNER  # 방장은 미리 볼 수 있음 (돈은 안 들어감)
    if day != DAY and not trial:
        await G.say(msg, closed(day))
        return
    if trial:
        i, nth = draw(), 1
    else:
        got = take(chat, user, day)
        if not got:
            await G.say(msg, f"🧧 {G.mention(user)} 님은 이미 <b>{_short(PRIZES[had(chat, user.id, day)][0])}</b> 받았어요!\n세뱃돈은 한 사람 한 번이에요. 👑 <b>.세뱃돈순위</b>")
            return
        i, nth = got
    amt, _, g = PRIZES[i]
    head = ("🧧 <b>새해 복 많이 받아요!</b>", "🧧 <b>복이 들어왔어요!</b>", "🎉 <b>두둑한 세뱃돈!</b>", "🔥 <b>대박 복주머니!!</b>", "👑 <b>전설의 복주머니!!!</b>")[g]
    text = f"{head}\n┣ {G.mention(user)} 님 세뱃돈 <b>+{_short(amt)}</b>\n"
    text += "┗ <i>시범이에요. 돈은 안 들어가요 (방장만 미리 볼 수 있어요)</i>" if trial else f"┣ 오늘 <b>{nth}번째</b> 세배\n┗ 💰 지갑 <b>{_short(G.balance(chat, user))}</b>"
    await G.clip(msg, ("newbok", i), fx_bok.throw, (_short(amt), g), text, pending=f"🙇 {G.mention(user)} 님이 세배를 올렸어요!\n수빈이가 복주머니를 던집니다… 🧧", reveal=fx_bok.POP + .5)


async def on_button(update, context) -> None:
    q = update.callback_query
    chat, day = q.message.chat.id, today()
    i = had(chat, q.from_user.id, day)
    if day == DAY and i is not None:
        await q.answer(f"이미 {_short(PRIZES[i][0])} 받았어요! 세뱃돈은 한 사람 한 번이에요 🧧", show_alert=True)
        return
    if day != DAY and not (day < DAY and q.from_user.id == OWNER):
        await q.answer("세뱃돈은 1월 1일 하루만 열려요 🧧", show_alert=True)
        return
    await q.answer("새해 복 많이 받아요! 🙇")
    await go(q.message, q.from_user)


async def handle(msg, user, cmd) -> bool:
    t = "".join(cmd.split())
    if t in RULE:
        await G.say(msg, rules())
    elif t in KING:
        await G.say(msg, king(msg.chat_id, today()))
    elif t in GO:
        await go(msg, user)
    else:
        return False
    return True
