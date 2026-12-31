"""로또: 맞힌 개수별 당첨금과 하루 한 번."""
import asyncio, os, sqlite3, sys
from types import SimpleNamespace as N
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
import bot as B, games as G, fx_misc
G.WALLET_MAX = 9999 * 10**20  # 계산 자체를 보려고 큰 금액 그대로 씀
db = __import__("bigdb").connect(":memory:", check_same_thread=False); sqlite3.connect(os.path.join(ROOT, "jeju.db")).backup(db)
G.setup(db, None, B.mention, B.prem); db.execute("DELETE FROM wallet")
caps, said = [], []
async def clip(msg, key, fn, args, cap, **k): caps.append((args, cap))
async def say(m, t, **k): said.append(t)
G.clip, G.say = clip, say
class R:
    def __init__(s, a, b): s.q = [a, b]
    def __getattr__(s, n): return getattr(REAL, n)
    def sample(s, *_): return s.q.pop(0)
REAL = G.random
async def main():
    mine = [1, 2, 3, 4, 5, 6]
    for hit, want in ((6, 10**9), (5, 3 * 10**7), (4, 5 * 10**5), (3, 5 * 10**4), (2, 0), (0, 0)):
        u = N(id=100 + hit + 10 * (want == 0), full_name="회원", is_bot=False); b = G.balance(-7, u)
        G.random = R(list(mine), mine[:hit] + list(range(20, 26 - hit))); await G.do_lotto(N(chat_id=-7), u); G.random = REAL
        print("OK " if G.balance(-7, u) - b == want else "!!!", hit, "개", caps[-1][1].splitlines()[-2])
    n = len(caps); await G.do_lotto(N(chat_id=-7), u); print("OK " if len(caps) == n and "하루 한 번" in said[-1] else "!!!", "하루 한 번")
    if len(sys.argv) > 1: open(sys.argv[1], "wb").write(fx_misc.lotto("회원님의 로또", mine, [1, 2, 3, 4, 5, 20], 10**19))
asyncio.run(main())
