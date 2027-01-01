"""답장 .정답 (텔레그램에 아무것도 안 보냄)"""
import asyncio, os, sys
from types import SimpleNamespace as N
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import bigdb, games as G, winners as W, event
bad, said, dm = [], [], []
def ok(c, n): print("OK " if c else "!!!", n); c or bad.append(n)
G.db = db = bigdb.connect(":memory:"); db.execute("CREATE TABLE kv(k TEXT PRIMARY KEY, v TEXT)"); G.prem_fn = lambda t: t; G.mention = lambda u: u.full_name
async def say(m, t, **k): said.append(t)
async def send(to, t, **k): dm.append((to, t))
G.say = say; W.setup(9); event.setup(db, say, lambda t: t, 9); db.execute("INSERT INTO event(chat_id, title, ts) VALUES(-1,'x',1)"); db.execute("INSERT INTO event_join VALUES(1, 2, '회원2', 1)")
U = lambda i, b=False: N(id=i, full_name=f"회원{i}", is_bot=b, username=None); B = N(send_message=send)
def go(by, c, to=None, b=False): return asyncio.run(W.handle(N(chat_id=-1, reply_to_message=to and N(from_user=U(to, b), sender_chat=None)), U(by), c, B))
ok(go(9, "정답", 2) and "회원2" in said[-1] and "배민쿠폰 2만원" in said[-1] and dm[-1][0] == 9 and "없는 분" not in dm[-1][1], "답장 .정답 → 등록"); n = len(dm)
go(9, "정답", 2); ok("이미" in said[-1] and len(dm) == n and db.execute("SELECT COUNT(*) FROM winners").fetchone()[0] == 1, "두 번은 안 됨")
go(9, "정답", 3); ok("없는 분" in dm[-1][1], "참여 명단에 없으면 방장에게만 알림"); go(9, "정답 배민쿠폰 1만원", 4); go(9, "정답", 5); ok("1만원" in dm[-1][1], "상품을 바꾸면 그대로 이어짐")
ok(not go(9, "정답") and not go(1, "정답 성산일출봉", 2), "답장 아닌 .정답(정답 보기)·회원의 .정답은 그대로 퀴즈로"); ok(not go(9, "정답", 7, True), "봇 글은 안 넣음"); go(9, "정답자취소", 3); ok("뺐어요" in said[-1], "취소"); go(9, "정답", 3); ok("축하" in said[-1], "취소 뒤 다시 됨"); go(1, "정답자"); ok("정답자 명단" in said[-1], "명단"); print(said[-1])
k = W.text(-1); go(1, "정답자초기화"); ok(W.text(-1) == k, "회원은 못 비움"); go(9, "정답자 초기화"); ok("비웠어요" in said[-1] and "아직 정답자가 없" in W.text(-1), "명단 비우기")
go(9, "정답", 2); ok("정답!" in said[-1] and "1명" in said[-1], "비운 뒤에는 다시 당첨 가능"); go(9, "정답자복구"); ok("회원3" in said[-1], "되살리기")
print("문제", len(bad), bad)
