"""파티: '.500000 파티' → 건 사람 지갑에서 빠지고, 버튼을 누른 사람들이 똑같이 나눠 가짐.
돈은 여는 순간 빠지고 DB 에 적혀 있어서 봇이 다시 켜져도 제시간에 나눠 줌. 아무도 안 누르면 돌려줌."""
import logging
import re
import time

import games as G

log = logging.getLogger("jejubot")
MIN, MINUTES = 10_000, 2
AMT = r"((?:[\d,]|(?<=[\d,천백만])해(?!녀)|경|조|억|만|천|백)+[Pp원]?|올인|전부|전재산)"
_shown = {}  # 파티 번호 → (마지막으로 글을 고친 때, 그때 인원)


def setup() -> None:
    G.db.execute("CREATE TABLE IF NOT EXISTS party(id INTEGER PRIMARY KEY, chat_id INTEGER, user_id INTEGER, name TEXT, amt INTEGER, msg_id INTEGER, ends REAL, open INTEGER)")
    G.db.execute("CREATE TABLE IF NOT EXISTS party_in(party_id INTEGER, user_id INTEGER, name TEXT, t REAL, PRIMARY KEY(party_id, user_id))")
    G.db.commit()


class _U:
    def __init__(s, i, name):
        s.id, s.full_name, s.is_bot = i, name, False


def _who(i, name):
    return G.mention(_U(i, name))


def _get(pid):
    return G.db.execute("SELECT id, chat_id, user_id, name, amt, msg_id, ends, open FROM party WHERE id=?", (pid,)).fetchone()


def _people(pid):
    return G.db.execute("SELECT user_id, name FROM party_in WHERE party_id=? ORDER BY t, rowid", (pid,)).fetchall()


def _kb(pid, n):
    from telegram import InlineKeyboardButton as B, InlineKeyboardMarkup as K
    return K([[B(f"🎉 나도 받기 ({n}명)", callback_data=f"pt:in:{pid}")], [B("⏱ 바로 나누기 (연 사람만)", callback_data=f"pt:end:{pid}")]])


def _text(p, n):
    from duel import short
    left = max(0, int(p[6] - time.time() + .5))
    each = f"\n👛 지금 나누면 한 사람에 <b>{short(p[4] // n)}</b>" if n else ""
    return (f"🎊🎊 <b>{short(p[4])} 파티!</b> 🎊🎊\n{_who(p[2], p[3])} 님이 쏩니다!\n\n"
            f"👇 버튼을 누른 사람끼리 <b>똑같이</b> 나눠 가져요\n👥 지금 <b>{n}명</b>{each}\n⏰ {f'{left // 60}분 {left % 60}초' if left >= 60 else f'{left}초'} 남음")


def split(amt, n):
    """→ 사람마다 받을 금액. 안 나눠지는 몇 P 는 먼저 누른 사람부터 1P 씩"""
    q, r = divmod(amt, n)
    return [q + (i < r) for i in range(n)]


def settle(pid):
    """나누기. 한 번만 됨 → (파티, [(id, 이름, 금액)]) 또는 None"""
    p = _get(pid)
    if not p or G.db.execute("UPDATE party SET open=0 WHERE id=? AND open=1", (pid,)).rowcount != 1:
        return None
    who = _people(pid)
    out = [(i, n, a) for (i, n), a in zip(who, split(p[4], len(who)))] if who else []
    for i, _n, a in out:
        G.add_points(p[1], i, a)
    if not out:
        G.add_points(p[1], p[2], p[4])
    G.db.commit()  # 닫기와 지급이 한 번에 저장됨
    _shown.pop(pid, None)
    log.info("party %d done: %d by %s to %d", pid, p[4], p[2], len(out))
    return p, out


async def _finish(bot, pid) -> None:
    from duel import short
    r = settle(pid)
    if not r:
        return
    p, out = r
    if out:
        rows = "\n".join(f"┣ {_who(i, n)} <b>+{short(a)}</b>" for i, n, a in out[:40])
        more = f"\n┗ 그 밖에 {len(out) - 40}명도 똑같이" if len(out) > 40 else ""
        text = f"🎉 <b>{short(p[4])} 파티 끝!</b>\n{_who(p[2], p[3])} 님이 쏜 돈을 <b>{len(out)}명</b>이 나눴어요\n👛 한 사람에 <b>{short(out[-1][2])}</b>\n\n{rows}{more}"
        done = f"🎊 <b>{short(p[4])} 파티</b> · {_who(p[2], p[3])} 님\n✅ <b>{len(out)}명</b>이 <b>{short(out[-1][2])}</b>씩 받았어요"
    else:
        text = f"😢 아무도 안 눌러서 <b>{short(p[4])}</b>를 {_who(p[2], p[3])} 님께 돌려드렸어요."
        done = f"🎊 <b>{short(p[4])} 파티</b> · {_who(p[2], p[3])} 님\n끝났어요 (받은 사람 없음)"
    for fn, kw in ((bot.edit_message_text, {"message_id": p[5], "text": G.prem_fn(done)}), (bot.send_message, {"text": G.prem_fn(text)})):
        try:
            await fn(chat_id=p[1], parse_mode="HTML", **kw)
        except Exception as e:
            log.warning("party result failed: %r", e)


async def _refresh(bot, p, gap=4.0) -> None:
    """인원 글 고치기. 여러 명이 한꺼번에 눌러도 몇 초에 한 번만 (나머지는 tick 이 맞춤)."""
    n, now = len(_people(p[0])), time.time()
    if now - _shown.get(p[0], (0, -1))[0] < gap:
        return
    _shown[p[0]] = (now, n)
    try:
        await bot.edit_message_text(chat_id=p[1], message_id=p[5], text=G.prem_fn(_text(p, n)), parse_mode="HTML", reply_markup=_kb(p[0], n))
    except Exception as e:
        if "not modified" not in str(e):
            log.warning("party edit failed: %r", e)


async def on_button(update, context) -> None:
    q = update.callback_query
    try:
        _, act, pid = q.data.split(":")
        p = _get(int(pid))
    except ValueError:
        p = None
    u = q.from_user
    if not p or not p[7]:
        await q.answer("이미 끝난 파티예요 😢")
        return
    if act == "end":
        if u.id != p[2]:
            await q.answer("파티를 연 사람만 누를 수 있어요")
        elif not _people(p[0]):
            await q.answer("아직 아무도 안 눌렀어요", show_alert=True)
        else:
            await q.answer("나눌게요!")
            await _finish(context.bot, p[0])
        return
    if u.id == p[2]:
        await q.answer("내가 연 파티는 내가 받을 수 없어요 😆", show_alert=True)
        return
    if time.time() >= p[6]:
        await q.answer("시간이 끝났어요 😢")
        return
    G.balance(p[1], u)
    c = G.db.execute("INSERT OR IGNORE INTO party_in VALUES(?,?,?,?)", (p[0], u.id, u.full_name, time.time()))
    G.db.commit()
    await q.answer("🎉 참여했어요! 끝나면 자동으로 들어와요" if c.rowcount == 1 else "이미 참여했어요 👍")
    if c.rowcount == 1:
        await _refresh(context.bot, p)


async def tick(context) -> None:
    for (pid,) in G.db.execute("SELECT id FROM party WHERE open=1").fetchall():
        p = _get(pid)
        if time.time() >= p[6]:
            await _finish(context.bot, pid)
        elif _shown.get(pid, (0, -1))[1] != len(_people(pid)) or time.time() - _shown[pid][0] > 20:
            await _refresh(context.bot, p)


async def handle(msg, user, cmd) -> bool:
    one = "".join(cmd.split())
    if "파티" not in one:
        return False
    m = re.fullmatch(f"{AMT}파티(?:(\\d{{1,2}})분)?", one) or re.fullmatch(f"파티{AMT}(?:(\\d{{1,2}})분)?", one)
    if not m:
        if one not in ("파티", "파티열기", "돈파티"):
            return False
        await G.say(msg, f"🎊 <b>파티</b> · 내 돈을 걸면 버튼 누른 사람끼리 똑같이 나눠 가져요\n<b>.500000 파티</b>  ({MINUTES}분 뒤에 나눔)\n<b>.500000 파티 5분</b>  (시간 정하기, 최대 60분)\n<i>아무도 안 누르면 돌려받아요</i>")
        return True
    chat = msg.chat_id
    bal = G.balance(chat, user)
    amt = bal if m[1] == "전재산" else G.parse_amount(m[1], bal)
    mins = min(60, max(1, int(m[2]))) if m[2] else MINUTES
    if not amt or amt < MIN:
        await G.say(msg, f"🎊 파티는 <b>{G.fmt(MIN)}</b>부터 열 수 있어요. 예) <b>.500000 파티</b>")
        return True
    if amt > bal:
        await G.say(msg, f"💸 잔액이 부족해요. (지갑 {G.fmt(bal)})")
        return True
    if G.db.execute("SELECT 1 FROM party WHERE chat_id=? AND user_id=? AND open=1", (chat, user.id)).fetchone():
        await G.say(msg, "🎊 지금 열어 둔 파티가 있어요. 그 파티가 끝나면 또 열 수 있어요.")
        return True
    G.add_points(chat, user.id, -amt)
    pid = G.db.execute("INSERT INTO party(chat_id, user_id, name, amt, msg_id, ends, open) VALUES(?,?,?,?,0,?,1)", (chat, user.id, user.full_name, amt, time.time() + mins * 60)).lastrowid
    G.db.commit()  # 빼기와 적기가 한 번에 저장됨
    log.info("party %d open: %d by %s, %d min", pid, amt, user.id, mins)
    _shown[pid] = (time.time(), 0)
    try:
        sent = await msg.get_bot().send_message(chat, G.prem_fn(_text(_get(pid), 0)), parse_mode="HTML", reply_markup=_kb(pid, 0))
    except Exception as e:
        log.warning("party send failed: %r", e)
        settle(pid)  # 글을 못 올렸으면 돌려줌
        await G.say(msg, "😢 파티 글을 못 올려서 돈을 돌려드렸어요. 잠시 뒤에 다시 해 주세요.")
        return True
    G.db.execute("UPDATE party SET msg_id=? WHERE id=?", (sent.message_id, pid))
    G.db.commit()
    return True
