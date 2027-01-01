"""스포츠방: 당일 경기 일정, 골·퇴장·결과를 바로 알림. 점수는 ESPN 이 공개한 점수판 자료 (키 없음, 비공식이라 막히면 조용히 쉼).
방은 방장이 그 방에서 .스포츠방연결 을 쳐서 정함. 돈을 거는 기능은 없음."""
import asyncio
import datetime as dt
import html
import io
import json
import logging
import time

import httpx

import fast
import games as G
from sports_names import player, team

log = logging.getLogger("jejubot")
KST = dt.timezone(dt.timedelta(hours=9))
URL = "https://site.api.espn.com/apis/site/v2/sports/{}/scoreboard"
OWNER = MAIN = 0
#         주소, 이름, 그림, 종류
LEAGUES = (("soccer/afc.asian.cup", "아시안컵", "🏆", "s"), ("soccer/eng.1", "프리미어리그", "🏴󠁧󠁢󠁥󠁮󠁧󠁿", "s"), ("soccer/esp.1", "라리가", "🇪🇸", "s"), ("soccer/ger.1", "분데스리가", "🇩🇪", "s"), ("soccer/ita.1", "세리에A", "🇮🇹", "s"),
           ("soccer/fra.1", "리그1", "🇫🇷", "s"), ("soccer/uefa.champions", "챔피언스리그", "⭐", "s"), ("soccer/uefa.europa", "유로파리그", "🟠", "s"), ("soccer/eng.fa", "FA컵", "🏆", "s"), ("soccer/eng.league_cup", "카라바오컵", "🏆", "s"),
           ("soccer/afc.champions", "AFC 챔피언스리그", "🌏", "s"), ("soccer/fifa.friendly", "국가대표 친선", "🤝", "s"), ("soccer/usa.1", "MLS", "🇺🇸", "s"), ("basketball/nba", "NBA", "🏀", "b"), ("baseball/mlb", "MLB", "⚾", "m"))
NAME = {k: (n, e, t) for k, n, e, t in LEAGUES}
LOOK, HOLD, POST_H = 20 * 60, 45, 12   # 일정 새로 보기(초) · 득점자 기다리기(초) · 매일 일정 올리는 시각(낮 12시)
_next, _lock, _client = 0.0, None, None
COLS = "id lg day ko home away hs aws st name clock ah aa red half soon col hold detail".split()


def setup(owner, main=0) -> None:
    global OWNER, MAIN
    OWNER, MAIN = owner, main
    G.db.execute("""CREATE TABLE IF NOT EXISTS sports_game(id TEXT PRIMARY KEY, lg TEXT, day TEXT, ko REAL, home TEXT, away TEXT, hs INTEGER, aws INTEGER, st TEXT, name TEXT, clock TEXT,
        ah INTEGER, aa INTEGER, red INTEGER, half INTEGER DEFAULT 0, soon INTEGER DEFAULT 0, col TEXT, hold REAL DEFAULT 0, detail TEXT)""")
    G.db.execute("DELETE FROM sports_game WHERE ko<?", (time.time() - 4 * 86400,))
    G.db.commit()


def _kv(k, v=None):
    if v is not None:
        G.db.execute("INSERT OR REPLACE INTO kv(k, v) VALUES(?,?)", (k, str(v)))
        G.db.commit()
        return v
    r = G.db.execute("SELECT v FROM kv WHERE k=?", (k,)).fetchone()
    return r[0] if r else ""


def room() -> int:
    return int(_kv("sports:room") or 0)


def off() -> set:
    return set(json.loads(_kv("sports:off") or "[]"))


def sday(now=None) -> dt.date:
    """스포츠 하루: 낮 12시부터 다음 날 낮 12시 (새벽 경기가 그날 저녁 일정에 들어가게)"""
    return (dt.datetime.fromtimestamp(now or time.time(), KST) - dt.timedelta(hours=12)).date()


def span(day) -> tuple:
    a = dt.datetime.combine(day, dt.time(12), KST).timestamp()
    return a, a + 86400


# ---------------------------------------------------------------- 받아 오기
def parse(lg, day, j) -> list:
    out = []
    for e in j.get("events", []):
        try:
            c = e["competitions"][0]
            t = {x["homeAway"]: x for x in c["competitors"]}
            h, a = t["home"], t["away"]
            side = {str(h["team"]["id"]): 0, str(a["team"]["id"]): 1}
            s = e["status"]
            ds = [d for d in c.get("details") or [] if not d.get("shootout") and (d.get("scoringPlay") or d.get("redCard"))]
            det = [{"t": d["clock"]["displayValue"], "s": side.get(str(d.get("team", {}).get("id")), 0), "r": int(bool(d.get("redCard"))), "og": int(bool(d.get("ownGoal"))), "pk": int(bool(d.get("penaltyKick"))),
                    "p": ((d.get("athletesInvolved") or [{}])[0]).get("displayName", "")} for d in ds]
            lead = {}
            for k, x in ((0, h), (1, a)):
                for l in x.get("leaders") or []:
                    if l.get("name") == "points" and l.get("leaders"):
                        lead[k] = (l["leaders"][0]["athlete"]["displayName"], l["leaders"][0]["displayValue"])
            num = lambda v: int(float(v or 0)) if str(v or 0).replace(".", "").isdigit() else 0
            out.append({"id": str(e["id"]), "lg": lg, "day": day, "ko": dt.datetime.fromisoformat(e["date"].replace("Z", "+00:00")).timestamp(), "home": h["team"]["displayName"], "away": a["team"]["displayName"],
                        "hs": num(h.get("score")), "aws": num(a.get("score")), "st": s["type"]["state"], "name": s["type"]["name"], "clock": s.get("displayClock") or "", "col": f"{h['team'].get('color') or ''},{a['team'].get('color') or ''}",
                        "detail": json.dumps({"d": det, "lead": lead, "pen": [h.get("shootoutScore"), a.get("shootoutScore")]}, ensure_ascii=False)})
        except (KeyError, IndexError, ValueError, TypeError) as x:
            log.warning("sports parse %s: %r", lg, x)
    return out


async def fetch(lg, day) -> list:
    """못 받으면 None"""
    global _client
    _client = _client or httpx.AsyncClient(timeout=12)
    try:
        r = await _client.get(URL.format(lg), params={"dates": day})
        r.raise_for_status()
        return parse(lg, day, r.json())
    except Exception as e:
        log.warning("sports fetch %s %s: %r", lg, day, e)
        return None


async def look(now=None) -> None:
    """오늘(스포츠 하루) 일정을 새로 봄. 처음 보는 경기는 지금 점수부터 시작 → 지난 골을 몰아서 알리지 않음"""
    global _next
    now = now or time.time()
    _next = now + LOOK
    d = sday(now)
    days = [(d + dt.timedelta(days=k)).strftime("%Y%m%d") for k in (-1, 0)]
    gate = asyncio.Semaphore(4)

    async def one(lg, day):
        async with gate:
            return await fetch(lg, day)
    for got in await asyncio.gather(*(one(lg, day) for lg, *_ in LEAGUES if NAME[lg][0] not in off() for day in days)):
        for g in got or []:
            if not game(g["id"]):
                first(g)
            elif g["st"] == "pre":  # 시간이 바뀐 경기
                G.db.execute("UPDATE sports_game SET ko=? WHERE id=?", (g["ko"], g["id"]))
    G.db.commit()


def game(i):
    r = G.db.execute(f"SELECT {','.join(COLS)} FROM sports_game WHERE id=?", (i,)).fetchone()
    return dict(zip(COLS, r)) if r else None


def _reds(g):
    return sum(d["r"] for d in json.loads(g["detail"])["d"])


def first(g) -> None:
    row = {**g, "ah": g["hs"], "aa": g["aws"], "red": _reds(g), "half": int(g["st"] != "pre" and g["name"] != "STATUS_FIRST_HALF"), "soon": 0, "hold": 0}
    G.db.execute(f"INSERT INTO sports_game({','.join(COLS)}) VALUES({','.join('?' * len(COLS))})", [row[c] for c in COLS])


# ---------------------------------------------------------------- 글
def vs(g, score=True) -> str:
    h, a = html.escape(team(g["home"])), html.escape(team(g["away"]))
    return f"<b>{h} {g['hs']} : {g['aws']} {a}</b>" if score else f"{h} vs {a}"


def goals(g) -> str:
    """득점자 목록"""
    d = [x for x in json.loads(g["detail"])["d"] if not x["r"]]
    return "".join(f"\n┣ ⚽ {html.escape(x['t'])} {html.escape(player(x['p']) or '득점')}{' (자책골)' if x['og'] else ' (PK)' if x['pk'] else ''} · {html.escape(team(g['away'] if x['s'] else g['home']))}" for x in d[:14])


def tag(g) -> str:
    n, e, _ = NAME[g["lg"]]
    return f"{e} {n}"


def scorer(g, side, k=-1):
    """그 팀이 마지막에 넣은 골"""
    d = [x for x in json.loads(g["detail"])["d"] if not x["r"] and x["s"] == side]
    return d[k] if d else None


def final(g) -> str:
    if g["name"] not in ("STATUS_FULL_TIME", "STATUS_FINAL", "STATUS_FINAL_PEN", "STATUS_FINAL_AET"):
        return f"⏸ {tag(g)} {vs(g, False)} 경기가 미뤄지거나 취소됐어요"
    x = json.loads(g["detail"])
    p = x.get("pen") or [None, None]
    w = g["hs"] - g["aws"] or ((p[0] or 0) - (p[1] or 0))
    win = "무승부" if not w else f"{html.escape(team(g['home'] if w > 0 else g['away']))} 승리!"
    t = f"🏁 <b>경기 끝!</b> {tag(g)}\n{vs(g)}" + (f" (승부차기 {p[0]}:{p[1]})" if p[0] is not None and p[1] is not None and NAME[g["lg"]][2] == "s" else "") + f"\n👉 <b>{win}</b>"
    if NAME[g["lg"]][2] == "s":
        return t + goals(g)
    return t + "".join(f"\n┣ 🔥 {html.escape(n)} {html.escape(str(v))}점 · {html.escape(team(g['away'] if int(k) else g['home']))}" for k, (n, v) in sorted(x["lead"].items()))


def step(g, now) -> list:
    """새로 받은 g 를 아까와 견줘 알릴 일을 찾고 저장 → [(종류, 글, 골 정보)]"""
    o = game(g["id"])
    if not o:
        first(g)
        return []
    if o["st"] == "post":
        return []
    out, soc = [], NAME[g["lg"]][2] == "s"
    ah, aa, hold, half, red = o["ah"], o["aa"], o["hold"], o["half"], _reds(g)
    if o["st"] == "pre" and g["st"] == "in":
        out.append(("start", f"{tag(g)} {vs(g, False)}", None))
    if g["st"] != "post" and soc:
        up, down = (g["hs"] - ah, g["aws"] - aa), g["hs"] < ah or g["aws"] < aa
        if down:
            out.append(("text", f"🚫 <b>골 취소!</b> {tag(g)}\n{vs(g)}", None))
            ah, aa, hold = g["hs"], g["aws"], 0
        elif any(up):
            known = all(len([x for x in json.loads(g["detail"])["d"] if not x["r"] and x["s"] == s]) >= n for s, n in ((0, g["hs"]), (1, g["aws"])))
            if not known and not hold:
                hold = now  # 득점자가 올라올 때까지 잠깐 기다림
            elif known or now - hold >= HOLD:
                for s in (0, 1):
                    for k in range(up[s]):
                        x = scorer(g, s, k - up[s]) if known else None
                        who = (player(x["p"]) + (" (자책골)" if x["og"] else " (PK)" if x["pk"] else "")) if x and x["p"] else ""
                        out.append(("goal", f"⚽ <b>{html.escape(team(g['away'] if s else g['home']))} 골!!</b> {tag(g)}\n{vs(g)}\n👟 <b>{html.escape(who or '득점자 확인 중')}</b> {html.escape(x['t'] if x else g['clock'])}",
                                    {"side": s, "who": who, "t": x["t"] if x else g["clock"]}))
                ah, aa, hold = g["hs"], g["aws"], 0
        if red > o["red"]:
            for x in [x for x in json.loads(g["detail"])["d"] if x["r"]][o["red"] - red:]:
                out.append(("text", f"🟥 <b>퇴장!</b> {html.escape(player(x['p']))} ({html.escape(team(g['away'] if x['s'] else g['home']))}) {html.escape(x['t'])}\n{tag(g)} {vs(g)}", None))
    if g["name"] == "STATUS_HALFTIME" and not half and g["st"] == "in" and not hold:
        half = 1
        out.append(("half", f"{tag(g)} {vs(g)}", None))
    if g["st"] == "post":
        out.append(("final", final(g), None))
    G.db.execute("UPDATE sports_game SET hs=?, aws=?, st=?, name=?, clock=?, ah=?, aa=?, red=?, half=?, hold=?, detail=?, ko=? WHERE id=?",
                 (g["hs"], g["aws"], g["st"], g["name"], g["clock"], ah, aa, max(red, o["red"]), half, hold, g["detail"], g["ko"], g["id"]))
    G.db.commit()
    return out


def today(day) -> list:
    a, b = span(day)
    o = off()
    rows = [dict(zip(COLS, r)) for r in G.db.execute(f"SELECT {','.join(COLS)} FROM sports_game WHERE ko>=? AND ko<? ORDER BY ko", (a, b)).fetchall()]
    return [g for g in rows if NAME.get(g["lg"]) and NAME[g["lg"]][0] not in o]


def board(day, live=False) -> str:
    gs = [g for g in today(day) if not live or g["st"] == "in"]
    if not gs:
        return "📭 지금 하고 있는 경기가 없어요. <b>.경기</b>로 오늘 일정을 볼 수 있어요." if live else "📭 오늘은 경기가 없어요."
    out, n = [], 0
    for lg, nm, e, _ in LEAGUES:
        rows = [g for g in gs if g["lg"] == lg]
        if not rows or n >= 50:
            continue
        ls = []
        for g in rows[:50 - n]:
            t = dt.datetime.fromtimestamp(g["ko"], KST)
            kr = "🇰🇷 " if "South Korea" in (g["home"], g["away"]) else ""
            ls.append(f"{t:%H:%M} {kr}{vs(g, False)}" if g["st"] == "pre" else f"{'🔴 ' + html.escape(g['clock']) if g['st'] == 'in' else '🏁'} {vs(g)}")
        n += len(ls)
        out.append(f"{e} <b>{nm}</b>\n<blockquote>" + "\n".join(ls) + "</blockquote>")
    more = len(gs) - n
    return (f"🔴 <b>지금 하는 경기</b>\n" if live else f"📅 <b>{day.month}월 {day.day}일 오늘의 경기</b> ({len(gs)}경기)\n<i>낮 12시 ~ 내일 낮 12시, 한국 시간</i>\n") + "\n".join(out) + (f"\n외 {more}경기" if more > 0 else "")


# ---------------------------------------------------------------- 보내기
async def send(bot, text, quiet=False) -> None:
    try:
        await fast.patient(lambda: bot.send_message(room(), G.prem_fn(text), parse_mode="HTML", disable_notification=quiet))
    except Exception as e:
        log.warning("sports send failed: %r", e)


async def tell(bot, evs) -> None:
    """한 번에 나온 일을 모아서 보냄. evs: [(경기, 종류, 글, 골)]"""
    for k, head in (("start", "▶️ <b>경기 시작!</b>"), ("half", "⏱ <b>전반 끝</b>")):
        ls = [t for _, kk, t, _ in evs if kk == k]
        if ls:
            await send(bot, head + "\n" + "\n".join(ls), True)
    gs = [(g, t, x) for g, k, t, x in evs if k == "goal"]
    if len(gs) > 3:
        for i in range(0, len(gs), 12):
            await send(bot, "\n\n".join(t for _, t, _ in gs[i:i + 12]))
    else:
        for g, t, x in gs:
            try:
                import fx_goal
                v = await asyncio.to_thread(fx_goal.video, NAME[g["lg"]][0], team(g["home"]), team(g["away"]), g["hs"], g["aws"], x["side"], x["who"].replace("🇰🇷", ""), x["t"], g["col"])
                await fast.patient(lambda: bot.send_animation(room(), io.BytesIO(v), filename="goal.mp4", width=960, height=640, caption=G.prem_fn(t), parse_mode="HTML"))
            except Exception as e:
                log.warning("sports goal video failed: %r", e)
                await send(bot, t)
    ls = [t for _, k, t, _ in evs if k in ("text", "final")]
    for i in range(0, len(ls), 6):
        await send(bot, "\n\n".join(ls[i:i + 6]))


async def tick(context) -> None:
    if not room():
        return
    now, bot = time.time(), context.bot
    if now >= _next:
        await look(now)
    d = sday(now)
    if _kv("sports:posted") != d.isoformat() and dt.datetime.fromtimestamp(now, KST).hour >= POST_H:
        _kv("sports:posted", d.isoformat())
        if today(d):
            await send(bot, board(d) + "\n\n<i>골이 터지면 바로 알려 드려요! 지금 점수는 .점수</i>")
    o = off()
    for (i,) in G.db.execute("SELECT id FROM sports_game WHERE soon=0 AND st='pre' AND ko BETWEEN ? AND ? AND (home='South Korea' OR away='South Korea')", (now, now + 1800)).fetchall():
        g = game(i)
        G.db.execute("UPDATE sports_game SET soon=1 WHERE id=?", (i,))
        G.db.commit()
        if NAME[g["lg"]][0] not in o:
            await send(bot, f"🇰🇷 <b>곧 대한민국 경기!</b> {dt.datetime.fromtimestamp(g['ko'], KST):%H:%M}\n{tag(g)} {vs(g, False)}\n다 같이 응원해요! 📣")
    want = {(lg, day) for lg, day in G.db.execute("SELECT DISTINCT lg, day FROM sports_game WHERE st<>'post' AND ko<? AND ko>?", (now + 30, now - 6 * 3600)).fetchall() if lg in NAME and NAME[lg][0] not in o}
    evs = []
    for got in await asyncio.gather(*(fetch(lg, day) for lg, day in sorted(want))):
        for g in got or []:
            evs += [(g, *e) for e in step(g, now)]
    if evs:
        log.info("sports events %s", [(g["id"], k) for g, k, *_ in evs])
        await tell(bot, evs)


# ---------------------------------------------------------------- 명령
async def show(msg, user, live=False) -> None:
    if not room() and time.time() >= _next:  # 스포츠방이 없을 때는 물어볼 때만 새로 봄
        await look()
    await G.say(msg, board(sday(), live) + ("" if live or not today(sday()) else "\n\n<i>지금 점수 .점수</i>"))


async def leagues(msg, user, t) -> None:
    o = off()
    names = [n for _, n, _, _ in LEAGUES]
    if len(t) > 2 and user.id == OWNER and t[1] in ("끄기", "켜기"):
        n = next((n for n in names if n.replace(" ", "").lower() == "".join(t[2:]).lower()), None)
        if n:
            o = o | {n} if t[1] == "끄기" else o - {n}
            _kv("sports:off", json.dumps(sorted(o), ensure_ascii=False))
            global _next
            _next = 0
    await G.say(msg, "🏟 <b>알려 드리는 리그</b>\n" + "\n".join(f"{'🔕' if n in o else '🔔'} {n}" for n in names) + ("\n\n방장: <b>.리그 끄기 MLS</b> · <b>.리그 켜기 MLS</b>" if user.id == OWNER else ""))


async def handle(msg, user, cmd) -> bool:
    t = cmd.split()
    w = t[0] if t else ""
    if w in ("경기", "오늘경기", "경기일정", "오늘의경기", "스포츠", "일정"):
        await show(msg, user)
    elif w in ("점수", "라이브", "스코어", "실시간"):
        await show(msg, user, True)
    elif w == "리그":
        await leagues(msg, user, t)
    else:
        return False
    return True


async def outside(update, context) -> bool:
    """본방이 아닌 방에서 온 글. 스포츠방이면 스포츠 명령만, 방장의 연결 명령은 어느 방에서나."""
    msg, user = update.message, update.effective_user
    if msg is None or user is None or not MAIN or msg.chat_id == MAIN or msg.chat.type not in ("group", "supergroup"):
        return False
    text = (msg.text or "").strip()
    if text[:1] not in (".", "/"):
        return msg.chat_id == room()
    cmd = text[1:].strip()
    w = "".join(cmd.split())
    if w in ("스포츠방연결", "스포츠방해제"):
        if msg.sender_chat is not None:
            await G.say(msg, "🙅 익명 관리자로는 연결할 수 없어요. 익명을 끄고 다시 쳐 주세요.")
        elif user.id != OWNER:
            await G.say(msg, "🔒 방장만 연결할 수 있어요.")
        elif w == "스포츠방해제":
            if msg.chat_id == room():
                _kv("sports:room", 0)
                await G.say(msg, "🔌 스포츠 알림을 껐어요.")
        else:
            _kv("sports:room", msg.chat_id)
            _kv("sports:posted", sday().isoformat())
            log.info("sports room linked")
            await G.say(msg, "✅ <b>스포츠방 연결 완료!</b>\n┣ 매일 낮 12시 오늘의 경기\n┣ ⚽ 골·퇴장·결과 바로 알림\n┗ <b>.경기</b> 일정 · <b>.점수</b> 지금 점수 · <b>.리그</b>")
            await look()
            await G.say(msg, board(sday()))
        return True
    if msg.chat_id == room():
        await handle(msg, user, cmd)
        return True
    return False
