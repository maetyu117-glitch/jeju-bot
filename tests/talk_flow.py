"""채팅왕 규칙을 DB 사본에서 시험 (텔레그램에 아무것도 안 보냄)."""
import asyncio, datetime as dt, os, sqlite3, sys
from types import SimpleNamespace as N
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
import bot as B, games as G, news9, talk as T, fx_misc
db = __import__("bigdb").connect(":memory:", check_same_thread=False); sqlite3.connect(os.path.join(ROOT, "jeju.db")).backup(db)
if B.db.row_factory: db.row_factory = B.db.row_factory
sent, C, day = [], -7, [dt.date(2027, 1, 5)]  # 화요일
async def say(m, t, **k): sent.append(t)
G.setup(db, say, B.mention, B.prem); news9.setup(1)
db.execute("DELETE FROM kv WHERE k LIKE 'talk_%'")
T.today = lambda: day[0]; T.START = dt.date(2027, 1, 1); T.setup(1, C); fx_misc.podium = lambda *a: b"x"
fail, gone = [0], set()
async def clip(m, key, fn, args, text, **k): fn(*args); sent.append(text)
G.clip = clip
class Bot:
    async def get_chat_member(s, c, u): return N(status="left" if u in gone else "member")
    async def send_animation(s, c, *a, **k):
        if fail[0]: fail[0] -= 1; raise RuntimeError("끊김")
        sent.append("[발표] " + k["caption"])
    async def send_message(s, c, t, **k): sent.append(t)
bot, n = Bot(), [0]
U = lambda i: N(id=i, full_name=f"사람{i}", is_bot=False)
def m(t): return N(chat_id=C, text=t, caption=None)
def talk(i, k):
    for _ in range(k): n[0] += 1; T.on_chat(m(f"말 {n[0]}"), U(i))
def ok(name, c): print("OK " if c else "!!!", name)
J = lambda: T.job(N(job=N(data=C), bot=bot))
R = lambda k="d": [(u, c) for u, _, c in T.ranking(C, k, T.today() if k == "d" else T.monday(T.today()))]
def pts(i): r = db.execute("SELECT points FROM wallet WHERE chat_id=? AND user_id=?", (C, i)).fetchone(); return r[0] - G.START_POINTS if r else 0
async def main():
    T.COOL = 5; T.on_chat(m("가나"), U(9)); T.on_chat(m("다라"), U(9)); T.on_chat(m("ㅋ"), U(8)); ok("5초 안 연달아·한 글자 안 셈", R() == [(9, 1)])
    T.COOL = 0
    for _ in range(5): T.on_chat(m("똑같은말"), U(8))
    ok("같은 말 반복 1번", (8, 1) in R())
    talk(1, 60); talk(10, 40); talk(11, 30); talk(12, 20); talk(13, 15); ok("방장은 순위에서 빠짐", R()[0] == (10, 40) and all(u != 1 for u, _ in R()))
    await J(); ok("날이 안 바뀌면 발표 없음", not sent)
    await T.handle(m(""), U(13), "채팅왕"); ok(".채팅왕 하루+일주일", "오늘 채팅왕" in sent[-1] and "이번 주 채팅왕" in sent[-1]); print(sent[-1])
    await T.handle(m(""), U(9), "채팅왕 상품 하루 치킨"); ok("상품은 방장만", "방장만" in sent[-1])
    await T.handle(m(""), U(1), "채팅왕 상품 일주일 배민쿠폰 5만원 / 배민쿠폰 3만원"); ok("상품 바꾸기 (순위별)", T.prizes(C) == {"d": ["배민쿠폰"], "w": ["배민쿠폰 5만원", "배민쿠폰 3만원"]})
    for bad in ("채팅왕 상품 배민쿠폰", "채팅왕 상품 하루", "채팅왕 상금 하루 100조"): await T.handle(m(""), U(1), bad); ok(f"안내: {bad}", "이렇게" in sent[-1])
    await T.handle(m(""), U(1), "채팅왕 하루 상품 배민쿠폰 2만원"); ok("순서 바꿔 써도 됨", T.prizes(C)["d"] == ["배민쿠폰 2만원"]); sent.clear()
    gone.add(11); day[0] += dt.timedelta(days=1); fail[0] = 1
    await asyncio.gather(J(), J()); await J(); await J()
    ok("하루 발표 1번 (전송 실패 뒤 다시) + 방장 알림", len(sent) == 2 and "보낼 분" in sent[1] and "사람12" not in sent[1]); print(*sent, sep="\n---\n")
    K = lambda: db.execute("SELECT user_id, prize FROM talk_king ORDER BY rowid").fetchall(); ok("1등만 상품 / 나간 사람 제외 / 포인트는 안 줌", K() == [(10, "배민쿠폰 2만원"), (12, ""), (13, "")] and pts(10) == 0)
    ok("새 날은 0부터, 주간은 이어짐", R() == [] and R("w")[0] == (10, 40))
    talk(12, 50); talk(10, 5); sent.clear()
    day[0] = dt.date(2027, 1, 11); await J(); await J()  # 월요일 (며칠 꺼져 있었다가 켜짐)
    ok("월요일 주간 발표 1번", sum("일주일 채팅왕 발표" in s for s in sent) == 1); print(sent[0])
    ok("주간 1·2등 상품", K()[3:] == [(12, "배민쿠폰 5만원"), (10, "배민쿠폰 3만원"), (13, "")])
    sent.clear(); talk(12, 1); day[0] += dt.timedelta(days=1); await J(); ok("1번만 쳐도 1등이면 상품", len(K()) == 7 and K()[-1] == (12, "배민쿠폰 2만원"))
    sent.clear(); day[0] += dt.timedelta(days=1); await J(); ok("채팅이 없던 날은 조용히 넘어감", not sent)
    T.setup(1, C); await J(); ok("재시작해도 다시 안 줌", not sent and len(K()) == 7)
async def before():
    """시작일 전후"""
    global C; C = -8; day[0] = dt.date(2026, 12, 29); T.setup(1, C); sent.clear(); k0 = len(db.execute("SELECT 1 FROM talk_king").fetchall())
    KK = lambda: db.execute("SELECT kind, start, user_id, n FROM talk_king WHERE chat_id=-8 ORDER BY rowid").fetchall()
    talk(20, 9); await T.handle(m(""), U(20), "채팅왕"); ok("시작 전: 연습 안내", "1월 1일 0시에 시작" in sent[-1] and "연습" in sent[-1] and "남음" not in sent[-1]); print(sent[-1]); sent.clear()
    for d in (30, 31): day[0] = dt.date(2026, 12, d); await J(); talk(20, 5)
    day[0] = dt.date(2027, 1, 1); await J(); ok("12월에는 발표·상품 없음", not sent and not KK())
    ok("1월 1일에 0번부터", R() == [] and R("w") == [])
    talk(21, 3); await T.handle(m(""), U(21), "채팅왕"); ok("시작 뒤: 연습 표시 없음", "연습" not in sent[-1] and "남음" in sent[-1]); sent.clear()
    day[0] = dt.date(2027, 1, 2); await J(); await J(); ok("1월 2일 0시 첫 하루 발표", KK() == [("d", "2027-01-01", 21, 3)] and "1월 1일" in sent[0]); talk(22, 2); sent.clear()
    day[0] = dt.date(2027, 1, 4); await J(); await J(); w = [k[2:] for k in KK() if k[0] == "w"]; ok("1월 4일 첫 주간 발표 (12월 채팅 제외)", w == [(21, 3), (22, 2)] and any("1월 1일 ~ 1월 3일" in x for x in sent))
asyncio.run(main()); asyncio.run(before())
