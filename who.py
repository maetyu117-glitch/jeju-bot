"""회원 정보: 글에 답장으로 .정보 → 들어온 날짜 · 채팅 수 · 순위 · 레벨. 답장 없이 치면 내 것.
텔레그램은 봇에게 지난 입장 날짜를 알려 주지 않아서, 봇이 적기 시작한 날(START)보다 먼저 들어온 사람은 '이전'으로만 나옴."""
import datetime as dt
import html
import logging
import time

import games as G

log = logging.getLogger("jejubot")
KST = dt.timezone(dt.timedelta(hours=9))
START = dt.datetime(2026, 12, 28, 22, tzinfo=KST)   # 입장·채팅 기록을 시작한 때
WORDS = {"정보", "회원정보", "상대정보", "누구", "누구야", "정보보기"}
info = None     # (chat, user) → (레벨, 칭호, 출석 수)


def setup(_info) -> None:
    global info
    info = _info
    new = not G.db.execute("SELECT 1 FROM sqlite_master WHERE name='member'").fetchone()
    G.db.execute("CREATE TABLE IF NOT EXISTS member(chat_id INTEGER, user_id INTEGER, joined REAL DEFAULT 0, n INTEGER DEFAULT 0, PRIMARY KEY(chat_id, user_id))")
    if new:  # 처음 한 번: 남아 있는 기록을 옮겨 담음 (원래 기록은 8일 뒤 지워짐)
        for c, u, t in G.db.execute("SELECT chat_id, user_id, MIN(ts) FROM daylog WHERE kind='join' GROUP BY chat_id, user_id").fetchall():
            G.db.execute("INSERT INTO member(chat_id, user_id, joined) VALUES(?,?,?)", (c, u, t))
        for c, u, n in G.db.execute("SELECT chat_id, user_id, SUM(n) FROM daychat GROUP BY chat_id, user_id").fetchall():
            G.db.execute("INSERT INTO member(chat_id, user_id, n) VALUES(?,?,?) ON CONFLICT(chat_id, user_id) DO UPDATE SET n=excluded.n", (c, u, n))
    G.db.commit()


def joined(chat, uid) -> None:
    """처음 들어온 날만 적음. 나갔다 다시 들어와도 그대로"""
    G.db.execute("INSERT INTO member(chat_id, user_id, joined) VALUES(?,?,?) ON CONFLICT(chat_id, user_id) DO NOTHING", (chat, uid, time.time()))


def chatted(chat, uid) -> None:
    G.db.execute("INSERT INTO member(chat_id, user_id, n) VALUES(?,?,1) ON CONFLICT(chat_id, user_id) DO UPDATE SET n=n+1", (chat, uid))


def text(chat, u, now=None) -> str:
    now = now or time.time()
    t = dt.datetime.fromtimestamp(now, KST)
    day = lambda x: f"{x.year}년 {x.month}월 {x.day}일"
    j, n = G.db.execute("SELECT joined, n FROM member WHERE chat_id=? AND user_id=?", (chat, u.id)).fetchone() or (0, 0)
    if j:
        x = dt.datetime.fromtimestamp(j, KST)
        since = f"<b>{day(x)}</b> {x:%H:%M} · <b>{(t.date() - x.date()).days + 1}일째</b>"
    else:
        since = f"<b>{day(START)} 이전</b> <i>(기록 전부터 계신 분)</i>"
    at = int(t.replace(hour=0, minute=0, second=0, microsecond=0).timestamp()) // 3600
    got = lambda h: G.db.execute("SELECT COALESCE(SUM(n), 0) FROM daychat WHERE chat_id=? AND user_id=? AND hour>=?", (chat, u.id, h)).fetchone()[0]
    rank = G.db.execute("SELECT COUNT(*) FROM member WHERE chat_id=? AND n>?", (chat, n)).fetchone()[0] + 1
    lv, title, att = info(chat, u)
    return (f"👤 <b>{html.escape(u.full_name[:24])}</b> 님 정보\n\n┣ 🚪 들어온 날 {since}\n┣ 💬 채팅 <b>{n:,}개</b>" + (f" · 전체 <b>{rank}위</b>" if n else "")
            + f"\n┣ 📅 오늘 <b>{got(at):,}개</b> · 최근 7일 <b>{got(at - 6 * 24):,}개</b>\n┣ 🏅 Lv.<b>{lv}</b> {html.escape(title)}\n┗ ✅ 출석 <b>{att:,}번</b>\n\n<i>채팅 수는 {START.month}월 {START.day}일부터, 명령어는 빼고 세요.</i>")


async def handle(msg, user, cmd) -> bool:
    if "".join(cmd.split()) not in WORDS:
        return False
    r = msg.reply_to_message
    who = r.from_user if r else user
    if r and (who is None or who.is_bot or r.sender_chat is not None or who.id == 777000):
        await G.say(msg, "🤔 봇이나 채널 글은 볼 수 없어요. <b>사람이 쓴 글에 답장</b>으로 <b>.정보</b> 를 쳐 주세요.")
        return True
    await G.say(msg, text(msg.chat_id, who))
    return True


async def key(msg, user) -> None:
    await handle(msg, user, "정보")


KEYS = {w: key for w in WORDS}
