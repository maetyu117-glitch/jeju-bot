"""해녀 대박 슬롯 (텔레그램에 아무것도 안 보냄)."""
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
import pearl as P, work, typo
from collections import Counter
q = lambda t: (lambda r: r and (r[2], r[3]))(G.parse(t))
ok(all(q(t) == ("1조", "해녀 슬롯") for t in ("해녀 1조", "해녀1조", "해녀슬롯 1조", "해녀 슬롯 1조", "진주 1조", "해녀 대박 1조")), "명령 읽기")
ok(q("해녀") is None and work.WORDS["해녀"] == "물질" and q("해녀슬롯") == (None, "해녀 슬롯") and q("슬롯 1조") == ("1조", "슬롯"), "'.해녀'만 치면 물질 그대로")
ok(typo._vocab() and "해녀슬롯" in typo.FIRST and "잭팟" in typo.FIRST, "오타 목록")
import re; ok(len(re.sub("<[^>]+>", "", G.GAME_HELP).encode("utf-16-le")) // 2 < 4096, f"도움말 길이 {len(G.GAME_HELP)}")
r = P.simulate(200000); ok(.86 < r[0] < .95, f"환수율(잭팟 빼고) {r}")
for s in range(20000):  # 규칙
    x = P.spin(random.Random(s)); g, tot, w0 = x["first"], 0, 1
    for c in g: w0 *= len(c); assert 2 <= len(c) <= 6
    assert x["ways"] == w0 <= 7776
    for st in x["steps"]:
        assert st["grid"] is g and st["hit"] and not any(c["s"] == P.PEARL for col in g for c in col if c["id"] in st["hit"])
        for sy, n, ways, m, pay in st["wins"]:
            cnt = [sum(c["s"] in (sy, P.WILD) for c in col) for col in g]; q = 1
            for v in cnt[:n]: q *= v
            assert q == ways > 0 and n >= 3 and (n == 5 or cnt[n] == 0) and m >= 1; tot += pay
        assert [len(c) for c in st["after"]] == [len(c) for c in g]
        assert all(any(c["id"] == a["id"] for a in st["after"][k]) for k, col in enumerate(g) for c in col if c["id"] not in st["hit"]); g = st["after"]
    assert not P.wins(g)[0] or len(x["steps"]) == P.MAX_CHAIN
    assert abs(x["base"] - min(tot, P.MAX_BASE)) < .01 and x["pearls"] == min(15, sum(c["s"] == P.PEARL for col in g for c in col)) and x["bonus"] == (x["pearls"] >= P.NEED)
    assert not any(c["s"] == P.WILD for k in (0, 4) for c in g[k])
    seen = dict(x["vals"])
    for new in x["rounds"]: assert not set(new) & set(seen); seen.update(new)
    assert x["full"] == (len(seen) == P.CELLS and x["bonus"])
    assert abs(x["total"] - x["base"] - (sum(seen.values()) if x["bonus"] else 0) - (P.FULL if x["full"] else 0)) < .011
    if x["bonus"] and not x["full"]: assert x["rounds"][-3:] == [{}] * 3
ok(True, "2만 판 규칙 확인")
ok(P.pot(db, 5) == P.POT_BASE and P.pot_step(db, 5, 10**15, False) == (0, P.POT_BASE + 2 * 10**13), "2% 쌓임")
g, left = P.pot_step(db, 5, 10**10, True); ok(g == P.POT_MAX * 10**10 and left == P.POT_BASE + 2 * 10**13 + 2 * 10**8 - g, f"작게 걸면 정해진 배수까지만 {g} {left}")
g, left = P.pot_step(db, 5, 10**16, True); ok(g > 10**14 and left == P.POT_BASE, "크게 걸면 다 가져가고 100조부터 다시")
ok(P.pot(db, 6) == P.POT_BASE, "방마다 따로")
real = P.spin
def go(seed, bet=10**12):
    P.spin = lambda rng=None: real(random.Random(seed)); put(10**14); m = M(); before = P.pot(db, 5); x = real(random.Random(seed))
    async def f():
        r = await G.handle(m, U, f"해녀 {bet}"); await asyncio.sleep(48 if x["bonus"] else 9); return r
    assert asyncio.run(f()); return x, m, pt() - 10**14, before
full = next(s for s in range(99999) if real(random.Random(s))["full"]); none = next(s for s in range(999) if not real(random.Random(s))["total"])
x, m, d, b = go(none); ok(d == -10**12 and "패배" in m.cap and len(m.vid[-1]) > 50000, f"꽝 {d}"); print(m.cap)
x, m, d, b = go(full); want = 10**12 * round(x["total"] * 100) // 100 + min(b + 2 * 10**10, P.POT_MAX * 10**12) - 10**12
ok(d == want and "공동 잭팟!!" in m.cap and "승리" in m.cap, f"잭팟 {d} {want}"); print(m.cap)
P.spin = real; asyncio.run(G.handle(M(), U, "잭팟")); ok("공동 잭팟" in said[-1], "잭팟 보기"); print(said[-1])
asyncio.run(G.handle(M(), U, "해녀 1억")); ok(G._last_game[(5, 1)][2] == "해녀 슬롯", "올인용 기억")
# --- 무료 스핀 구매
q = lambda t: (lambda r: r and (r[2], r[3]))(G.parse(t))
N = "해녀 프리스핀"
ok(all(q(t) == ("10억", N) for t in ("무료스핀 10억", "무료스핀구매 10억", "무료 스핀 10억", "무료스핀10억", "해녀 무료스핀 10억", "해녀무료스핀 구매 10억", "해녀 프리스핀 10억", "진주구매 10억", "해녀구매 10억", "프리스핀 해녀 10억", "프리스핀구매 해녀 10억", "프리스핀 구매 해녀 10억", "해녀 프리스핀 구매 10억", "프리스핀해녀 10억"))
   and q("무료스핀") == (None, N) and q("무료스핀 올인") == ("올인", N) and q("해녀 올인") == ("올인", "해녀 슬롯"), "무료 스핀 명령")
ok(all(q(t) == ("10억", "번개 프리스핀") for t in ("프리스핀 10억", "프리스핀구매 10억", "프리스핀 구매 10억", "번개 구매 10억")) and q("무료나눔") is None and q("무료 쿠폰") is None and q("해녀 1조") == ("1조", "해녀 슬롯"), "다른 말은 그대로")
g = random.Random(5); R = [P.free_spins(g) for _ in range(60000)]; T = [x["total"] / P.BUY for x in R]; full = sum(x["full"] for x in R)
rt = sum(T) / len(T); ok(1.42 < rt < 1.58, f"환수율 {rt:.3f} · 잭팟 1/{len(R) / full:.0f} · 잭팟 포함 최대 {rt + full / len(R) * P.FREE_POT:.3f} · 본전 이상 {100 * sum(t >= 1 for t in T) / len(T):.0f}% · 최대 {max(T):.0f}배")
for x in R[:5000]:
    seen = dict(x["vals"]); assert len(x["spins"]) == P.FREE and len(seen) == max(P.NEED, x["pearls"]) and x["bonus"]
    for new in x["rounds"]: assert not set(new) & set(seen); seen.update(new)
    assert x["full"] == (len(seen) == P.CELLS) and abs(x["total"] - sum(s["base"] for s in x["spins"]) - sum(seen.values()) - P.FULL * x["full"]) < .02
ok(True, "무료 스핀 규칙"); rf = P.free_spins
for want_full in (False, True):
    sd = next(s for s in range(9999) if rf(random.Random(s))["full"] == want_full); x = rf(random.Random(sd)); P.free_spins = lambda rng=None: rf(random.Random(sd))
    put(10**14); m = M(); b = P.pot(db, 5)
    async def f(): await G.handle(m, U, "무료스핀 10조"); await asyncio.sleep(80)
    asyncio.run(f()); d = pt() - 10**14; w = 10**13 * round(x["total"] * 100) // 5000 + (min(b + 2 * 10**11, 3 * 10**13) if want_full else 0) - 10**13
    ok(d == w and "진주 모으기" in m.cap and ("공동 잭팟!!" in m.cap) == want_full and len(m.cap) < 1000, f"무료 스핀 한 판 {d} {w}"); print(m.cap)
