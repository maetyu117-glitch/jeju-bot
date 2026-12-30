"""배민 쿠폰 상품: 초성퀴즈 · 한라산 (텔레그램에 아무것도 안 보냄)."""
import asyncio, os, sqlite3, sys
from types import SimpleNamespace as N
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
import bot as B, games as G, quiz as Q, volcano as V, fx_volcano
db = sqlite3.connect(":memory:", check_same_thread=False); sqlite3.connect(os.path.join(ROOT, "jeju.db")).backup(db)
sent, C = [], -7
async def say(m, t, **k): sent.append((m.chat_id, t))
G.setup(db, say, B.mention, B.prem); Q.setup(1, C); V.setup(1); V.setup(1); Q.card = lambda *a: b"x"
real, args = fx_volcano.video, []
fx_volcano.video = lambda *a: args.append(a) or b"x"
class Bot:
    async def send_photo(s, c, p, caption, **k): sent.append((c, caption))
    async def send_message(s, c, t, **k): sent.append((c, t))
    async def send_animation(s, c, p, caption, **k): sent.append((c, caption)); return N(text=None, edit_caption=edit)
async def edit(t, **k): sent.append((C, t))
b = Bot(); U = lambda i: N(id=i, full_name=f"사람{i}", is_bot=False, username=f"u{i}")
M = lambda t="": N(chat_id=C, text=t, message_id=9, get_bot=lambda: b)
bad = []
def ok(n, c): print("OK " if c else "!!!", n); c or bad.append(n)
pts = lambda i: (db.execute("SELECT points FROM wallet WHERE chat_id=? AND user_id=?", (C, i)).fetchone() or [None])[0]
async def main():
    await Q.handle(M(), U(1), "초성퀴즈 배민쿠폰 5천원 5문제", b); d = Q._get(C)
    ok("초성 쿠폰 5문제", d["gift"] == "배민쿠폰 5천원" and d["rounds"] == 5 and "배민쿠폰 5천원" in sent[-1][1])
    await Q.on_chat(M(d["ans"]), U(5)); ok("맞히면 방에 표시 · 방장에게 1:1", "직접 드려요" in sent[-2][1] and sent[-1][0] == 1 and "@u5" in sent[-1][1] and pts(5) is None); print(sent[-1][1])
    Q._put(C, None); await Q.handle(M(), U(1), "초성퀴즈 1경 3문제", b); ok("포인트도 그대로", Q._get(C)["prize"] == 10**16 and not Q._get(C)["gift"]); Q._put(C, None)
    n = len(sent); await V.handle(M(), U(5), "한라산 분화 배민쿠폰 1만원 3명"); ok("남은 못 함", "방장만" in sent[-1][1] and not args)
    await V.handle(M(), U(1), "한라산 분화 배민쿠폰 1만원 3명"); ok("쿠폰 분화", args[-1] == ("배민쿠폰 1만원", 3) and "3명" in sent[-1][1]); vid = db.execute("SELECT MAX(id) FROM volcano").fetchone()[0]
    ans = []
    async def press(i):
        async def a(t=None): ans.append((i, t))
        await V.on_button(N(callback_query=N(data=f"vo:{vid}", from_user=U(i), message=N(chat_id=C, text=None, edit_caption=edit), answer=a)), N(bot=b))
    await asyncio.gather(*(press(i) for i in (11, 12, 13, 14, 11)))
    ok("딱 3명만", db.execute("SELECT count(*), sum(amt) FROM volcano_pick WHERE vid=?", (vid,)).fetchone() == (3, 0) and sum(c == 1 and "한라산" in t for c, t in sent) == 3); print(V._post(vid, 0)[0])
    await V.handle(M(), U(1), "한라산 분화"); ok("그냥 분화는 포인트 10명", args[-1][1] == 10 and "상금" in sent[-1][1]); vid = db.execute("SELECT MAX(id) FROM volcano").fetchone()[0]; await press(11); ok("포인트 줌", (pts(11) or 0) > 10**12)
    await V.handle(M(), U(1), "한라산 분화 아무거나"); ok("잘못 쓰면 안내", "이렇게" in sent[-1][1])
asyncio.run(main()); print("문제", len(bad), bad)
