"""서바이벌 OX 퀴즈를 DB 사본에서 시험 (텔레그램에 아무것도 안 보냄)."""
import asyncio, os, re, sqlite3, sys, time
from types import SimpleNamespace as N
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
import bot as B, games as G, ox as X, quiz as Q
G.WALLET_MAX = 9999 * 10**20  # 계산 자체를 보려고 큰 금액 그대로 씀
db = __import__("bigdb").connect(":memory:", check_same_thread=False); sqlite3.connect(os.path.join(ROOT, "jeju.db")).backup(db)
db.execute("DELETE FROM kv WHERE k='ox_prize'")
room, dm, ans, edits, C, nodm, texts, gone = [], [], [], [], -7, [False], [], []
async def say(m, t, **k): (room if m.chat_id == C else dm).append(t)
G.setup(db, say, B.mention, B.prem); __import__("winners").setup(1); X.setup(1, C); Q.setup(1, C); X.card = lambda *a: b"x"; LONG = X.ASK + 1
class Bot:
    async def send_photo(s, c, p, caption, **k): room.append(caption); return N(message_id=50)
    async def send_message(s, c, t, **k):
        if c == 1 and nodm[0]: raise RuntimeError("1:1 안 열림")
        (room if c == C else dm).append(t); return N(message_id=51)
    async def edit_message_text(s, t, **k): texts.append(t)
    async def delete_message(s, *a): gone.append(a)
    async def edit_message_reply_markup(s, **k): edits.append(k["reply_markup"])
b = Bot(); U = lambda i: N(id=i, full_name=f"사람{i}", is_bot=False)
M = lambda t="", c=C: N(chat_id=c, text=t, message_id=9, get_bot=lambda: b)
cmd = lambda t, u=1, c=C: X.handle(M(t, c), U(u), t, b)
send = lambda t, u=1: X.on_private(M(t, u), U(u), b)
st = lambda: X._get(C); ctx = N(bot=b, job=N(data=C)); bad = 0
def ok(n, c, more=""):
    global bad; bad += not c; print("OK " if c else "!!!", n, more)
def pts(i): return (db.execute("SELECT points FROM wallet WHERE chat_id=? AND user_id=?", (C, i)).fetchone() or [G.START_POINTS])[0]
async def later(s): d = st(); d["at"] -= s; X._put(C, d); await X.tick(ctx)
async def tap(u, a, data=None):
    d = st(); q = N(data=data or f"ox:{d['id']}:{d['no']}:{a}", from_user=U(u), message=M())
    async def answer(t="", **k): ans.append(t)
    q.answer = answer; await X.on_button(N(callback_query=q), None)
async def draft(a, text, u=1):
    async def answer(t="", **k): ans.append(t)
    async def edit(t, **k): dm.append(t)
    q = N(data=f"oxa:{a}", from_user=U(u), message=N(text=text, chat_id=1, edit_text=edit), answer=answer); await X.on_button(N(callback_query=q), None)
async def rnd(q, **who):   # 문제 내고 고르고 마감
    if q: await send(q)
    await later(8); assert st()["phase"] == "ask"
    for u, a in who.items(): await tap(int(u[1:]), a)
    await later(LONG)
async def main():
    for t, w in (("한라산은 높다 O", ["한라산은 높다", True, ""]), ("한라산은 높다, x, 풀이, 더", ["한라산은 높다", False, "풀이, 더"]), ("한라산은 높다", ["한라산은 높다", None, ""]), ("물은 100도에 끓는다 ❌", ["물은 100도에 끓는다", False, ""]), ("FOX", ["FOX", None, ""]), ("제주는 섬이다 ⭕️", ["제주는 섬이다", True, ""])): ok("읽기 " + t, X.parse_q(t) == w, str(X.parse_q(t)))
    ok("다른 말은 통과", not await cmd("플 1억") and not await send("안녕하세요") and not await cmd("oxygen"))
    await cmd("OX", 5); ok("남은 시작 못 함", "방장이" in room[-1] and not st())
    nodm[0] = True; await cmd("OX"); ok("1:1 안 열려 있으면 안내", "1:1" in room[-1] and not st()); nodm[0] = False
    await cmd("OX"); ok("시작 → 참가 신청 글, 1:1 안내", "참가하기" not in room[-1] and "참가돼요" in room[-1] and "100,000원" in room[-1] and "첫 문제" in dm[-1] and st()["phase"] == "join"); await cmd("ox 1억"); ok("겹쳐 시작 막음", "진행 중" in room[-1])
    J = lambda u: tap(u, 0, f"oxj:{st()['id']}"); await J(1); ok("방장은 참가 못 함", "방장" in ans[-1]); await J(5); await J(5); ok("두 번 눌러도 한 번만", len(st()["players"]) == 1 and "이미" in ans[-1])
    await send("문제 O"); ok("1명이면 시작 안 됨", "1명" in dm[-1] and not st()["queue"]); ok("남의 1:1 은 무시", not await send("문제 O", 5)); [await J(u) for u in (6, 7, 8)]; await X.tick(ctx); ok("명단 갱신", "참가자 4명" in texts[-1] and "사람8" in texts[-1])
    n = len(room); await cmd("OX"); ok("다시 치면 명단을 아래로", len(room) == n + 1 and "사람5" in room[-1] and gone); oldj = f"oxj:{st()['id']}"
    n = len(room); await send("한라산은 백두산보다 높다"); ok("정답을 물어봄", "정답이 뭐예요" in dm[-1] and "4명" in dm[-1] and len(room) == n); await draft("0", "한라산은 백두산보다 높다", 5); ok("남은 정답 못 정함", st()["draft"])
    await draft("0", "❓ 한라산은 백두산보다 높다"); await X.tick(ctx); ok("첫 문제 → 참가 마감", st()["phase"] == "ask" and "한라산은 백두산보다" in room[-1] and "4명" in room[-1] and "참가 마감" in texts[-1]); await tap(9, 0, oldj); ok("늦은 참가 막음", "마감" in ans[-1])
    await tap(9, 0); ok("명단에 없으면 못 누름", "명단" in ans[-1] and "9" not in st()["ans"]); [await tap(u, 0) for u in (5, 6, 7)]; await tap(8, 1); await later(LONG); ok("한 명 탈락", len(st()["alive"]) == 3 and "탈락 <b>1명" in room[-1])
    await send("거미는 곤충이다 X"); await later(8); await tap(8, 0); ok("탈락자는 못 누름", "탈락" in ans[-1] and "8" not in st()["ans"]); await tap(5, 1); await tap(5, 0); ok("바꿀 수 있음", "바꿨어요" in ans[-1]); await tap(6, 0); old = f"ox:{st()['id']}:{st()['no']}:1"
    await X.tick(ctx); ok("고른 사람 수 표시", edits and "2명" in edits[-1].inline_keyboard[1][0].text); await later(LONG); ok("안 누르면 탈락", set(st()["alive"]) == {"5", "6"}); await tap(5, 1, old); ok("지난 문제 버튼은 무효", "마감" in ans[-1])
    await rnd("틀린 문제 O", u5=0, u6=0); ok("전원 오답 → 부활", len(st()["alive"]) == 2 and "부활" in room[-1]); await rnd("아무도 안 누름 O"); ok("아무도 안 눌러도 이어짐", len(st()["alive"]) == 2)
    p = pts(5); await rnd("마지막 O", u5=1, u6=0); ok("최후의 1인 100조", not st() and pts(5) == p + 10**5 and "최후의 1인" in room[-1], re.sub("<[^>]+>", "", room[-1]).replace("\n", " / "))
    await cmd("OX 배민쿠폰 2만원"); ok("쿠폰 상품", "배민쿠폰 2만원" in room[-1]); p = pts(5); [await J(u) for u in (5, 6, 7)]
    await send("첫째 문제\n둘째 문제 X"); ok("여러 줄은 정답 필요", "정답이 없는 줄" in dm[-1] and not st()["queue"]); await send("첫째 문제 O\n둘째 문제 X, \n랜덤이 아님 O".replace("X, ", "X")); ok("세 문제 줄 세움", len(st()["queue"]) == 3)
    await rnd(None, u5=1, u6=1, u7=1); await rnd(None, u5=0, u6=1, u7=0); ok("이어서 나감", set(st()["alive"]) == {"5", "7"} and len(st()["queue"]) == 1); await rnd(None, u5=1, u7=0); ok("쿠폰은 방장이 직접, 포인트 그대로", not st() and "방장이 직접" in room[-1] and pts(5) == p and "사람5" in dm[-1])
    await cmd("OX 2억"); [await J(u) for u in (5, 6)]; await send("랜덤"); await later(8); a = int(st()["cur"][1]); ok("랜덤 문제", st()["cur"][0] in [q[2] for q in X.BANK]); [await tap(u, a) for u in (5, 6)]; await cmd("OX마감"); ok("문제 중 마감 안 됨", "끝난 뒤" in room[-1] and st()); await later(LONG)
    p, q = pts(5), pts(6); await cmd("OX마감", 1, 1); ok("마감하면 나눔", not st() and pts(5) == p + 10**8 and pts(6) == q + 10**8 and "공동 우승" in room[-1])
    await cmd("OX 1억"); await cmd("퀴즈그만"); ok("멈추기", not st() and "멈췄" in room[-1]); await cmd("OX 200경"); ok("상금 한도", not st())
    await cmd("OX"); await later(25 * 3600); ok("오래 두면 닫힘", not st() and "닫았어요" in dm[-1])
    await cmd("OX상품 배민쿠폰 2만원"); ok("상품 저장", "배민쿠폰 2만원" in room[-1]); await cmd("OX"); ok("다음 OX 에 적용", st()["gift"] == "배민쿠폰 2만원"); await cmd("ox 상품 3억"); ok("열려 있는 판도 바뀜", st()["prize"] == 3 * 10**8 and not st()["gift"])
    await cmd("OX상품", 5); ok("남은 못 바꿈", "방장이" in room[-1]); await cmd("OX상품"); ok("지금 상품 보기", "300,000,000원" in room[-1]); await cmd("OX그만")
    print("문제", bad)
asyncio.run(main())
