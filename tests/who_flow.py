"""회원 정보 (텔레그램에 아무것도 안 보냄). 실제 자료 복사본으로 옮겨 담기도 확인."""
import asyncio, datetime as dt, os, sqlite3, sys, time
from types import SimpleNamespace as N
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import bot, bigdb, games as G, who as W, news9, rooms
bad, said = [], []
def ok(c, n): print("OK " if c else "!!!", n); c or bad.append(n)
G.db = db = bigdb.connect(":memory:"); bot.db = db
for n, q in sqlite3.connect(f"file:{bot.BASE}/jeju.db?mode=ro", uri=True).execute("SELECT name, sql FROM sqlite_master WHERE type='table' AND sql NOT NULL AND name NOT LIKE 'sqlite%'"): n == "member" or db.execute(q)
async def say(m, t, **k): said.append(t)
G.say = say; A, now = -1001, time.time(); rooms.setup(A, 9); K = W.KST
U = {i: N(id=i, full_name=f"회원{i}", is_bot=False, username=None) for i in (2, 3, 4)}
db.execute("INSERT INTO daylog VALUES(?,?,?,?,?,?,?)", (now - 3 * 86400, A, 2, "join", "", 0, 0)); db.execute("INSERT INTO daylog VALUES(?,?,?,?,?,?,?)", (now - 50, A, 2, "join", "", 0, 0))
h = int(now) // 3600; db.execute("INSERT INTO daychat VALUES(?,?,?,40)", (h - 48, A, 2)); db.execute("INSERT INTO daychat VALUES(?,?,?,100)", (h - 24 * 5, A, 3))
info = lambda c, u: (lambda r: (bot.level_of(r["xp"]), bot.title_of(1), r["attend_total"] or 0))(bot.get_user(c, u))
W.setup(info); W.setup(info); ok(db.execute("SELECT user_id, n FROM member ORDER BY 1").fetchall() == [(2, 40), (3, 100)], "옮겨 담기 한 번만")
for _ in range(5): news9.chat_one(A, 2)
t = W.text(A, U[2]); print(t); d = dt.datetime.fromtimestamp(now - 3 * 86400, K); ok(f"{d.month}월 {d.day}일</b>" in t and "4일째" in t and "45개" in t and "전체 <b>2위" in t and "오늘 <b>5개" in t and "7일 <b>45개" in t, "처음 들어온 날·채팅 수")
ok("이전" in W.text(A, U[3]) and "1위" in W.text(A, U[3]), "기록 전부터 있던 사람"); news9.note(A, 4, "join"); t = W.text(A, U[4]); ok("1일째" in t and "0개" in t and "위</b>" not in t, "방금 들어온 사람"); db.execute("DELETE FROM daylog"); db.execute("DELETE FROM daychat"); ok("45개" in W.text(A, U[2]), "옛 기록이 지워져도 남음")
m = lambda r=None, sc=None, b=False: N(chat_id=A, reply_to_message=r and N(from_user=N(**{**vars(r), "is_bot": b}), sender_chat=sc)); run = asyncio.run
run(W.handle(m(U[3]), U[2], "정보")); ok("회원3" in said[-1], "답장한 사람"); run(W.handle(m(), U[2], "정보")); ok("회원2" in said[-1], "답장 없으면 나"); run(W.handle(m(U[3], b=True), U[2], "정보")); ok("사람이 쓴" in said[-1], "봇 글"); ok(not run(W.handle(m(), U[2], "정보 알려줘")), "다른 말은 그대로")
print("문제", len(bad), bad)
