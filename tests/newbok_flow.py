"""세뱃돈: 확률, 하루 한 번, 날짜, 방장 시범, 버튼, 순위, 0시 글 버튼."""
import asyncio, datetime as dt, os, re, sqlite3, sys
from collections import Counter
from types import SimpleNamespace as N
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
import bot as B, games as G, shop as S, newbok as X, attend as A, typo, logging
logging.disable(logging.CRITICAL)
db = __import__("bigdb").connect(":memory:", check_same_thread=False); sqlite3.connect(os.path.join(ROOT, "jeju.db")).backup(db)
G.setup(db, None, B.mention, B.prem); S.init(db); X.setup(777); A.setup(777)
db.execute("DELETE FROM wallet"); db.execute("DELETE FROM newbok")
said, clips, ans, posts, bad = [], [], [], [], []
def ok(c, n):
    print("OK " if c else "!!!", n)
    if not c: bad.append(n)
async def say(m, t, **k): said.append(t)
async def clip(m, key, fn, args, text, **k): clips.append((key, args, text, k))
G.say, G.clip = say, clip
def u(i): return N(id=i, full_name=f"회원{i}", is_bot=False)
msg = N(chat_id=-7, chat=N(id=-7))
async def answer(t=None, show_alert=False): ans.append((t, show_alert))
async def tap(i): await X.on_button(N(callback_query=N(data="nb:go", from_user=u(i), message=msg, answer=answer)), None)
async def main():
    ok(sum(w for _, w, _ in X.PRIZES) == 1000, "확률 합 100%")
    c = Counter(X.draw() for _ in range(60000)); ok(all(abs(c[i] / 60000 - w / 1000) < .01 for i, (_, w, _) in enumerate(X.PRIZES)), "뽑아도 표와 같음")
    X.today = lambda: X.DAY - dt.timedelta(days=1)
    b = G.balance(-7, u(1)); ok(await X.handle(msg, u(1), "세배") and "0시" in said[-1] and not clips and G.balance(-7, u(1)) == b, "하루 전: 안내만")
    b = G.balance(-7, u(777)); await X.handle(msg, u(777), "세배"); ok(len(clips) == 1 and "시범" in clips[-1][2] and G.balance(-7, u(777)) == b and X.had(-7, 777, X.DAY) is None, "방장 시범: 돈 안 들어감")
    X.today = lambda: X.DAY
    b = G.balance(-7, u(1)); await X.handle(msg, u(1), "세배"); i = X.had(-7, 1, X.DAY)
    ok(G.balance(-7, u(1)) - b == X.PRIZES[i][0] and len(clips) == 2, "세뱃돈 들어감")
    ok("+" not in clips[-1][3]["pending"] and clips[-1][3]["reveal"] > 3, "금액은 영상 뒤에")
    b = G.balance(-7, u(1)); await X.handle(msg, u(1), "세뱃돈"); await tap(1); ok(G.balance(-7, u(1)) == b and len(clips) == 2 and "이미" in said[-1] and ans[-1][1], "한 번만 (글·버튼)")
    await tap(777); ok(len(clips) == 3 and "시범" not in clips[-1][2] and "2번째" in clips[-1][2], "당일엔 방장도 진짜")
    r = X.draw; X.draw = lambda: 6; await asyncio.gather(tap(3), tap(3)); X.draw = r
    ok(db.execute("SELECT COUNT(*) FROM newbok WHERE user_id=3").fetchone()[0] == 1 and G.balance(-7, u(3)) < 1300 * X.만, "연타해도 한 번")
    ok(await X.handle(msg, u(1), "세뱃돈 순위") and "10,000,000원" in said[-1].split("\n")[1] and "3명" in said[-1], "순위")
    ok(await X.handle(msg, u(1), "세뱃돈 확률") and "0.5%" in said[-1], "확률"); print(said[-1])
    ok(not await X.handle(msg, u(1), "세배 뭐임") and not await X.handle(msg, u(1), "안녕"), "다른 말 무시")
    X.today = lambda: X.DAY + dt.timedelta(days=1); n = len(clips); await X.handle(msg, u(9), "세배"); await tap(9); ok(len(clips) == n, "다음 날 닫힘")
    async def photo(chat, b, caption=None, reply_markup=None, **k): posts.append((caption, reply_markup)); return N(message_id=5)
    class D(dt.datetime):
        @classmethod
        def now(cls, tz=None): return cls(2027, 1, 1, 0, 0, 5, tzinfo=tz)
    A.dt = N(datetime=D, date=dt.date, timedelta=dt.timedelta); db.execute("DELETE FROM kv WHERE k LIKE 'attend_%'")
    await A.tick(N(job=N(data=-7), bot=N(send_photo=photo)))
    ok(len(posts) == 1 and posts[0][1].inline_keyboard[1][0].callback_data == "nb:go" and "세배" in posts[0][0] and len(re.sub("<[^>]+>", "", posts[0][0])) < 1000, "0시 글에 세배 버튼")
    print(posts and re.sub("<[^>]+>", "", posts[0][0])[:200])
    ok(typo.fix("새벳돈")[0] and typo.fix("새벳돈")[0][0] in X.GO, "오타")
    print("끝 실패", len(bad))
asyncio.run(main())
