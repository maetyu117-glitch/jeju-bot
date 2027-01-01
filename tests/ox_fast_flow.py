"""OX: 모두 고르면 바로 공개 · 1분 · 마감 되돌리기 (텔레그램에 아무것도 안 보냄)"""
import asyncio, os, sys, time
from types import SimpleNamespace as N
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import bigdb, games as G, ox as X, winners as W
G.db = bigdb.connect(":memory:"); G.db.execute("CREATE TABLE kv(k TEXT PRIMARY KEY, v TEXT)"); G.prem_fn = lambda t: t; W.setup(9); X.setup(9, -1); closed, said, room = [], [], []
real = X._close
async def close(b, c, d): closed.append(d["no"])
async def tell(b, t, **k): said.append(t); return True
async def say(m, t, **k): said.append(t)
async def photo(b, c, a, t, **k): room.append(t); return N(message_id=7)
async def send(c, t, **k): room.append(t)
X._close = close; X._tell = tell; G.say = say; X._photo = photo
B = N(edit_message_reply_markup=lambda **k: asyncio.sleep(0), send_message=send); ctx = N(bot=B, job=N(data=-1)); run = asyncio.run; bad = []
def put(ago, ans, **k): X._put(-1, {"id": 1, "no": 2, "phase": "ask", "at": time.time() - ago, "alive": {"1": "a", "2": "b"}, "ans": {u: ["a", True] for u in ans}, "shown": 0, "mid": 5, "queue": [], "started": True, "gift": "x", "prize": 0, "cur": ["q", True, ""], **k})
def tick(): closed.clear(); run(X.tick(ctx)); return bool(closed)
def ok(c, n): print("OK " if c else "!!!", n); c or bad.append(n)
put(10, "1", ask=60, full=0); ok(not tick(), "한 명 남았으면 기다림"); put(10, "12", ask=60, full=0); ok(not tick() and X._get(-1)["full"], "모두 고르면 3초만"); d = X._get(-1); d["full"] -= 4; X._put(-1, d); ok(tick(), "그다음 바로 공개")
put(61, "1", ask=60, full=0); ok(tick(), "1분이면 끝"); put(61, "1"); ok(not tick(), "전에 나간 문제는 3분")
# 되돌리기
X._close = real; X._put(-1, None); W.add(-1, N(id=77, full_name="옛날"), "OX 퀴즈", "배민쿠폰 2만원"); G.db.execute("UPDATE winners SET ts=ts-100"); W.add(-1, N(id=50, full_name="숫자"), "숫자 맞추기", "배민쿠폰 2만원")
for i in range(100, 123): W.add(-1, N(id=i, full_name=f"생존{i}"), "OX 퀴즈", "배민쿠폰 2만원")
M = N(chat_id=-1, reply_to_message=None, delete=lambda: asyncio.sleep(0)); H = lambda c, u=9: run(X.handle(M, N(id=u, is_bot=False, full_name="x"), c, B))
H("OX이어하기", 5); ok(not X._get(-1), "회원은 못 함"); H("OX 이어하기"); d = X._get(-1); cnt = lambda w: G.db.execute("SELECT COUNT(*) FROM winners WHERE what=?", (w,)).fetchone()[0]
ok(d and len(d["alive"]) == 23 and cnt("OX 퀴즈") == 1 and cnt("숫자 맞추기") == 1 and "23명" in room[-1], "23명 그대로, 그 당첨만 취소"); print(room[-1][:160])
run(X.on_private(N(text="문어의 심장은 3개다 O"), N(id=9), B)); d = X._get(-1); d["at"] -= 20; X._put(-1, d); run(X.tick(ctx)); d = X._get(-1); ok(d["phase"] == "ask" and d["no"] == 2 and "생존자 <b>23명" in room[-1], "2번 문제 나감")
ans = []
def tap(u, a): q = N(data=f"ox:{d['id']}:2:{a}", message=N(chat_id=-1), from_user=N(id=u, full_name=str(u)), answer=lambda t="", **k: asyncio.sleep(0, ans.append(t))); run(X.on_button(N(callback_query=q), ctx))
tap(500, 1); ok("탈락" in ans[-1], "탈락자는 못 누름"); [tap(i, int(i < 106)) for i in range(100, 123)]; run(X.tick(ctx)); e = X._get(-1); e["full"] -= 5; X._put(-1, e); run(X.tick(ctx)); e = X._get(-1); ok(len(e["alive"]) == 6 and e["phase"] == "wait", "맞힌 6명만 남음")
H("OX마감"); ok(X._get(-1) and "모두 당첨" in said[-1] and cnt("OX 퀴즈") == 1, "여럿 남았을 때 마감은 한 번 더 물음"); e = X._get(-1); e["alive"] = {"100": "a", "101": "b"}; e["sure"] = 0; X._put(-1, e); H("OX마감"); ok(not X._get(-1) and cnt("OX 퀴즈") == 3, "2명이면 바로 둘 다 당첨")
# 오늘 이미 받은 사람은 참가 못 함 (명단을 비웠어도)
def join(u): q = N(data=f"oxj:{X._get(-1)['id']}", message=N(chat_id=-1), from_user=N(id=u, full_name=str(u)), answer=lambda t="", **k: asyncio.sleep(0, ans.append(t))); run(X.on_button(N(callback_query=q), ctx))
X._post_roster = X._show_roster = lambda *a, **k: asyncio.sleep(0); G.db.execute("INSERT OR REPLACE INTO kv VALUES('win_clear', ?)", (str(time.time()),)); H("OX 배민쿠폰 2만원")
join(100); ok("이미 상품" in ans[-1] and not X._get(-1)["players"], "받은 사람은 참가 못 함"); [join(i) for i in (300, 301)]; e = X._get(-1); e["players"]["50"] = "숫자"; X._put(-1, e)
run(X.on_private(N(text="고래는 물고기다 X"), N(id=9), B)); run(X.tick(ctx)); ok(set(X._get(-1)["alive"]) == {"300", "301"}, "먼저 들어와 있던 당첨자도 첫 문제에서 빠짐")
X._put(-1, None); H("OX 100000"); join(100); ok("100" in X._get(-1)["players"], "포인트 상금이면 누구나 참가")
print("문제", len(bad), bad)
