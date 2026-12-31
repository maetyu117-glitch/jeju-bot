"""DB 사본에서 명령을 돌려 봄 (방에 아무것도 안 보냄). 사용: .venv/bin/python tests/cmds.py [--owner] 명령 명령 …"""
import asyncio, os, re, sqlite3, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import bot as B, games as G, shop as S
src = sqlite3.connect(os.path.join(ROOT, "jeju.db")); db = __import__("bigdb").connect(":memory:", check_same_thread=False); src.backup(db)
out = []
async def say(m, t, *a, **k): out.append(t)
G.setup(db, say, B.mention, B.prem); S.init(db)
import news9; news9.setup(1)
class M:
    chat_id = B.GROUP_ID; message_id = 5; reply_to_message = None; animation = None; from_user = None
    async def reply_photo(s, *a, **k): out.append("[사진] " + (k.get("caption") or "")); return s
    async def reply_animation(s, *a, **k): out.append("[영상] " + (k.get("caption") or "")); return s
    async def reply_video(s, *a, **k): out.append("[영상] " + (k.get("caption") or "")); return s
    async def reply_text(s, t, **k): out.append(t); return s
    async def edit_caption(s, *a, **k): pass
class T: id = 2; full_name = "받는이"; is_bot = False
class Rp: from_user = T()
class U: id = 1; full_name = "테스트"; is_bot = False
async def main():
    a = sys.argv[1:]
    reply = "--reply" in a
    if reply: a.remove("--reply")
    if "--owner" in a: a.remove("--owner"); S.OWNER_ID = 1
    G.balance(B.GROUP_ID, U()); db.execute("UPDATE wallet SET points=? WHERE user_id=1", (G.WALLET_MAX,))
    for c in a:
        out.clear(); G._last_play.clear(); S._park_at.clear(); m = M(); m.reply_to_message = Rp() if reply else None; r = await G.handle(m, U(), c)
        print("OK " if r and out else "!!!", c, "→", re.sub("<[^>]+>", "", " | ".join(out)).replace("\n", " / ")[:420])
asyncio.run(main())
