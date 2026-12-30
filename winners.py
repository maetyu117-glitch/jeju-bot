"""진짜 상품(쿠폰) 받을 사람 명단. 퀴즈·숫자·한라산·OX 는 저절로 들어오고, 방장이 직접 하는 이벤트는 정답자 글에 답장으로 .정답자 상품"""
import datetime as dt
import html
import logging
import time

import games as G

log = logging.getLogger("jejubot")
KST = dt.timezone(dt.timedelta(hours=9))
OWNER = 0


def setup(owner) -> None:
    global OWNER
    OWNER = owner
    G.db.execute("CREATE TABLE IF NOT EXISTS winners(id INTEGER PRIMARY KEY AUTOINCREMENT, chat_id INTEGER, user_id INTEGER, name TEXT, uname TEXT, what TEXT, gift TEXT, ts REAL)")
    G.db.commit()


def add(chat, user, what, gift) -> None:
    G.db.execute("INSERT INTO winners(chat_id,user_id,name,uname,what,gift,ts) VALUES(?,?,?,?,?,?,?)",
                 (chat, user.id, user.full_name, getattr(user, "username", None) or "", what, gift, time.time()))
    G.db.commit()
    log.info("winner %s %s %s", user.id, what, gift)


def _since():
    """하루는 낮 12시에 바뀜 → 밤 이벤트가 자정을 넘겨도 한 명단."""
    n = dt.datetime.now(KST) - dt.timedelta(hours=12)
    return n.replace(hour=12, minute=0, second=0, microsecond=0).timestamp()


def text(chat) -> str:
    rows = G.db.execute("SELECT user_id, name, what, gift FROM winners WHERE chat_id=? AND ts>=? ORDER BY id", (chat, _since())).fetchall()
    if not rows:
        return "🏆 오늘은 아직 정답자가 없어요. 첫 번째 주인공이 되어 보세요!"
    out, last = [f"🏆 <b>정답자 명단</b> · {len(rows)}명"], None
    for u, n, w, g in rows[-60:]:
        if w != last:
            out.append(f"\n🎯 <b>{html.escape(w)}</b>")
            last = w
        out.append(f'┣ <a href="tg://user?id={u}">{html.escape(n[:20])}</a>' + (f" · 🎁 {html.escape(g)}" if g else ""))
    return "\n".join(out) + "\n\n<i>상품은 방장이 직접 드려요. 축하해요!</i>"


async def won(bot, chat, user, what, gift, show=True) -> None:
    """명단에 넣고, 방장에게 1:1 로 알리고, 방에 명단을 띄움."""
    add(chat, user, what, gift)
    at = f" @{user.username}" if getattr(user, "username", None) else ""
    for to, t in ((OWNER, f"🎁 <b>상품 보낼 분</b>\n{html.escape(what)} · {G.mention(user)}{at}\n<b>{html.escape(gift)}</b>"), (chat, text(chat) if show else "")):
        if t:
            try:
                await bot.send_message(to, G.prem_fn(t), parse_mode="HTML")
            except Exception as e:
                log.warning("winner note failed: %r", e)


async def handle(msg, user, cmd, bot) -> bool:
    t = cmd.split(None, 1)
    w = t[0] if t else ""
    if w in ("정답자명단", "당첨명단", "당첨자명단", "당첨자") or cmd in ("정답자 명단", "당첨 명단", "당첨자 명단"):
        await G.say(msg, text(msg.chat_id))
        return True
    if w not in ("정답자", "당첨", "정답자취소", "당첨취소"):
        return False
    r = msg.reply_to_message
    who = r.from_user if r else None
    if user.id != OWNER or (not who and w == "정답자" and len(t) < 2):  # 멤버가 .정답자 → 명단 보기
        await G.say(msg, text(msg.chat_id))
        return True
    if not who or who.is_bot or getattr(r, "sender_chat", None):
        await G.say(msg, "🏆 <b>맞힌 사람 글에 답장</b>으로 이렇게 보내 주세요.\n<b>.정답자 배민쿠폰 1만원</b>\n<b>.정답자 인물맞추기, 배민쿠폰 1만원</b>  (이벤트 이름도 적기)\n<b>.정답자취소</b>  답장한 사람 빼기 · <b>.정답자명단</b>  명단 보기")
        return True
    if w.endswith("취소"):
        x = G.db.execute("SELECT id FROM winners WHERE chat_id=? AND user_id=? AND ts>=? ORDER BY id DESC LIMIT 1", (msg.chat_id, who.id, _since())).fetchone()
        if x:
            G.db.execute("DELETE FROM winners WHERE id=?", x)
            G.db.commit()
        await G.say(msg, f"↩️ {G.mention(who)} 님을 명단에서 뺐어요." if x else "🤔 오늘 명단에 없는 분이에요.")
        return True
    p = [x.strip() for x in (t[1] if len(t) > 1 else "").split(",", 1)]
    what, gift = (p[0] or "인물맞추기", p[1]) if len(p) > 1 else ("인물맞추기", p[0])
    await won(bot, msg.chat_id, who, what[:20], gift[:30])
    return True
