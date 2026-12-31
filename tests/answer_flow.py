"""버튼 응답이 느리거나 실패해도 블랙잭 더블이 끝까지 진행되고 돈이 맞는지."""
import asyncio, os, sqlite3, sys, time
from types import SimpleNamespace as N
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
import bot as B, games as G, bj, news9
from telegram import CallbackQuery, User
db = __import__("bigdb").connect(":memory:", check_same_thread=False); sqlite3.connect(os.path.join(ROOT, "jeju.db")).backup(db)
G.setup(db, None, B.mention, B.prem); news9.setup(1)
class V(bytes): reveal = 0
bj.final_video = lambda *a: V(b"x"); G._reveal_save = lambda *a: None
async def no(*a): pass
G._reveal_caption = no
async def main():
    async def slow(self, *a, **k): await asyncio.sleep(1); raise RuntimeError("Query is too old")
    B._answer = slow
    u = User(1, "테스트", False); G.balance(-7, u); db.execute("UPDATE wallet SET points=500 WHERE chat_id=-7 AND user_id=1")
    async def em(*a, **k): pass
    msg = N(chat_id=-7, message_id=3, edit_media=em, edit_caption=em)
    bj._save(-7, "m1", {"uid": 1, "name": "테스트", "base": 100, "cur": 0, "hands": [{"c": [("5", "♠"), ("6", "♥")], "bet": 100, "dbl": False, "done": False}], "d": [("9", "♦"), ("8", "♣")], "t": time.time()})
    q = CallbackQuery("1", u, "c", data="bj:d:m1"); q._unfreeze(); q.message = msg
    t = time.time(); await bj.on_button(N(callback_query=q), None); dt = time.time() - t
    left = db.execute("SELECT points FROM wallet WHERE chat_id=-7 AND user_id=1").fetchone()[0]
    ok = bj._load(-7, "m1") is None and left in (400, 600, 800) and dt < .8
    print("OK " if ok else "!!!", "더블 끝까지 진행", f"{dt:.2f}초", "지갑", left); await asyncio.sleep(1.2)
asyncio.run(main())
