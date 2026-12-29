"""제주유흥도감 9시 뉴스: 방에서 실제로 있었던 일을 적어 두었다가 매일 밤 9시에 영상으로 전함. 지어낸 소식은 없음."""
import asyncio
import datetime as dt
import io
import logging
import os
import re
import time

import games as G
from fx_misc import clean

log = logging.getLogger("jejubot")
KST = dt.timezone(dt.timedelta(hours=9))
DAY = 86400
OWNER = 0
_busy = False


def setup(owner) -> None:
    global OWNER
    OWNER = owner
    G.db.executescript("""
    CREATE TABLE IF NOT EXISTS daylog(ts REAL, chat_id INTEGER, user_id INTEGER, kind TEXT, name TEXT, amt INTEGER, other INTEGER);
    CREATE TABLE IF NOT EXISTS daychat(hour INTEGER, chat_id INTEGER, user_id INTEGER, n INTEGER, PRIMARY KEY(hour, chat_id, user_id));
    """)
    G.db.execute("DELETE FROM daylog WHERE ts<?", (time.time() - 8 * DAY,))
    G.db.execute("DELETE FROM daychat WHERE hour<?", (int(time.time() - 8 * DAY) // 3600,))
    G.db.commit()


def note(chat, uid, kind, name="", amt=0, other=0) -> None:
    """오늘 있었던 일 한 줄. 실패해도 게임은 멈추지 않음."""
    try:
        G.db.execute("INSERT INTO daylog VALUES(?,?,?,?,?,?,?)", (time.time(), chat, uid, kind, name, int(amt), other))
        G.db.commit()
    except Exception as e:
        log.warning("news note failed: %r", e)


def chat_one(chat, uid) -> None:
    G.db.execute("INSERT INTO daychat VALUES(?,?,?,1) ON CONFLICT(hour, chat_id, user_id) DO UPDATE SET n=n+1", (int(time.time()) // 3600, chat, uid))
    G.db.commit()


def import_log(chat, path) -> int:
    """기록을 처음 켤 때 한 번: 봇 로그에 남은 지난 하루치를 옮겨 옴."""
    if G.db.execute("SELECT 1 FROM daylog").fetchone() or not os.path.exists(path):
        return 0
    n = 0
    for l in open(path, errors="ignore"):
        try:
            ts = dt.datetime.strptime(l[:19], "%Y-%m-%d %H:%M:%S").timestamp()
        except ValueError:
            continue
        if time.time() - ts > DAY:
            continue
        for pat, kind in ((r"jejubot: game (\d+) (\S+) bet=\d+ mult=\S+ net=([+-]\d+)", "game"), (r"jejubot: bj end (\d+)(:) .*net=(-?\d+)", "game"),
                          (r"jejubot: shop buy (\d+) (.+) x\d+ cost=(\d+)", "buy")):
            m = re.search(pat, l)
            if m and int(m[1]) > 1000:
                G.db.execute("INSERT INTO daylog VALUES(?,?,?,?,?,?,0)", (ts, chat, int(m[1]), kind, "블랙잭" if m[2] == ":" else m[2], int(m[3])))
                n += 1
    G.db.commit()
    return n


def josa(w, a, b):
    """받침이 있으면 a, 없으면 b."""
    c = ord(w[-1]) - 0xAC00 if w else -1
    return w + (a if 0 <= c < 11172 and c % 28 else b)


def _amt(n):
    import duel
    return duel.short(abs(int(n))).replace("P", " 포인트")


def stories(chat, since):
    """→ [{tag, head, big, tone, art, say}] 큰일부터."""
    db, out, used = G.db, [], set()
    who = lambda u: clean((db.execute("SELECT name FROM wallet WHERE chat_id=? AND user_id=?", (chat, u)).fetchone()
                           or db.execute("SELECT name FROM users WHERE chat_id=? AND user_id=?", (chat, u)).fetchone() or ["이름 없음"])[0])
    q = lambda sql, *a: db.execute(sql.replace("@", "FROM daylog WHERE chat_id=? AND ts>?"), (chat, since, *a)).fetchone()

    def add(tag, head, big, tone, art, say):
        out.append({"tag": tag, "head": head, "big": big, "tone": tone, "art": art, "say": say})
    r = q("SELECT count(*), max(amt) @ AND kind='volcano'")
    if r[0]:
        add("속보", "한라산이 분화했습니다", f"상금 {_amt(r[1])}", "gold", "volcano", f"속보입니다. 오늘 한라산이 {f'{r[0]}번 ' if r[0] > 1 else ''}분화했습니다. 상금 {_amt(r[1])}을 두고 주민들이 줍기 경쟁을 벌였습니다.")
    r = q("SELECT user_id, name, amt @ AND kind='game' AND amt>0 ORDER BY amt DESC LIMIT 1")
    if r:
        n = who(r[0])
        used.add(r[0])
        add("속보" if not out else "경제", f"{n} 씨, {r[1]} 한 판에 대박", f"+{_amt(r[2])}", "up", "up", f"{'속보입니다. ' if not out else ''}{n} 씨가 {r[1]} 한 판으로 {josa(_amt(r[2]), '을', '를')} 벌었습니다. 오늘 가장 큰 한 방입니다.")
    r = q("SELECT user_id, name, amt @ AND kind='game' AND amt<0 ORDER BY amt LIMIT 1")
    if r:
        n = who(r[0])
        add("사건", f"{n} 씨, {r[1]}에서 큰 손실", f"-{_amt(r[2])}", "down", "down", f"안타까운 소식입니다. {n} 씨가 {r[1]}에서 {josa(_amt(r[2]), '을', '를')} 잃었습니다." + (" 하지만 앞서 전해 드린 대박의 주인공이기도 합니다." if r[0] in used else " 심심한 위로를 전합니다."))
    r = q("SELECT user_id, name, amt, other @ AND kind='duel' ORDER BY amt DESC LIMIT 1")
    if r:
        a, b = who(r[0]), who(r[3])
        add("스포츠", f"{a} 씨, 1:1 대결 승리", f"{a} 승 · {b} 패", "gold", "duel", f"스포츠 소식입니다. {a} 씨가 {b} 씨와의 {r[1]} 대결에서 이겨 {josa(_amt(r[2]), '을', '를')} 가져갔습니다.")
    r = q("SELECT user_id, name, amt @ AND kind='buy' ORDER BY amt DESC LIMIT 1")
    if r:
        n = who(r[0])
        add("생활", f"{n} 씨, {r[1]} 구매", _amt(r[2]), "gold", f"photo:{r[1]}", f"생활 소식입니다. {n} 씨가 {_amt(r[2])}짜리 {josa(r[1], '을', '를')} 샀습니다. 주민들의 부러움을 사고 있습니다.")
    r = q("SELECT user_id, sum(amt) s, count(*) c @ AND kind='game' GROUP BY user_id ORDER BY c DESC LIMIT 1")
    if r and r[2] >= 10:
        n = who(r[0])
        add("인물", f"오늘의 승부사 {n} 씨", f"게임 {r[2]}판", "gold", "crown", f"오늘의 승부사는 {n} 씨입니다. 하루 동안 {r[2]}판을 하고 " + (f"{josa(_amt(r[1]), '을', '를')} {'벌었습니다' if r[1] > 0 else '잃었습니다'}." if r[1] else "본전을 지켰습니다."))
    r = db.execute("SELECT user_id, sum(n) s FROM daychat WHERE chat_id=? AND hour>? GROUP BY user_id ORDER BY s DESC LIMIT 1", (chat, int(since) // 3600)).fetchone()
    if r and r[1] >= 10:
        n = who(r[0])
        add("문화", f"오늘의 수다왕 {n} 씨", f"채팅 {r[1]}번", "gold", "chat", f"오늘 가장 말이 많았던 주민은 {n} 씨입니다. 채팅 {r[1]}번으로 수다왕에 올랐습니다.")
    r = q("SELECT count(DISTINCT user_id) @ AND kind='join'")
    if r[0]:
        add("지역", "새 주민이 이사 왔습니다", f"새 식구 {r[0]}명", "gold", "chat", f"오늘 새 주민 {r[0]}명이 이사 왔습니다. 따뜻하게 맞아 주시기 바랍니다.")
    return out[:6]


def closing(chat):
    r = G.db.execute("SELECT name, points FROM wallet WHERE chat_id=? ORDER BY points DESC LIMIT 1", (chat,)).fetchone()
    return (clean(r[0]), _amt(r[1])) if r and r[1] > 0 else None


async def air(bot, chat, quiet=False) -> bool:
    """뉴스 한 회. 전할 일이 없으면 방송하지 않음."""
    global _busy
    st = stories(chat, time.time() - DAY)
    if not st or _busy:
        return False
    _busy = True
    try:
        import fx_news
        now = dt.datetime.now(KST)
        vid = await asyncio.to_thread(fx_news.video, now.strftime("%Y년 %m월 %d일").replace(" 0", " "), st, closing(chat))
        cap = "📺 <b>제주유흥도감 9시 뉴스</b>\n" + "\n".join(f"┣ [{s['tag']}] {s['head']}" for s in st[:-1]) + ("\n" if len(st) > 1 else "") + f"┗ [{st[-1]['tag']}] {st[-1]['head']}\n\n🔊 <i>소리를 켜고 보세요</i>"
        if getattr(vid, "typecast", False):
            cap += "\n🎙 <i>AI 음성: Typecast</i>"
        for k in range(3):
            try:
                await bot.send_video(chat, io.BytesIO(vid), filename="news9.mp4", width=960, height=640, caption=G.prem_fn(cap), parse_mode="HTML", supports_streaming=True)
                break
            except Exception as e:
                w = getattr(e, "retry_after", None)
                if w is None or k == 2:
                    raise
                await asyncio.sleep(float(getattr(w, "total_seconds", lambda: w)()) + 1)
        log.info("news9 aired %s stories", len(st))
        return True
    finally:
        _busy = False


def _today():
    return dt.datetime.now(KST).date().isoformat()


async def job(context) -> None:
    """매일 밤 9시. 9시에 봇이 꺼져 있었으면 9시 30분까지는 켜지는 대로 방송."""
    chat = context.job.data
    now = dt.datetime.now(KST)
    if now.hour != 21 or now.minute >= 30:
        return
    if G.db.execute("SELECT 1 FROM kv WHERE k='news9_day' AND v=?", (_today(),)).fetchone():
        return
    G.db.execute("INSERT OR REPLACE INTO kv(k, v) VALUES('news9_day', ?)", (_today(),))
    G.db.commit()
    try:
        await air(context.bot, chat)
    except Exception as e:
        log.warning("news9 failed: %r", e)


async def handle(msg, user, cmd) -> bool:
    if "".join(cmd.split()) not in ("9시뉴스", "아홉시뉴스", "뉴스9"):
        return False
    if user.id != OWNER:
        await G.say(msg, "📺 <b>제주유흥도감 9시 뉴스</b>는 매일 밤 9시에 방송해요. 오늘의 주인공이 되어 보세요!")
    elif _busy:
        await G.say(msg, "🎬 지금 뉴스를 만드는 중이에요.")
    elif not stories(msg.chat_id, time.time() - DAY):
        await G.say(msg, "📺 아직 전할 소식이 없어요.")
    else:
        try:
            import shop
            await shop.busy(lambda m: air(m.get_bot(), m.chat_id))(msg)
        except Exception as e:
            log.warning("news9 failed: %r", e)
            await G.say(msg, "⚠️ 뉴스를 만들지 못했어요. 잠시 뒤 다시 해 주세요.")
    return True
