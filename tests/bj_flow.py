"""블랙잭 버튼 흐름을 DB 사본에서 여러 판 돌려 돈 계산을 확인 (방에 안 보냄)."""
import asyncio, os, random, sqlite3, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
import bot as B, games as G, bj
db = __import__("bigdb").connect(":memory:", check_same_thread=False); sqlite3.connect(os.path.join(ROOT, "jeju.db")).backup(db)
async def say(m, t, *a, **k): print("say", t[:80])
G.setup(db, say, B.mention, B.prem)
import news9; news9.setup(1)
cap, kb, kinds = [""], [None], []
class M:
    chat_id = B.GROUP_ID; message_id = 5
    async def reply_animation(s, *a, **k): kb[0] = k["reply_markup"]; kinds.append("deal"); return s
    async def edit_media(s, m, reply_markup=None): kb[0] = reply_markup; cap[0] = m.caption; kinds.append(type(m).__name__)
    async def edit_caption(s, *a, **k): kinds.append("CAPTION")
class U: id = 1; full_name = "테스트"; is_bot = False
class Q:
    message = M(); from_user = U()
    def __init__(s, d): s.data = d
    async def answer(s, *a, **k): pass
class UP: pass
async def shown(m, text, delay): cap[0] = text; G._reveal_done(m.chat_id, m.message_id)
G._reveal_caption = shown
real = bj.draw_card
async def main():
    acts = {}
    for g in range(int(sys.argv[1]) if len(sys.argv) > 1 else 14):
        G.balance(B.GROUP_ID, U()); db.execute("UPDATE wallet SET points=? WHERE user_id=1", (10**18,)); G._last_play.clear(); kinds.clear()
        force = [['8', '♠'], ['8', '♥']] if g % 3 == 1 else []  # 세 판에 한 번은 스플릿이 되는 패
        bj.draw_card = lambda: list(force.pop(0)) if force else real()
        await bj.start(M(), U(), "1경"); path = []
        while kb[0]:
            bs = [b.callback_data for r in kb[0].inline_keyboard for b in r]
            pick = next((b for b in bs if ":p:" in b), None) or next((b for b in bs if ":d:" in b and g % 3 == 0), None) or random.choice(bs[:2])
            path.append(pick.split(":")[1]); u = UP(); u.callback_query = Q(pick); await bj.on_button(u, None)
        await asyncio.sleep(0)
        now = db.execute("SELECT points FROM wallet WHERE user_id=1").fetchone()[0]
        for p in path: acts[p] = acts.get(p, 0) + 1
        ok = f"{now:,}P" in cap[0] and all(k in ("deal", "InputMediaAnimation") for k in kinds)
        print("OK " if ok else "!!!", "".join(path), f"{(now - 10**18) / 10**16:+.1f}경", len(kinds), "장면")
    print("쓴 버튼", acts, "남은 판", db.execute("SELECT count(*) FROM kv WHERE k LIKE 'bj:%'").fetchone()[0])
asyncio.run(main())
