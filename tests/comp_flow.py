"""콤프 (텔레그램에 아무것도 안 보냄)."""
import asyncio, os, sqlite3, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import bot, games as G, comp as C, mission, news9, shop
bad = []
def ok(c, n): print("OK " if c else "!!!", n); c or bad.append(n)
G.db = db = __import__("bigdb").connect(":memory:"); bot.db = db
for n, q in sqlite3.connect(f"file:{bot.BASE}/jeju.db?mode=ro", uri=True).execute("SELECT name, sql FROM sqlite_master WHERE type='table' AND sql NOT NULL AND name NOT LIKE 'sqlite%'"): n in ("comp", "mission_cnt", "mission_done") or db.execute(q)
C.setup(); C.setup(); mission.setup(); said = []
class O:
    def __init__(s, **k): s.__dict__.update(k)
U, M = O(id=2, full_name="가나", is_bot=False), O(chat_id=5, reply_to_message=None)
async def say(m, t, **k): said.append((t, k))
async def snd(m, v): v[0][0](*v[0][1]); said.append((v[1], {"reply_markup": v[2]}))
G.say, shop._send, G.mention = say, snd, bot.mention
h = lambda c: asyncio.run(C.handle(M, U, c)); n = lambda net, bet, kind="game": news9.note(5, 2, kind, "바카라" if kind == "game" else "주사위", net, 3, bet=bet)
n(-10**6, 10**6); n(10**6, 10**6); ok(C.get(5, 2) == (2 * 10**6, 6000, 0, 0), "이기든 지든 0.3%"); n(0, 10**6); n(10**6, 10**6, "duel"); ok(C.get(5, 2)[1] == 6000 and C.get(5, 3)[0] == 0, "무승부·대결은 안 쌓임")
asyncio.run(G.do_wallet(M, U)); ok("콤프 <b>6,000원" in said[-1][0], "지갑에 보임"); h("콤프"); print(said[-1][0]); ok(all(b.callback_data[2:] in bot.KEYWORDS for r in said[-1][1]["reply_markup"].inline_keyboard for b in r), "버튼")
b = G.balance(5, U); h("콤프 받기"); ok(G.balance(5, U) == b + 6000 and C.get(5, 2)[1:3] == (0, 6000), "받기"); h("콤프받기"); ok(G.balance(5, U) == b + 6000 and "부터" in said[-1][0], "두 번 못 받음")
n(-1, 8 * 10**6); ok(C.get(5, 2)[1] == 24000 + 100000 and C.get(5, 2)[3] == 1, "실버 승급 + 축하금"); n(-1, 10**6); ok(C.get(5, 2)[1] == 129000, "실버 0.5%")
n(-1, 10**11); ok(C.get(5, 2)[3] == 4 and C.get(5, 2)[1] == 129000 + 5 * 10**8 + 500000 + 3 * 10**6 + 2 * 10**7, "한 번에 여러 등급"); h("콤프"); print(said[-1][0])
db.execute("UPDATE wallet SET points=?", (G.WALLET_MAX - 5000,)); p = C.get(5, 2)[1]; h("콤프받기"); ok(G.balance(5, U) == G.WALLET_MAX and C.get(5, 2)[1] == p - 5000, "지갑이 가득 차면 남은 콤프는 그대로")
for _ in range(300): n(-1, G.WALLET_MAX)
ok(C.get(5, 2)[0] > 2 * 10**14, "큰 금액"); h("콤프순위"); print(said[-1][0]); print("문제", len(bad), bad)
