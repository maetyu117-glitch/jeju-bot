import asyncio, os, sqlite3, sys
from types import SimpleNamespace as N
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
import bot as B, games as G, shop as S
db = __import__("bigdb").connect(":memory:", check_same_thread=False); sqlite3.connect(os.path.join(ROOT, "jeju.db")).backup(db)
G.setup(db, None, B.mention, B.prem)
said, vids = [], []
async def say(m, t, **k): said.append(t)
async def make(p): return b"x"
async def ani(*a, **k): vids.append(k["caption"]); return N(animation=None)
G.say, S._make = say, make
ok = lambda c, n: print("OK " if c else "!!!", n)
async def main():
    for uid, item, can in ((1, None, 0), (2, "파르테논신전", 0), (3, "아테나의방패", 0), (4, "제우스의왕좌", 1)):
        if item: db.execute("INSERT INTO assets VALUES(-7,?,?,1,0)", (uid, item))
        u = N(id=uid, full_name=f"회원{uid}", is_bot=False); a, b = len(said), len(vids)
        await S.power(N(chat_id=-7, reply_to_message=None, reply_animation=ani), -7, u)
        ok((len(vids) - b, len(said) - a) == (can, 1), f"{item or '없음'} → {'쓸 수 있음' if can else '안내만'}")
    print(said[-1])
asyncio.run(main())
