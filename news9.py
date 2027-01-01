"""제주유흥도감 오늘의 뉴스: 방에서 실제로 있었던 일을 적어 두었다가 매일 밤 9시에 영상으로 전함. 지어낸 소식은 없음."""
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
    CREATE TABLE IF NOT EXISTS game_rec(chat_id INTEGER, user_id INTEGER, game TEXT, win INTEGER DEFAULT 0, lose INTEGER DEFAULT 0, tie INTEGER DEFAULT 0,
        PRIMARY KEY(chat_id, user_id, game));
    """)
    if not G.db.execute("SELECT 1 FROM kv WHERE k='game_rec:from_daylog'").fetchone():  # 남아 있던 지난 판들도 한 번만 옮겨 담음
        for chat, uid, kind, name, amt, other in G.db.execute("SELECT chat_id, user_id, kind, name, amt, other FROM daylog WHERE kind IN ('game','duel')").fetchall():
            _count(chat, uid, kind, name, amt, other)
        G.db.execute("INSERT INTO kv(k, v) VALUES('game_rec:from_daylog', '1')")
    G.db.execute("DELETE FROM daylog WHERE ts<?", (time.time() - 8 * DAY,))
    G.db.execute("DELETE FROM daychat WHERE hour<?", (int(time.time() - 8 * DAY) // 3600,))
    G.db.commit()


def _count(chat, uid, kind, name, amt, other) -> None:
    """게임 전적 (.내정보 의 승패·승률). 본전이면 무승부."""
    if kind == "game":
        rows = [(uid, name, "tie" if amt == 0 else "win" if amt > 0 else "lose")]
    elif kind == "duel":
        rows = [(uid, "대결", "win"), (other, "대결", "lose")]
    else:
        return
    for u, g, k in rows:
        G.db.execute("INSERT OR IGNORE INTO game_rec(chat_id, user_id, game) VALUES(?,?,?)", (chat, u, g))
        G.db.execute(f"UPDATE game_rec SET {k}={k}+1 WHERE chat_id=? AND user_id=? AND game=?", (chat, u, g))


def record(chat, uid, only=None) -> str:
    """'승률 52.3% · 23승 21패 2무'. only 가 있으면 그 이름으로 끝나는 게임만."""
    w = l = t = 0
    for g, a, b, c in G.db.execute("SELECT game, win, lose, tie FROM game_rec WHERE chat_id=? AND user_id=?", (chat, uid)):
        if not only or g.endswith(only):
            w, l, t = w + a, l + b, t + c
    if not w + l + t:
        return "아직 기록 없음"
    return (f"승률 <b>{w * 100 / (w + l):.1f}%</b> · " if w + l else "") + f"{w:,}승 {l:,}패" + (f" {t:,}무" if t else "")


def note(chat, uid, kind, name="", amt=0, other=0, bet=0, shown=False, even=True) -> None:
    """오늘 있었던 일 한 줄. 실패해도 게임은 멈추지 않음. bet(건 돈)·shown(결과가 이미 공개됨)·even(반반 승부인지)은 연승 업적용."""
    try:
        G.db.execute("INSERT INTO daylog VALUES(?,?,?,?,?,?,?)", (time.time(), chat, uid, kind, name, int(amt), other))
        _count(chat, uid, kind, name, amt, other)
        if kind == "join":
            import who
            who.joined(chat, uid)
        if kind in ("game", "duel"):
            import wins
            wins.add(chat, uid, "대결" if kind == "duel" else name, amt, bet, other, shown, even)
            if kind == "game":
                import comp
                comp.add(chat, uid, bet, amt)
            import mission
            mission.played(chat, uid, "대결" if kind == "duel" else name)
            if kind == "duel":
                wins.add(chat, other, "대결", -amt, bet)
                mission.played(chat, other, "대결")
        G.db.commit()
    except Exception as e:
        log.warning("news note failed: %r", e)


def chat_one(chat, uid) -> None:
    G.db.execute("INSERT INTO daychat VALUES(?,?,?,1) ON CONFLICT(hour, chat_id, user_id) DO UPDATE SET n=n+1", (int(time.time()) // 3600, chat, uid))
    try:
        import who
        who.chatted(chat, uid)
    except Exception as e:
        log.warning("member count failed: %r", e)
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
        add("속보", "한라산이 분화했습니다", f"상금 {_amt(r[1])}", "gold", "volcano", f"속보입니다. 오늘 한라산이 {f'{r[0]}번 ' if r[0] > 1 else ''}분화했습니다. 상금 {josa(_amt(r[1]), '을', '를')} 두고 주민들이 줍기 경쟁을 벌였습니다.")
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
    r = q("SELECT user_id, 0, count(*) c @ AND kind='game' GROUP BY user_id ORDER BY c DESC LIMIT 1")
    if r:  # 합계는 파이썬에서: 경 단위가 쌓이면 SQLite 정수 한도를 넘어 멈춤
        r = (r[0], sum(x[0] for x in db.execute("SELECT amt FROM daylog WHERE chat_id=? AND ts>? AND kind='game' AND user_id=?", (chat, since, r[0]))), r[2])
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


def find(chat, word):
    """이름 일부로 멤버 찾기 → (번호, 이름) · 없으면 None. '나'·'저' 는 방장."""
    if word in ("나", "저", "내", "방장"):
        word = None
    rows = [(u, clean(n or "")) for u, n in G.db.execute("SELECT user_id, name FROM wallet WHERE chat_id=? ORDER BY points DESC", (chat,)).fetchall()]
    if word is None:
        return next(((u, n) for u, n in rows if u == OWNER), None)
    key = lambda x: "".join(x.split()).lower()
    for ok in (lambda n: key(n) == key(word), lambda n: key(n).startswith(key(word)), lambda n: key(word) in key(n)):
        hit = next(((u, n) for u, n in rows if n and ok(n)), None)
        if hit:
            return hit
    return None


def special(chat, people, since):
    """고른 멤버들의 지난 하루 소식. 전부 실제 기록에서만."""
    out, each = [], 3 if len(people) == 1 else 2 if len(people) < 4 else 1
    n_all = lambda sql, *a: G.db.execute(sql, (chat, *a)).fetchall()
    talk = sorted(n_all("SELECT user_id, sum(n) FROM daychat WHERE chat_id=? AND hour>? GROUP BY user_id", int(since) // 3600), key=lambda x: -x[1])
    rich = [u for u, _ in n_all("SELECT user_id, points FROM wallet WHERE chat_id=? ORDER BY points DESC")]
    for uid, n in people:
        got, log_ = [], n_all("SELECT kind, name, amt, other FROM daylog WHERE chat_id=? AND ts>? AND user_id=?", since, uid)

        def add(rank, tag, head, big, tone, art, say):
            got.append((rank, {"tag": tag, "head": head, "big": big, "tone": tone, "art": art, "say": say}))
        buys = sorted((x for x in log_ if x[0] == "buy"), key=lambda x: -x[2])
        if buys:
            top, total = buys[0], _amt(sum(x[2] for x in buys))
            if len(buys) > 1:
                add(0, "생활", f"{n} 씨, 물건 {len(buys)}번 구매", total, "gold", f"photo:{top[1]}", f"{n} 씨가 하루 동안 물건을 {len(buys)}번 사들였습니다. 가장 비싼 것은 {_amt(top[2])}짜리 {top[1]}. 쓴 돈은 모두 {total}입니다.")
            else:
                add(0, "생활", f"{n} 씨, {top[1]} 구매", total, "gold", f"photo:{top[1]}", f"{n} 씨가 {total}짜리 {josa(top[1], '을', '를')} 샀습니다. 주민들의 부러움을 사고 있습니다.")
        games = [x for x in log_ if x[0] == "game"]
        win, lose = max(games, key=lambda x: x[2], default=None), min(games, key=lambda x: x[2], default=None)
        if win and win[2] > 0:
            add(1, "경제", f"{n} 씨, {win[1]} 한 판에 대박", f"+{_amt(win[2])}", "up", "up", f"{n} 씨가 {win[1]} 한 판으로 {josa(_amt(win[2]), '을', '를')} 벌었습니다. 하루 동안 게임은 모두 {len(games)}판을 했습니다.")
        if lose and lose[2] < 0:
            add(2 if win and win[2] > 0 else 1, "사건", f"{n} 씨, {lose[1]}에서 큰 손실", f"-{_amt(lose[2])}", "down", "down", f"안타까운 소식입니다. {n} 씨가 {lose[1]} 한 판에 {josa(_amt(lose[2]), '을', '를')} 잃었습니다. 심심한 위로를 전합니다.")
        duel = max((x for x in log_ if x[0] == "duel"), key=lambda x: x[2], default=None)
        if duel:
            foe = G.db.execute("SELECT name FROM wallet WHERE chat_id=? AND user_id=?", (chat, duel[3])).fetchone()
            foe = clean(foe[0]) if foe else "상대"
            add(1.5, "스포츠", f"{n} 씨, 1:1 대결 승리", f"{n} 승 · {foe} 패", "gold", "duel", f"스포츠 소식입니다. {n} 씨가 {foe} 씨와의 대결에서 이겨 {josa(_amt(duel[2]), '을', '를')} 가져갔습니다.")
        chat_n = next(((k + 1, c) for k, (u, c) in enumerate(talk) if u == uid), None)
        if chat_n:
            add(3 if chat_n[0] > 3 else .5, "문화", f"{n} 씨, 오늘 수다 {chat_n[0]}위", f"채팅 {chat_n[1]}번", "gold", "chat", f"{n} 씨는 하루 동안 채팅 {chat_n[1]}번으로 수다 {chat_n[0]}위를 기록했습니다.")
        if not got and uid in rich:
            pts = G.db.execute("SELECT points FROM wallet WHERE chat_id=? AND user_id=?", (chat, uid)).fetchone()[0]
            add(9, "인물", f"{n} 씨, 방 재산 {rich.index(uid) + 1}위", _amt(pts), "gold", "crown", f"{n} 씨는 오늘 조용한 하루를 보냈습니다. 현재 재산은 {josa(_amt(pts), '으로', '로')} 방에서 {rich.index(uid) + 1}위입니다.")
        out += [x for _, x in sorted(got, key=lambda x: x[0])[:each]]
    return out


def closing(chat):
    r = G.db.execute("SELECT name, points FROM wallet WHERE chat_id=? ORDER BY points DESC LIMIT 1", (chat,)).fetchone()
    return (clean(r[0]), _amt(r[1])) if r and r[1] > 0 else None


async def air(bot, chat, quiet=False, picked=None) -> bool:
    """뉴스 한 회. 전할 일이 없으면 방송하지 않음."""
    global _busy
    st = picked or stories(chat, time.time() - DAY)
    if not st or _busy:
        return False
    _busy = True
    try:
        import fx_news
        now = dt.datetime.now(KST)
        vid = await asyncio.to_thread(fx_news.video, now.strftime("%Y년 %m월 %d일").replace(" 0", " "), st, closing(chat))
        cap = f"📺 <b>제주유흥도감 {'오늘의 뉴스 특집' if picked else '오늘의 뉴스'}</b>\n" + "\n".join(f"┣ [{s['tag']}] {s['head']}" for s in st[:-1]) + ("\n" if len(st) > 1 else "") + f"┗ [{st[-1]['tag']}] {st[-1]['head']}\n\n🔊 <i>소리를 켜고 보세요</i>"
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
    m = re.fullmatch(r"(?:뉴스\s*특집|특집\s*뉴스|수빈이?\s*뉴스)(?:\s+(.+))?", cmd.strip())
    if m:
        return await _special(msg, user, (m[1] or "").replace(",", " ").split())
    if "".join(cmd.split()) not in ("오늘의뉴스", "오늘뉴스", "9시뉴스", "아홉시뉴스"):
        return False
    if user.id != OWNER:
        await G.say(msg, "📺 <b>제주유흥도감 오늘의 뉴스</b>는 매일 밤 9시에 방송해요. 오늘의 주인공이 되어 보세요!")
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


async def _special(msg, user, names) -> bool:
    if user.id != OWNER:
        await G.say(msg, "📺 뉴스 특집은 방장만 만들 수 있어요. 매일 밤 오늘의 뉴스를 기다려 주세요!")
        return True
    found = [(w, find(msg.chat_id, w)) for w in names[:5]]
    miss = [w for w, p in found if not p]
    people = list(dict.fromkeys(p for _, p in found if p))
    if not names or miss:
        import html
        await G.say(msg, (f"🤔 <b>{html.escape(', '.join(miss))}</b> 님을 못 찾았어요.\n" if miss else "")
                    + "📺 뉴스에 낼 사람 이름을 써 주세요 (5명까지, 이름 일부만 써도 돼요)\n<b>.뉴스특집 닉네임1 닉네임2</b> · 나도 넣으려면 <b>.뉴스특집 나 닉네임</b>")
        return True
    if _busy:
        await G.say(msg, "🎬 지금 뉴스를 만드는 중이에요.")
        return True
    try:
        import shop
        st = special(msg.chat_id, people, time.time() - DAY)
        await shop.busy(lambda m: air(m.get_bot(), m.chat_id, picked=st))(msg)
    except Exception as e:
        log.warning("news special failed: %r", e)
        await G.say(msg, "⚠️ 뉴스를 만들지 못했어요. 잠시 뒤 다시 해 주세요.")
    return True
