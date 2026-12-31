"""배민 쿠폰 상품: 초성퀴즈 · 한라산 (텔레그램에 아무것도 안 보냄)."""
import asyncio, os, sqlite3, sys
from types import SimpleNamespace as N
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
import bot as B, games as G, quiz as Q, volcano as V, number as NU, winners as WI, ox, fx_volcano
G.WALLET_MAX = 9999 * 10**20  # 계산 자체를 보려고 큰 금액 그대로 씀
db = __import__("bigdb").connect(":memory:", check_same_thread=False); sqlite3.connect(os.path.join(ROOT, "jeju.db")).backup(db)
sent, C = [], -7
async def say(m, t, **k): sent.append((m.chat_id, t))
G.setup(db, say, B.mention, B.prem); Q.setup(1, C); V.setup(1); V.setup(1); WI.setup(1); NU.setup(1, C); Q.card = lambda *a: b"x"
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
    Q._put(C, None); await Q.handle(M(), U(1), "초성퀴즈 1억 3문제", b); ok("포인트도 그대로", Q._get(C)["prize"] == 10**8 and not Q._get(C)["gift"]); Q._put(C, None)
    n = len(sent); await V.handle(M(), U(5), "한라산 분화 배민쿠폰 1만원 3명"); ok("남은 못 함", "방장만" in sent[-1][1] and not args)
    await V.handle(M(), U(1), "한라산 분화 배민쿠폰 1만원 3명"); ok("쿠폰 분화", args[-1] == ("배민쿠폰 1만원", 3) and "3명" in sent[-1][1]); vid = db.execute("SELECT MAX(id) FROM volcano").fetchone()[0]
    ans = []
    async def press(i):
        async def a(t=None): ans.append((i, t))
        await V.on_button(N(callback_query=N(data=f"vo:{vid}", from_user=U(i), message=N(chat_id=C, text=None, edit_caption=edit), answer=a)), N(bot=b))
    await asyncio.gather(*(press(i) for i in (11, 12, 13, 14, 11)))
    ok("딱 3명만", db.execute("SELECT count(*), sum(amt) FROM volcano_pick WHERE vid=?", (vid,)).fetchone() == (3, 0) and sum(c == 1 and "한라산" in t for c, t in sent) == 3); print(V._post(vid, 0)[0])
    await V.handle(M(), U(1), "한라산 분화"); ok("그냥 분화는 포인트 10명", args[-1][1] == 10 and "상금" in sent[-1][1]); vid = db.execute("SELECT MAX(id) FROM volcano").fetchone()[0]; await press(11); ok("포인트 줌", (pts(11) or 0) > 10**4)
    await V.handle(M(), U(1), "한라산 분화 아무거나"); ok("잘못 쓰면 안내", "이렇게" in sent[-1][1])
async def nums():
    db.execute("DELETE FROM winners"); say_ = lambda t, i: NU.on_chat(M(t), U(i)); h = lambda t, i=1, c=C, r=None: (NU if "숫자" in t else WI).handle(N(chat_id=c, text=t, message_id=9, get_bot=lambda: b, delete=dl, reply_to_message=r), U(i), t, b)
    async def dl(): dele.append(1)
    dele = []; ctx = N(bot=b, job=N(data=C))
    ok("시작 전 숫자는 그냥 채팅", not await say_("237", 5)); await h("숫자맞추기 배민쿠폰 1만원", 5); ok("남은 시작 못 함", "방장이" in sent[-1][1] and not NU.active(C))
    await h("숫자맞추기 배민쿠폰 1만원 2명"); d = NU._get(C); ok("시작", d["rounds"] == 2 and d["gift"] == "배민쿠폰 1만원" and 1 <= d["ans"] <= 500 and str(d["ans"]) not in set(__import__("re").findall(r"\d+", __import__("re").sub("<[^>]+>", "", sent[-1][1]))) - {"1", "2", "500"}); print(sent[-1][1])
    a = d["ans"]; ok("틀리면 조용히", await say_(str(a % 500 + 1), 5) and NU._get(C)["tries"] == 1); ok("말은 그냥 채팅", not await say_("안녕 3", 5))
    ok("2초 안에 또 치면 안 셈", await say_(str(a), 5) and NU._get(C)["phase"] == "ask")
    for _ in range(9):
        d = NU._get(C); d["at"] -= 61; NU._put(C, d); await NU.tick(ctx); d = NU._get(C); assert 1 <= d["lo"] <= a <= d["hi"] <= 500
    ok("범위가 줄고 정답은 늘 안에", d["hi"] - d["lo"] == 4)
    await asyncio.gather(*(say_(f"{a}", i) for i in (6, 7, 8))); d = NU._get(C); ok("셋이 동시에 맞혀도 한 명", len(d["names"]) == 1 and d["phase"] == "gap")
    d["at"] -= 9; NU._put(C, d); await NU.tick(ctx); a = NU._get(C)["ans"]; NU._hit.clear(); await say_(str(a), 6); ok("받은 사람은 또 못 받음", NU.active(C)); await say_(f"{a}!", 7)
    ok("끝나면 명단", not NU.active(C) and "정답자 명단" in sent[-1][1] and "사람6" in sent[-1][1] and "사람7" in sent[-1][1]); print(sent[-1][1])
    await h("숫자맞추기 배민쿠폰 1만원 정답 237"); ok("방에서 정답 정하면 지우고 안내", dele and not NU.active(C)); await h("숫자맞추기 배민쿠폰 1만원 정답 237", 1, 1); ok("1:1 에서 정답 정하기", NU._get(C)["ans"] == 237); NU._hit.clear(); await say_("237", 1); ok("방장은 못 맞힘", NU.active(C)); ok("안 적으면 3명", NU._get(C)["rounds"] == 3); await h("숫자그만"); ok("멈추기", not NU.active(C))
    await h("숫자맞추기 1억"); a = NU._get(C)["ans"]; NU._hit.clear(); await say_(str(a), 31); ok("포인트도 됨", (pts(31) or 0) >= 10**8)
    await h("정답자 배민쿠폰 1만원", 1, C, N(from_user=U(9), sender_chat=None)); ok("직접 진행한 정답자 넣기", "인물맞추기" in sent[-1][1] and "사람9" in sent[-1][1]); await h("정답자 배민쿠폰", 5, C, N(from_user=U(5), sender_chat=None)); ok("남은 못 넣음", "사람5" not in WI.text(C)); await h("정답자취소", 1, C, N(from_user=U(9), sender_chat=None)); ok("빼기", "사람9" not in WI.text(C))
    ox._award(C, {"alive": {"77": "최후"}, "prize": 0, "gift": "배민쿠폰 2만원", "no": 5, "joined": 9}); ok("OX 우승자도 명단에", "최후" in WI.text(C) and "OX 퀴즈" in WI.text(C))
asyncio.run(main()); asyncio.run(nums()); print("문제", len(bad), bad)
