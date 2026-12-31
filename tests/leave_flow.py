"""나가면 차단 · .입장허용 을 가짜 봇으로 시험 (텔레그램에 아무것도 안 보냄)."""
import asyncio, os, re, sqlite3, sys
from types import SimpleNamespace as N
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
import leave
calls, out, now = [], [], ["left"]
class Bot:
    async def get_chat_member(s, c, u): return N(status=now[0])
    async def ban_chat_member(s, c, u): calls.append(("ban", u))
    async def unban_chat_member(s, c, u, only_if_banned): calls.append(("unban", u))
async def say(m, t, **k): out.append(t)
leave.setup(__import__("bigdb").connect(":memory:"), say, lambda x: x, -100, 1)
async def ev(old, new, uid=7, by=None, bot=False, chat=-100, inn=True):
    calls.clear(); u = N(id=uid, is_bot=bot, full_name=f"사람{uid}")
    await leave.on_member(N(chat_member=N(chat=N(id=chat), old_chat_member=N(status=old, is_member=inn), new_chat_member=N(status=new, user=u), from_user=N(id=by or uid))), N(bot=Bot()))
    return list(calls)
def ok(n, c): print("OK " if c else "!!!", n)
async def main():
    ok("스스로 나감 → 차단", await ev("member", "left") == [("ban", 7)])
    ok("채팅 제한 중 나감 → 차단", await ev("restricted", "left", 8) == [("ban", 8)])
    for n, a in (("관리자 나감", ("administrator", "left")), ("방장 계정", ("member", "left", 1)), ("관리자가 내보냄", ("member", "left", 9, 1)), ("관리자가 차단", ("member", "kicked", 9, 1)),
                 ("차단 풀림", ("kicked", "left", 9, 1)), ("입장", ("left", "member", 9)), ("봇", ("member", "left", 9, None, True)), ("다른 방", ("member", "left", 9, None, False, -5))):
        ok(n + " → 그대로", await ev(*a) == [])
    now[0] = "member"; ok("이미 돌아옴 → 그대로", await ev("member", "left", 9) == []); now[0] = "left"
    await leave.handle(None, N(id=5), "입장허용 전부", Bot()); ok("남이 쓰면 거절", "방장만" in out[-1] and not calls)
    await leave.handle(None, N(id=1), "입장허용", Bot()); ok("목록", "2명" in out[-1])
    await leave.handle(None, N(id=1), "입장허용 사람7", Bot()); ok("이름으로 풀기", calls == [("unban", 7)] and "1명" in out[-1])
    ans = []
    async def answer(t, **k): ans.append(t)
    async def edit(t, **k): out.append(t)
    for who in (5, 1): await leave.on_button(N(callback_query=N(from_user=N(id=who), data="lv:8", answer=answer, message=N(edit_text=edit))), N(bot=Bot()))
    ok("버튼: 남은 거절, 방장은 풀림", "방장만" in ans[0] and "풀었" in ans[1] and calls[-1] == ("unban", 8) and "없어요" in out[-1])
asyncio.run(main())
