"""랜덤박스: 확률 합, 값 빠짐, 물건 지급, 한정 수량, 무료 하루 한 번, 버튼, 명령."""
import asyncio, os, sqlite3, sys
from collections import Counter
from types import SimpleNamespace as N
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
import bot as B, games as G, shop as S, box as X, fx_box as F, typo, logging
logging.disable(logging.CRITICAL)
db = __import__("bigdb").connect(":memory:", check_same_thread=False); sqlite3.connect(os.path.join(ROOT, "jeju.db")).backup(db)
G.setup(db, None, B.mention, B.prem); S.init(db)
for t in ("assets", "wallet"): db.execute(f"DELETE FROM {t}")
db.execute("DELETE FROM kv WHERE k LIKE 'box_%' OR k LIKE 'stock:-7:%'")
said, clips, pics, bad = [], [], [], []
def ok(c, n):
    print("OK " if c else "!!!", n)
    if not c: bad.append(n)
async def say(m, t, **k): said.append(t)
async def clip(m, key, fn, args, text, **k): clips.append((key, fn, args, text, k))
async def photo(b, **k): pics.append(k)
G.say, G.clip = say, clip
def u(i): return N(id=i, full_name=f"회원{i}", is_bot=False)
msg = N(chat_id=-7, chat=N(id=-7), reply_photo=photo)
async def do(i, c):
    X._last.clear(); return await X.handle(msg, u(i), c)
async def main():
    for t in X.BOXES:
        tb = X.table(t); ok(sum(w for _, w in tb) == X.ALL and min(w for _, w in tb) > 0 and .90 < X.rate(t) < .96, f"{t} 확률 합 100%, 평균 {X.rate(t):.1%}")
        ok(all(os.path.exists(f"{S.PHOTO_DIR}/{a}.jpg") for a, _ in tb if isinstance(a, str)), f"{t} 사진")
        X.rng.seed(1) if hasattr(X.rng, "seed") else None
        c = Counter(X.draw(t) for _ in range(60000)); ok(all(abs(c[a] / 60000 - w / X.ALL) < .012 for a, w in tb), f"{t} 실제로 뽑아도 표와 같음")
    ok(isinstance(X.unbox(-7, u(1), "황금", 1), str), "돈 없으면 못 엶")
    G.balance(-7, u(1)); G.add_points(-7, 1, 5000 * X.해); b0 = G.balance(-7, u(1))
    real = X.draw
    X.draw = lambda t: "티라노사우루스"; l0 = S.left_of(-7, "티라노사우루스"); X.unbox(-7, u(1), "황금", 1)
    ok(b0 - G.balance(-7, u(1)) == X.해 and S.owned(-7, 1)["티라노사우루스"][0] == 1 and S.left_of(-7, "티라노사우루스") == l0, "물건 지급, 상점 수량 그대로")
    X.unbox(-7, u(1), "황금", 10); ok(S.owned(-7, 1)["티라노사우루스"][0] == 11, "10개")
    S.do_sell(-7, u(1), "티라노사우루스", 1); ok(S.owned(-7, 1)["티라노사우루스"][0] == 10, "되팔기")
    X.draw = lambda t: 2; b0 = G.balance(-7, u(1)); X.unbox(-7, u(1), "은", 1); ok(G.balance(-7, u(1)) - b0 == 10 * X.경, "2배")
    X.draw = lambda t: X.MISS; b0 = G.balance(-7, u(1)); X.unbox(-7, u(1), "나무", 10); ok(b0 - G.balance(-7, u(1)) == 900 * X.조, "꽝은 10% 돌려줌")
    X.draw = real
    n = len(clips); ok(await do(2, "무료상자") and len(clips) == n + 1, "무료 (돈 없어도)")
    ok(await do(2, "무료상자") and len(clips) == n + 1 and "이미" in said[-1], "무료는 하루 한 번")
    for c, t, k in (("황금상자", "황금", 1), ("황금상자 10", "황금", 10), ("랜덤박스 은", "은", 1), ("랜덤박스 나무 10개", "나무", 10), ("금상자 10연차", "황금", 10)):
        n = len(clips); ok(await do(1, c) and len(clips) == n + 1 and clips[-1][2][0] == t and (clips[-1][1] is (F.one if k == 1 else F.ten)), "." + c)
    ok("두구두구" in clips[-1][4]["pending"] and "지갑" in clips[-1][3] and clips[-1][4]["reveal"] > 3, "결과는 영상 뒤에")
    for c in ("황금상자 3", "랜덤박스 돌", "랜덤박스 은 -1"): n = len(clips); ok(await do(1, c) and len(clips) == n, "잘못: " + c)
    ok(await do(1, "랜덤박스") and pics[-1]["reply_markup"].inline_keyboard[3][1].callback_data == "bx:황금:10", "메뉴")
    ok(all(len(b.callback_data.encode()) <= 64 for r in pics[-1]["reply_markup"].inline_keyboard for b in r) and len(__import__("re").sub("<[^>]+>", "", pics[-1]["caption"])) < 1000, "버튼·글 길이")
    ok(await do(1, "랜덤박스 확률") and "꽝 (10% 돌려줌) · 52.9%" in said[-1] and "티라노사우루스 · 0.05%" in said[-1], "확률 공개")
    ans = []
    async def answer(t=None, show_alert=False): ans.append(t)
    async def tap(i, d): X._last.clear(); await X.on_button(N(callback_query=N(data=d, from_user=u(i), message=msg, answer=answer)), None)
    n = len(clips); await tap(1, "bx:은:1"); ok(len(clips) == n + 1, "버튼으로 열기")
    await tap(2, "bx:무료:1"); await tap(9, "bx:황금:1"); await tap(1, "bx:황금:999"); await tap(1, "bx:없음:1"); ok(len(clips) == n + 1 and "이미" in ans[-4] and "모자라" in ans[-3], "안 되는 버튼")
    ok(not await do(1, "상자 옮겨줘 지금 당장") and not await do(1, "안녕"), "다른 말 무시")
    n = len(clips); await asyncio.gather(X.go(msg, u(1), "나무", 1), X.go(msg, u(1), "나무", 1)); ok(len(clips) == n + 1, "연타 방지")
    ok(typo.fix("랜덤빡스")[0] and typo.fix("랜덤빡스")[0][0] == "랜덤박스", "오타")
    print(X.menu()); print(clips[-1][3]); print("끝 실패", len(bad))
asyncio.run(main())
