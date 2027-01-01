"""제주 일터 (텔레그램에 아무것도 안 보냄)."""
import asyncio, os, random, sqlite3, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import bot, games as G, salary as S, work as W, typo
G.WALLET_MAX = 9999 * 10**20  # 계산 자체를 보려고 큰 금액 그대로 씀
bad = []
def ok(c, n): print("OK " if c else "!!!", n); c or bad.append(n)
G.db = db = __import__("bigdb").connect(":memory:"); bot.db = db
for (q,) in sqlite3.connect(f"file:{bot.BASE}/jeju.db?mode=ro", uri=True).execute("SELECT sql FROM sqlite_master WHERE type='table' AND sql NOT NULL AND name NOT LIKE 'sqlite%' AND name NOT IN ('work','work_gear')"): db.execute(q)
W.setup(); W.setup(); said, clips = [], []
async def say(m, t, **k): said.append((t, k))
async def clip(m, key, fn, a, t, **k): said.append((t, k)); clips.append((fn, a))
import shop
async def snd(m, v): said.append((v[1], {})); v[0][0](*v[0][1])
shop._send = snd
G.say, G.clip = say, clip; G.mention = bot.mention
class O:
    def __init__(s, **k): s.__dict__.update(k)
U, V = O(id=2, full_name="가나", is_bot=False), O(id=3, full_name="다라", is_bot=False); M = O(chat_id=5)
h = lambda c, u=U: asyncio.run(W.handle(M, u, c)); pt = lambda u=U: G.balance(5, u)
def reset(): db.execute("UPDATE work SET last=0")
pay = S.JOBS[0][1]
for j, (_e, _w, t) in W.JOBS.items():
    w = sum(x[3] for x in t); ev = sum(x[2] * x[3] for x in t) / w
    print(f"    {j}: 평균 월급의 {ev / 100:.2f}% · 꽝 {sum(x[3] for x in t if not x[2]) / w:.0%}"); ok(30 < ev < 60 and t[-1][2] >= 3000, f"{j} 버는 양")
for j in W.JOBS:
    b, n = pt(), len(said); ok(h(j) and len(said) == n + 1, f".{j}"); got = pt() - b
    ok(got == W.worth(5, 2, next(x[2] for x in W.JOBS[j][2] if x[0] == clips[-1][1][2 if j != "낚시" else 1])), f"{j} 받은 돈이 맞음"); b = pt(); h(j); ok(pt() == b and "뒤에" in said[-1][0], f"{j} 바로 또 하면 안 줌")
b = pt(V); h("물질", V); ok("뒤에" not in said[-1][0], "다른 사람은 따로")
real = random.choices
random.choices = lambda t, w=None, **k: [t[-1]]
reset(); b = pt(); h("해녀"); ok(pt() - b == pay * 3 and "대박" in said[-1][0] and "진주" in said[-1][0], "진주 대박"); print(said[-1][0])
random.choices = real
db.execute("UPDATE wallet SET points=? WHERE user_id=2", (150000,)); h("장비"); ok("목장갑" in said[-1][0], "장비 보기")
h("장비업"); ok(W.gear(5, 2) == 1 and pt() == 50000, "장비 사기"); h("장비업"); ok(W.gear(5, 2) == 1 and pt() == 50000 and "더 모아" in said[-1][0], "돈 모자라면 안 삼")
ok(W.worth(5, 2, 100) == pay * 12 // 100, "장비 +20%")
db.execute("UPDATE wallet SET points=? WHERE user_id=2", (G.WALLET_MAX,)); h("장비업"); ok(clips[-1][0].__name__ == "upgrade" and "장만" in said[-1][0], "새 장비 영상"); [h("장비업") for _ in range(11)]; ok(W.gear(5, 2) == 10 and "제일 좋은" in said[-1][0], "끝까지 올리면 멈춤")
bot.get_user(5, U); db.execute("UPDATE users SET xp=99900"); db.execute("UPDATE wallet SET points=? WHERE user_id=2", (G.WALLET_MAX,)); db.execute("UPDATE work SET earned=?", (G.WALLET_MAX,)); reset()
for j in W.JOBS: h(j)
ok(pt() == G.WALLET_MAX, "지갑이 가득 차도 안 멈춤"); h("일꾼순위"); ok("가나" in said[-1][0], "순위"); print(said[-1][0])
h("일터"); ok(all(j in said[-1][0] for j in W.JOBS) and said[-1][1].get("reply_markup"), "일터 안내"); print(said[-1][0])
data = [b.callback_data for r in said[-1][1]["reply_markup"].inline_keyboard for b in r]; ok(all(d[2:] in bot.KEYWORDS for d in data), "버튼이 다 이어짐")
ok(h("귤 따기") and not h("안녕"), "띄어 써도 됨"); print("    오타:", [(w, typo.fix(w)) for w in ("물잘", "귤따긱", "고사라", "낙시", "일타")])
h("장비"); ok("제일 좋은" in said[-1][0], "끝 단계 장비 보기"); import time
db.execute("UPDATE work SET last=?", (time.time() - 151,)); ok(not W.left(5, 2, "물질"), "제일 좋은 장비는 2분 30초"); db.execute("UPDATE work_gear SET lv=5"); ok(W.left(5, 2, "물질") in (149, 150), "용왕은 5분 그대로")
reset(); h("물질"); ok("용왕의 도구 <b>+100%" in said[-1][0] and clips[-1][1][-1] == 5, "일할 때 장비 보임"); print(said[-1][0])
for j in ("낚시", "물질"):
    db.execute("UPDATE work SET last=0"); h(j); f, a = clips[-1]; open(f"/private/tmp/claude-501/s/779565525304/scratchpad/w_{j}.mp4", "wb").write(f(*a)) if os.environ.get("SHOW") else None
print("문제", len(bad), bad)
