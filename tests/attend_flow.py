"""출석 이벤트: 시작 전, 선착순, 연속 보너스, 끊김, 두 번 출석, 순위, 그림."""
import asyncio, datetime as dt, os, sys
from types import SimpleNamespace as N
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
import bot as B, games as G, attend as A, typo
db = __import__("bigdb").connect(":memory:", check_same_thread=False)
db.executescript("CREATE TABLE users(chat_id INTEGER, user_id INTEGER, name TEXT, xp INTEGER DEFAULT 0, last_attend TEXT, streak INTEGER DEFAULT 0, attend_total INTEGER DEFAULT 0, last_msg REAL DEFAULT 0, PRIMARY KEY(chat_id, user_id));")
db.row_factory = getattr(B.db, "row_factory", None)
B.db = db; G.setup(db, None, B.mention, B.prem); A.setup()
for i in range(1, 21): db.execute("INSERT INTO users(chat_id,user_id,name) VALUES(-7,?,?)", (i, f"회원{i}"))
said, pics, bad = [], [], []
def ok(c, n):
    print("OK " if c else "!!!", n)
    if not c: bad.append(n)
async def say(m, t, **k): said.append(t)
async def photo(b, caption=None, **k): pics.append(b.read()); said.append(caption)
async def xp(*a): pass
G.say = B.say = say; B.add_xp = xp
def u(i): return N(id=i, full_name=f"회원{i}", is_bot=False, username=None)
msg = N(chat_id=-7, reply_photo=photo)
D = dt.date
async def main():
    ok(A.mark(-7, u(1), D(2026, 12, 31)) is None, "시작 전에는 상금 없음")
    b0 = G.balance(-7, u(1))
    r = [A.mark(-7, u(i), D(2027, 1, 1)) for i in range(1, 13)]
    ok([x[0] for x in r] == list(range(1, 13)), "몇 번째")
    ok([sum(a for _, a in x[2]) // A.경 for x in r] == [10100, 5100, 3100] + [1100] * 7 + [100, 100], "선착순 상금")
    ok(G.balance(-7, u(1)) - b0 == 10100 * A.경, "지갑에 들어감")
    ok(A.mark(-7, u(1), D(2027, 1, 1)) is None, "하루 두 번 안 됨")
    for n in range(2, 32):
        x = A.mark(-7, u(1), D(2027, 1, n))
        b = [a for k, a in x[2] if "연속" in k]
        ok(x[1] == n and b == ([A.STREAK[n]] if n in A.STREAK else []), f"{n}일 연속 {b}") if n in A.STREAK or n in (2, 31) else None
    A.mark(-7, u(2), D(2027, 1, 2)); x = A.mark(-7, u(2), D(2027, 1, 4)); ok(x[1] == 1, "하루 빠지면 1일부터")
    ok(A.bonus(33) == A.STREAK[3] and A.next_bonus(30) == (3, A.STREAK[3]), "30일 뒤 다시 처음부터")
    k = A.king(-7, D(2027, 1, 31)); ok(k.index("회원1<") < k.index("회원2<") and "31일" in k, "출석왕 차례")
    real = B.dt.datetime
    class Now(real):
        @classmethod
        def now(cls, tz=None): return cls._t.replace(tzinfo=tz)
    Now._t = real(2027, 2, 1, 0, 0, 5); B.dt.datetime = Now
    try:
        await B.do_attend(msg, u(1)); ok(len(pics) == 1 and "연속 <b>32일" in said[-1], ".출석 → 도장판")
        await B.do_attend(msg, u(1)); ok("이미 출석" in said[-1] and len(pics) == 1, "두 번째는 안내")
        ok(await A.handle(msg, u(1), "출첵", B.do_attend) and "이미" in said[-1], ".출첵")
        ok(await A.handle(msg, u(1), "출석 왕") and "2월 출석왕" in said[-1], ".출석왕")
        ok(await A.handle(msg, u(3), "출석판") and len(pics) == 2 and "아직" in said[-1], ".출석판")
        ok(await A.handle(msg, u(3), "출석이벤트") and "선착순" in said[-1], ".출석이벤트")
        Now._t = real(2026, 12, 31, 20); await B.do_attend(msg, u(20)); ok("XP" in said[-1] and "내일" in said[-1], "오늘(시작 전) 출석")
    finally: B.dt.datetime = real
    ok(not await A.handle(msg, u(1), "출석아 안녕"), "다른 말은 무시")
    ok(typo.fix("출석이밴트")[0] and typo.fix("출석이밴트")[0][0] == "출석이벤트", "오타")
    if "그림" in sys.argv:
        o = sys.argv[-1]; days = {1: 1, 2: 4, 3: 12, 4: 2, 5: 25, 6: 14, 7: 3}
        open(o + "/c1.jpg", "wb").write(A.card("발타자르", D(2027, 1, 7), days, 7, 3, 53100 * A.경)); open(o + "/c2.jpg", "wb").write(A.card("abcdefghij", D(2027, 5, 31), {i: i for i in range(1, 31)}, 30))
    print("끝 실패", len(bad))
asyncio.run(main())
