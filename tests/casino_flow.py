"""드래곤타이거 · 하이로우 (텔레그램에 아무것도 안 보냄)."""
import asyncio, os, random, sqlite3, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import bot, games as G, hilo as H, news9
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
# --- 드래곤타이거 규칙
P = lambda t: (lambda r: r and (r[1], r[2], r[3]))(G.parse(t))
ok(P("드래곤 1조") == ("드래곤", "1조", "드래곤타이거") and P("용 1조")[0] == "드래곤" and P("호랑이 1조")[0] == "타이거" and P("타이거1조") == ("타이거", "1조", "드래곤타이거") and P("드타 타이 1조")[0] == "타이", "명령 읽기")
ok(P("타이 1조")[2] == "바카라" and P("플 1조")[2] == "바카라", "바카라 타이는 그대로")
random.seed(3); n = 200000; back = {k: sum(G.g_dragon(k)[0] for _ in range(n)) / n for k in ("드래곤", "타이거", "타이")}
ok(abs(back["드래곤"] - .9615) < .01 and abs(back["타이거"] - .9615) < .01 and abs(back["타이"] - .923) < .05, f"환수율 {back}")
async def play(t, m):
    r = await G.handle(m, U, t); await asyncio.sleep(12); return r
put(10**13); m = M(); r = asyncio.run(play("드래곤 1조", m)); d = pt() - 10**13
ok(r and d in (10**12, -10**12, -5 * 10**11) and "지갑" in m.cap and len(m.vid[0]) > 50000 and db.execute("SELECT length(v) FROM kv WHERE k='dtroad:5'").fetchone()[0] == 1, f"한 판 {d}"); print(m.cap)
asyncio.run(G.handle(M(), U, "드타")); ok("드래곤타이거" in said[-1], "사용법")
# --- 하이로우 규칙
for r in range(1, 14):
    for a in "hl":
        e = H.odds(r, a) * len(H.wins(r, a)) / 13
        assert .94 < e <= .9701 and H.odds(r, a) > 1, (r, a, e)
ok(H.wins(1, "l") == [1] and H.wins(13, "h") == [13] and 1 not in H.wins(1, "h") and 13 not in H.wins(13, "l") and H.wins(7, "h")[0] == 7, "어느 쪽이든 97% 이하 · 배수 1 넘음")
async def tap(m, act, gid, n, u=U):
    out = []
    async def ans(t=None, **k): out.append(t)
    await H.on_button(O(callback_query=O(data=f"hl:{act}:{gid}:{n}", from_user=u, message=m, answer=ans)), None); return out[-1] if out else None
async def flow():
    deck = []; H.draw = lambda: list(deck.pop(0))
    put(10**13); m = M(); deck[:] = [(5, "♥")]
    ok(await G.handle(m, U, "하이로우 1조") and pt() == 9 * 10**12 and len(m.kb.inline_keyboard) == 1, "시작하면 베팅 빠짐 · 처음엔 받기 없음")
    gid = H._all()[0][0]
    ok(await tap(m, "h", gid, 0, V) == "본인 게임만 누를 수 있어요 🙅" and H._load(gid)["n"] == 0, "남이 못 누름")
    ok(await tap(m, "c", gid, 0) and pt() == 9 * 10**12, "안 고르고 받기 안 됨")
    await G.handle(M(), U, "하이로우 1조"); ok("아직 안 끝난" in said[-1] and pt() == 9 * 10**12, "한 번에 한 판")
    deck[:] = [(9, "♠"), (9, "♦")]
    await asyncio.gather(tap(m, "h", gid, 0), tap(m, "h", gid, 0)); st = H._load(gid)
    ok(st["n"] == 1 and st["mult"] == H.odds(5, "h") == 1.4 and len(deck) == 1, "두 번 눌러도 한 번")
    await tap(m, "l", gid, 1); st = H._load(gid); ok(st["n"] == 2 and st["mult"] == 1.96 and len(m.kb.inline_keyboard) == 2 and "x" not in m.cap, "같은 숫자도 성공 · 배수 곱해짐")
    await asyncio.gather(tap(m, "c", gid, 2), tap(m, "c", gid, 2)); await asyncio.sleep(1.5)
    ok(pt() == 9 * 10**12 + 196 * 10**10 and not H._all() and "2번 연속 성공" in m.cap and not m.kb, "받기 한 번만"); print(m.cap)
    put(10**13); deck[:] = [(12, "♥"), (2, "♣")]; m = M(); await G.handle(m, U, "하이로우 1조"); gid = H._all()[0][0]; await tap(m, "h", gid, 0); await asyncio.sleep(1.5)
    ok(pt() == 9 * 10**12 and "실패" in m.cap and not H._all(), "틀리면 잃음"); print(m.cap)
    ok(await tap(m, "c", gid, 1) == "끝난 게임이에요" and pt() == 9 * 10**12, "끝난 뒤 못 누름")
    class B:
        async def edit_message_caption(s, **k): s.k = k
    b = B(); put(10**13); deck[:] = [(5, "♥"), (6, "♣")]; m = M(); await G.handle(m, U, "하이로우 1조"); gid = H._all()[0][0]; await tap(m, "h", gid, 0)
    await H.tick(O(bot=b)); ok(H._all() and pt() == 9 * 10**12, "2분 전엔 그대로")
    st = H._load(gid); st["t"] -= 200; H._save(gid, st); await H.tick(O(bot=b)); ok(pt() == 9 * 10**12 + 14 * 10**11 and not H._all() and b.k["message_id"] == 77, "시간 지나면 자동 받기")
    put(10**13); deck[:] = [(5, "♥")]; await G.handle(M(), U, "하이로우 올인"); gid, st = H._all()[0]; st["t"] -= 200; H._save(gid, st); await H.tick(O(bot=b)); ok(pt() == 10**13, "안 골랐으면 환불")
    put(9000 * 10**20); deck[:] = [(5, "♥"), (9, "♥")]; m = M(); await G.handle(m, U, "하이로우 올인"); await tap(m, "h", H._all()[0][0], 0); ok(pt() == 9999 * 10**20 and not H._all(), "지갑 한도에 닿으면 바로 받기")
    put(100); await G.handle(M(), U, "하이로우 1조"); ok("부족" in said[-1] and pt() == 100, "잔액 부족")
    class Bad(M):
        async def reply_animation(s, *a, **k): raise RuntimeError("x")
    put(10**13); deck[:] = [(5, "♥")]; await G.handle(Bad(), U, "하이로우 1조"); ok(pt() == 10**13 and not H._all(), "못 보내면 환불")
asyncio.run(flow())
