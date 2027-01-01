"""1조 달성 이벤트: 직접 번 게임머니가 1조가 되는 순간 자리를 잡고, 결과가 공개된 뒤 방에 축하 글 · 방장에게 1:1. 한 사람당 한 번, SEATS 가 0이면 인원 제한 없음.
직접 번 돈 = 지갑 - 선물로 받은 돈(보낸 만큼은 뺌) - 아직 안 갚은 빚. 쿠폰은 방장이 직접 보냄.
방장: .1조취소 (그 사람 글에 답장) → 자리에서 빼고 한 자리 다시 엶"""
import asyncio
import html
import io
import logging
import time

import fast
import games as G
import rooms
import winners

log = logging.getLogger("jejubot")
GOAL, SEATS, GIFT = 10**12, 0, "배민쿠폰 1만원"
WORDS = {"1조", "일조", "1조이벤트", "일조이벤트", "1조도전", "1조순위", "1조현황"}
OWNER = MAIN = 0
_last = 0.0


def setup(owner, main) -> None:
    global OWNER, MAIN
    OWNER, MAIN = owner, main
    G.db.execute("CREATE TABLE IF NOT EXISTS jo_win(user_id INTEGER PRIMARY KEY, ts REAL, name TEXT, posted INTEGER DEFAULT 0, void INTEGER DEFAULT 0)")
    G.db.execute("CREATE TABLE IF NOT EXISTS jo_gift(ts REAL, giver INTEGER, taker INTEGER, amt INTEGER)")
    G.db.commit()


def _home(chat) -> int:
    return MAIN if chat == rooms.game() and chat else chat


def gift(chat, giver, taker, amt) -> None:
    """송금·방장 선물 기록. 돈이 오가기 전에 부름"""
    if MAIN and _home(chat) == MAIN:
        G.db.execute("INSERT INTO jo_gift VALUES(?,?,?,?)", (time.time(), giver, taker, amt))


def given(uid) -> int:
    """받은 선물 - 보낸 선물 (0 아래로는 안 내려감)"""
    return max(0, sum(a if t == uid else -a for t, a in G.db.execute("SELECT taker, amt FROM jo_gift WHERE taker=? OR giver=?", (uid, uid))))


def debt(uid) -> int:
    return sum(r[0] for r in G.db.execute("SELECT owe FROM loans WHERE chat_id=? AND user_id=? AND done=0", (MAIN, uid)))


def rows() -> list:
    return G.db.execute("SELECT user_id, name, ts FROM jo_win WHERE void=0 ORDER BY ts").fetchall()


def full() -> bool:
    return bool(SEATS) and len(rows()) >= SEATS


def _left() -> str:
    return f"남은 자리 <b>{SEATS - len(rows())}명</b>" if SEATS else ""


def check(chat, uid, points) -> None:
    """지갑이 늘 때마다 games.add_points 가 부름 (await 없음 → 자리가 겹치지 않음)"""
    if points < GOAL or not MAIN or _home(chat) != MAIN or uid == OWNER or full():
        return
    if G.db.execute("SELECT 1 FROM jo_win WHERE user_id=?", (uid,)).fetchone() or points - given(uid) - debt(uid) < GOAL:
        return
    r = G.db.execute("SELECT name FROM wallet WHERE chat_id=? AND user_id=?", (MAIN, uid)).fetchone()
    G.db.execute("INSERT INTO jo_win(user_id, ts, name) VALUES(?,?,?)", (uid, time.time(), (r and r[0]) or "회원"))
    import wins
    wins._seen.setdefault((MAIN, uid, "1조", 1), (wins._reveals(chat, uid), None, False))
    log.info("jo reached %s", uid)


def card(name, no) -> bytes:
    from PIL import ImageDraw
    import fx
    from fx_earn import _jpg, _v
    w, h = 1200, 675
    im = _v((70, 10, 92), (14, 6, 34), w, h)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((24, 24, w - 24, h - 24), 40, outline=(255, 60, 170), width=8)
    d.text((w / 2, 96), "제주유흥도감", font=fx.ko(44), fill=(255, 150, 210), anchor="mm")
    d.text((w / 2, 226), "1조 달성!", font=fx.ko(150), fill=(255, 226, 40), anchor="mm", stroke_width=8, stroke_fill=(40, 4, 50))
    f = fx.ko(76)
    while d.textlength(name, font=f) > 1000:
        f = fx.ko(f.size - 4)
    d.text((w / 2, 372), name, font=f, fill=(255, 255, 255), anchor="mm")
    d.text((w / 2, 458), f"{no}번째 1조 부자", font=fx.ko(46), fill=(255, 190, 226), anchor="mm")
    d.rounded_rectangle((330, 520, 870, 612), 46, fill=(232, 20, 130))
    d.text((w / 2, 566), "배민쿠폰 만원", font=fx.ko(52), fill=(255, 255, 255), anchor="mm")
    return _jpg(im)


async def tick(context) -> None:
    global _last
    now = time.time()
    if not MAIN:
        return
    if now - _last > 30:  # 혹시 놓친 사람 (빚을 갚아서 조건이 된 경우 등)
        _last = now
        for uid, p in G.db.execute("SELECT user_id, points FROM wallet WHERE chat_id=? AND points>=?", (MAIN, GOAL)).fetchall():
            check(MAIN, uid, p)
        G.db.commit()
    import wins
    for uid, name, ts in G.db.execute("SELECT user_id, name, ts FROM jo_win WHERE posted=0 AND void=0 ORDER BY ts").fetchall():
        if not wins.ready((MAIN, uid, "1조", 1), now, ts):  # 게임 결과 영상보다 먼저 나가지 않게
            continue
        G.db.execute("UPDATE jo_win SET posted=1 WHERE user_id=?", (uid,))  # 먼저 적어 둠 → 두 번 안 올라감
        G.db.commit()
        wins._seen.pop((MAIN, uid, "1조", 1), None)
        await _post(context.bot, uid, name)


async def _post(bot, uid, name) -> None:
    from fx_misc import clean
    no = next((i for i, r in enumerate(rows(), 1) if r[0] == uid), 0)
    who = f'<a href="tg://user?id={uid}">{html.escape(name)}</a>'
    text = (f"👑🎊 <b>1조 달성!!!</b> 🎊👑\n\n{who} 님이 게임머니 <b>1,000,000,000,000원</b>을 만들었어요!\n┣ 🏆 <b>{no}번째</b> 1조 부자\n┗ 🎁 <b>{GIFT}</b> <i>(방장이 확인하고 보내 드려요)</i>\n\n"
            + ("🔥 " + (_left() or "다음 1조 부자는 누구?") + " · 내 도전은 <b>.1조</b>" if not full() else f"🏁 <b>선착순 {SEATS}명이 모두 나와서 1조 이벤트를 마감해요!</b> 도전해 주셔서 고마워요 💕"))
    chat = rooms.where(MAIN, uid)
    try:
        img = await asyncio.to_thread(card, clean(name) or "회원", no)
        await fast.patient(lambda: bot.send_photo(chat, io.BytesIO(img), caption=G.prem_fn(text), parse_mode="HTML"))
    except Exception as e:
        log.warning("jo card failed: %r", e)
        try:
            await fast.patient(lambda: bot.send_message(chat, G.prem_fn(text), parse_mode="HTML"))
        except Exception as e2:
            log.warning("jo text failed: %r", e2)
    u = G.db.execute("SELECT SUM(CASE WHEN user_id=? THEN amt ELSE -amt END), COUNT(*) FROM daylog WHERE chat_id=? AND kind='duel' AND (user_id=? OR other=?)", (uid, MAIN, uid, uid)).fetchone()
    loans = G.db.execute("SELECT COUNT(*) FROM loans WHERE chat_id=? AND user_id=?", (MAIN, uid)).fetchone()[0]
    got = G.db.execute("SELECT COUNT(*) FROM jo_gift WHERE taker=? AND giver!=0", (uid,)).fetchone()[0]
    memo = (f"🎁 <b>1조 달성 · 쿠폰 보낼 분</b>\n{who} ({no}번째{', ' + _left() if SEATS else ''})\n<b>{GIFT}</b>\n\n🔎 <b>확인하실 것</b>\n"
            f"┣ 받은 선물 <b>{got}번</b> · 보낸 것 빼고 {G.fmt(given(uid))} <i>(1조에서 이미 뺌)</i>\n┣ 빌린 적 <b>{loans}번</b> · 안 갚은 빚 {G.fmt(debt(uid))} <i>(이미 뺌)</i>\n"
            f"┗ 최근 8일 1:1 대결 <b>{u[1]}판</b> · 딴 돈 {G.fmt(u[0] or 0)}\n\n<i>부계정이면 그분 글에 답장으로 .1조취소 → 명단에서 빠져요.</i>")
    try:
        await bot.send_message(OWNER, G.prem_fn(memo), parse_mode="HTML")
    except Exception as e:
        log.warning("jo owner note failed: %r", e)
    G.db.execute("INSERT INTO winners(chat_id,user_id,name,uname,what,gift,ts) VALUES(?,?,?,?,?,?,?)", (MAIN, uid, name, "", "1조 달성", GIFT, time.time()))
    G.db.commit()


async def show(msg, user) -> None:
    bal, win = G.balance(msg.chat_id, user), rows()
    mine = max(0, bal - given(user.id) - debt(user.id))
    out = bal - mine
    p = min(10, mine * 10 // GOAL)
    lines = [f"💰 <b>1조 만들면 {GIFT}!</b>", "", f"👛 직접 번 게임머니 <b>{G.fmt(mine)}</b>", f"{'●' * p}{'○' * (10 - p)} <b>{mine * 100 / GOAL:.{2 if mine >= GOAL // 1000 else 4}f}%</b>"]
    if out:
        lines.append(f"<i>선물로 받았거나 빌린 {G.fmt(out)}은 빼고 세요.</i>")
    if any(r[0] == user.id for r in win):
        lines.append("🏆 <b>이미 1조를 달성하셨어요! 축하해요 🎉</b>")
    elif not full():
        lines.append(f"🔥 남은 금액 <b>{G.fmt(max(0, GOAL - mine))}</b>")
    lines += ["", f"👑 <b>1조 부자</b> ({len(win)}{f'/{SEATS}' if SEATS else ''}명)" + (" · 마감" if full() else "")]
    lines += [f"{'🥇🥈🥉'[i] if i < 3 else '┣'} {html.escape(n[:20])}" for i, (_, n, _) in enumerate(win[:50])] or ["<i>아직 아무도 없어요. 첫 번째가 되어 보세요!</i>"]
    await G.say(msg, "\n".join(lines))


async def handle(msg, user, cmd) -> bool:
    w = "".join(cmd.split())
    if w in WORDS:
        await show(msg, user)
        return True
    if w not in ("1조취소", "일조취소") or user.id != OWNER:
        return False
    r = msg.reply_to_message
    who = r.from_user if r else None
    n = G.db.execute("UPDATE jo_win SET void=1 WHERE user_id=? AND void=0", (who.id,)).rowcount if who else 0
    if n:
        G.db.execute("DELETE FROM winners WHERE chat_id=? AND user_id=? AND what='1조 달성'", (MAIN, who.id))
        G.db.commit()
    await G.say(msg, f"↩️ {G.mention(who)} 님을 1조 명단에서 뺐어요. {_left()}" if n else "🤔 1조 명단에 있는 분의 글에 답장으로 쳐 주세요.")
    return True


async def key(msg, user) -> None:
    await show(msg, user)


KEYS = {w: key for w in WORDS}
