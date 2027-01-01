"""진짜 상품(쿠폰) 받을 사람 명단. 퀴즈·숫자·한라산·OX 는 저절로 들어오고, 방장이 직접 하는 이벤트는 정답자 글에 답장으로 .정답 (상품을 바꿀 때만 .정답 배민쿠폰 1만원)"""
import datetime as dt
import html
import logging
import time

import games as G

log = logging.getLogger("jejubot")
KST = dt.timezone(dt.timedelta(hours=9))
OWNER = 0
GIFT = "배민쿠폰 2만원"   # .정답 만 쳤을 때 상품 (한 번 적으면 그다음부터 그것으로)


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


def got(chat):
    """오늘 이미 상품을 받은 사람들 (명단을 비웠어도 기억함. 1조 달성은 따로)"""
    return {r[0] for r in G.db.execute("SELECT DISTINCT user_id FROM winners WHERE chat_id=? AND ts>=? AND what!='1조 달성'", (chat, _noon()))}


def _noon():
    """하루는 낮 12시에 바뀜 → 밤 이벤트가 자정을 넘겨도 한 명단."""
    n = dt.datetime.now(KST) - dt.timedelta(hours=12)
    return n.replace(hour=12, minute=0, second=0, microsecond=0).timestamp()


def _since():
    r = G.db.execute("SELECT v FROM kv WHERE k='win_clear'").fetchone()   # 방장이 명단을 비운 때 (기록은 남아서 되살릴 수 있음)
    return max(_noon(), float(r[0]) if r else 0)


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


async def quick(msg, who, rest, bot) -> None:
    """방장이 맞힌 글에 답장으로 .정답 → 바로 등록. 오늘 이미 받은 사람은 안 넣음"""
    chat = msg.chat_id
    old = G.db.execute("SELECT what FROM winners WHERE chat_id=? AND user_id=? AND ts>=? AND what!='1조 달성' ORDER BY id DESC LIMIT 1", (chat, who.id, _since())).fetchone()
    if old:
        await G.say(msg, f"🙅 {G.mention(who)} 님은 이미 <b>{html.escape(old[0])}</b>에서 당첨됐어요. 한 사람당 한 번이라 <b>다음 분께 기회</b>가 가요!")
        return
    p = [x.strip() for x in rest.split(",", 1)]
    what, gift = (p[0] or "인물맞추기", p[1]) if len(p) > 1 else ("인물맞추기", p[0])
    if gift:
        G.db.execute("INSERT OR REPLACE INTO kv(k, v) VALUES('win_gift', ?)", (gift[:30],))
    else:
        r = G.db.execute("SELECT v FROM kv WHERE k='win_gift'").fetchone()
        gift = r[0] if r else GIFT
    add(chat, who, what[:20], gift[:30])
    await G.say(msg, f"🎉 <b>정답!</b> {G.mention(who)} 님 축하해요!\n🎁 <b>{html.escape(gift[:30])}</b>\n\n" + text(chat))
    at = f" @{who.username}" if getattr(who, "username", None) else ""
    e = G.db.execute("SELECT id FROM event WHERE chat_id=? ORDER BY id DESC LIMIT 1", (chat,)).fetchone()
    listed = e and G.db.execute("SELECT 1 FROM event_join WHERE event_id=? AND user_id=?", (e[0], who.id)).fetchone()
    try:
        await bot.send_message(OWNER, G.prem_fn(f"🎁 <b>상품 보낼 분</b>\n{html.escape(what[:20])} · {G.mention(who)}{at}\n<b>{html.escape(gift[:30])}</b>"
                                                + ("" if listed or not e else "\n\n⚠️ <b>참여 명단에 없는 분</b>이에요. 빼려면 그분 글에 답장으로 <b>.정답자취소</b>")), parse_mode="HTML")
    except Exception as x:
        log.warning("winner note failed: %r", x)


async def handle(msg, user, cmd, bot) -> bool:
    t = cmd.split(None, 1)
    w = t[0] if t else ""
    if w in ("정답", "정답자") and user.id == OWNER and msg.reply_to_message:
        r = msg.reply_to_message
        if r.from_user and not r.from_user.is_bot and not getattr(r, "sender_chat", None):
            await quick(msg, r.from_user, t[1] if len(t) > 1 else "", bot)
            return True
    if w in ("정답자명단", "당첨명단", "당첨자명단", "당첨자") or cmd in ("정답자 명단", "당첨 명단", "당첨자 명단"):
        await G.say(msg, text(msg.chat_id))
        return True
    c = "".join(cmd.split())
    if c in ("정답자초기화", "정답자비우기", "정답자삭제", "정답자지우기", "정답자명단초기화", "정답자명단삭제", "정답자복구") and user.id == OWNER:
        if c == "정답자복구":
            G.db.execute("DELETE FROM kv WHERE k='win_clear'")
        else:
            G.db.execute("INSERT OR REPLACE INTO kv(k, v) VALUES('win_clear', ?)", (str(time.time()),))
        G.db.commit()
        log.info("winners %s", "restore" if c == "정답자복구" else "clear")
        await G.say(msg, text(msg.chat_id) if c == "정답자복구" else "🧹 정답자 명단을 비웠어요. 새 이벤트를 시작해 주세요!")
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
