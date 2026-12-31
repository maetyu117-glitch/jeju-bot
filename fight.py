"""제주 파이트 나이트: .격투 → 60초 동안 다 같이 베팅 → 만화 격투 영상 → 정산.
승자와 끝나는 방식은 베팅이 끝난 뒤에, 글에 적힌 확률 그대로 뽑음. 건 포인트와 진행 상태는 DB 에 있어 재시작돼도 이어짐."""
import asyncio
import html
import io
import logging
import random
import re
import time

import games as G

log = logging.getLogger("jejubot")
BET_TIME, GAP, KEEP = 60, 20, 0.95   # 베팅 시간(초), 다음 경기까지 쉬는 시간(초), 돌려주는 비율
P_WAY = {"KO": .55, "SUB": .22, "DEC": .23}
WAY = {"KO": "KO", "SUB": "서브미션", "DEC": "판정"}
SIDE = {"A": ("🔴", "홍"), "B": ("🔵", "청")}
AMT = r"((?:[\d,]|(?<=[\d,천백만])해(?!녀)|경|조|억|만|천|백)+[Pp원]?|올인|전부)"
_rnd = random.SystemRandom()
OWNER = 0
_dirty, _tasks = set(), set()


def setup(owner) -> None:
    global OWNER
    OWNER = owner
    G.db.executescript("""
    CREATE TABLE IF NOT EXISTS fight(id INTEGER PRIMARY KEY AUTOINCREMENT, chat_id INTEGER, a TEXT, b TEXT, pa INTEGER, state TEXT, mid INTEGER, photo INTEGER,
      close_ts REAL, win INTEGER, how TEXT, done_ts REAL);
    CREATE TABLE IF NOT EXISTS fight_bet(fid INTEGER, user_id INTEGER, name TEXT, pick TEXT, amt INTEGER, PRIMARY KEY(fid, user_id, pick));
    """)


def _row(where, *a):
    c = G.db.execute(f"SELECT id, chat_id, a, b, pa, state, mid, photo, close_ts, win, how, done_ts FROM fight WHERE {where} ORDER BY id DESC LIMIT 1", a).fetchone()
    return dict(zip(("id", "chat", "a", "b", "pa", "state", "mid", "photo", "close", "win", "how", "done"), c)) if c else None


def chance(pick, pa) -> float:
    """pick: 'A' 'B' 'KO' 'A+KO' …"""
    p = 1.0
    for x in pick.split("+"):
        p *= pa / 100 if x == "A" else 1 - pa / 100 if x == "B" else P_WAY[x]
    return p


def odds(pick, pa) -> int:
    """배당 x100 (정수, 버림)"""
    return int(KEEP * 100 / chance(pick, pa) + 1e-6)


def hit(pick, win, how) -> bool:
    return all(x == "AB"[win] if x in "AB" else x == how for x in pick.split("+"))


def label(pick) -> str:
    out = [f"{SIDE[x][0]} {SIDE[x][1]}" if x in SIDE else WAY[x] for x in pick.split("+")]
    return " ".join(out)


def x(n) -> str:
    return f"x{n / 100:.2f}"


def parse(text):
    """'홍 1억' '1억 청' '홍 KO 1조' '판정 올인' → (pick, 금액 글 또는 None)"""
    s = re.sub(r"\s+", "", text).upper().replace("케이오", "KO").replace("케오", "KO").replace("서브미션", "SUB").replace("서브", "SUB").replace("판정", "DEC")
    m = re.fullmatch(f"{AMT}?(?:(홍|청)(?:코너|승)?)?(KO|SUB|DEC)?(?:승)?{AMT}?", s)
    if not m or not (m[2] or m[3]) or (m[1] and m[4]):
        return None
    return "+".join(v for v in ({"홍": "A", "청": "B"}.get(m[2]), m[3]) if v), m[1] or m[4]


def _who(uid, name):
    n = " ".join(name.split())
    return f'<a href="tg://user?id={uid}">{html.escape(n[:12] + ("…" if len(n) > 12 else "")) or "이름 없음"}</a>'


def _bets(fid):
    return G.db.execute("SELECT user_id, name, pick, amt FROM fight_bet WHERE fid=? ORDER BY rowid", (fid,)).fetchall()


def post(f) -> str:
    """베팅 받는 동안의 글"""
    from duel import short
    from fx_fight import MEN
    pa, bets = f["pa"], _bets(f["id"])
    t = "🥊 <b>제주 파이트 나이트</b>\n\n"
    for k, n, p in (("A", f["a"], pa), ("B", f["b"], 100 - pa)):
        t += f"{SIDE[k][0]} <b>{SIDE[k][1]} · {n}</b>  <b>{x(odds(k, pa))}</b> <i>(승률 {p}%)</i>\n      “{MEN[n][1]}”\n"
    t += "\n" + " · ".join(f"{WAY[w]} <b>{x(odds(w, pa))}</b>" for w in P_WAY) + "\n"
    t += "<blockquote>" + "\n".join(f"{SIDE[k][0]} " + " · ".join(f"{SIDE[k][1]} {WAY[w]} {x(odds(k + '+' + w, pa))}" for w in P_WAY) for k in "AB") + "</blockquote>\n"
    if f["state"] == "bet":
        t += f"⏳ <b>{BET_TIME}초 동안 베팅!</b>\n<b>.홍 100000</b> · <b>.청 올인</b> · <b>.KO 100000</b> · <b>.홍 KO 100000</b>\n"
    elif f["state"] == "void":
        t += "🚫 <b>취소된 경기</b> · 건 포인트는 모두 돌려드렸어요\n"
    else:
        t += "🔒 <b>베팅 마감!</b> 선수 입장 중… 곧 영상이 올라와요 🎬\n"
    if bets:
        s = {k: sum(b[3] for b in bets if b[2].startswith(k)) for k in "AB"}
        t += f"\n🔴 {short(s['A'])}  🆚  🔵 {short(s['B'])} · {len({b[0] for b in bets})}명 참여\n"
        t += "\n".join(f"{_who(u, n)} {label(p)} {short(a)}" for u, n, p, a in bets[-8:])
        if len(bets) > 8:
            t += f"\n<i>… 외 {len(bets) - 8}건</i>"
    return t


async def _caption(bot, f, text) -> None:
    kw = dict(chat_id=f["chat"], message_id=f["mid"], parse_mode="HTML")
    for _ in range(3):
        try:
            if f["photo"]:
                await bot.edit_message_caption(caption=G.prem_fn(text), **kw)
            else:
                await bot.edit_message_text(G.prem_fn(text), **kw)
            return
        except Exception as e:
            wait = getattr(e, "retry_after", None)
            if wait is None:
                if "not modified" not in str(e):
                    log.warning("fight edit failed: %r", e)
                return
            await asyncio.sleep(float(getattr(wait, "total_seconds", lambda: wait)()) + 1)


def _spawn(co) -> None:
    t = asyncio.ensure_future(co)
    _tasks.add(t)
    t.add_done_callback(_tasks.discard)


async def _refresh(bot, fid) -> None:
    """건 사람이 몰려도 글은 2.5초에 한 번만 고침"""
    if fid in _dirty:
        return
    _dirty.add(fid)
    try:
        await asyncio.sleep(2.5)
    finally:
        _dirty.discard(fid)
    f = _row("id=?", fid)
    if f and f["state"] == "bet" and f["mid"]:
        await _caption(bot, f, post(f))


def _state(f, state) -> bool:
    """상태를 한 번만 넘김 (commit 은 부르는 쪽). kv 표시는 교대할 때 경기가 끝나길 기다리게 함."""
    ok = G.db.execute("UPDATE fight SET state=? WHERE id=? AND state=?", (state, f["id"], f["state"])).rowcount == 1
    if ok:
        f["state"] = state
        if state in ("done", "void"):
            G.db.execute("DELETE FROM kv WHERE k=?", (f"fight:{f['chat']}",))
            G.db.execute("UPDATE fight SET done_ts=? WHERE id=?", (time.time(), f["id"]))
    return ok


def void(f) -> bool:
    """취소하고 전부 돌려줌"""
    if not _state(f, "void"):
        return False
    for u, _, _, a in _bets(f["id"]):
        G.add_points(f["chat"], u, a)
    G.db.commit()
    log.info("fight %s void", f["id"])
    return True


def draw(f) -> None:
    """베팅이 끝난 뒤 적힌 확률대로 뽑음"""
    if f["state"] != "bet":
        return
    win = 0 if _rnd.random() * 100 < f["pa"] else 1
    how = _rnd.choices(list(P_WAY), list(P_WAY.values()))[0]
    if _state(f, "drawn"):
        G.db.execute("UPDATE fight SET win=?, how=? WHERE id=?", (win, how, f["id"]))
        f["win"], f["how"] = win, how
    G.db.commit()


def settle(f):
    """당첨금 지급 (딱 한 번) → 결과 글. 이미 했으면 None"""
    import news9
    from duel import short
    if f["state"] != "drawn" or not _state(f, "done"):
        return None
    got, lost, net, bet = [], 0, {}, {}
    for u, n, p, a in _bets(f["id"]):
        pay = a * odds(p, f["pa"]) // 100 if hit(p, f["win"], f["how"]) else 0
        if pay:
            G.add_points(f["chat"], u, pay)
            got.append((pay - a, u, n, p))
        else:
            lost += a
        net[u] = net.get(u, 0) + pay - a
        bet[u] = bet.get(u, 0) + a
    G.db.commit()
    log.info("fight %s done win=%s how=%s bets=%s", f["id"], f["win"], f["how"], len(got))
    for u, v in net.items():
        news9.note(f["chat"], u, "game", "격투", max(-G.WALLET_MAX, min(G.WALLET_MAX, v)), bet=bet[u], shown=True)
    k, champ = "AB"[f["win"]], (f["a"], f["b"])[f["win"]]
    t = (f"🥊 <b>제주 파이트 나이트</b>\n🏆 {SIDE[k][0]} <b>{SIDE[k][1]} · {champ}</b> 승리! <b>({WAY[f['how']]})</b>\n\n")
    if got:
        got.sort(reverse=True)
        t += "🎉 <b>적중</b>\n" + "\n".join(f"{_who(u, n)} {label(p)} <b>+{short(v)}</b>" for v, u, n, p in got[:12])
        if len(got) > 12:
            t += f"\n<i>… 외 {len(got) - 12}건</i>"
    else:
        t += "😱 맞힌 사람이 없어요!"
    if lost:
        t += f"\n\n💀 빗나간 포인트 {short(lost)}"
    return t + "\n\n<i>다음 경기는 <b>.격투</b></i>"


class _At:
    """shop.busy 에 넘길 방 정보"""
    def __init__(self, bot, chat):
        self.bot, self.chat_id = bot, chat

    def get_bot(self):
        return self.bot


async def run(bot, f) -> None:
    """마감까지 기다림 → 추첨 → 영상 → 정산. 재시작 뒤에는 남은 단계부터."""
    try:
        fresh = f["state"] == "bet"
        if fresh:
            await asyncio.sleep(max(0.0, f["close"] - time.time()))
            f = _row("id=?", f["id"])
            if f["state"] != "bet":
                return
            if not _bets(f["id"]):
                void(f)
                await _caption(bot, f, f"🥊 <b>제주 파이트 나이트</b>\n🔴 {f['a']} 🆚 🔵 {f['b']}\n\n🙅 아무도 걸지 않아서 경기가 취소됐어요. <b>.격투</b> 로 다시 열 수 있어요.")
                return
            draw(f)
            await _caption(bot, f, post(f))
        sent = None
        if fresh:
            try:
                import fx_fight, shop
                vid = await shop.busy(lambda _m: asyncio.to_thread(fx_fight.video, f["a"], f["b"], f["win"], f["how"], f["id"]))(_At(bot, f["chat"]))
                sent = await bot.send_video(f["chat"], io.BytesIO(vid), filename="fight.mp4", supports_streaming=True, width=960, height=640, parse_mode="HTML", write_timeout=90, read_timeout=60,
                                                caption=G.prem_fn(f"🥊 <b>제주 파이트 나이트</b>\n🔴 <b>{f['a']}</b> 🆚 🔵 <b>{f['b']}</b>\n⏳ 경기 중…"))
                await asyncio.sleep(fx_fight.reveal(f["how"]) + G.REVEAL_LAG)
            except Exception as e:
                log.warning("fight video failed: %r", e)
        text = settle(f)
        if text and sent is not None:
            await _caption(bot, {"chat": f["chat"], "mid": sent.message_id, "photo": 1}, text)
        elif text:
            await bot.send_message(f["chat"], G.prem_fn(text), parse_mode="HTML")
    except Exception:
        log.exception("fight run failed")


def resume(bot) -> None:
    """꺼지기 전에 열려 있던 경기를 이어서 진행"""
    for (i,) in G.db.execute("SELECT id FROM fight WHERE state IN ('bet','drawn')").fetchall():
        log.info("fight resume %s", i)
        _spawn(run(bot, _row("id=?", i)))


async def start(msg, user, bot) -> None:
    from fx_fight import MEN
    chat, now = msg.chat_id, time.time()
    old = _row("chat_id=?", chat)
    if old and old["state"] in ("bet", "drawn"):
        left = int(old["close"] - now)
        await G.say(msg, f"🥊 지금 경기가 열려 있어요! {left}초 남았어요.\n<b>.홍 100000</b> · <b>.청 100000</b> · <b>.KO 100000</b>" if old["state"] == "bet" and left > 0 else "🥊 지금 경기 중이에요. 끝나면 다시 열 수 있어요!")
        return
    if old and now - (old["done"] or 0) < GAP:
        await G.say(msg, f"🧹 케이지를 정리하는 중이에요. {int(GAP - now + old['done']) + 1}초 뒤에 다시 열어 주세요!")
        return
    a, b = _rnd.sample(list(MEN), 2)
    pa = round(100 / (1 + 10 ** ((MEN[b][0] - MEN[a][0]) / 40)))
    fid = G.db.execute("INSERT INTO fight(chat_id, a, b, pa, state, photo, close_ts) VALUES(?,?,?,?,'bet',0,?)", (chat, a, b, pa, now + BET_TIME + 5)).lastrowid
    G.db.execute("INSERT OR REPLACE INTO kv(k, v) VALUES(?, ?)", (f"fight:{chat}", str(fid)))
    G.db.commit()
    f, sent = _row("id=?", fid), None
    log.info("fight %s open by %s: %s vs %s %s%%", fid, user.id, a, b, pa)
    try:
        try:
            import fx_fight
            pic = await asyncio.to_thread(fx_fight.poster, a, b)
            sent, photo = await msg.reply_photo(io.BytesIO(pic), caption=G.prem_fn(post(f)), parse_mode="HTML"), 1
        except Exception as e:
            log.warning("fight poster failed: %r", e)
            sent, photo = await G.say(msg, post(f)), 0
        G.db.execute("UPDATE fight SET mid=?, photo=?, close_ts=? WHERE id=?", (sent.message_id, photo, time.time() + BET_TIME, fid))
        G.db.commit()
    except Exception:
        void(f)
        raise
    _spawn(run(bot, _row("id=?", fid)))


async def bet(msg, user, bot, pick, tok) -> bool:
    from duel import short
    f = _row("chat_id=?", msg.chat_id)
    if not f or f["state"] != "bet" or time.time() >= f["close"]:
        if tok is None:
            return False
        await G.say(msg, "🔒 베팅이 마감됐어요. 다음 경기를 기다려 주세요!" if f and f["state"] in ("bet", "drawn") else "🥊 지금 열린 경기가 없어요. <b>.격투</b> 로 열어 보세요!")
        return True
    # 여기부터 commit 까지 기다림(await) 없이 한 번에
    bal = G.balance(msg.chat_id, user)
    amt = G.parse_amount(tok, bal)
    if amt is None:
        return False
    if amt <= 0 or amt > bal:
        await G.say(msg, f"💸 잔액이 부족해요. (지갑 {G.fmt(bal)})")
        return True
    old = G.db.execute("SELECT amt FROM fight_bet WHERE fid=? AND user_id=? AND pick=?", (f["id"], user.id, pick)).fetchone()
    total = amt + (old[0] if old else 0)
    if total > G.WALLET_MAX:
        await G.say(msg, f"💸 한 곳에는 {G.fmt(G.WALLET_MAX)}까지만 걸 수 있어요.")
        return True
    G.add_points(msg.chat_id, user.id, -amt)
    G.db.execute("INSERT OR REPLACE INTO fight_bet VALUES(?,?,?,?,?)", (f["id"], user.id, user.full_name, pick, total))
    G.db.commit()
    log.info("fight %s bet %s %s %s", f["id"], user.id, pick, amt)
    o = odds(pick, f["pa"])
    _spawn(_refresh(bot, f["id"]))
    await G.say(msg, f"✅ {label(pick)} <b>{short(amt)}</b> 베팅!" + (f" (합계 {short(total)})" if old else "") + f"\n맞히면 {x(o)} → <b>{short(total * o // 100)}</b>")
    return True


async def handle(msg, user, cmd, bot) -> bool:
    c = "".join(cmd.split()).lower()
    if c in ("격투", "격투기", "파이트", "ufc", "제주파이트", "파이트나이트"):
        await start(msg, user, bot)
        return True
    if c in ("격투취소", "파이트취소") and user.id == OWNER:
        f = _row("chat_id=?", msg.chat_id)
        if f and f["state"] == "bet" and void(f):
            if f["mid"]:
                await _caption(bot, f, post(f))
            await G.say(msg, "🚫 경기를 취소하고 건 포인트를 모두 돌려드렸어요.")
        else:
            await G.say(msg, "🥊 취소할 수 있는 경기가 없어요. (베팅 받는 동안만 돼요)")
        return True
    p = parse(cmd) if len(cmd) <= 30 else None
    return bool(p) and await bet(msg, user, bot, *p)
