"""항구·격납고를 DB 사본에서 시험 (방에 안 보냄)."""
import asyncio, os, sqlite3, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
import bot as B, games as G, shop
db = __import__("bigdb").connect(":memory:", check_same_thread=False); sqlite3.connect(os.path.join(ROOT, "jeju.db")).backup(db)
G.setup(db, None, B.mention, B.prem)
out, bad = [], 0
async def say(m, t, **k): out.append(("글", t))
G.say = say
class U:
    is_bot = False
    def __init__(s, i, n): s.id, s.full_name, s.first_name = i, n, n
class A: file_id = "f"
class M:
    chat_id = B.GROUP_ID; message_id = 5; reply_to_message = None; animation = None
    async def reply_text(s, t, **k): out.append(("글", t)); return s
    async def reply_animation(s, a, **k): out.append(("영상", k["caption"], [b.text for r in k["reply_markup"].inline_keyboard for b in r])); return s
def ok(n, c):
    global bad; bad += not c; print("OK " if c else "틀림", n)
u, seen = U(1, "하나"), []
real = shop._dock_plan
def plan(who, fleet): fn, a, k = real(who, fleet); seen.append((a, k)); return (lambda *x: b"v"), a, k
shop._dock_plan = plan
async def go(t):
    out.clear(); seen.clear(); shop._park_at.clear(); r = await shop.handle(M(), u, t.split()); return r
async def main():
    db.execute("DELETE FROM assets WHERE user_id=1")
    ok("아직 없을 때 안내", await go("정박") and out[0][0] == "글" and "요트·크루즈·항공모함" in out[0][1]); print("   ", out[0][1])
    for n, q in (("요트", 2), ("크루즈", 1), ("항공모함", 1), ("비행기", 1), ("헬기", 3), ("전투기", 2)):
        db.execute("INSERT INTO assets VALUES(?,?,?,?,0)", (B.GROUP_ID, 1, n, q))
    for w in ("정박", "항구", "내크루즈"):
        ok(f".{w} 배 전부", await go(w) and dict(seen[0][0][0]) == {"항공모함": 1, "크루즈": 1, "요트": 2})
    print("   ", out[-1][1].replace("\n", " / "), "|", seen[0][0][2], "|", out[-1][2])
    for w in ("격납고", "착륙", "내헬기"):
        ok(f".{w} 비행기 전부", await go(w) and dict(seen[0][0][0]) == {"전투기": 2, "비행기": 1, "헬기": 3})
    print("   ", out[-1][1].replace("\n", " / "), "|", seen[0][0][2])
    for t, n in (("정박 크루즈", "크루즈"), ("격납고 헬기", "헬기"), ("주차 전투기", "전투기"), ("정박 항모", "항공모함")):
        ok(f".{t} 하나만", await go(t) and [x for x, _ in seen[0][0][0]] == [n])
    for n in shop.DOCKS:
        ok(f"자랑 {n}", shop._video_plan(B.GROUP_ID, u, n)[1][0][0][0] == n)
    ok("진열장 버튼은 두 개", len(shop._dock_nav(list(shop.DOCKS))) == 2)
    shop._dock_plan = real
    for t in ("정박", "격납고"):
        out.clear(); shop._park_at.clear(); await shop.handle(M(), u, [t]); ok(f".{t} 진짜 영상", [o[0] for o in out] == ["글", "영상"])
    got = []
    async def rank(m, c): got.append(c)
    shop.rank_show = rank
    for w in ("재산순위", "재산 순위", "자산순위", "부자순위", "명품랭킹"):
        n = len(got); await shop.handle(M(), u, w.split()); ok(f".{w}", len(got) == n + 1)
    print("문제", bad)
asyncio.run(main())
