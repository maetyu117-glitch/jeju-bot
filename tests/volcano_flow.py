"""한라산 분화·오늘의 뉴스 규칙을 DB 사본에서 시험 (텔레그램에 아무것도 안 보냄)."""
import asyncio, os, re, sqlite3, sys, time
from types import SimpleNamespace as N
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
import bot as B, games as G, volcano as V, news9, fx_volcano, fx_news
G.WALLET_MAX = 9999 * 10**20  # 계산 자체를 보려고 큰 금액 그대로 씀
db = __import__("bigdb").connect(":memory:", check_same_thread=False); sqlite3.connect(os.path.join(ROOT, "jeju.db")).backup(db)
if B.db.row_factory: db.row_factory = B.db.row_factory
sent, ans, C = [], [""], -7
async def say(m, t, **k): sent.append(t)
G.setup(db, say, B.mention, B.prem); V.setup(1); news9.setup(1)
fx_volcano.video = lambda *a: b"x"; fx_news.video = lambda *a: b"n"; V.COOL = 0; V.GOAL, V.PRIZE, V.GAP_H = 100, 10**16, 0
last = [""]
class Msg:
    text = None; caption = "x"
    async def edit_caption(s, t, **k): last[0] = t; last.append(k["reply_markup"])
class Bot:
    async def send_message(s, c, t, **k): sent.append(t)
    async def send_animation(s, c, *a, **k): sent.append("[분화] " + k["caption"]); return Msg()
    async def send_video(s, c, *a, **k): sent.append("[뉴스] " + k["caption"])
bot, n = Bot(), [0]
def m(t): n[0] += 1; return N(chat_id=C, text=t, caption=None, get_bot=lambda: bot)
U = lambda i: N(id=i, full_name=f"사람{i}", is_bot=False)
def ok(name, c): print("OK " if c else "!!!", name)
P = lambda: V._pct(V._get(C))
async def tap(i, vid):
    async def answer(t="", **k): ans[0] = t
    mm = Msg(); mm.chat_id = C
    await V.on_button(N(callback_query=N(data=f"vo:{vid}", from_user=U(i), message=mm, answer=answer)), None)
async def main():
    for i in range(80): await V.on_chat(m(f"도배 {i}"), U(10))
    ok("혼자 80번 → 30%에서 멈춤", P() == 30)
    for _ in range(9): await V.on_chat(m("같은말"), U(11))
    ok("같은 말 반복은 1번만", P() == 31)
    await V.on_chat(m("ㅋ"), U(12)); ok("한 글자는 안 셈", P() == 31)
    V.COOL = 15; await V.on_chat(m("가나"), U(13)); await V.on_chat(m("다라"), U(13)); V.COOL = 0; ok("15초 안에 두 번 → 1번", P() == 32)
    for i in range(29): await V.on_chat(m(f"말 {i}"), U(11))
    ok("50% 안내 한 번", sum("흔들리기" in s for s in sent) == 1 and P() == 61)
    for i in range(29): await V.on_chat(m(f"말 {i}"), U(12))
    ok("80% 안내 한 번", sum("곧 터질" in s for s in sent) == 1)
    await asyncio.gather(*(V.on_chat(m(f"끝 {i}"), U(14 + i % 3)) for i in range(14)))
    ok("가득 차면 한 번만 분화, 용암은 비워짐", sum("[분화]" in s for s in sent) == 1 and P() < 10)
    vid = db.execute("SELECT max(id) FROM volcano").fetchone()[0]
    V.asyncio = asyncio
    await asyncio.gather(*(tap(i, vid) for i in (*range(20, 34), 20, 21)))
    rows = db.execute("SELECT user_id, amt FROM volcano_pick WHERE vid=?", (vid,)).fetchall()
    ok("14명이 동시에 → 10명만, 합계 정확히 1경", len(rows) == 10 and sum(r[1] for r in rows) == 10**16)
    ok("지갑에 들어감", db.execute("SELECT points FROM wallet WHERE chat_id=? AND user_id=20", (C,)).fetchone()[0] == 3 * 10**15 + G.START_POINTS)
    ok("다 주우면 버튼 사라짐", "줍기 끝" in last[0] and last[-1] is None)
    await tap(20, vid); ok("두 번 못 주움", "이미" in ans[0])
    db.execute("INSERT INTO volcano(chat_id, prize, ts) VALUES(?,?,?)", (C, 5, time.time() - 700)); await tap(50, vid + 1); ok("시간 지나면 못 주움", "식었" in ans[0])
    await V.handle(m(""), U(5), "한라산 상금 5경"); ok("남은 설정 못 바꿈", "방장만" in sent[-1] and V._get(C)["prize"] == 10**16)
    await V.handle(m(""), U(1), "한라산 상금 2500만"); ok("상금 바꾸기", V._get(C)["prize"] == 25 * 10**6)
    await V.handle(m(""), U(1), "한라산 목표 200"); ok("목표 바꾸기", V._get(C)["goal"] == 200)
    await V.handle(m(""), U(1), "한라산 상금 많이"); ok("이상한 금액 → 사용법", "이렇게" in sent[-1])
    await V.handle(m(""), U(5), "한라산"); ok("누구나 보기", "용암" in sent[-1])
    # 뉴스
    st = news9.stories(C, time.time() - 86400); ok("분화가 첫 소식", st[0]["art"] == "volcano")
    sent.clear(); ok("방송", await news9.air(bot, C) and "[뉴스]" in sent[-1])
    ok("소식 없는 방은 방송 안 함", not await news9.air(bot, -999))
    await news9.handle(m(""), U(5), "오늘의뉴스"); ok("남이 치면 안내만", "매일 밤 9시" in sent[-1])
    real = news9.dt.datetime
    class D(real):
        h, mi = 21, 0
        @classmethod
        def now(c, tz=None): return real(2026, 12, 29, c.h, c.mi, 1, tzinfo=tz)
    news9.dt.datetime = D; ctx = N(bot=bot, job=N(data=C)); cnt = lambda: sum("[뉴스]" in s for s in sent)
    sent.clear(); await news9.job(ctx); await news9.job(ctx); ok("9시에 하루 한 번만", cnt() == 1)
    db.execute("DELETE FROM kv WHERE k='news9_day'"); sent.clear(); D.h = 20; await news9.job(ctx); D.h, D.mi = 21, 45; await news9.job(ctx); ok("다른 시각에는 안 함", cnt() == 0)
asyncio.run(main())
