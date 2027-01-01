import asyncio, os, sys, time
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, R); os.chdir(R)
import bigdb, random, types
import games as G, beg as B, jo
N = types.SimpleNamespace; bad = []
def ok(c, w):
    print("OK " if c else "!!!", w); c or bad.append(w)
db = bigdb.connect(":memory:"); said = []
async def say(m, t, **k):
    said.append((t, k.get("reply_markup"))); return N(text=t, edit_text=edit)
async def edit(t, **k): said.append((t, k.get("reply_markup")))
db.execute("CREATE TABLE wallet(chat_id INTEGER, user_id INTEGER, name TEXT, points, last_claim REAL, last_lotto TEXT, PRIMARY KEY(chat_id,user_id))")
db.execute("CREATE TABLE kv(k TEXT PRIMARY KEY, v TEXT)")
G.setup(db, say, lambda u: u.full_name, lambda t: t); B.setup(); gifts = []; jo.gift = lambda *a: gifts.append(a)
U = lambda i: N(id=i, full_name=f"손님{i}<b>", is_bot=False); M = N(chat_id=-1)
run = asyncio.new_event_loop().run_until_complete; asyncio.sleep_ = asyncio.sleep
bal = lambda i: G.balance(-1, U(i)); start = G.START_POINTS
async def go(i, c): r = await B.handle(M, U(i), c); await asyncio.sleep(0); return r
B.luck = lambda: (50000, "테스트"); ok(run(go(1, "구걸")) and bal(1) == start + 50000, "구걸하면 돈이 들어옴")
ok("&lt;b&gt;" in said[-1][0] and [b.text for r in said[-1][1].inline_keyboard for b in r][3:] == ["💝 1억원", "💝 10억원", "💝 50억원"], "이름 안전 + 적선 버튼 6개"); print(said[-1][0])
run(go(1, "구걸")); ok("10분" in said[-1][0] and bal(1) == start + 50000, "10분 안에 또 하면 안 줌")
ans = []
async def answer(*a, **k): ans.append(a[0] if a else "")
async def tap(i, m, bid=1): await B.on_button(N(callback_query=N(data=f"bg:{bid}:{m}", from_user=U(i), message=N(chat_id=-1, edit_text=edit), answer=answer)), None)
G.balance(-1, U(2)); G.change(-1, 2, 5 * 10**6)
b1, b2 = bal(1), bal(2)
async def many(): await asyncio.gather(*(tap(2, 10**6) for _ in range(20)))
run(many()); n = db.execute("SELECT COUNT(*) FROM beg_give").fetchone()[0]
ok(bal(1) - b1 == b2 - bal(2) == n * 10**6 and bal(2) >= 0 and n == b2 // 10**6, f"빠르게 눌러도 돈이 딱 맞음 ({n}번)"); ok(len(gifts) == n, "적선은 1조 이벤트에서 송금처럼 셈")
print(said[-1][0]); x = bal(1); run(tap(1, 10**5)); ok(bal(1) == x and "내 돈" in ans[-1], "내 깡통엔 못 넣음"); run(tap(2, 123)); ok(bal(1) == x, "없는 금액은 무시")
G.change(-1, 2, 2 * 10**8); y = bal(2); run(tap(2, 10**8)); ok(bal(2) == y, "1억은 한 번 누르면 안 나감"); run(tap(2, 10**8)); ok(y - bal(2) == 10**8 == bal(1) - x, "두 번 누르면 나감"); run(tap(2, 10**8)); ok(y - bal(2) == 10**8, "그다음도 다시 두 번")
G.change(-1, 1, x - bal(1)); db.execute("UPDATE beg SET ts=ts-700"); G.change(-1, 2, 10**7); run(tap(2, 10**6)); ok(bal(1) == x and said[-1][1] is None, "10분 지나면 끝")
G.change(-1, 1, 10**8); c = len(said); run(go(1, "구걸")); ok("구걸이요" in said[-1][0], "1억 넘으면 못 함"); run(go(3, "구걸왕")); ok("구걸왕" in said[-1][0] and "기부왕" in said[-1][0], "구걸왕·기부왕")
import importlib; importlib.reload(B); rng = random.Random(1); v = [B.luck(rng)[0] for _ in range(50000)]; print("평균", sum(v) // len(v), "0원", v.count(0) / len(v)); ok(max(v) == 10**7 and min(v) == 0, "금액 범위")
print("문제", len(bad), bad)
