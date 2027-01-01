"""이벤트 참여 명단을 가짜 봇으로 시험 (텔레그램에 아무것도 안 보냄)."""
import asyncio, os, re, sqlite3, sys
from types import SimpleNamespace as N
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
import event, leave
out, post, ans, st = [], [""], [""], {"mid": 10, "edits": 0, "del": []}
class Bot:
    async def send_message(s, c, t, **k): st["mid"] += 1; post[0] = t; st["kb"] = k["reply_markup"]; return N(message_id=st["mid"])
    async def edit_message_text(s, t, **k): assert k["message_id"] == st["mid"]; post[0] = t; st["kb"] = k["reply_markup"]; st["edits"] += 1
    async def delete_message(s, c, m): st["del"].append(m)
async def say(m, t, **k): assert len(re.sub("<[^>]+>", "", t)) < 4096; out.append(t)
db = __import__("bigdb").connect(":memory:"); b = Bot(); leave.setup(db, say, lambda x: x, -100, 1); event.setup(db, say, lambda x: x, 1); event.GAP = .05
M = N(chat_id=-100)
async def cmd(t, uid=1): return await event.handle(M, N(id=uid), t, b)
async def tap(uid, eid=1, name=None):
    async def answer(t="", **k): ans[0] = t
    await event.on_button(N(callback_query=N(data=f"ev:{eid}", message=M, answer=answer, from_user=N(id=uid, is_bot=False, full_name=name or f"사람{uid}"))), N(bot=b))
def ok(n, c): print("OK " if c else "!!!", n)
async def main():
    ok("다른 명령은 통과", not await cmd("플 1000"))
    await cmd("이벤트 쿠폰", 5); ok("남은 못 엶", "방장만" in out[-1])
    await cmd("이벤트 배민쿠폰 <20만원>"); ok("열기", "&lt;20만원&gt;" in post[0] and st["kb"])
    await tap(7, name="<b>회원</b>"); ok("참여", "1번" in ans[0] and "1. " in post[0] and "&lt;b&gt;회원" in post[0])
    await tap(7); ok("두 번 눌러도 한 번", "이미" in ans[0] and "1명" in post[0])
    st["edits"] = 0; await asyncio.gather(*(tap(i) for i in range(100, 200))); await asyncio.sleep(.1)
    ok(f"100명이 한꺼번에 → 글 고치기 {st['edits']}번", "101명" in post[0] and st["edits"] <= 2 and "외 21명" in post[0] and len(re.sub("<[^>]+>", "", post[0])) < 4096)
    db.execute("INSERT INTO left_ban VALUES(-100,7,'x',0)"); n = len(out); await cmd("명단"); txt = "\n".join(out[n:]); ok("명단 전체 + 나간 사람 표시", "101. " in txt and txt.count("(나감)") == 1)
    n = len(out); await cmd("명단", 5); ok("남은 명단 못 봄", "방장만" in out[-1])
    old = st["mid"]; await cmd("이벤트", 5); ok("다시 올리기 (예전 글 삭제)", st["mid"] == old + 1 and st["del"][-1] == old)
    await cmd("이벤트 또"); ok("겹쳐 열기 막음", "먼저" in out[-1])
    await cmd("마감"); ok("마감", "마감" in post[0] and st["kb"] is None); await tap(500); ok("마감 뒤 참여 막음", "마감" in ans[0])
    await cmd("마감취소", 5); ok("남은 다시 못 엶", "방장만" in out[-1]); await cmd("마감취소"); ok("마감취소: 명단 그대로", "101명" in post[0] and st["kb"]); await tap(501); await asyncio.sleep(.1); ok("다시 연 뒤 참여", "102번" in ans[0] and "102명" in post[0]); await cmd("마감")
    await cmd("이벤트 새것"); await tap(7, 2); ok("새 이벤트는 1번부터", "1번" in ans[0]); await tap(8, 1); ok("옛 버튼 막음", "마감" in ans[0])
asyncio.run(main())
