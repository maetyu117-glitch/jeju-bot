"""파티: 누른 사람끼리 나눠 갖기 (텔레그램에 아무것도 안 보냄)."""
import re, asyncio, os, random, sqlite3, sys, time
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
import party as Y
Y.setup()
us = [O(id=i, full_name=f"회원{i}", is_bot=False) for i in range(1, 60)]
pt = lambda i=1: db.execute("SELECT points FROM wallet WHERE user_id=?", (i,)).fetchone()[0]
total = lambda: db.execute("SELECT sum(points) FROM wallet").fetchone()[0]
class Bot:
    log = []; fail = False
    async def send_message(s, chat_id, text, **k):
        if s.fail: raise RuntimeError("x")
        s.log.append(("send", text, k)); return O(message_id=len(s.log))
    async def edit_message_text(s, **k): s.log.append(("edit", k["text"], k))
B = Bot(); C = O(bot=B)
class P(M):
    def get_bot(s): return B
run = asyncio.run
def cmd(t, u=us[0]): return run(Y.handle(P(), u, t))
def tap(d, u):
    a = []
    async def ans(t=None, **k): a.append(t)
    run(Y.on_button(O(callback_query=O(data=d, from_user=u, answer=ans)), C)); return a[0]
for u in us: G.balance(5, u)
db.execute("UPDATE wallet SET points=?", (10**16,)); T = total()
ok(cmd("5000조 파티") and pt() == 5 * 10**15 and "5,000,000,000,000,000원 파티" in B.log[-1][1] and "2분" in B.log[-1][1], "열면 지갑에서 빠짐"); print(B.log[-1][1])
ok(cmd("1조 파티") and "열어 둔" in said[-1] and pt() == 5 * 10**15, "한 사람이 두 개는 못 엶")
ok("받을 수 없" in tap("pt:in:1", us[0]) and "참여했" in tap("pt:in:1", us[1]) and "이미" in tap("pt:in:1", us[1]), "연 사람 안 됨 · 두 번 안 됨")
ok("연 사람만" in tap("pt:end:1", us[1]), "바로 나누기는 연 사람만")
for u in us[2:7]: tap("pt:in:1", u)
n0 = len([1 for x in B.log if x[0] == "edit"]); ok(n0 <= 1, "몰려도 글은 몇 초에 한 번만 고침"); Y._shown[1] = (0, 0); run(Y.tick(C)); ok("6명" in B.log[-1][1], "인원 맞춤"); print(B.log[-1][1])
db.execute("UPDATE party SET ends=0"); ok("끝났" in tap("pt:in:1", us[20]), "시간 지나면 못 누름"); run(Y.tick(C)); run(Y.tick(C))
a = [pt(i) - 10**16 for i in range(2, 8)]; ok(sum(a) == 5 * 10**15 and max(a) - min(a) <= 1 and total() == T and pt(21) == 10**16, f"똑같이 나눔 {a}"); print(B.log[-1][1]); print(B.log[-2][1])
ok("끝난" in tap("pt:in:1", us[9]) and Y.settle(1) is None, "두 번 안 나눔")
ok(cmd("파티 3억 5분") and abs(Y._get(2)[6] - time.time() - 300) < 2, "시간 정하기"); db.execute("UPDATE party SET ends=0"); run(Y.tick(C)); ok(total() == T and pt() == 5 * 10**15 and "돌려" in B.log[-1][1], "아무도 없으면 돌려줌")
ok(cmd("올인 파티") and pt() == 0 and "아직" in tap("pt:end:3", us[0]), "올인"); [tap("pt:in:3", u) for u in us[1:51]]; tap("pt:end:3", us[0]); ok(total() == T and len(B.log[-1][1]) < 4096 and "50명" in B.log[-1][1] and len(B.log[-1][1]) < 4000, f"바로 나누기 50명 {len(B.log[-1][1])}자")
ok(cmd("5조 파티") and "부족" in said[-1] and cmd("1000 파티") and "부터" in said[-1] and total() == T, "잔액 부족 · 너무 작음")
B.fail = True; ok(cmd("1억 파티", us[1]) and total() == T and "돌려" in said[-1], "글을 못 올리면 돌려줌"); B.fail = False
ok(cmd("파티") and not cmd("생일파티") and not cmd("파티하자") and not cmd("대결 1조"), "다른 말은 그대로"); print(said[-1])
import inspect, typo; ok("party.handle" in inspect.getsource(bot.run_command), "명령 연결")
ok(len(re.sub("<[^>]+>", "", G.GAME_HELP).encode("utf-16-le")) // 2 < 4096, "도움말 길이")
