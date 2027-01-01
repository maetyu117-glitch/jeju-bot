"""입장 선물: 방에 처음 들어온 사람 지갑에 포인트를 넣어 줌 (한 사람에 한 번).
방장 전용 .충전 200경: 내 지갑에 넣기 (결과는 1:1 로만). 남의 글에 답장으로 치면 그 사람에게 선물."""
import datetime as dt
import html
import logging

import games as G

log = logging.getLogger("jejubot")
JOIN_GIFT = 1_000_000
OWNER = 0


def join(chat, user) -> int:
    """지갑이 없던 사람에게만 줌 (나갔다 들어와도 또 받지 않음). → 준 금액"""
    c = G.db.execute("INSERT OR IGNORE INTO wallet(chat_id,user_id,name,points) VALUES(?,?,?,?)", (chat, user.id, user.full_name, JOIN_GIFT))
    G.db.commit()
    if c.rowcount == 1:
        log.info("join gift %s %d", user.id, JOIN_GIFT)
        return JOIN_GIFT
    return 0


async def handle(msg, user, cmd, bot) -> bool:
    t = cmd.split()
    if not t or not t[0].startswith("충전") or user.id != OWNER or not OWNER:  # 다른 사람이 치면 아무 반응 없음
        return False
    raw = "".join(t)[2:]
    n = G.parse_amount(raw, 0) if raw else None
    if not n or n <= 0:
        return await _private(msg, bot, "💰 이렇게 써 주세요\n<b>.충전 1000000</b>  내 지갑에 넣기\n남의 글에 답장으로 <b>.충전 100000</b>  그분 지갑에 넣기")
    r = msg.reply_to_message
    to = r.from_user if r else None
    if r and (to is None or to.is_bot or r.sender_chat is not None):
        return await _private(msg, bot, "🤔 봇이나 채널 글에는 충전할 수 없어요. 받을 분이 쓴 글에 답장해 주세요.")
    to = to or user
    before = G.balance(msg.chat_id, to)
    if to.id != OWNER:
        import jo
        jo.gift(msg.chat_id, OWNER, to.id, n)
    now = G.change(msg.chat_id, to.id, n)
    log.info("owner charge %s %d", to.id, now - before)
    full = f"\n<i>지갑 한도 {G.fmt(G.WALLET_MAX)}까지만 들어갔어요.</i>" if now - before < n else ""
    if to.id != OWNER:
        await G.say(msg, f"🎁 방장님이 {G.mention(to)} 님께 <b>{G.fmt(now - before)}</b>를 선물했어요!\n💰 지갑 <b>{G.fmt(now)}</b>{full}")
        return True
    return await _private(msg, bot, f"💰 <b>{G.fmt(now - before)}</b> 충전했어요\n지갑 <b>{G.fmt(now)}</b>{full}")


async def _private(msg, bot, text) -> bool:
    """방에 쓴 명령은 지우고 방장에게 1:1 로만 알림. 1:1 이 막혀 있으면 방에 답함."""
    try:
        await bot.send_message(OWNER, G.prem_fn(text), parse_mode="HTML")
    except Exception as e:
        log.warning("charge notice failed: %r", e)
        await G.say(msg, text)
        return True
    if msg.chat_id != OWNER:
        try:
            await msg.delete()
        except Exception:
            pass
    return True


def setup(owner, chat) -> None:
    global OWNER
    OWNER = owner
    if chat:
        undo(owner, chat)
        fill(owner, chat)
        refill(chat)


def refill(chat, mark="restock:2026-12-30-full") -> None:
    """방장이 부탁한 재입고 (한 번만): 한정품을 전부 원래 수량까지 다시 채움."""
    if G.db.execute("SELECT 1 FROM kv WHERE k=?", (mark,)).fetchone():
        return
    import shop
    G.db.execute("INSERT INTO kv(k, v) VALUES(?, '1')", (mark,))
    for n in shop.ORDER:
        lim, left = shop.ITEMS[n]["limit"], shop.left_of(chat, n)
        if lim and left < lim:
            shop.restock(chat, n, lim - left)
    G.db.commit()


def fill(owner, chat, mark="give:2026-12-31-owner", n=900 * 10**16) -> None:
    """방장이 부탁한 충전 (한 번만)."""
    if G.db.execute("SELECT 1 FROM kv WHERE k=?", (mark,)).fetchone() or not G.db.execute("SELECT 1 FROM wallet WHERE chat_id=? AND user_id=?", (chat, owner)).fetchone():
        return
    G.db.execute("INSERT INTO kv(k, v) VALUES(?, '1')", (mark,))
    log.info("owner fill -> %d", G.change(chat, owner, n))


def undo(owner, chat) -> None:
    """2026-12-29 16:25 에 잘못 나간 전체 지급(2천만씩)을 한 번만 되돌림. 이미 쓴 사람은 0 까지만."""
    q, mark, n = G.db.execute, "give:2026-12-29-a", 20_000_000
    if not q("SELECT 1 FROM kv WHERE k=?", (mark,)).fetchone() or q("SELECT 1 FROM kv WHERE k=?", (mark + ":undo",)).fetchone():
        return
    at = dt.datetime(2026, 12, 29, 16, 25, 27, tzinfo=dt.timezone(dt.timedelta(hours=9))).timestamp()
    who = ("chat_id=? AND user_id<>? AND user_id NOT IN (SELECT user_id FROM left_ban WHERE ts<?) "
           "AND user_id NOT IN (SELECT user_id FROM daylog WHERE kind='join' AND ts>?)")
    a = (chat, owner, at, at)
    try:
        d = q(f"DELETE FROM wallet WHERE {who} AND points=? AND last_claim=0 AND last_lotto IS NULL", (*a, n + G.START_POINTS)).rowcount
        u = q(f"UPDATE wallet SET points=MAX(0, points-?) WHERE {who}", (n, *a)).rowcount
        q("INSERT INTO kv(k,v) VALUES(?,?)", (mark + ":undo", f"{d}+{u}"))
        G.db.commit()
        log.info("give undo %d+%d", d, u)
    except Exception:
        G.db.rollback()
        raise
