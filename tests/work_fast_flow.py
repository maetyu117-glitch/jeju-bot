"""일터 버튼을 막 눌러도 안 밀리는지 (텔레그램에 아무것도 안 보냄)"""
import asyncio, os, sqlite3, sys
from types import SimpleNamespace as N
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import bot, games as G, work as W, fx_misc, fx_work
bad, said, pop, keys = [], [], [], []
def ok(c, n): print("OK " if c else "!!!", n); c or bad.append(n)
G.db = db = __import__("bigdb").connect(":memory:"); bot.db = db
for (q,) in sqlite3.connect(f"file:{bot.BASE}/jeju.db?mode=ro", uri=True).execute("SELECT sql FROM sqlite_master WHERE type='table' AND sql NOT NULL AND name NOT LIKE 'sqlite%' AND name NOT IN ('work','work_gear')"): db.execute(q)
W.setup(); G.mention = bot.mention
async def say(m, t, **k): said.append(t)
async def clip(m, key, fn, a, t, **k): keys.append((key, fn, a)); await asyncio.sleep(.05); said.append(t)
G.say, G.clip = say, clip; bot.rooms.ours = lambda c: True; bot.rooms.seen = lambda *a: None
def U(i): return N(id=i, full_name=f"회원{i}", is_bot=False)
def press(u, w):
    async def answer(t="", **k): pop.append((t, k.get("show_alert")))
    return bot.on_button(N(callback_query=N(data="g:" + w, message=N(chat_id=5, chat=N(id=5)), from_user=U(u), answer=answer)), None)
async def main():
    await asyncio.gather(*(press(2, j) for j in (*W.JOBS, *W.JOBS)))
    ok(len(said) == 1 and sum(bool(a) for _, a in pop) == 7 and "중이에요" in pop[1][0], "여덟 번 막 눌러도 방에는 하나, 나머지는 나만 보는 안내"); print(pop[1][0])
    ok((2, ) not in W._doing and not W._doing, "끝나면 풀림"); n = len(said); await press(2, "낚시"); ok(len(said) == n and "뒤에" in pop[-1][0] and pop[-1][1], "쉬는 중이면 글 안 쌓임"); print(pop[-1][0])
    b = G.balance(5, U(2)); await press(2, "전부일하기"); ok(len(said) == n + 1 and "⏳" in said[-1] and G.balance(5, U(2)) - b == sum(r[0] for r in db.execute("SELECT earned FROM work WHERE user_id=2 AND job!='낚시'")), "한꺼번에: 남은 세 군데, 돈 맞음"); print(said[-1])
    n = len(said); await press(2, "전부일하기"); ok(len(said) == n and "뒤에" in pop[-1][0], "한꺼번에도 두 번은 안 됨"); await W.handle(N(chat_id=5), U(2), "전부 일하기"); ok("모두 쉬는 중" in said[-1], "글로 쳐도 안내")
    await press(3, "전부일하기"); ok(said[-1].count("┣") == 4 and "⏳" not in said[-1], "처음이면 네 군데 모두"); db.execute("UPDATE work SET last=0")
    async def boom(*a, **k): raise RuntimeError("x")
    G.clip = boom
    try: await W.do(N(chat_id=5), U(3), "물질")
    except RuntimeError: pass
    ok(not W._doing, "영상이 실패해도 안 막힘"); G.clip = clip; keys.clear()
    import random; real = random.choices; random.choices = lambda t, w=None, **k: [t[2]]; db.execute("UPDATE work SET last=0")
    await W.do(N(chat_id=5), U(2), "물질"); await W.do(N(chat_id=5), U(3), "물질"); random.choices = real; ok(keys[0][0] == keys[1][0] and "회원" not in str(keys[0]), "다른 사람이 같은 것을 잡으면 같은 영상")
    ok(len(keys[0][1](*keys[0][2])) > 10**5 and len(fx_misc.fishing("제주 낚시", "멸치", 100, 2, "낚았다!")) > 10**5, "영상 만들어짐")
    await press(2, "일터"); ok("전부일하기" in said[-1] and all(w in bot.KEYWORDS for w in W.WORDS), "일터 안내에 나옴")
asyncio.run(main()); print("문제", len(bad), bad)
