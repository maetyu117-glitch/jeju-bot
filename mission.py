"""오늘의 미션 (가상 포인트): 매일 0시에 모두에게 같은 미션 3개. 하나 깰 때마다 상금, 다 깨면 보너스. 채팅·일터·게임에서 hit() 으로 셈."""
import asyncio
import datetime as dt
import html
import io
import logging
import random

import fast
import games as G
import rooms

log = logging.getLogger("jejubot")
KST = dt.timezone(dt.timedelta(hours=9))
만 = 10**4
#        세는 것, 이름, 몇 번, 하는 법, 그림
CHAT = (("chat", "채팅하기", 30, "방에서 수다 떨기", "💬"), ("chat", "채팅하기", 50, "방에서 수다 떨기", "💬"), ("chat", "채팅하기", 70, "방에서 수다 떨기", "💬"))
WORK = (("낚시", "낚시하기", 3, ".낚시", "🎣"), ("물질", "물질하기", 3, ".물질", "🤿"), ("귤따기", "귤따기", 3, ".귤따기", "🍊"), ("고사리", "고사리 캐기", 3, ".고사리", "🌱"),
        ("work", "일터에서 일하기", 6, ".일터", "🏝"))
PLAY = (("game", "아무 게임이나 하기", 7, ".게임", "🎰"), ("bac", "바카라 하기", 5, ".플 10000", "🃏"), ("블랙잭", "블랙잭 하기", 3, ".블랙잭 10000", "🂡"),
        ("slot", "번개·해녀 슬롯 돌리기", 4, ".번개 10000", "⚡"), ("game", "아무 게임이나 하기", 10, ".게임", "🎰"))
PRIZE, ALL = (5 * 만, 10 * 만, 15 * 만), 20 * 만
WORDS = ("미션", "오늘의미션", "일일미션", "데일리미션", "퀘스트", "일일퀘스트", "오늘미션", "미션보기", "내미션")


def setup() -> None:
    G.db.executescript("""CREATE TABLE IF NOT EXISTS mission_cnt(day TEXT, chat_id INTEGER, user_id INTEGER, k TEXT, n INTEGER, PRIMARY KEY(day, chat_id, user_id, k));
        CREATE TABLE IF NOT EXISTS mission_done(day TEXT, chat_id INTEGER, user_id INTEGER, i INTEGER, told INTEGER DEFAULT 0, PRIMARY KEY(day, chat_id, user_id, i));""")
    G.db.execute("DELETE FROM mission_cnt WHERE day<?", ((dt.datetime.now(KST).date() - dt.timedelta(days=3)).isoformat(),))
    G.db.commit()


def today() -> str:
    return dt.datetime.now(KST).date().isoformat()


def tasks(day) -> tuple:
    """그날의 미션 3개. 날짜로 정해져서 모두에게 같고, 봇이 다시 켜져도 그대로"""
    r = random.Random(f"mission:{day}")
    return r.choice(CHAT), r.choice(WORK), r.choice(PLAY)


def count(day, chat, uid) -> list:
    got = dict(G.db.execute("SELECT k, n FROM mission_cnt WHERE day=? AND chat_id=? AND user_id=?", (day, chat, uid)).fetchall())
    return [min(t[2], got.get(t[0], 0)) for t in tasks(day)]


def done(day, chat, uid) -> set:
    return {r[0] for r in G.db.execute("SELECT i FROM mission_done WHERE day=? AND chat_id=? AND user_id=?", (day, chat, uid))}


def hit(chat, uid, *keys) -> None:
    """무언가를 한 번 함. 다 채우면 바로 상금 (await 없음 → 두 번 못 받음). 실패해도 하던 일은 안 멈춤."""
    try:
        day = today()
        for k in keys:
            G.db.execute("INSERT INTO mission_cnt VALUES(?,?,?,?,1) ON CONFLICT(day, chat_id, user_id, k) DO UPDATE SET n=n+1", (day, chat, uid, k))
        ts, have = tasks(day), done(day, chat, uid)
        new = [i for i, (n, t) in enumerate(zip(count(day, chat, uid), ts)) if i not in have and n >= t[2]]
        if new:
            if len(have | set(new)) == 3:
                new.append(3)
            r = G.db.execute("SELECT name FROM users WHERE chat_id=? AND user_id=?", (chat, uid)).fetchone()
            G.db.execute("INSERT OR IGNORE INTO wallet(chat_id, user_id, name, points) VALUES(?,?,?,?)", (chat, uid, (r and r[0]) or "회원", G.START_POINTS))
            for i in new:
                G.db.execute("INSERT INTO mission_done(day, chat_id, user_id, i) VALUES(?,?,?,?)", (day, chat, uid, i))
                G.add_points(chat, uid, ALL if i == 3 else PRIZE[i])
            log.info("mission %s %s", uid, new)
        G.db.commit()
    except Exception as e:
        log.warning("mission hit failed: %r", e)


def played(chat, uid, name) -> None:
    """게임 한 판 (news9.note 에서 부름)"""
    hit(chat, uid, "game", *(["bac"] if name.endswith("바카라") else []), *(["slot"] if name.startswith(("번개", "해녀")) else []), *(["블랙잭"] if name == "블랙잭" else []))


def news(day, chat) -> str:
    """아직 안 알린 완료를 한 글로 (한 번에 8명까지)"""
    rows = G.db.execute("SELECT user_id, i FROM mission_done WHERE day=? AND chat_id=? AND told=0 ORDER BY rowid", (day, chat)).fetchall()
    who = {}
    for u, i in rows:
        who.setdefault(u, []).append(i)
    out = []
    for u in list(who)[:8]:
        r = G.db.execute("SELECT name FROM wallet WHERE chat_id=? AND user_id=?", (chat, u)).fetchone()
        nm = f'<a href="tg://user?id={u}">{html.escape(((r and r[0]) or "회원")[:16])}</a>'
        ts = tasks(day)
        n = len(done(day, chat, u) - {3}) - len([i for i in who[u] if i < 3])
        for i in who[u]:
            n += i < 3
            out.append(f"🎊 {nm} 님 <b>미션 모두 완료!</b> 보너스 <b>+{G.fmt(ALL)}</b>" if i == 3 else f"✅ {nm} 님 {ts[i][4]} {ts[i][1]} <b>+{G.fmt(PRIZE[i])}</b> ({n}/3)")
        G.db.execute("UPDATE mission_done SET told=1 WHERE day=? AND chat_id=? AND user_id=?", (day, chat, u))
    G.db.commit()
    return "📋 <b>오늘의 미션</b>\n" + "\n".join(out) + "\n<i>내 미션 보기 .미션</i>" if out else ""


async def tick(context) -> None:
    for day in {today(), (dt.datetime.now(KST) - dt.timedelta(minutes=5)).date().isoformat()}:
        text = news(day, context.job.data)
        if text:
            try:
                await fast.patient(lambda: context.bot.send_message(rooms.play(context.job.data), G.prem_fn(text), parse_mode="HTML", disable_notification=True))
            except Exception as e:
                log.warning("mission tell failed: %r", e)


def text_of(chat, user, day) -> str:
    ts, n, have = tasks(day), count(day, chat, user.id), done(day, chat, user.id)
    out = [f"{'✅' if i in have else '⬜'} {t[4]} <b>{t[1]}</b> {n[i]}/{t[2]} · {G.fmt(PRIZE[i])}" + ("" if i in have else f"\n     <i>{t[3]}</i>") for i, t in enumerate(ts)]
    return (f"📋 <b>오늘의 미션</b> · {G.mention(user)} 님\n" + "\n".join(out) + f"\n{'🎊' if 3 in have else '🎁'} 셋 다 깨면 보너스 <b>{G.fmt(ALL)}</b>\n\n"
            "<i>깨면 바로 지갑에 들어와요. 매일 0시에 새 미션!</i>")


async def show(msg, user) -> None:
    import fx_earn
    import fx_misc
    day = today()
    cap = text_of(msg.chat_id, user, day)
    G.balance(msg.chat_id, user)
    try:
        ts, n, have = tasks(day), count(day, msg.chat_id, user.id), done(day, msg.chat_id, user.id)
        img = await asyncio.to_thread(fx_earn.mission_card, fx_misc.clean(user.full_name), f"{int(day[5:7])}월 {int(day[8:])}일",
                                      [(t[1], n[i], t[2], G.fmt(PRIZE[i]), i in have) for i, t in enumerate(ts)], G.fmt(ALL), 3 in have)
        await fast.patient(lambda: msg.reply_photo(io.BytesIO(img), caption=G.prem_fn(cap), parse_mode="HTML"))
    except Exception as e:
        log.warning("mission card failed: %r", e)
        await G.say(msg, cap)


async def handle(msg, user, cmd) -> bool:
    if "".join(cmd.split()) not in WORDS:
        return False
    await show(msg, user)
    return True


KEYS = {w: show for w in WORDS}
