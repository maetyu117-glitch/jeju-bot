"""스포츠방 (텔레그램에 아무것도 안 보냄). LIVE=1 이면 진짜 점수판도 받아 봄."""
import asyncio, copy, datetime as dt, json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import bot, games as G, sports as P
bad = []
def ok(c, n): print("OK " if c else "!!!", n); c or bad.append(n)
G.db = db = __import__("bigdb").connect(":memory:"); bot.db = db
db.execute("CREATE TABLE kv(k TEXT PRIMARY KEY, v TEXT)"); P.setup(9, 5); P.setup(9, 5)
class O:
    def __init__(s, **k): s.__dict__.update(k)
said, sent, vids, edits, pins = [], [], [], [], []
class Bot:
    async def send_message(s, c, t, **k): sent.append((c, t)); return O(message_id=900)
    async def send_photo(s, c, v, caption="", **k): vids.append((c, caption, len(v.read()), k.get("reply_markup")))
    async def edit_message_text(s, t, c, m, **k): edits.append(t)
    async def pin_chat_message(s, c, m, **k): pins.append(m)
    async def unpin_chat_message(s, c, m): pins.append(-m)
async def say(m, t, **k): said.append(t)
G.say = say; run = asyncio.run
now = time.time(); z = lambda t: dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ")
d = lambda s, who, t, **k: {"clock": {"displayValue": t}, "team": {"id": str(s)}, "scoringPlay": not k.get("redCard"), "athletesInvolved": [{"displayName": who}], **k}
def ev(st, name, h, a, det=(), ko=None, i="1", home="South Korea", away="Yemen", **k):
    return {"id": i, "date": z(ko or now - 600), "status": {"displayClock": "37'", "type": {"state": st, "name": name}}, "competitions": [{"details": list(det), "competitors": [
        {"homeAway": "home", "score": str(h), "team": {"id": "1", "displayName": home, "color": "c60c30"}, **k.get("hx", {})}, {"homeAway": "away", "score": str(a), "team": {"id": "2", "displayName": away}, **k.get("ax", {})}]}]}
AC, NBA = "soccer/afc.asian.cup", "basketball/nba"
go = lambda *a, lg=AC, t=now, **k: P.step(P.parse(lg, "20270110", {"events": [ev(*a, **k)]})[0], t)
ok(go("pre", "STATUS_SCHEDULED", 0, 0) == [], "처음 보는 경기는 조용히"); ok([x[0] for x in go("in", "STATUS_FIRST_HALF", 0, 0)] == ["start"] and not go("in", "STATUS_FIRST_HALF", 0, 0), "시작 한 번")
g1 = d(1, "Son Heung-Min", "12'"); ok(go("in", "STATUS_FIRST_HALF", 1, 0) == [], "득점자 기다림"); r = go("in", "STATUS_FIRST_HALF", 1, 0, [g1], t=now + 20); ok(len(r) == 1 and "손흥민" in r[0][1] and "대한민국 골" in r[0][1] and not go("in", "STATUS_FIRST_HALF", 1, 0, [g1]), "골 한 번"); print(r[0][1])
g2 = d(2, "A <b> B", "30'"); go("in", "STATUS_FIRST_HALF", 1, 1, [g1]); r = go("in", "STATUS_FIRST_HALF", 1, 1, [g1], t=now + 60); ok("확인 중" in r[0][1], "오래 기다리면 그냥 알림"); r = go("in", "STATUS_FIRST_HALF", 1, 0, [g1]); ok("골 취소" in r[0][1], "취소된 골")
r = go("in", "STATUS_HALFTIME", 1, 1, [g1, g2]); ok([x[0] for x in r] == ["goal", "half"] and "&lt;b&gt;" in r[0][1] and not go("in", "STATUS_HALFTIME", 1, 1, [g1, g2]), "전반 끝")
rc = d(2, "C", "60'", redCard=True); r = go("in", "STATUS_SECOND_HALF", 1, 1, [g1, g2, rc]); ok(len(r) == 1 and "퇴장" in r[0][1] and "예멘" in r[0][1], "퇴장")
g3, g4 = d(2, "D", "70'", ownGoal=True), d(1, "Lee Kang-In", "90'", penaltyKick=True); r = go("post", "STATUS_FULL_TIME", 2, 2, [g1, g2, g3, g4, rc], hx={"shootoutScore": 4}, ax={"shootoutScore": 3}); ok([x[0] for x in r] == ["final"] and "승부차기 4:3" in r[0][1] and "대한민국 승리" in r[0][1] and "(PK)" in r[0][1] and not go("post", "STATUS_FULL_TIME", 2, 2), "결과 한 번"); print(r[0][1])
ok(go("in", "STATUS_SECOND_HALF", 3, 0, i="2") == [] and not go("in", "STATUS_SECOND_HALF", 3, 0, i="2"), "도중에 처음 본 경기는 지난 골 안 알림")
go("pre", "STATUS_SCHEDULED", 0, 0, i="3", lg=NBA, home="Los Angeles Lakers", away="Boston Celtics"); k = dict(i="3", lg=NBA, home="Los Angeles Lakers", away="Boston Celtics"); go("in", "STATUS_IN_PROGRESS", 0, 0, **k); ok(not go("in", "STATUS_IN_PROGRESS", 50, 40, **k), "농구는 득점마다 안 알림")
ok([x[0] for x in go("in", "STATUS_HALFTIME", 55, 50, **k)] == ["half"], "농구 전반"); r = go("post", "STATUS_FINAL", 110, 101, hx={"leaders": [{"name": "points", "leaders": [{"displayValue": "40", "athlete": {"displayName": "Luka"}}]}]}, **k); ok("LA 레이커스 승리" in r[0][1] and "40점" in r[0][1], "농구 결과"); print(r[0][1])
go("pre", "STATUS_SCHEDULED", 0, 0, i="4"); ok("미뤄지거나" in go("post", "STATUS_POSTPONED", 0, 0, i="4")[0][1], "연기")
# 방 연결
def msg(t, u=9, c=77, sc=None): return O(message=O(chat_id=c, chat=O(type="supergroup"), text=t, sender_chat=sc), effective_user=O(id=u))
async def nolook(now=None): P._next = time.time() + 999
look, P.look = P.look, nolook; out = lambda *a, **k: run(P.outside(msg(*a, **k), None))
ok(not out(".경기", c=5) and not out(".경기") and not said, "연결 전엔 다른 방에서 조용"); out(".스포츠방연결", 3); ok("방장만" in said[-1] and not P.room(), "아무나 연결 못 함"); out(".스포츠방 연결", sc=1); ok("익명" in said[-1] and not P.room(), "익명 관리자")
ok(out(".스포츠방 연결") and P.room() == 77, "연결"); print(said[-1]); ok(out("안녕", 3) and out(".바카라", 3), "스포츠방에선 게임 안 됨"); n = len(said); out(".점수", 3); ok("지금 하는" in said[-1], "점수")
# tick: 골 글, 몰린 골은 한 글로
async def fake(lg, day): return P.parse(lg, day, {"events": cur})
P.fetch = fake; lv, P.live = P.live, (lambda *a: asyncio.sleep(0)); P.links[:] = [('채널', 'https://t.me/x')]; ctx = O(bot=Bot()); db.execute("DELETE FROM sports_game"); P._kv("sports:posted", P.sday().isoformat()); G.REVEAL_LAG = 0
for i in range(6): P.first(P.parse(AC, "20270110", {"events": [ev("in", "STATUS_FIRST_HALF", 0, 0, i=f"m{i}")]})[0])
cur = [ev("in", "STATUS_FIRST_HALF", 1, 0, [g1], i="m0")]; run(P.tick(ctx)); ok(len(sent) == 1 and sent[0][0] == 77 and "손흥민" in sent[0][1], "골 글이 스포츠방으로")
cur = [ev("in", "STATUS_FIRST_HALF", 2, 0, [g1, g1], i=f"m{i}") for i in range(1, 6)]; n = len(sent); run(P.tick(ctx)); ok(len(sent) == n + 1 and sent[-1][1].count("골!!") == 10, "몰리면 한 글로")
P.first(P.parse(AC, "20270110", {"events": [ev("pre", "STATUS_SCHEDULED", 0, 0, i="kr", ko=now + 1500)]})[0]); cur = []; n = len(sent); run(P.tick(ctx)); run(P.tick(ctx)); ok(len(sent) == n + 1 and "곧 대한민국" in sent[-1][1], "한국 경기 30분 전 한 번")
run(P.leagues(O(), O(id=9), ["리그", "끄기", "nba"])); ok("🔕 NBA" in said[-1] and "NBA" in P.off(), "리그 끄기"); run(P.leagues(O(), O(id=3), ["리그", "켜기", "nba"])); ok("NBA" in P.off(), "회원은 못 바꿈")
# 결과 카드 · LIVE 판
db.execute("DELETE FROM sports_game"); q = lambda *v: [{"displayValue": str(x)} for x in v]; B = dict(lg=NBA, home="New York Knicks", away="Phoenix Suns")
def nb(st, name, h, a, hq, aq, i, clock="5:12", p=2):
    e = ev(st, name, h, a, i=i, home="New York Knicks", away="Phoenix Suns", hx={"linescores": q(*hq)}, ax={"linescores": q(*aq)}); e["status"].update(displayClock=clock, period=p); return e
P._kv("sports:off", "[]"); P.first(P.parse(NBA, "20270110", {"events": [nb("in", "STATUS_IN_PROGRESS", 35, 19, (25, 10), (12, 7), "L1")]})[0]); x = ev("in", "STATUS_FIRST_HALF", 1, 0, [g1], i="L2"); x["status"]["period"] = 1; P.first(P.parse(AC, "20270110", {"events": [x]})[0])
print(P.live_text("b", now)); print(P.live_text("s", now)); n = len(sent); run(lv(Bot(), now)); ok(len(sent) == n + 2 and pins == [900, 900], "종목마다 판 하나 + 고정"); run(lv(Bot(), now + 10)); ok(not edits, "너무 자주 안 고침"); run(lv(Bot(), now + 130)); ok(len(edits) == 2 and "업데이트" in edits[0], "같은 글을 고침")
cur = [nb("post", "STATUS_FINAL", 102, 121, (25, 30, 20, 27), (30, 30, 30, 31), "L1", "0.0", 4)]; vids.clear(); run(P.tick(ctx)); ok(len(vids) == 1 and vids[0][0] == 77 and "피닉스 선즈 승리" in vids[0][1] and vids[0][3], "결과 카드 + 버튼"); print(vids[0][1]); run(lv(Bot(), now + 200)); ok(pins[-1] == -900 and any("모두 끝났" in e for e in edits), "끝나면 고정 풂")
K = lambda s, a, b: {"events": [{"idEvent": "1", "strHomeTeam": "Wonju DB Promy", "strAwayTeam": "Changwon LG Sakers", "intHomeScore": a, "intAwayScore": b, "strStatus": s, "strTimestamp": "2027-01-01T05:00:00"}]}
p = lambda *a: P.parse_kr("tsdb/5124", "20270101", K(*a))[0]; ok(P.step(p("NS", None, None), now) == [] and P.step(p("2Q", "3", "4"), now) == [], "KBL 경기 중엔 조용"); r = P.step(p("FT", "80", "91"), now); ok(len(r) == 1 and "창원 LG 승리" in r[0][1] and P.step(p("FT", "80", "91"), now) == [], "KBL 결과 한 번")
if os.environ.get("LIVE"):
    import importlib; importlib.reload(P); P.setup(9, 5); db.execute("DELETE FROM sports_game")
    async def lv(): t = time.time(); await P.look(); [await P.slow(time.time() + k) for k in range(5)]; print(f"받는 데 {time.time() - t:.1f}초"); print(P.board(P.sday())); h = await P.fetch("soccer/eng.1", "20261230"); print(P.final(h[0])); h = await P.fetch(NBA, "20261230"); print(P.final(h[0]))
    run(lv())
print("문제", len(bad), bad)
