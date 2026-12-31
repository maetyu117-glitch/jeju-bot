"""1:1 대결을 DB 사본에서 시험 (방에 안 보냄)."""
import asyncio, os, re, sqlite3, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
import bot as B, games as G, duel, shop, fx_duel
G.WALLET_MAX = 9999 * 10**20  # 계산 자체를 보려고 큰 금액 그대로 씀
db = __import__("bigdb").connect(":memory:", check_same_thread=False); sqlite3.connect(os.path.join(ROOT, "jeju.db")).backup(db)
kb, last, ans, vids = [None], [""], [""], [0]
fake = "--video" not in sys.argv
import fx_dice
class V(bytes): reveal = 0
if fake: fx_duel.video = lambda *a: b"x"
_dv = fx_dice.duel_video
fx_dice.duel_video = (lambda *a: V(b"x")) if fake else (lambda *a: V(_dv(*a)))
class U:
    is_bot = False
    def __init__(s, i, n): s.id, s.full_name = i, n
P, F, X = U(1, "하나"), U(2, "둘 🍊"), U(3, "구경")
class M:
    chat_id = B.GROUP_ID; message_id = 5; reply_to_message = None
    async def edit_text(s, t, **k): last[0] = t; kb[0] = None
    async def reply_animation(s, *a, **k): vids[0] += 1; return s
    reply_video = reply_animation
    async def edit_caption(s, t, **k): last[0] = t
async def say(m, t, *a, reply_markup=None, **k): last[0] = t; kb[0] = reply_markup; return M()
G.setup(db, say, B.mention, B.prem); shop.init(db); G.REVEAL_LAG = 0; fx_duel.REVEAL = 0
import news9; news9.setup(1)
class Q:
    message = M()
    def __init__(s, u, d): s.from_user, s.data = u, d
    async def answer(s, t="", **k): ans[0] = t
async def tap(u, act, data=None):
    class UP: callback_query = Q(u, data or next(b.callback_data for b in kb[0].inline_keyboard[0] if b.callback_data[3] == act))
    ans[0] = ""; await duel.on_button(UP(), None); await asyncio.sleep(.02)
def pts(): return tuple(db.execute("SELECT points FROM wallet WHERE user_id=? AND chat_id=?", (i, B.GROUP_ID)).fetchone()[0] for i in (1, 2))
def setp(a, b):
    for u, v in ((P, a), (F, b)): G.balance(B.GROUP_ID, u); db.execute("UPDATE wallet SET points=? WHERE user_id=?", (v, u.id))
async def ask(t, foe=F):
    m = M()
    if foe: m.reply_to_message = M(); m.reply_to_message.from_user = foe
    kb[0] = None; assert await G.handle(m, P, t), t
def ok(n, c): print("OK " if c else "!!!", n, "|", re.sub("<[^>]+>", "", last[0]).replace("\n", " / ")[:150], "|", ans[0])
async def main():
    J = 10**12
    for t, a in (("대결 1조", J), ("1조 대결", J), ("대결1조", J), ("대결 카드 1경 5000조", 15000 * J), ("카드 대결 5만", 50000), ("대결 올인", 30000 * J), ("대결 1000", 1000)):
        setp(40000 * J, 30000 * J); await ask(t); await tap(F, "y"); p = pts()
        ok(t, sum(p) == 70000 * J and abs(p[0] - 40000 * J) == a)
    setp(5 * J, 5 * J)
    await ask("대결", F); ok("금액 없음", kb[0] is None)
    await ask("대결 1조", None); ok("답장 없음", kb[0] is None)
    await ask("대결 1조", P); ok("자기 자신", kb[0] is None)
    await ask("대결 6조"); ok("내 돈 부족", kb[0] is None)
    setp(9 * J, 5 * J); await ask("대결 6조"); ok("상대 돈 부족", kb[0] is None)
    await ask("대결 1조"); await tap(X, "y"); ok("구경꾼 수락", pts() == (9 * J, 5 * J)); await tap(P, "y"); ok("신청자가 수락", pts() == (9 * J, 5 * J)); await tap(X, "n"); ok("구경꾼 거절", kb[0])
    k = kb[0]; await ask("대결 1조"); ok("두 번 신청", kb[0] is None); kb[0] = k
    data = k.inline_keyboard[0][0].callback_data
    setp(0, 5 * J); await tap(F, "y"); ok("그새 신청자 돈 없음", pts() == (0, 5 * J))
    setp(9 * J, 5 * J); await ask("대결 5조"); data = kb[0].inline_keyboard[0][0].callback_data; await tap(F, "n"); ok("거절", pts() == (9 * J, 5 * J)); await tap(F, "y", data); ok("거절 뒤 수락", pts() == (9 * J, 5 * J))
    await ask("대결 5조"); data = kb[0].inline_keyboard[0][0].callback_data; v = vids[0]; await asyncio.gather(tap(F, "y", data), tap(F, "y", data)); ok("동시에 두 번 수락", vids[0] == v + 1 and abs(pts()[0] - 9 * J) == 5 * J)
    setp(9 * J, 5 * J); await ask("대결 5조"); data = kb[0].inline_keyboard[0][0].callback_data; db.execute("UPDATE kv SET v=json_set(v,'$.t',0) WHERE k LIKE 'duel:%'"); await tap(F, "y", data); ok("시간 지남", pts() == (9 * J, 5 * J))
    duel.WAIT = .1; await ask("대결 1조"); await asyncio.sleep(.2); ok("자동 취소", "사라졌" in last[0])
    for g in ("주사위", "카드"): n = 100000; print(g, "신청자 승률 %.2f%%" % (sum(duel.roll(g)[2] for _ in range(n)) / n * 100))
    print("남은 신청", db.execute("SELECT count(*) FROM kv WHERE k LIKE 'duel:%'").fetchone()[0])
asyncio.run(main())
