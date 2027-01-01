"""본방은 수다, 게임은 게임방 (텔레그램에 아무것도 안 보냄)"""
import asyncio, os, sys
from types import SimpleNamespace as N
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import bot, bigdb, games as G, rooms as R, pause as P, holdem
from telegram.ext import ApplicationHandlerStop
bad, said, made = [], [], []
def ok(c, n): print("OK " if c else "!!!", n); c or bad.append(n)
G.db = db = bigdb.connect(":memory:"); bot.db = db; G.prem_fn = bot.prem; db.execute("CREATE TABLE kv(k TEXT PRIMARY KEY, v TEXT)")
A, B, S = -1001, -1002, -1003; R.setup(A, 9); P.setup(9); P.SHOW = 0; holdem._table = lambda c: None; run = asyncio.run
async def say(m, t, **k): said.append((m.chat_id, t, k.get("reply_markup"))); return N(delete=lambda: asyncio.sleep(0))
G.say = say
class T:
    async def get_chat(s, c): return N(username=None)
    async def create_chat_invite_link(s, c, **k): made.append(c); return N(invite_link=f"https://t.me/+x{-c}")
M = lambda c: N(chat_id=c, get_bot=lambda: T()); U = lambda i: N(id=i); urls = lambda: [r[0].url for r in said[-1][2].inline_keyboard] if said[-1][2] else []
go = lambda i, w, c=A: run(P.handle(M(c), U(i), w))
go(9, "게임방으로"); ok("연결되지" in said[-1][1] and not P.closed(A), "게임방이 없으면 안 옮김"); run(R.handle(M(A), U(1), "방")); ok("준비 중" in said[-1][1] and not urls(), ".방 (연결 전)")
R._kv("rooms:game", B); R._apply(); go(1, "게임방으로"); ok(not P.closed(A), "회원은 못 옮김"); go(9, "게임방으로", B); ok("소통방(본방)" in said[-1][1] and not P.closed(B), "게임방에서는 안 됨")
go(9, "게임 방으로"); ok(P.closed(A) and P.moved(A) == B and not P.closed(B) and urls() == ["https://t.me/+x1002"], "옮김: 본방만 닫힘 + 버튼"); print(said[-1][1])
run(P.tell(M(A))); ok("게임방" in said[-1][1] and urls() and made == [B], "본방에서 게임을 치면 게임방 버튼, 주소는 한 번만 만듦")
R._kv("sports:room", S); run(R.handle(M(A), U(1), "방 안내")); ok(len(urls()) == 2 and "스포츠방" in said[-1][1], ".방 안내"); print(said[-1][1])
def btn(c):
    a = []
    try: run(P.on_update(N(callback_query=N(data="g:낚시", message=N(chat=N(id=c)), answer=lambda t, **k: asyncio.sleep(0, a.append(t)))), None)); return ""
    except ApplicationHandlerStop: return a[0]
ok("게임방" in btn(A) and not btn(B), "본방 옛 버튼은 안내, 게임방은 됨")
t = []; tick = P.quiet(lambda c: asyncio.sleep(0, t.append(c.job.data))); c = N(bot=None, job=N(data=A)); run(tick(c)); ok(t == [B], "돈벼락·배달은 게임방에"); go(9, "게임끄기", B); run(tick(c)); ok(t == [B] and P.closed(B), "게임방도 따로 끔"); go(9, "게임켜기", B)
go(9, "게임끄기"); ok(P.closed(A) and not P.moved(A), "이벤트 때 끄기는 그대로"); go(9, "게임켜기"); ok(not P.closed(A), "켜면 본방에서도 다시 됨"); go(9, "게임방으로"); R._kv("rooms:game", 0); R._apply(); ok(not P.closed(A), "게임방 연결을 풀면 본방에서 다시 됨")
R._kv("rooms:game", B); R._apply(); bot.GROUP_ID = A; bot.GROUP_URL = "https://t.me/+main"; run(R.links(T())); txt = lambda kb: [[(b.text, b.url or b.callback_data) for b in r] for r in kb.inline_keyboard]
k = str(txt(bot.notice_kb())); ok("+x1002" in k and "+x1003" in k and "일터" not in k and "출석" in k, "공지 버튼: 게임방·스포츠방, 막힌 게임 버튼은 뺌"); print(txt(bot.game_kb(A)))
k = str(txt(bot.game_kb(B))); ok("일터" in k and "+x1002" not in k and "+x1003" in k and "+main" in k, "게임방 메뉴: 게임 그대로 + 스포츠방·소통방"); ok("+x1002" in str(txt(bot.welcome_kb(A))), "환영 글 버튼")
import sports as Z; Z.links[:] = [("소통방", "https://t.me/+main")]; ok("+x1002" in str(txt(Z._kb())), "스포츠방 글에도 게임방 버튼"); ok(all(P.passes(b[1]) for r in txt(bot.game_kb(A))[1:] for b in r), "소통방 메뉴 버튼은 다 됨")
import mission as Mi, loan as L; sent = []
async def sm(c, t, **k): sent.append(c)
Mi.news = lambda d, c: "미션" if c == A and not sent else ""; run(Mi.tick(N(bot=N(send_message=sm), job=N(data=A)))); ok(sent == [B], "미션 알림은 게임방에"); ok(R.where(A, 77) == B and R.play(A) == B and R.play(B) == B, "업적·대출·1조 글도 게임방에")
said.clear(); db.execute("CREATE TABLE IF NOT EXISTS users(chat_id, user_id)"); ok(P.closed(A) and not P.free("미션") and not P.free("업적"), "소통방에서 .미션 을 치면 게임방 안내")
go(9, "게임켜기"); ok("일터" in str(txt(bot.game_kb(A))), "다시 켜면 게임 버튼도 돌아옴"); ok(R.play(A) == A, "다시 켜면 미션 알림도 소통방에")
ic = [(b.text, b.api_kwargs.get("style"), bool(b.api_kwargs.get("icon_custom_emoji_id"))) for kb in (run(R.doors(T())), bot.game_kb(B), Z._kb()) for r in kb.inline_keyboard for b in r if b.url]; ok(all(x[1] and x[2] for x in ic), "방 버튼은 모두 색 + 프리미엄 아이콘"); print(ic)
async def gc_test():
    import gc
    asyncio.get_running_loop().set_task_factory(bot._keep); hit = []
    async def late(): await asyncio.get_running_loop().create_future() if 0 else await asyncio.sleep(.05); hit.append(1)
    asyncio.ensure_future(late()); gc.collect(); await asyncio.sleep(.1); return hit and not [t for t in bot._alive if t is not asyncio.current_task()]
ok(run(gc_test()), "맡겨 둔 일 붙잡기")
print("문제", len(bad), bad)
