"""레벨 월급 (텔레그램에 아무것도 안 보냄)."""
import asyncio, datetime as dt, os, sqlite3, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import bot, games as G, salary as S, shop, loan
ok = lambda c, n: print("OK " if c else "!!!", n)
old = G.db; G.db = db = __import__("bigdb").connect(":memory:"); bot.db = db
for (q,) in sqlite3.connect(f"file:{bot.BASE}/jeju.db?mode=ro", uri=True).execute("SELECT sql FROM sqlite_master WHERE type='table' AND sql NOT NULL AND name NOT LIKE 'sqlite%' AND name NOT IN ('salary')"): db.execute(q)
S.setup(); said, clips = [], []
async def say(m, t, **k): said.append(t)
async def clip(m, key, fn, a, t, *z, **k): said.append(t); clips.append((fn, a))
G.say, G.clip = say, clip; G.prem_fn = lambda t: t; G.mention = bot.mention
class O:
    def __init__(s, **k): s.__dict__.update(k)
async def send(t, **k): said.append(t)
U = O(id=2, full_name="가나", is_bot=False); M = O(chat_id=5, chat=O(send_message=send))
cmd = lambda c: asyncio.run(S.handle(M, U, c)); pt = lambda: G.balance(5, U)
def xp(n): bot.get_user(5, U); db.execute("UPDATE users SET xp=?", (n,))
xp(0); b = pt(); ok(cmd("월급") and "10번" in said[-1] and pt() == b, "채팅 10번 전엔 안 줌")
db.execute("INSERT INTO talk VALUES(?,5,2,'가나',10)", (S.today().isoformat(),)); cmd("월급"); ok(pt() - b == 10**10 and "백수" in said[-1], "1레벨 100억"); b = pt(); cmd("월급"); ok(pt() == b and "이미" in said[-1], "하루 한 번")
xp(950); d = S.today(); b = pt()
r = [S.take(5, 2, d + dt.timedelta(days=i)) for i in range(1, 9)]; ok([x[1] for x in r] == list(range(2, 10)) and [x[0] // 10**16 for x in r] == [1, 1, 1, 1, 1, 2, 1, 1], "10레벨 1경 · 7일째 2배")
ok(S.take(5, 2, d + dt.timedelta(days=20))[1] == 1, "빠지면 연속 끊김")
for lv, (n, p, bk, rt) in enumerate(S.JOBS, 1): assert S.job(lv)[0] == n
ok(all(a[1] < b[1] and a[2] < b[2] and a[3] <= b[3] for a, b in zip(S.JOBS, S.JOBS[1:])) and S.job(14)[0] == "제주 재벌" and S.job(0)[0] == "백수", "레벨이 높을수록 많음")
xp(199); b = pt(); asyncio.run(bot.add_xp(M, U, 2)); ok(pt() - b == 3 * 10 * 10**12 and "해녀" in said[-1] and "30조" in said[-1], "3레벨 되면 30조 보너스"); print(said[-1])
b, k = pt(), len(said); asyncio.run(bot.add_xp(M, U, 2)); ok(pt() == b and len(said) == k, "레벨 안 오르면 없음")
e = next(n for n in shop.ORDER if shop.ITEMS[n]["estate"])
def rent(x):
    xp(x); db.execute("DELETE FROM assets"); db.execute("INSERT INTO assets VALUES(5,2,?,1,?)", (e, time.time() - 7200)); b = pt(); t = shop.do_rent(5, U); return pt() - b, t
a, c, f = rent(0), rent(450), rent(950); ok(abs(c[0] / a[0] - 1.2) < .01 and abs(f[0] / a[0] - 1.5) < .01 and "+20%" in c[1] and "%" not in a[1], "월세 +20% · +50%"); print(c[1])
xp(450); cmd("월급표"); ok("👉 <b>Lv.5" in said[-1], "월급표"); print(said[-1]); ok(S.bank_limit(5, 2) == 1000 * 10**12, "은행 한도")
asyncio.run(bot.do_myinfo(M, U)) if False else None
ok(not cmd("월세") and not cmd("출석"), "다른 명령과 안 겹침"); fn, a = clips[0]; v = fn(*a); ok(len(v) > 50000, "월급봉투 영상"); open("/private/tmp/claude-501/s/779565525304/scratchpad/sal.mp4", "wb").write(v)
