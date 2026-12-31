"""뉴스특집 명령어: 방장만, 이름 찾기, 실제 기록만."""
import asyncio, os, sqlite3, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import games as G, news9 as N, shop
ok = lambda c, n: print("OK " if c else "!!!", n)
G.db = __import__("bigdb").connect(":memory:")
G.db.execute("CREATE TABLE wallet(chat_id INTEGER, user_id INTEGER, name TEXT, points INTEGER)")
N.setup(1)
G.db.executemany("INSERT INTO wallet VALUES(5,?,?,?)", [(1, "방장님", 900), (2, "김가나", 500), (3, "다 라", 100)])
N.note(5, 2, "game", "바카라", 300); N.note(5, 2, "game", "슬롯", -50); N.note(5, 2, "buy", "롤렉스", 70)
said, aired = [], []
async def say(m, t, *a, **k): said.append(t)
async def air(bot, chat, quiet=False, picked=None): aired.append(picked); return True
def busy(f):
    async def g(m): return await f(m)
    return g
G.say, N.air, shop.busy = say, air, busy
class M:
    chat_id = 5
    def get_bot(self): return None
class U:
    def __init__(s, i): s.id = i
run = lambda u, c: asyncio.run(N.handle(M(), U(u), c))
ok(run(2, "뉴스특집 가나") and not aired, "방장이 아니면 안 됨")
ok(run(1, "뉴스특집") and not aired and "이름" in said[-1], "이름 없으면 안내")
ok(run(1, "뉴스특집 없는사람") and not aired and "없는사람" in said[-1], "없는 이름은 안내")
ok(run(1, "뉴스 특집 가나, 다라") and {x["tag"] for x in aired[-1]} >= {"생활", "경제", "인물"}, "이름 일부로 두 명")
ok(run(1, "수빈이뉴스 나") and "방장님" in aired[-1][0]["head"], "'나' 는 방장")
ok(run(1, "수빈이 뉴스 나 가나") and len(aired) == 3, "수빈이 뉴스 로도 됨")
ok(not run(1, "뉴스속보"), "다른 말에는 반응 안 함")
ok(len(N.special(5, [(2, "김가나")], time.time() - 60)) == 3, "한 명이면 소식 3개")
n = len(aired); ok(not run(1, "뉴스") and len(aired) == n, "'.뉴스' 는 원래 기능 그대로")
ok(run(1, "오늘의뉴스") and len(aired) == n + 1 and run(1, "9시뉴스"), "오늘의뉴스 (예전 9시뉴스도 됨)")
