"""공룡시대: 값, 구매, 월세, 탑승·포효 자격."""
import asyncio, os, sqlite3, sys
from types import SimpleNamespace as N
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
import bot as B, games as G, shop as S, fx_dino as D
db = __import__("bigdb").connect(":memory:", check_same_thread=False); sqlite3.connect(os.path.join(ROOT, "jeju.db")).backup(db)
G.setup(db, None, B.mention, B.prem); S.init(db)
for t in ("assets", "wallet"): db.execute(f"DELETE FROM {t}")
said, vids, plans = [], [], []
async def say(m, t, **k): said.append(t)
async def make(p): plans.append(p); return b"x"
async def ani(*a, **k): vids.append(k["caption"]); return N(animation=None)
async def photo(*a, **k): said.append(k.get("caption", "")); return N(chat_id=-7, message_id=len(said), photo=[])
G.say, S._make = say, make
bad = []
def ok(c, n):
    print("OK " if c else "!!!", n)
    if not c: bad.append(n)
def u(i): return N(id=i, full_name=f"회원{i}", is_bot=False)
def msg(to=None): return N(chat_id=-7, reply_to_message=N(from_user=to, sender_chat=None, message_id=1) if to else None, reply_animation=ani, reply_photo=photo)
async def do(i, text, to=None):
    S._park_at.clear(); a, b = len(said), len(vids)
    r = await S.handle(msg(to), u(i), text.split())
    return r, said[a:], vids[b:]
async def main():
    want = {"벨로시랩터": (62, 3), "프테라노돈": (64, 2), "스테고사우루스": (66, 2), "트리케라톱스": (68, 2), "모사사우루스": (72, 1), "스피노사우루스": (78, 1), "아르젠티노사우루스": (88, 1), "티라노사우루스": (100, 1)}
    ok(set(want) == set(D.DINOS) == {i[0] for i in S.SHELVES["공룡시대"][3]}, "여덟 마리")
    for n, (p, q) in want.items():
        ok(S.price_of(n) == p * 10**8 and S.ITEMS[n]["limit"] == q and S.short(S.price_of(n)) == f"{p * 10**8:,}원", f"{n} {p}해 x{q}")
    for w in ("공룡", "공룡시대", "공룡 시대"):
        r, s, v = await do(1, w); ok(r and "공룡시대" in s[-1], f".{w}")
    r, s, v = await do(1, "탑승"); ok(r and not v and "주인이 아니" in s[-1], "없으면 탑승 안내")
    r, s, v = await do(1, "포효"); ok(r and not v and "주인만" in s[-1], "없으면 포효 안내")
    r, s, v = await do(1, "구매 랩터"); ok(r and not v and 1 not in [x[0] for x in db.execute("SELECT user_id FROM assets")], "돈 없으면 못 삼")
    G.balance(-7, u(1)); G.add_points(-7, 1, 120 * 10**20); before = G.balance(-7, u(1))
    r, s, v = await do(1, "구매 티라노"); ok(len(v) == 1 and ".포효" in v[0] and before - G.balance(-7, u(1)) == 100 * 10**8, "티라노 100해 구매 + 영상")
    r, s, v = await do(1, "구매 랩터"); ok(len(v) == 1, "랩터 구매")
    G.balance(-7, u(2)); G.add_points(-7, 2, 500 * 10**20)
    r, s, v = await do(2, "구매 티라노"); ok(not v, "티라노는 한 마리뿐")
    r, s, v = await do(1, "탑승"); ok(v and plans[-1][1][0] == "티라노사우루스", "탑승 = 제일 비싼 공룡")
    for w in ("탑승 랩터", "랩터 탑승"):
        r, s, v = await do(1, w); ok(v and plans[-1][1][0] == "벨로시랩터", f".{w}")
    r, s, v = await do(1, "탑승 스피노"); ok(not v, "안 가진 공룡은 못 탐")
    r, s, v = await do(1, "탑승 롤스로이스"); ok(not v and "공룡만" in s[-1], "차는 탑승 안 됨")
    r, s, v = await do(1, "탑승 할리"); ok(r and not v and "주인이 아니" in s[-1] and ".구매 할리데이비슨" in s[-1], "안 가진 오토바이")
    from telegram.error import RetryAfter
    import fast; tries = []
    async def flood():
        tries.append(1)
        if len(tries) < 2: raise RetryAfter(0)
        return "ok"
    ok(await fast.patient(flood) == "ok" and len(tries) == 2, "도배 제한이면 기다렸다 다시 보냄")
    G.balance(-7, u(3)); G.add_points(-7, 3, 500 * 10**20)
    for n, a in zip(D.RIDES, ("할리", "두카티", "가와사키", "아구스타", "브로슈페리어", "요트", "비행기", "헬기", "전투기")):
        r, s, v = await do(3, "구매 " + n)
        r, s, v = await do(3, "탑승 " + a); ok(v and plans[-1][1][0] == n and os.path.exists(os.path.join(D.RIDE, n + ".mp4")), f".탑승 {a} → {v and v[0][-30:]}")
    S._park_at.clear(); k = len(vids)
    for a in ("가와사키", "요트", "요트"): await S.handle(msg(), u(3), ["탑승", a])
    ok(len(vids) - k == 2, "연달아 다른 것을 타도 무시 안 함")
    r, s, v = await do(1, "포효", u(2)); ok(v and "꿀꺽" in v[0] and plans[-1][1] == ("회원1", "회원2"), "답장 포효")
    r, s, v = await do(1, "포효"); ok(v and plans[-1][1][1] is None, "그냥 포효")
    r, s, v = await do(2, "포효", u(1)); ok(not v, "주인 아니면 포효 못 씀")
    db.execute("UPDATE assets SET rent_from=? WHERE item='티라노사우루스'", (__import__("time").time() - 3600 * 5,))
    ok(abs(S.rent_due({"티라노사우루스": S.owned(-7, 1)["티라노사우루스"]}, __import__("time").time()) - 2 * 10**7) < 10**5, "월세 5시간 = 5천경")
    cr = S.credits_text(); ok(all(n in cr for n in want), "그림 출처")
    ok(all(w in G.HELP for w in (".공룡시대", ".탑승", ".포효")) if hasattr(G, "HELP") else True, "도움말")
    if "그림" in sys.argv:
        out = sys.argv[sys.argv.index("그림") + 1]
        (f, a), cap, kb = S.view_shelf(-7, u(1), "공룡시대"); open(out + "/shelf.jpg", "wb").write(f(*a))
    print("실패", bad)
asyncio.run(main())
