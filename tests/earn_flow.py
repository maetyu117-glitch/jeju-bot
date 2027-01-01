"""미션 · 돈벼락 · 배달 · 가게 · 은행 털기 (텔레그램에 아무것도 안 보냄)."""
import asyncio, os, random, sqlite3, sys, time, datetime as dt
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import bot, games as G, mission as MI, rain as R, delivery as D, store as S, heist as X, news9, talk, work, wins, shop, fx_earn, typo
bad = []
def ok(c, n): print("OK " if c else "!!!", n); c or bad.append(n)
G.db = db = __import__("bigdb").connect(":memory:"); bot.db = db
mine = {"mission_cnt", "mission_done", "rain", "rain_pick", "delivery", "store", "heist", "heist_crew"}
for n, q in sqlite3.connect(f"file:{bot.BASE}/jeju.db?mode=ro", uri=True).execute("SELECT name, sql FROM sqlite_master WHERE type='table' AND sql NOT NULL AND name NOT LIKE 'sqlite%'"): n in mine or db.execute(q)
for _ in 1, 2: MI.setup(); R.setup(9); D.setup(9); S.setup(); X.setup(); __import__("comp").setup()
class O:
    def __init__(s, **k): s.__dict__.update(k)
U = {i: O(id=i, full_name=n, is_bot=False) for i, n in ((2, "가나"), (3, "다라"), (4, "마바"), (9, "방장"))}
said, sent, edits, ans = [], [], [], []
class Msg(O):
    text = None
    async def edit_text(s, t, **k): edits.append((t, k))
    async def edit_caption(s, t, **k): edits.append((t, k))
    async def reply_photo(s, p, caption="", **k): said.append((caption, k))
class Bot:
    n = 100
    async def _s(s, t, k): Bot.n += 1; sent.append((t, k)); return Msg(chat_id=5, message_id=Bot.n, text=None)
    async def send_message(s, c, t, **k): return await s._s(t, k)
    async def send_animation(s, c, v, caption="", **k): return await s._s(caption, k)
    async def edit_message_text(s, t, c, m, **k): edits.append((t, k))
    async def edit_message_media(s, m, c, i, **k): edits.append((m.caption, k)); return Msg(chat_id=5, message_id=i)
B = Bot(); M = Msg(chat_id=5, get_bot=lambda: B, message_id=1)
async def say(m, t, **k): said.append((t, k)); return Msg(chat_id=5, message_id=77)
async def snd(m, v): v[0][0](*v[0][1]); said.append((v[1], {"reply_markup": v[2]}))
G.say, shop._send, G.mention, G.REVEAL_LAG = say, snd, bot.mention, 0
run = asyncio.run; pt = lambda i=2: G.balance(5, U[i]); setp = lambda n, i=2: (pt(i), db.execute("UPDATE wallet SET points=? WHERE user_id=?", (n, i)))
def press(mod, data, i):
    async def f():
        async def a(t="", **k): ans.append(t)
        await mod.on_button(O(callback_query=O(data=data, from_user=U[i], message=Msg(chat_id=5, message_id=50), answer=a)), O(bot=B))
    run(f())
# 미션
day = MI.today(); ok(MI.tasks(day) == MI.tasks(day) and len({MI.tasks(f"2027-01-{i:02d}") for i in range(1, 29)}) > 8, "날마다 다른 미션")
MI.tasks = lambda d: (MI.CHAT[0], MI.WORK[0], MI.PLAY[1])
b = pt(); [MI.hit(5, 2, "chat") for _ in range(29)]; ok(pt() == b, "29번은 아직"); MI.hit(5, 2, "chat"); MI.hit(5, 2, "chat"); ok(pt() == b + 50000, "30번이면 한 번만 지급")
b = pt(); db.execute("UPDATE work SET last=0"); wj = []
async def clip(*a, **k): pass
G.clip = clip
for _ in range(3): run(work.do(M, U[2], "낚시")); db.execute("UPDATE work SET last=0")
ok(MI.count(day, 5, 2)[1] == 3 and 1 in MI.done(day, 5, 2), "낚시가 세어짐")
b = pt(); [news9.note(5, 2, "game", "스피드 바카라", -100, bet=100) for _ in range(5)]; ok(pt() == b + 150000 + 200000, "바카라 5판 + 보너스")
t = MI.news(day, 5); ok(t.count("가나") == 4 and "모두 완료" in t and not MI.news(day, 5), "완료 알림은 한 번"); print(t)
run(MI.handle(M, U[2], "오늘의 미션")); ok("✅" in said[-1][0], "미션판"); print(said[-1][0]); run(MI.handle(M, U[3], "미션")); ok("0/30" in said[-1][0], "새 사람 미션판")
news9.note(5, 2, "duel", "주사위", 10, 3, bet=10); ok(db.execute("SELECT n FROM mission_cnt WHERE user_id=3 AND k='game'").fetchone()[0] == 1, "대결은 둘 다 셈")
# 돈벼락
ok(all(sum(R.split(t, n)) == t and min(R.split(t, n)) > 0 for t in (10**6, 30000, 999_999_999) for n in (1, 10, 30)), "몫의 합이 총액")
run(R.handle(M, U[2], "돈벼락")); ok("하루" in said[-1][0] and not sent, "회원은 안내만")
async def rn(c): await R.handle(M, U[9], c)
run(rn("돈벼락 300000 2명")); ok("300,000원" in sent[-1][0] and "2명" in sent[-1][0], "방장이 뿌림")
b = pt(), pt(3), pt(4); press(R, "rn:1", 2); press(R, "rn:1", 2); ok("이미" in ans[-1], "한 사람 한 번"); press(R, "rn:1", 3); press(R, "rn:1", 4)
ok(pt() + pt(3) - b[0] - b[1] == 300000 and pt(4) == b[2] and "한발" in ans[-1], "두 명이 나눠 가짐"); ok("다 주웠" in edits[-1][0] and edits[-1][1]["reply_markup"] is None, "끝나면 버튼 없음"); print(edits[-1][0])
run(rn("돈벼락 300000")); db.execute("UPDATE rain SET ts=ts-999 WHERE id=2"); b = pt(); press(R, "rn:2", 2); ok(pt() == b, "마감 뒤 못 주움")
p = R.plan(dt.date(2027, 1, 5)); ok(len(p) == 2 and p == R.plan(dt.date(2027, 1, 5)), "하루 2번 계획")
talk._seen.clear(); ok(not R.due(p[0] + 5, 5), "조용하면 안 뿌림"); [talk._seen.__setitem__((5, i), (p[0], "")) for i in range(3)]
ok(R.due(p[0] + 5, 5), "북적이면 뿌림"); db.execute("INSERT INTO rain(chat_id, ts, parts, auto) VALUES(5,?,'1',1)", (p[0] + 6,)); ok(not R.due(p[0] + 9, 5), "한 번만"); db.execute("DELETE FROM rain WHERE auto=1")
# 배달
run(D.handle(M, U[9], "배달 지금")); o = D.order(1); ok("배달 주문" in sent[-1][0] and o["mid"], "주문")
press(D, "dl:t:1", 2); press(D, "dl:t:1", 3); ok("먼저" in ans[-1] and D.order(1)["user_id"] == 2, "먼저 잡은 사람만"); press(D, "dl:r:1:0", 3); ok("잡은 분만" in ans[-1], "남이 길을 못 고름")
fx_earn.RIDE_REVEAL = .1; b = pt(); press(D, "dl:r:1:0", 2); press(D, "dl:r:1:2", 2); ok(pt() == b + o["pay"] and "배달 완료" in edits[-1][0], "시내길 지급 한 번"); print(edits[-1][0])
rr = random.Random(3); got = [0, 0, 0]
for k in range(3):
    for _ in range(3000): i = db.execute("INSERT INTO delivery(chat_id, ts, food, place, pay, user_id, name) VALUES(5,1,'a','b',100,4,'마바')").lastrowid; got[k] += D.finish(i, k, rr)["got"]
ok(got[0] == 300000 and abs(got[1] / 3e5 - 1.2) < .08 and abs(got[2] / 3e5 - 1.25) < .15, f"길마다 기대값 {[g / 3e5 for g in got]}")
run(D.new(B, 5)); i = db.execute("SELECT MAX(id) FROM delivery").fetchone()[0]; db.execute("UPDATE delivery SET ts=ts-700 WHERE id=?", (i,)); ctx = O(bot=B, job=O(data=5)); run(D.tick(ctx)); ok(D.order(i)["over"] and "수빈이가 먹" in edits[-1][0], "아무도 안 잡으면 사라짐")
run(D.new(B, 5)); i += 1; D.take(i, U[3]); db.execute("UPDATE delivery SET took=took-200 WHERE id=?", (i,)); b = pt(3); run(D.tick(ctx)); ok(pt(3) > b, "길을 안 고르면 시내길"); run(D.handle(M, U[2], "배달")); print(said[-1][0])
# 가게
setp(10**6); run(S.handle(M, U[2], "가게")); ok("차리기" in said[-1][0], "가게 없을 때"); print(said[-1][0]); run(S.handle(M, U[2], "가게 차리기")); ok(pt() == 500000 and S.get(5, 2)["lv"] == 0, "노점 개업"); print(said[-1][0])
run(S.handle(M, U[2], "장사")); ok("방금" in said[-1][0], "바로는 수금 못 함"); run(S.handle(M, U[2], "가게키우기")); ok("더 모아" in said[-1][0] and pt() == 500000, "돈 모자람")
db.execute("UPDATE store SET since=since-99999"); ok(S.sales(S.get(5, 2)) == 48000, "6시간까지만"); b = pt(); r = S.collect(5, U[2]); ok(pt() == b + r[1] and not S.collect(5, U[2]), "수금 한 번")
db.execute("UPDATE store SET since=since-3600"); setp(5 * 10**8)
for k in range(1, 6): run(S.handle(M, U[2], "가게키우기")); ok(S.get(5, 2)["lv"] == k, S.STORES[k][0])
run(S.handle(M, U[2], "가게키우기")); ok("제일 큰" in said[-1][0], "끝 단계"); run(S.handle(M, U[2], "가게이름 <b>수빈이네")); ok(S.get(5, 2)["title"] == "b수빈이네", "이름"); run(S.handle(M, U[2], "가게순위")); print(said[-1][0]); run(S.handle(M, U[2], "내 가게")); print(said[-1][0])
ok(all(d.callback_data[2:] in bot.KEYWORDS for r in said[-1][1]["reply_markup"].inline_keyboard for d in r), "가게 버튼")
# 은행 털기
fx_earn.HEIST_REVEAL = .1
for i in (2, 3, 4): setp(10**6, i)
run(X.handle(M, U[2], "은행 털기 200000")); ok(pt() == 800000 and "성공 확률 <b>0%" in said[-1][0], "모집"); run(X.handle(M, U[3], "은행털기")); ok("모으는 팀" in said[-1][0] and pt(3) == 10**6, "한 팀씩")
press(X, "hs:j:1", 3); press(X, "hs:j:1", 3); ok(pt(3) == 800000 and "이미" in ans[-1], "참가비 한 번"); setp(5, 4); press(X, "hs:j:1", 4); ok("모자라" in ans[-1] and pt(4) == 5, "돈 없으면 못 낌"); press(X, "hs:x:1", 3); ok("처음 모은" in ans[-1], "남이 취소 못 함")
press(X, "hs:x:1", 2); press(X, "hs:x:1", 2); ok(pt() == pt(3) == 10**6, "그만두면 모두 돌려줌")
run(X.handle(M, U[2], "은행털기")); db.execute("UPDATE heist SET ts=ts-70"); tasks = []
async def tk(): 
    await X.tick(O(bot=B, application=O(create_task=lambda c: tasks.append(asyncio.ensure_future(c))))); await asyncio.gather(*tasks); tasks.clear()
run(tk()); ok(pt() == 10**6 and "혼자" in edits[-1][0], "혼자면 환불")
for w in (True, False):
    X.chance = lambda n, w=w: 100 * w
    for i in (2, 3): setp(10**6, i)
    db.execute("UPDATE heist SET ts=0"); run(X.handle(M, U[2], "은행털기")); i = X._open(5)[0]; press(X, f"hs:j:{i}", 3); db.execute("UPDATE heist SET ts=ts-70 WHERE id=?", (i,)); run(tk()); ok(pt() == pt(3) and ((pt() in (1120000, 1400000)) if w else pt() == 900000), f"{'성공' if w else '실패'} 정산"); print(edits[-1][0])
run(X.handle(M, U[2], "은행털기")); ok("경찰이" in said[-1][0], "쉬는 시간"); ok(X.settle(i) is None, "두 번 정산 없음")
print("기대값", {n: round(c / 100 * (.95 * 2.2 + .05 * 5), 2) for n, c in {**X.CHANCE, 8: 52}.items()})
# 명령이 겹치지 않는지 · 도움말 길이
import boss
ok(len(boss.HELP if hasattr(boss, "HELP") else "") < 4096, "방장 도움말 길이"); print("    오타:", [(w, typo.fix(w)) for w in ("미셩", "은행털긔", "장샤", "배댤")])
print("문제", len(bad), bad)
