"""연승 업적·연승/연패 이벤트·잭팟: 세는 법, 상금 한 번만, 결과 공개 뒤에 올림, 명령."""
import asyncio, os, sqlite3, sys, time, json, re
from types import SimpleNamespace as N
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
import bot as B, games as G, news9, wins as X, fx_medal as F, duel, typo, logging
logging.disable(logging.CRITICAL)
db = __import__("bigdb").connect(":memory:", check_same_thread=False); sqlite3.connect(os.path.join(ROOT, "jeju.db")).backup(db)
G.setup(db, None, B.mention, B.prem); news9.setup(1)
db.execute("DROP TABLE IF EXISTS wins"); db.execute("DROP TABLE IF EXISTS feats"); db.execute("DELETE FROM kv WHERE k LIKE 'reveal:%'"); X.setup()
said, sent, pics, bad, 경, 해 = [], [], [], [], X.경, X.해
def ok(c, n):
    print("OK " if c else "!!!", n)
    if not c: bad.append(n)
async def say(m, t, **k): said.append(t)
G.say = say
C = -7
def u(i): return N(id=i, full_name=f"회원번호{i}", is_bot=False)
def bal(i): return G.balance(C, u(i))
def play(i, g, r, bet=10**8, **k): news9.note(C, i, "game", g, {"w": bet, "l": -bet, "t": 0}.get(r, r), bet=bet, **k)
def cur(i, g): return db.execute("SELECT cur, best, cold FROM wins WHERE chat_id=? AND user_id=? AND game=?", (C, i, g)).fetchone()
class Never:
    def randrange(self, n): return 1
class Always:
    def randrange(self, n): return 0
X.rng = Never()
async def photo(b, **k): pics.append(k)
msg = N(chat_id=C, chat=N(id=C), reply_photo=photo)
class Bot:
    async def send_animation(self, c, v, **k): sent.append(k["caption"])
    async def send_message(self, c, t, **k): sent.append("TEXT" + t)
ctx = N(bot=Bot())
async def tick(n=1.6):
    await X.tick(ctx); await asyncio.sleep(.05)
async def main():
    for i in range(1, 30): bal(i)
    b = bal(1)
    for r in "wwtw": play(1, "바카라", r)
    ok(cur(1, "바카라")[0] == 3 and bal(1) - b == 10 * 경, "무승부는 안 끊김, 3연승 메달 10경")
    ok("바카라 3연승 중" in X.line(C, 1, "8바카라") and "5연승이면" in X.line(C, 1, "바카라") and "잭팟" in X.line(C, 1, "바카라"), "결과 밑 줄")
    b = bal(1); play(1, "바카라", "w"); play(1, "바카라", "w")
    ok(bal(1) - b == 150 * 경, "5연승: 메달 100경 + 이벤트 50경")
    play(1, "바카라", "l"); ok(cur(1, "바카라") == (0, 5, 1), "지면 끊김, 최고는 남음")
    b = bal(1)
    for r in "wwwww": play(1, "바카라", r)
    ok(bal(1) == b, "같은 날 다시 5연승은 상금 없음")
    d = X.today; X.today = lambda: "2099-01-01"; play(1, "바카라", "l"); b = bal(1)
    for r in "wwwww": play(1, "바카라", r)
    ok(bal(1) - b == 50 * 경, "다음 날은 이벤트 상금만 다시"); X.today = d
    for r in "ww": play(2, "하이로우", r)
    play(2, "하이로우", 3 * 10**7); ok(cur(2, "하이로우")[0] == 2, "조금 번 판은 안 셈")
    play(2, "하이로우", "w", bet=1000); ok(cur(2, "하이로우")[0] == 2, "작게 건 판은 안 셈")
    b = bal(3)
    for _ in range(5): play(3, "홀짝", "l")
    ok(bal(3) - b == 30 * 경 and "홀짝 5연패" in X.line(C, 3, "홀짝"), "5연패 위로금")
    for _ in range(10): play(3, "홀짝", "l")
    ok(bal(3) - b == (30 + 300 + 3000) * 경 + 10 * 해, "15연패까지 위로금 합")
    n = X.pot(C); b = bal(20)
    async def none(*a, **k): return None
    def lose(q):
        def m(*a): raise RuntimeError("test")
        m.key = "P"; return 0, "x", m
    for g, p in (("바카라", "타이"), ("8바카라", "플"), ("8바카라", "플페어"), ("드래곤타이거", "타이")):
        for _ in range(16): G._last_play.clear(); G.add_points(C, 20, 10**9); await G.play(N(chat_id=C, reply_text=none, reply_video=none), u(20), (lose, p, "1억", g))
    ok(not cur(20, "바카라") and not cur(20, "드래곤타이거") and bal(20) - b == 64 * (10**9 - 10**8) and X.pot(C) == n + 48 * 10**6, "타이·페어·8바카라만 걸면 연패 안 쌓임, 위로금 없음")
    G._last_play.clear(); G.add_points(C, 21, 10**9); await G.play(N(chat_id=C, reply_text=none, reply_video=none), u(21), (lose, "플", "1억", "바카라")); ok(cur(21, "바카라")[2] == 1, "플은 셈")
    play(22, "바카라", "l"); play(22, "바카라", "l"); play(22, "바카라", 10**7); ok(cur(22, "바카라")[2] == 0, "조금 이겨도 연패는 끝")
    b = bal(4)
    for _ in range(7): play(4, "블랙잭", "l")
    ok(bal(4) == b, "블랙잭 연패는 위로금 없음")
    b = bal(5)
    for foe in (6, 6, 6, 7, 6): news9.note(C, 5, "duel", "주사위", 10**8, foe, bet=10**8)
    ok(cur(5, "대결")[0] == 2 and cur(6, "대결")[2] == 4 and bal(5) == b, "대결: 같은 상대는 한 번만")
    news9.note(C, 5, "duel", "주사위", 10**8, 8, bet=10**8); ok(bal(5) - b == 10 * 경, "세 사람 이기면 3연승")
    b = bal(9)
    for _ in range(25): play(9, "드래곤타이거", "w")
    ok(bal(9) - b == sum(a for _, a in X.TIER.values()) and cur(9, "드래곤타이거")[0] == 25, "20연승까지 메달 합 (이벤트 없음)")
    # 잭팟
    p = X.pot(C); play(10, "바카라", "l", bet=해); ok(X.pot(C) - p == 해 // 100, "잭팟 1% 쌓임")
    p = X.pot(C); play(10, "블랙잭", "w", bet=해); play(10, "바카라", "w", bet=1000); ok(X.pot(C) == p, "다른 게임·작은 판은 안 쌓임")
    X.rng = Always(); b = bal(11); play(11, "홀짝", "l", bet=10**8); ok(bal(11) - b == p + 10**6 and X.pot(C) == X.POT_SEED, "잭팟 전부 지급, 다시 시작"); X.rng = Never()
    X.pot(C, X.POT_MAX - 1); play(10, "바카라", "l", bet=1000 * 해); ok(X.pot(C) == X.POT_MAX, "잭팟 상한")
    h = 0; rng = __import__("random").Random(5)
    for _ in range(60000): h += rng.randrange(X.ODDS) == 0
    ok(150 < h < 250, "확률 1/300")
    # 올리는 때
    db.execute("UPDATE feats SET posted=1"); X._seen.clear()
    for r in "www": play(12, "바카라", r)
    await tick(); ok(not sent, "결과 전에는 안 올림")
    G._reveal_save(C, 501, f"x {G.mention(u(12))}", time.time() + 9); await tick(); await tick(); ok(not sent, "결과 대기 중에는 안 올림")
    G._reveal_save(C, 502, f"x {G.mention(u(12))}", time.time() + 20); G._reveal_done(C, 501); await tick()
    for _ in range(60):
        if sent: break
        await asyncio.sleep(.2)
    ok(len(sent) == 1 and "바카라 3연승" in sent[0] and "불붙은 손" in sent[0], "그 판이 공개되면 올림 (다음 판과 상관없이)")
    await tick(); ok(len(sent) == 1, "한 번만")
    db.execute("DELETE FROM kv WHERE k LIKE 'reveal:%'"); sent.clear()
    for r in "wwwww": play(13, "격투", r, shown=True)
    for r in "lllll": play(14, "바카라", r, shown=True)
    X.rng = Always(); play(15, "바카라", "w", shown=True); X.rng = Never()
    for r in "wwwww": play(16, "홀짝", r, shown=True)
    db.execute("UPDATE feats SET posted=1 WHERE tier=3")
    await tick()
    for _ in range(100):
        if len(sent) == 4: break
        await asyncio.sleep(.2)
    t = "\n---\n".join(re.sub("<[^>]+>", "", s) for s in sent); print(t)
    ok(len(sent) == 4 and "5연패 위로금" in t and "잭팟이 터졌다" in t and "메달 상금 +100경" in t and "+150경" in t and "TEXT" not in t, "네 가지 축하 글 (같은 단계는 한 글로)")
    X._seen.clear(); sent.clear()
    for r in "www": play(17, "블랙잭", r)
    db.execute("UPDATE feats SET ts=ts-60 WHERE posted=0"); X._seen.clear(); await tick(); await asyncio.sleep(4); ok(len(sent) == 1, "재시작돼도 올림")
    for c, w in (("연승왕", "드래곤타이거 25연승"), ("연승이벤트", "15연패"), ("연패 이벤트", "위로금"), ("잭팟이벤트", "300분의 1"), ("업적상금", "신의 손")):
        ok(await X.handle(msg, u(1), c) and w in re.sub("<[^>]+>", "", said[-1]), "." + c)
        print(re.sub("<[^>]+>", "", said[-1]), "\n")
    ok("최근 당첨" in X.pot_text(C), "최근 당첨")
    for c in ("업적", "메달", "연승"): n = len(pics); ok(await X.handle(msg, u(1), c) and len(pics) == n + 1, "." + c)
    ok(len(re.sub("<[^>]+>", "", pics[-1]["caption"])) < 1000 and "메달 2개" in re.sub("<[^>]+>", "", pics[-1]["caption"]), "메달판 글")
    ok(not await X.handle(msg, u(1), "안녕") and not await X.handle(msg, u(1), "잭팟"), "다른 말·해녀 잭팟은 그대로")
    ok(typo.fix("연승이밴트")[0][0] == "연승이벤트", "오타")
    print("끝 실패", len(bad))
asyncio.run(main())
