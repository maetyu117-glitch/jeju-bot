"""8바카라: 뱅커 첫 장이 항상 8 (텔레그램에 아무것도 안 보냄)."""
import asyncio, os, random, sqlite3, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import bot, games as G, news9
G.WALLET_MAX = 9999 * 10**20  # 계산 자체를 보려고 큰 금액 그대로 씀
ok = lambda c, n: print("OK " if c else "!!!", n)
db = __import__("bigdb").connect(":memory:")
for (q,) in sqlite3.connect(f"file:{bot.BASE}/jeju.db?mode=ro", uri=True).execute("SELECT sql FROM sqlite_master WHERE type='table' AND sql NOT NULL AND name NOT LIKE 'sqlite%'"): db.execute(q)
said = []
async def say(m, t, **k): said.append(t)
G.db = db; bot.db = db; G.say = say; G.mention = bot.mention; G.prem_fn = lambda t: t; G.PLAY_COOLDOWN = 0; G.REVEAL_LAG = 0
class O:
    def __init__(s, **k): s.__dict__.update(k)
class M:
    chat_id, message_id = 5, 77
    def __init__(s): s.cap, s.kb, s.vid = "", None, []
    async def reply_animation(s, b, caption=None, reply_markup=None, **k): s.cap, s.kb = caption, reply_markup; s.vid.append(b.read()); return s
    async def reply_video(s, b, caption=None, **k): s.cap = caption; s.vid.append(b.read()); return s
    async def edit_media(s, m, reply_markup=None): s.cap, s.kb = m.caption, reply_markup; s.vid.append(1)
    async def edit_caption(s, t, reply_markup=None, **k): s.cap, s.kb = t, reply_markup
U, V = O(id=1, full_name="가나", is_bot=False), O(id=2, full_name="다라", is_bot=False)
pt = lambda: db.execute("SELECT points FROM wallet WHERE user_id=1").fetchone()[0]
put = lambda n: (G.balance(5, U), db.execute("UPDATE wallet SET points=? WHERE user_id=1", (n,)))
import re
q = lambda t: (lambda r: r and (r[1], r[2], r[3]))(G.parse(t))
N = "8바카라"
for t, w in {"8뱅 1억": "뱅", "8 뱅 1억": "뱅", "8뱅커 1억": "뱅", "8뱅1억": "뱅", "올웨이즈 뱅 1억": "뱅", "8바카라 플 1억": "플", "8웨이즈 플레이어 1억": "플", "8타이 1억": "타이", "8플페어 1억": "플페어", "8 뱅커 페어 1억": "뱅페어", "웨이즈 뱅 1억": "뱅"}.items():
    if q(t) != (w, "1억", N): ok(False, f"{t} {q(t)}")
ok(q("8뱅") == ("뱅", None, N) and q("8뱅 올인") == ("뱅", "올인", N) and q("뱅 1억") == ("뱅", "1억", "바카라") and q("바카라 뱅 1억")[2] == "바카라" and q("8") is None and q("88뱅") is None, "명령 읽기")
n = 300000; back = {}
for k, want in {"플": .9802, "뱅": .9829, "타이": .9589, "플페어": 12 / 13, "뱅페어": 11 / 13}.items():
    v = sum(G.g_bac8(k)[0] for _ in range(n)) / n; back[k] = round(v, 4); ok(abs(v - want) < (.006 if k in ("플", "뱅") else .03), f"{k} 환수율 {v:.4f} (실제 {want:.4f})")
base = [sum(G.g_baccarat(k)[0] for _ in range(n)) / n for k in ("플", "뱅")]; ok(abs(base[0] - .9876) < .006 and abs(base[1] - .989) < .006, f"원래 바카라 그대로 {base}")
ok(all(re.search(r"뱅커 \[.8 ", G.g_bac8("뱅")[1]) for _ in range(3000)), "뱅커 첫 장은 항상 8")
ok(len(re.sub("<[^>]+>", "", G.GAME_HELP).encode("utf-16-le")) // 2 < 4096, "도움말 길이")
G.shoe_step(5, "P"); G.shoe_step(5, "B", "8"); G.shoe_step(5, "T", "8"); ok(G.shoe_now(5) == ("P", 1) and G.shoe_now(5, "8") == ("BT", 1), "슈가 따로")
for k in ("뱅", "플페어"):
    for win in (True, False):
        sd = next(s for s in range(9999) if (random.seed(s), G.g_bac8(k)[0])[1] == (G.BAC8_PAY[k] if win else 0)); put(10**14); m = M(); real = G.g_bac8
        def fixed(p, sd=sd): random.seed(sd); return real(p)
        G.g_bac8 = fixed
        async def f(): r = await G.handle(m, U, f"8{k} 1조"); await asyncio.sleep(17); return r
        assert asyncio.run(f()); G.g_bac8 = real; d = pt() - 10**14
        ok(d == (10**12 * round(G.BAC8_PAY[k] * 100) // 100 - 10**12 if win else -10**12) and N in m.cap and len(m.vid[-1]) > 90000, f"{k} {'이김' if win else '짐'} {d}")
print(m.cap); ok(len(G.shoe_now(5, "8")[0]) == 6 and G.shoe_now(5)[0] == "P", "8바카라 그림장에만 적힘")
asyncio.run(G.handle(M(), U, "8")); ok("항상 8" in said[-1], "사용법"); print(said[-1])
class R(M):
    async def reply_photo(s, b, caption=None, **k): s.cap = caption; s.vid.append(b)
m = R(); asyncio.run(G.handle(m, U, "8그림장")); ok("8바카라 그림장" in m.cap and "6/60" in m.cap, m.cap)
import fx_bac; ok(len(fx_bac.shoe_video("BP" * 30, 1, "8")) > 50000, "새 슈 영상")
