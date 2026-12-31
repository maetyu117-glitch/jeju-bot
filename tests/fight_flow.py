"""격투 베팅을 DB 사본에서 시험 (방에 안 보냄)."""
import asyncio, os, re, sqlite3, sys, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
import bot as B, games as G, fight as X, shop, fx_fight, news9
G.WALLET_MAX = 9999 * 10**20  # 계산 자체를 보려고 큰 금액 그대로 씀
db = __import__("bigdb").connect(":memory:", check_same_thread=False); sqlite3.connect(os.path.join(ROOT, "jeju.db")).backup(db)
out, caps = [], []
class U:
    is_bot = False
    def __init__(s, i, n): s.id, s.full_name = i, n
A, C, O = U(1, "하나 <b>"), U(2, "둘 🍊 아주아주아주긴이름입니다"), U(99, "방장")
class M:
    chat_id = B.GROUP_ID; message_id = 5; reply_to_message = None
    async def reply_photo(s, *a, **k): out.append(k["caption"]); return s
class Bot:
    async def send_video(s, c, a, **k): out.append("[영상]" + k["caption"]); return M()
    async def edit_message_caption(s, caption, **k): caps.append(caption)
    async def edit_message_text(s, t, **k): caps.append(t)
    async def send_message(s, c, t, **k): out.append(t)
    async def send_chat_action(s, *a): pass
bot = Bot()
async def say(m, t, *a, **k): out.append(t); return M()
G.setup(db, say, B.mention, B.prem); shop.init(db); news9.setup(1); X.setup(99)
fx_fight.video = lambda *a: b"x"; fx_fight.poster = lambda *a: b"x"; fx_fight.reveal = lambda e: .3; G.REVEAL_LAG = 0; X.GAP = 0
def pts(u): return G.balance(B.GROUP_ID, u)
def setp(u, v): pts(u); db.execute("UPDATE wallet SET points=? WHERE user_id=? AND chat_id=?", (v, u.id, B.GROUP_ID))
async def cmd(u, t): n = len(out); r = await X.handle(M(), u, t, bot); return r, re.sub("<[^>]+>", "", " | ".join(out[n:])).replace("\n", " / ")
bad = 0
def ok(n, c, more=""):
    global bad; bad += not c; print("OK " if c else "!!!", n, more)
async def main():
    for t, w in (("홍 1억", ("A", "1억")), ("1억 청", ("B", "1억")), ("홍 KO 1조", ("A+KO", "1조")), ("청서브미션 올인", ("B+SUB", "올인")), ("판정", ("DEC", None)), ("ko 1경 5000조", ("KO", "1경5000조")),
                 ("홍콩", None), ("청소", None), ("판정승", ("DEC", None)), ("1억 홍 2억", None), ("홀 1억", None), ("1억", None), ("서비스", None)):
        ok("읽기 " + t, X.parse(t) == w, str(X.parse(t)))
    E = 10**16
    ok("경기 없을 때 말은 지나감", not (await cmd(A, "홍"))[0]); print((await cmd(A, "홍 1억"))[1])
    X.BET_TIME = 1.0; setp(A, 10 * E); setp(C, 5 * E)
    print((await cmd(A, "격투"))[1]); print((await cmd(C, "격투"))[1])
    for u, t in ((A, "홍 1경"), (A, "홍 1경"), (A, "KO 2경"), (C, "청 올인"), (C, "청 1억"), (A, "청 KO 1경"), (A, "홍 100경")): print("  ", t, "→", (await cmd(u, t))[1])
    ok("베팅만큼 빠짐", pts(A) == 5 * E and pts(C) == 0)
    f = X._row("1=1"); full = X.post(f); ok("설명글 길이", len(re.sub("<[^>]+>", "", full)) < 1000, str(len(re.sub("<[^>]+>", "", full)))); print(re.sub("<[^>]+>", "", full))
    await asyncio.sleep(1.15); f = X._row("1=1"); ok("영상 중에는 지갑 그대로", f["state"] == "drawn" and pts(A) == 5 * E); print((await cmd(C, "홍 1억"))[1])
    await asyncio.sleep(.6); f = X._row("1=1"); want = {A: 5 * E, C: 0}
    for u, p, a in ((A, "A", 2 * E), (A, "KO", 2 * E), (A, "B+KO", E), (C, "B", 5 * E)):
        if X.hit(p, f["win"], f["how"]): want[u] += a * X.odds(p, f["pa"]) // 100
    ok("정산", f["state"] == "done" and all(pts(u) == v for u, v in want.items()), f"{f['win']} {f['how']}"); print(re.sub("<[^>]+>", "", caps[-1]))
    ok("두 번 정산 안 됨", X.settle(dict(f, state="drawn")) is None and pts(A) == want[A]); ok("교대 표시 지워짐", not db.execute("SELECT 1 FROM kv WHERE k LIKE 'fight:%'").fetchone())
    n = len(out); await cmd(A, "격투"); await asyncio.sleep(1.3); ok("아무도 안 걸면 취소", X._row("1=1")["state"] == "void", re.sub("<[^>]+>", "", caps[-1])[-60:])
    setp(A, 3 * E); await cmd(A, "격투"); await cmd(A, "홍 올인"); print((await cmd(A, "격투취소"))); print(await cmd(O, "격투취소")); ok("취소 환불", pts(A) == 3 * E); await asyncio.sleep(1.2); ok("취소 뒤 진행 안 됨", X._row("1=1")["state"] == "void" and pts(A) == 3 * E)
    # 재시작: 돌던 일을 끊고 이어서
    for stage in ("bet", "drawn"):
        setp(A, 3 * E); await cmd(A, "격투"); await cmd(A, "홍 1경")
        if stage == "drawn": await asyncio.sleep(1.1)
        for t in list(X._tasks): t.cancel()
        await asyncio.sleep(.01); f = X._row("1=1"); assert f["state"] == stage, f; X.resume(bot); await asyncio.sleep(1.6); f = X._row("1=1")
        ok("재시작 " + stage, f["state"] == "done" and pts(A) == 2 * E + (E * X.odds("A", f["pa"]) // 100 if f["win"] == 0 else 0))
    def boom(*a): raise RuntimeError("시험")
    fx_fight.video = boom; fx_fight.poster = boom; setp(A, 3 * E); await cmd(A, "격투"); await cmd(A, "홍 1경"); await asyncio.sleep(1.4); ok("영상이 안 돼도 글로 정산", X._row("1=1")["state"] == "done" and "승리" in out[-1])
    setp(A, G.WALLET_MAX); await cmd(A, "격투"); await cmd(A, "홍 KO 올인"); await asyncio.sleep(1.4); ok("900경 올인도 안 멈춤", X._row("1=1")["state"] == "done" and 0 <= pts(A) <= G.WALLET_MAX)
    # 뽑힌 비율과 돌려주는 비율
    N, W, H = 20000, 0, {}
    for _ in range(N):
        f = dict(id=-1, chat=0, pa=62, state="bet"); db.execute("INSERT OR REPLACE INTO fight(id, chat_id, a, b, pa, state) VALUES(-1,0,'','',62,'bet')"); X.draw(f); W += f["win"] == 0; H[f["how"]] = H.get(f["how"], 0) + 1
    ok("확률", abs(W / N - .62) < .015 and all(abs(H[k] / N - p) < .015 for k, p in X.P_WAY.items()), f"{W / N:.3f} {H}")
    ok("환수율 95%", all(.93 < X.chance(p, pa) * X.odds(p, pa) / 100 <= .9501 for pa in range(28, 73) for p in ("A", "B", "KO", "SUB", "DEC", "A+KO", "B+SUB", "A+DEC")))
    print("문제", bad)
asyncio.run(main())
