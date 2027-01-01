"""채널 구독 필수 (텔레그램에 아무것도 안 보냄)."""
import asyncio, os, sys
from types import SimpleNamespace as N
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import gate as T, boss
from telegram.ext import ApplicationHandlerStop
bad, kv, sent, gone, subs, asked = [], {}, [], [], {2}, []
def ok(c, n): print("OK " if c else "!!!", n); c or bad.append(n)
class Bot:
    err = None
    async def get_chat_member(s, c, u):
        asked.append(u); assert c == -9
        if s.err: raise Exception(s.err)
        return N(status="member" if u in subs else "left")
    async def send_message(s, c, t, **k):
        sent.append(t); m = N(message_id=len(sent)); m.delete = lambda: asyncio.sleep(0, gone.append("안내")); m.edit_text = lambda t, **k: asyncio.sleep(0, sent.append("고침" + t)); return m
async def adm(c, chat, u): return u == 5
T.setup(-7, -9, 1, kv.get, kv.__setitem__, lambda t: t, lambda: None, adm); T.GAP = 0
def msg(uid, text="안녕", chat=-7, sc=None, auto=False, **k):
    d = dict(new_chat_members=(), left_chat_member=None, pinned_message=None, new_chat_title=None, new_chat_photo=(), video_chat_started=None, video_chat_ended=None, video_chat_participants_invited=None); d.update(k)
    return N(chat_member=None, effective_user=N(id=uid, is_bot=False, full_name=f"회원{uid}"), message=N(chat_id=chat, text=text, sender_chat=sc, is_automatic_forward=auto, delete=lambda: asyncio.sleep(0, gone.append(uid)), **d))
cm = lambda uid, st: N(message=None, chat_member=N(chat=N(id=-9), new_chat_member=N(status=st, user=N(id=uid))))
bot = Bot(); ctx = N(bot=bot)
async def go(u):
    try: await T.on_update(u, ctx); return True
    except ApplicationHandlerStop: return False
async def main():
    ok(await go(msg(2)) and await go(msg(2)) and asked == [2], "구독한 사람은 통과 (한 번만 확인)")
    ok(not await go(msg(3)) and gone == [3], "안 한 사람 글은 지움"); ok(not await go(msg(3, ".바카라")) and not await go(msg(4, None)), "명령어·사진도 막음")
    await asyncio.sleep(1.2); ok(len(sent) == 1 and "회원3" in sent[0] and "회원4" in sent[0], "안내는 묶어서 하나"); print(sent[0])
    subs.add(4); await go(cm(4, "member")); ok(sent[-1].startswith("고침") and "회원4" not in sent[-1] and "회원3" in sent[-1] and "안내" not in gone, "묶은 안내에서 구독한 사람만 빠짐"); await go(cm(3, "member")); ok(gone[-1] == "안내" and not T._open, "다 구독하면 안내가 사라짐"); subs.discard(4); T._ok.clear()
    subs.add(3); await go(cm(3, "member")); ok(await go(msg(3)), "구독하면 바로 채팅"); subs.discard(3); await go(cm(3, "left")); ok(not await go(msg(3)), "구독을 끊으면 다시 막음"); subs.add(4); ok(await go(msg(4)), "소식을 놓쳐도 다시 확인해서 통과")
    ok(await go(msg(5)) and await go(msg(1)) and await go(msg(777000)) and await go(msg(8, auto=True)) and await go(msg(8, sc=N(id=-7, title="방"))) and await go(msg(8, new_chat_members=(1,))), "관리자·방장·채널 자동 글·입장 알림은 그대로")
    ok(not await go(msg(8, sc=N(id=-55, title="내채널"))), "개인 채널 이름으로 우회 막음"); ok(await go(msg(8, chat=-70)) and await go(msg(8, chat=8)), "다른 방·1:1은 상관없음")
    bot.err = "Timed out"; ok(await go(msg(9)), "확인이 안 되면 막지 않음"); bot.err = "Bad Request: user not found"; ok(not await go(msg(9)), "채널에 없는 사람"); bot.err = None
    ok(not await go(msg(1, ".채널필수 끄기")) and await go(msg(10)) and not await go(msg(1, ".채널필수 켜기")) and not await go(msg(10)), "방장이 끄고 켬"); ok(not await go(msg(10, ".채널필수 끄기")) and T.on(), "회원은 못 끔")
async def link():
    made, url, ap = [], [], []
    class L:
        async def create_chat_invite_link(s, c, name, creates_join_request): made.append((c, creates_join_request)); return N(invite_link="https://t.me/+new")
    T.use_link = url.append; await T.open_link(L()); await T.open_link(L()); ok(made == [(-9, False)] and url == ["https://t.me/+new"] * 2, "바로 입장 링크는 한 번만 만들고 계속 씀")
    rq = lambda c: N(chat_join_request=N(chat=N(id=c), from_user=N(id=3), approve=lambda: asyncio.sleep(0, ap.append(c))))
    await T.on_request(rq(-9), ctx); await T.on_request(rq(-7), ctx); ok(ap == [-9], "채널 입장 요청만 바로 승인")
asyncio.run(link())
async def press():
    al = []; bq = lambda u: N(callback_query=N(from_user=N(id=u), answer=lambda s, show_alert: asyncio.sleep(0, al.append((s[0], show_alert)))))
    subs.discard(3); await T.on_button(bq(3), ctx); subs.add(3); await T.on_button(bq(3), ctx); subs.discard(3); T._ok[3] = 9e12; await T.on_button(bq(3), ctx)
    ok(al == [("❌", True), ("✅", True), ("❌", True)] and 3 not in T._ok, "구독 확인 버튼 (기억 말고 새로 확인)")
asyncio.run(press()); asked.clear(); T._ok.clear()
asyncio.run(main()); ok(len(boss.BOOK) < 4096, f"명령어집 길이 {len(boss.BOOK)}"); print("문제", len(bad), bad)
