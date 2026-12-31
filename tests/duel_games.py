"""새 대결 종목을 실제로 그려서 끝까지 시험 (방에 안 보냄)."""
import asyncio, os, sqlite3, sys, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
import duel, games as G, shop
G.db = __import__("bigdb").connect(":memory:"); G.db.execute("CREATE TABLE wallet(chat_id, user_id, points)"); G.db.executemany("INSERT INTO wallet VALUES(5,?,100)", [(1,), (2,)])
G.prem_fn, G.mention, G._reveal_save = (lambda t: t), (lambda u: u.full_name), (lambda *a: None)
got, said = [], []
async def cap(sent, text, d): got.append((text, d))
async def say(m, t, **k): said.append(t)
G._reveal_caption, G.say = cap, say
def busy(f):
    async def g(m): return await f(m)
    return g
shop.busy = busy
class M:
    message_id = 1
    async def reply_video(s, f, **k): s.n = len(f.getvalue()); return s
    reply_animation = reply_video
async def main():
    for g in duel.GAMES:
        t, m = time.time(), M()
        await duel.show(m, 5, {"a": 1, "b": 2, "an": "가나", "bn": "다라", "amt": 10**16, "game": g}, *duel.roll(g)); await asyncio.sleep(0)
        ok = not said and getattr(m, "n", 0) > 50000 and got and got[-1][1] > 2 and "승리" in got[-1][0]
        print("OK " if ok else "!!!", g, f"{m.__dict__.get('n', 0) // 1024}KB 만드는 데 {time.time() - t:.1f}초 · 결과 {got[-1][1] if got else 0:.1f}초"); said.clear()
asyncio.run(main())
