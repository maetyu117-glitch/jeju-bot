"""스포츠방: 당일 경기 일정, 골·퇴장·결과를 바로 알림. 점수는 ESPN 이 공개한 점수판 자료 (키 없음, 비공식이라 막히면 조용히 쉼).
국내 리그(KBL·V리그·K리그1·KBO)는 TheSportsDB 무료 자료라 일정과 결과만 (실시간 점수 없음).
방은 방장이 그 방에서 .스포츠방연결 을 쳐서 정함. 돈을 거는 기능은 없음."""
import asyncio
import datetime as dt
import html
import io
import json
import logging
import time

import httpx
from telegram import InlineKeyboardButton, InlineKeyboardMarkup

import fast
import games as G
import rooms
from sports_names import korean, player, team

log = logging.getLogger("jejubot")
KST = dt.timezone(dt.timedelta(hours=9))
TSDB = "https://www.thesportsdb.com/api/v1/json/123/eventsday.php"
URL = "https://site.api.espn.com/apis/site/v2/sports/{}/scoreboard"
OWNER = MAIN = 0
#         주소, 이름, 그림, 종류
LEAGUES = (("soccer/afc.asian.cup", "아시안컵", "🏆", "s"), ("soccer/eng.1", "프리미어리그", "🏴󠁧󠁢󠁥󠁮󠁧󠁿", "s"), ("soccer/esp.1", "라리가", "🇪🇸", "s"), ("soccer/ger.1", "분데스리가", "🇩🇪", "s"), ("soccer/ita.1", "세리에A", "🇮🇹", "s"),
           ("soccer/fra.1", "리그1", "🇫🇷", "s"), ("soccer/uefa.champions", "챔피언스리그", "⭐", "s"), ("soccer/uefa.europa", "유로파리그", "🟠", "s"), ("soccer/eng.fa", "FA컵", "🏆", "s"), ("soccer/eng.league_cup", "카라바오컵", "🏆", "s"),
           ("soccer/afc.champions", "AFC 챔피언스리그", "🌏", "s"), ("soccer/fifa.friendly", "국가대표 친선", "🤝", "s"), ("soccer/usa.1", "MLS", "🇺🇸", "s"), ("basketball/nba", "NBA", "🏀", "b"), ("baseball/mlb", "MLB", "⚾", "m"),
           ("tsdb/5124", "KBL", "🇰🇷", "b"), ("tsdb/5757", "V리그 남자", "🏐", "v"), ("tsdb/5756", "V리그 여자", "🏐", "v"), ("tsdb/4689", "K리그1", "🇰🇷", "s"), ("tsdb/4830", "KBO", "🇰🇷", "m"))
NAME = {k: (n, e, t) for k, n, e, t in LEAGUES}
LOOK, HOLD, POST_H = 20 * 60, 45, 12   # 일정 새로 보기(초) · 득점자 기다리기(초) · 매일 일정 올리는 시각(낮 12시)
_next, _client, _slow = 0.0, None, {}  # _slow: 국내 리그를 마지막으로 본 시각
links = []                            # 결과 카드 밑 버튼 (글자, 주소)
COLS = "id lg day ko home away hs aws st name clock ah aa red half soon col hold detail".split()


def setup(owner, main=0, _links=()) -> None:
    global OWNER, MAIN
    OWNER, MAIN = owner, main
    links[:] = [x for x in _links if x[1]]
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
            q = [[str(l.get("displayValue") or int(l.get("value") or 0)) for l in x.get("linescores") or []] for x in (h, a)]
            num = lambda v: int(float(v or 0)) if str(v or 0).replace(".", "").isdigit() else 0
            out.append({"id": str(e["id"]), "lg": lg, "day": day, "ko": dt.datetime.fromisoformat(e["date"].replace("Z", "+00:00")).timestamp(), "home": h["team"]["displayName"], "away": a["team"]["displayName"],
                        "hs": num(h.get("score")), "aws": num(a.get("score")), "st": s["type"]["state"], "name": s["type"]["name"], "clock": s.get("displayClock") or "", "col": f"{h['team'].get('color') or ''},{a['team'].get('color') or ''}",
                        "detail": json.dumps({"d": det, "lead": lead, "q": q, "p": s.get("period") or 0, "say": s["type"].get("shortDetail") or "", "pen": [h.get("shootoutScore"), a.get("shootoutScore")]}, ensure_ascii=False)})
        except (KeyError, IndexError, ValueError, TypeError) as x:
            log.warning("sports parse %s: %r", lg, x)
    return out


def parse_kr(lg, day, j) -> list:
    """국내 리그: 끝난 경기만 점수가 믿을 만함 → 끝나기 전엔 모두 '시작 전'으로 둠"""
    out = []
    for e in j.get("events") or []:
        try:
            s = str(e.get("strStatus") or "").upper()
            end = s in ("FT", "AOT", "AET", "AP", "MATCH FINISHED") and e.get("intHomeScore") is not None
            gone = s in ("PST", "POST", "CANC", "ABD") or e.get("strPostponed") == "yes"
            out.append({"id": "k" + e["idEvent"], "lg": lg, "day": day, "ko": dt.datetime.fromisoformat(e["strTimestamp"].split("+")[0]).replace(tzinfo=dt.timezone.utc).timestamp(),
                        "home": korean(NAME[lg][0], e["strHomeTeam"]), "away": korean(NAME[lg][0], e["strAwayTeam"]), "hs": int(e["intHomeScore"]) if end else 0, "aws": int(e["intAwayScore"]) if end else 0,
                        "st": "post" if end or gone else "pre", "name": "STATUS_FINAL" if end else "STATUS_POSTPONED" if gone else "STATUS_SCHEDULED", "clock": "", "col": ",", "detail": json.dumps({"d": [], "lead": {}})})
        except (KeyError, ValueError, TypeError, AttributeError) as x:
            log.warning("sports parse %s: %r", lg, x)
    return out


async def fetch(lg, day) -> list:
    """못 받으면 None"""
    global _client
    _client = _client or httpx.AsyncClient(timeout=12)
    if lg.startswith("tsdb/"):
        try:
            r = await _client.get(TSDB, params={"d": f"{day[:4]}-{day[4:6]}-{day[6:]}", "l": lg[5:]})
            r.raise_for_status()
            return parse_kr(lg, day, r.json())
        except Exception as e:
            log.warning("sports fetch %s %s: %r", lg, day, e)
            return None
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
    for got in await asyncio.gather(*(one(lg, day) for lg, *_ in LEAGUES if NAME[lg][0] not in off() and not lg.startswith("tsdb/") for day in days)):
        for g in got or []:
            if not game(g["id"]):
                first(g)
            elif g["st"] == "pre":  # 시간이 바뀐 경기
                G.db.execute("UPDATE sports_game SET ko=? WHERE id=?", (g["ko"], g["id"]))
    G.db.commit()


async def slow(now) -> list:
    """국내 리그는 한 번에 하나씩 천천히 (무료 자료라 자주 못 물어봄). 일정은 한 시간에 한 번, 끝날 때가 된 경기는 3분에 한 번 → 새 소식"""
    day = sday(now).strftime("%Y%m%d")
    for lg, nm, _, k in LEAGUES:
        if not lg.startswith("tsdb/") or nm in off():
            continue
        near = G.db.execute("SELECT 1 FROM sports_game WHERE lg=? AND st='pre' AND ko<? AND ko>?", (lg, now - 75 * 60, now - 7 * 3600)).fetchone()
        at, d = _slow.get(lg, (0, ""))
        if d == day and now - at < (180 if near else 3600):
            continue
        got = await fetch(lg, day)
        _slow[lg] = (now if got is not None else now - (180 if near else 3600) + 120, day)
        return [(g, *e) for g in got or [] for e in step(g, now)]
    return []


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
            ls.append(f"{t:%H:%M} {kr}{vs(g, False)}" if g["st"] == "pre" and g["ko"] > time.time() else f"▶️ {t:%H:%M} {vs(g, False)} <i>진행 중</i>" if g["st"] == "pre" else f"{'🔴 ' + html.escape(g['clock']) if g['st'] == 'in' else '🏁'} {vs(g)}")
        n += len(ls)
        out.append(f"{e} <b>{nm}</b>\n<blockquote>" + "\n".join(ls) + "</blockquote>")
    more = len(gs) - n
    return (f"🔴 <b>지금 하는 경기</b>\n" if live else f"📅 <b>{day.month}월 {day.day}일 오늘의 경기</b> ({len(gs)}경기)\n<i>낮 12시 ~ 내일 낮 12시, 한국 시간</i>\n") + "\n".join(out) + (f"\n외 {more}경기" if more > 0 else "")


# ---------------------------------------------------------------- LIVE 판 (글 하나가 저절로 바뀜)
KIND = {"s": ("⚽", "축구"), "b": ("🏀", "농구"), "m": ("⚾", "야구")}
SHOW = 20


def dots(p) -> str:
    n = max(0, min(10, round(p * 10)))
    return "●" * n + "○" * (10 - n)


def _sec(c) -> float:
    try:
        m = [float(x) for x in c.replace("'", "").split("+")[0].split(":")]
        return m[0] * 60 + m[1] if len(m) > 1 else m[0]
    except ValueError:
        return 0


def now_line(g) -> str:
    """🔴 2쿼터 5:12 ●●●●○○○○○○"""
    x, k = json.loads(g["detail"]), NAME[g["lg"]][2]
    p, c = x.get("p") or 0, html.escape(g["clock"])
    if g["name"] == "STATUS_HALFTIME":
        return "⏸ 전반 끝 " + dots(.5)
    if k == "s":
        if g["name"] == "STATUS_SHOOTOUT":
            return "🥅 승부차기"
        return f"🔴 {'전반' if p < 2 else '후반' if p == 2 else '연장'} {c} " + dots(_sec(g["clock"]) / (90 if p < 3 else 120))
    if k == "b":
        if g["name"] == "STATUS_END_PERIOD":
            return f"⏸ {p}쿼터 끝 " + dots(p / 4)
        return f"🔴 {f'{p}쿼터' if p < 5 else '연장'} {c} " + dots((p - 1 + 1 - _sec(g["clock"]) / 720) / 4 if p < 5 else 1)
    half = x.get("say", "").split()[:1]
    return f"🔴 {p}회{ {'Top': '초', 'Bot': '말', 'Bottom': '말', 'Mid': '초 끝', 'Middle': '초 끝', 'End': '말 끝'}.get(half[0] if half else '', '')} " + dots((p - .5) / 9)


def score_line(g) -> str:
    """쿼터·회별 점수, 축구는 골"""
    x, k = json.loads(g["detail"]), NAME[g["lg"]][2]
    if k == "s":
        d = [v for v in x["d"] if not v["r"]]
        return "⚽ " + " · ".join(f"{html.escape(v['t'])} {html.escape(player(v['p']) or '골')}" for v in d[-6:]) if d else ""
    q = x.get("q") or [[], []]
    row = [f"{i + 1}{'Q' if k == 'b' else '회'} {html.escape(a)}-{html.escape(b)}" for i, (a, b) in enumerate(zip(*q))]
    if k == "m":
        row = [r for r in row if not r.endswith(" 0-0")]
    return "📊 " + " · ".join(row) if row else ""


def live_text(kind, now) -> str:
    gs = [g for g in today(sday(now)) + [g for g in today(sday(now) - dt.timedelta(days=1)) if g["st"] == "in"] if g["st"] == "in" and NAME[g["lg"]][2] == kind]
    if not gs:
        return ""
    t = dt.datetime.fromtimestamp(now, KST)
    e, n = KIND[kind]
    out = [f"🔴 <b>{e} {n} LIVE</b> 🔥🔥\n📅 {t.month}월 {t.day}일 ({'월화수목금토일'[t.weekday()]}) · 진행 {len(gs)}"]
    for lg, nm, le, _ in LEAGUES:
        rows = [g for g in gs[:SHOW] if g["lg"] == lg]
        if rows:
            out.append(f"{le} <b>{nm}</b>\n" + "\n".join("<blockquote>" + "\n".join(x for x in (
                f"<b>{html.escape(team(g['home']))}</b>  <code>{g['hs']} : {g['aws']}</code>  <b>{html.escape(team(g['away']))}</b>", now_line(g), score_line(g)) if x) + "</blockquote>" for g in rows))
    return "\n\n".join(out) + (f"\n\n외 {len(gs) - SHOW}경기" if len(gs) > SHOW else "")


async def live(bot, now) -> None:
    """종목마다 글 하나: 경기가 시작되면 올려 고정하고, 바뀔 때마다 고치고, 다 끝나면 고정을 풂"""
    chat = room()
    for kind in KIND:
        k = f"sports:live:{kind}"
        o = json.loads(_kv(k) or "{}")
        if o and o["chat"] != chat:
            o = {}
        text = live_text(kind, now)
        stamp = f"\n\n⚡ {dt.datetime.fromtimestamp(now, KST):%H:%M} 업데이트 · 실시간 자동 갱신"
        if not text:
            if o:
                _kv(k, "{}")
                try:
                    await bot.edit_message_text(G.prem_fn(f"🏁 <b>{KIND[kind][0]} {KIND[kind][1]} 경기가 모두 끝났어요</b>\n결과는 아래 카드로 · 일정은 <b>.경기</b>"), chat, o["mid"], parse_mode="HTML")
                    await bot.unpin_chat_message(chat, o["mid"])
                except Exception as e:
                    log.warning("sports live end: %r", e)
            continue
        if o and now - o["ts"] < 35 or o and text == o["text"] and now - o["ts"] < 120:
            continue
        try:
            if o:
                await bot.edit_message_text(G.prem_fn(text + stamp), chat, o["mid"], parse_mode="HTML")
            else:
                m = await bot.send_message(chat, G.prem_fn(text + stamp), parse_mode="HTML", disable_notification=True)
                o = {"chat": chat, "mid": m.message_id}
                try:
                    await bot.pin_chat_message(chat, m.message_id, disable_notification=True)
                except Exception as e:
                    log.warning("sports pin failed: %r", e)  # 고정 권한이 없어도 판은 계속 바뀜
        except Exception as e:
            log.warning("sports live edit: %r", e)
            if "not found" in str(e):  # 누가 지웠으면 다음에 새로 올림
                _kv(k, "{}")
                continue
            if not o:
                continue
        _kv(k, json.dumps({**o, "ts": now, "text": text}, ensure_ascii=False))


# ---------------------------------------------------------------- 보내기
def _kb():
    row = [rooms.button(t.split(None, 1)[-1], u, "📢" if "채널" in t else "💬", "primary") for t, u in links]
    g = rooms.url("game")
    rows = ([row] if row else []) + ([[rooms.button("게임방 입장", g, "🎮", "danger")]] if g else [])
    return InlineKeyboardMarkup(rows) if rows else None


async def result(bot, gs) -> None:
    """경기 결과 카드 (한 번에 4경기까지) + 글 + 버튼"""
    text = "\n\n".join(final(g) for g in gs)
    try:
        import fx_sports
        x = dt.datetime.fromtimestamp(gs[0]["ko"], KST)
        rows = [(NAME[g["lg"]][0], team(g["home"]), team(g["away"]), g["hs"], g["aws"], g["col"]) for g in gs]
        img = await asyncio.to_thread(fx_sports.card, f"{x.month}월 {x.day}일 ({'월화수목금토일'[x.weekday()]})", rows)
        await fast.patient(lambda: bot.send_photo(room(), io.BytesIO(img), caption=G.prem_fn(text), parse_mode="HTML", reply_markup=_kb()))
    except Exception as e:
        log.warning("sports card failed: %r", e)
        await send(bot, text)


async def send(bot, text, quiet=False) -> None:
    try:
        await fast.patient(lambda: bot.send_message(room(), G.prem_fn(text), parse_mode="HTML", disable_notification=quiet))
    except Exception as e:
        log.warning("sports send failed: %r", e)


async def tell(bot, evs) -> None:
    """한 번에 나온 일을 모아서 보냄 (시작·전반 끝은 LIVE 판에 보이니 따로 안 보냄). evs: [(경기, 종류, 글, 골)]"""
    gs = [t for _, k, t, _ in evs if k == "goal"]
    for i in range(0, len(gs), 12):  # 한꺼번에 터지면 한 글로
        await send(bot, "\n\n".join(gs[i:i + 12]))
    ends = [g for g, k, *_ in evs if k == "final" and g["name"].startswith(("STATUS_F",))]
    for i in range(0, len(ends), 4):
        await result(bot, ends[i:i + 4])
    ls = [t for g, k, t, _ in evs if k == "text" or k == "final" and g not in ends]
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
    want = {(lg, day) for lg, day in G.db.execute("SELECT DISTINCT lg, day FROM sports_game WHERE st<>'post' AND ko<? AND ko>?", (now + 30, now - 6 * 3600)).fetchall() if lg in NAME and NAME[lg][0] not in o and not lg.startswith("tsdb/")}
    evs = await slow(now)
    for got in await asyncio.gather(*(fetch(lg, day) for lg, day in sorted(want))):
        for g in got or []:
            evs += [(g, *e) for e in step(g, now)]
    if evs:
        log.info("sports events %s", [(g["id"], k) for g, k, *_ in evs])
        await tell(bot, evs)
    await live(bot, now)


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
    if msg is None or user is None or not MAIN or msg.chat_id in (MAIN, rooms.game()) or msg.chat.type not in ("group", "supergroup"):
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
            _kv(f"rooms:link:{msg.chat_id}", "")
            _kv("sports:posted", sday().isoformat())
            log.info("sports room linked")
            await G.say(msg, "✅ <b>스포츠방 연결 완료!</b>\n┣ 매일 낮 12시 오늘의 경기\n┣ 🔴 경기 중엔 LIVE 판이 저절로 바뀜\n┣ ⚽ 골·퇴장 바로 알림 · 🏁 끝나면 결과 카드\n┗ <b>.경기</b> 일정 · <b>.점수</b> 지금 점수 · <b>.리그</b>")
            await look()
            for _ in range(5):  # 국내 리그 일정도 바로
                await slow(time.time())
            await G.say(msg, board(sday()))
        return True
    if msg.chat_id == room():
        await handle(msg, user, cmd)
        return True
    return False
