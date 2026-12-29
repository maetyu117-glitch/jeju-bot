"""모두에게 포인트 주기: 방장이 .전체지급 2천만 / 켜질 때 한 번만 하는 지급(ONCE)."""
import logging

import games as G

log = logging.getLogger("jejubot")
OWNER = 0
WORDS = ("전체지급", "모두지급", "단체지급")
ONCE = [("2026-12-29-a", 20_000_000)]  # (이름표, 금액): 이름표마다 딱 한 번만


def setup(owner, group):
    global OWNER
    OWNER = owner
    for tag, n in ONCE if group else ():
        if not G.db.execute("SELECT 1 FROM kv WHERE k=?", (f"give:{tag}",)).fetchone():
            c = give(group, n, f"give:{tag}")
            log.info("give once %s %d x %d", tag, n, c)


def give(chat, n, mark=None) -> int:
    """방 사람 모두(방장·나간 사람 빼고) 지갑에 더함. 지갑이 없던 사람은 기본 포인트로 만들어 줌. → 받은 사람 수"""
    out = "user_id<>? AND user_id NOT IN (SELECT user_id FROM left_ban WHERE chat_id=?)"
    try:
        G.db.execute(f"INSERT OR IGNORE INTO wallet(chat_id,user_id,name,points) SELECT chat_id,user_id,name,? FROM users WHERE chat_id=? AND {out}",
                     (G.START_POINTS, chat, OWNER, chat))
        ids = [r[0] for r in G.db.execute(f"SELECT user_id FROM wallet WHERE chat_id=? AND {out}", (chat, OWNER, chat))]
        for u in ids:
            G.add_points(chat, u, n)
        if mark:
            G.db.execute("INSERT INTO kv(k,v) VALUES(?,?)", (mark, str(len(ids))))
        G.db.commit()
    except Exception:
        G.db.rollback()
        raise
    return len(ids)


async def handle(msg, user, cmd) -> bool:
    t = cmd.split()
    if not t or t[0] not in WORDS:
        return False
    if user.id != OWNER:
        await G.say(msg, "🔒 전체 지급은 방장만 할 수 있어요.")
        return True
    n = G.parse_amount("".join(t[1:]), 0) if len(t) > 1 else None
    if not n or n <= 0:
        await G.say(msg, "🎁 이렇게 써 주세요: <b>.전체지급 2천만</b>")
        return True
    c = give(msg.chat_id, n)
    log.info("give all %d x %d", n, c)
    await G.say(msg, f"🎁 <b>방장님의 선물!</b>\n모두 <b>{G.fmt(n)}</b>씩 받았어요 ({c}명)\n내 지갑 보기: <b>.지갑</b>")
    return True
