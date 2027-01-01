"""1조 달성 이벤트 (텔레그램에 아무것도 안 보냄)."""
import asyncio, os, sqlite3, sys, time
from types import SimpleNamespace as N
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import bot, bigdb, games as G, jo as J, wins, loan, rooms, boss, give, winners, comp
bad, said, sent, pics = [], [], [], []
def ok(c, n): print("OK " if c else "!!!", n); c or bad.append(n)
G.db = db = bigdb.connect(":memory:"); bot.db = db
new = {"jo_win", "jo_gift", "comp", "comp_out"}
for n, q in sqlite3.connect(f"file:{bot.BASE}/jeju.db?mode=ro", uri=True).execute("SELECT name, sql FROM sqlite_master WHERE type='table' AND sql NOT NULL AND name NOT LIKE 'sqlite%'"): n in new or db.execute(q)
J.SEATS = 3; A = -1001; comp.setup(); rooms.setup(A, 9); J.setup(9, A); give.OWNER = 9; T = 10**12
async def say(m, t, **k): said.append(t); return N(chat_id=A, message_id=1)
async def clip(*a, **k): said.append(a[4])
G.say, G.clip, G.mention = say, clip, (lambda u: u.full_name)
class Bot:
    async def send_photo(s, c, v, caption="", **k): assert v.read(2) == b"\xff\xd8"; pics.append((c, caption))
    async def send_message(s, c, t, **k): sent.append((c, t))
ctx = N(bot=Bot()); run = asyncio.run
U = {i: N(id=i, full_name=f"회원{i}", username=None, is_bot=False) for i in (2, 3, 4, 5, 6, 9)}
m = lambda r=None: N(chat_id=A, chat=N(id=A), reply_to_message=r and N(from_user=r, sender_chat=None), get_bot=lambda: Bot())
def put(i, n): G.balance(A, U[i]); db.execute("UPDATE wallet SET points=? WHERE user_id=?", (n, i))
def late(): db.execute("UPDATE jo_win SET ts=ts-500 WHERE posted=0"); run(J.tick(ctx))
ids = lambda: [r[0] for r in J.rows()]
ok(G.WALLET_MAX > T * 100, "지갑 한도가 1조보다 큼")
put(2, T - 10); G.change(A, 2, 9); ok(not ids(), "1원 모자라면 아님"); G.change(A, 2, 1); ok(ids() == [2], "딱 1조"); run(J.tick(ctx)); ok(not pics, "결과 공개 전에는 조용"); G.change(A, 2, -T); late()
ok(len(pics) == 1 and "1번째" in pics[0][1] and "2명" in pics[0][1] and sent[0][0] == 9, "축하 글 + 방장 1:1 (찍고 나서 잃어도 인정)"); print(pics[0][1]); print(sent[0][1]); late(); G.change(A, 2, 2 * T); late(); ok(len(pics) == 1, "한 사람 한 번")
put(3, 10**6); put(4, 5 * T - 1); db.execute("DELETE FROM jo_gift")
run(G.do_gift(m(U[3]), U[4], "1000000000000")); ok(3 not in ids() and G.balance(A, U[3]) == T + 10**6, "선물로 채우면 아님"); run(J.show(m(), U[3])); ok("1,000,000원" in said[-1] and "빼고" in said[-1], "내 현황"); print(said[-1]); db.execute("DELETE FROM jo_win WHERE user_id=4")
put(4, 100); run(give.handle(m(U[3]), U[9], "충전 1000000000000", Bot())); ok(3 not in ids(), "방장 선물도 아님"); G.change(A, 3, T); ok(3 in ids(), "선물 빼고도 1조면 인정")
put(5, 10**6); loan.lend(A, 0, "은행", 5, "회원5", T, 10, 86400); ok(5 not in ids() and G.balance(A, U[5]) == T + 10**6, "빌린 돈으로는 아님")
put(9, 10); G.change(A, 9, 3 * T); ok(9 not in ids(), "방장은 제외"); put(6, 0); G.change(A, 6, T); late(); ok(ids() == [2, 3, 6] and "마감" in pics[-1][1], "세 명이면 마감"); put(4, 0); G.change(A, 4, T); ok(4 not in ids(), "마감 뒤에는 안 받음"); run(J.handle(m(), U[4], "1조")); ok("마감" in said[-1], "현황 마감"); print(said[-1])
run(J.handle(m(U[6]), U[4], "1조취소")); ok(6 in ids(), "회원은 취소 못 함"); run(J.handle(m(U[6]), U[9], "1조취소")); ok(6 not in ids(), "방장이 취소"); J._last = 0; run(J.tick(ctx)); ok(ids() == [2, 3, 4], "빈 자리에 다음 사람, 취소된 사람은 다시 안 됨")
ok(not run(J.handle(m(), U[4], "1조 송금")) and len(boss.BOOK) < 4096, "다른 명령 그대로"); ok(db.execute("SELECT COUNT(*) FROM winners").fetchone()[0] == 2, "정답자명단에도"); open("/private/tmp/claude-501/s/779565525304/scratchpad/jc.jpg", "wb").write(J.card("제주유흥 꽃돼지", 1)) if os.path.isdir("/private/tmp/claude-501/s/779565525304/scratchpad") else 0
J.SEATS = 0; db.execute("DELETE FROM jo_win"); pics.clear()
for i in (2, 3, 4, 5, 6): db.execute("DELETE FROM loans"); db.execute("DELETE FROM jo_gift"); put(i, 0); G.change(A, i, T)
late(); ok(len(ids()) == 5 and len(pics) == 5 and not any("마감" in c or "남은 자리" in c or "선착순" in c for _, c in pics), "제한 없음: 다섯 명 모두"); G.change(A, 2, T); late(); ok(len(pics) == 5, "한 사람은 한 번만"); run(J.show(m(), U[2])); ok("(5명)" in said[-1] and "마감" not in said[-1], "현황 글"); print(pics[-1][1]); run(J.handle(m(U[6]), U[9], "1조취소")); print(said[-1])
print("문제", len(bad), bad)
