"""입장 선물: 방에 처음 들어온 사람 지갑에 포인트를 넣어 줌 (한 사람에 한 번)."""
import datetime as dt
import logging

import games as G

log = logging.getLogger("jejubot")
JOIN_GIFT = 20_000_000


def join(chat, user) -> int:
    """지갑이 없던 사람에게만 줌 (나갔다 들어와도 또 받지 않음). → 준 금액"""
    c = G.db.execute("INSERT OR IGNORE INTO wallet(chat_id,user_id,name,points) VALUES(?,?,?,?)", (chat, user.id, user.full_name, JOIN_GIFT))
    G.db.commit()
    if c.rowcount == 1:
        log.info("join gift %s %d", user.id, JOIN_GIFT)
        return JOIN_GIFT
    return 0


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
