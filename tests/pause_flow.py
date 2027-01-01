"""게임 끄기·켜기 (텔레그램에 아무것도 안 보냄)"""
import asyncio, os, sqlite3, sys, time
from types import SimpleNamespace as N
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import bot, bigdb, games as G, holdem, pause as P, event, ox, number, quiz, winners, boss, news9, clips, subin, talk, give, leave, evad
from telegram.ext import ApplicationHandlerStop
bad, said, ran = [], [], []
def ok(c, n): print("OK " if c else "!!!", n); c or bad.append(n)
G.db = db = bigdb.connect(":memory:"); bot.db = db; G.prem_fn = lambda t: t
for n, q in sqlite3.connect(f"file:{bot.BASE}/jeju.db?mode=ro", uri=True).execute("SELECT name, sql FROM sqlite_master WHERE type='table' AND sql NOT NULL AND name NOT LIKE 'sqlite%'"): db.execute(q)
async def say(m, t, **k): said.append(t); return N(delete=lambda: asyncio.sleep(0, said.append("지움")))
G.say = say; A = -1001; P.setup(9); bot.rooms.seen = lambda *a: None; P.SHOW = 0
U = lambda i: N(id=i, full_name=f"회원{i}", is_bot=False, username=None, first_name="a"); M = lambda: N(chat_id=A, get_bot=lambda: None, reply_to_message=None, chat=N(id=A), text="")
mods = dict(event="이벤트", ox="ox", number="숫자", quiz="초성퀴즈", winners="당첨자", boss="방장", news9="오늘뉴스", clips="영상", subin="수빈", talk="채팅왕", give="선물주기", leave="탈퇴", evad="공지")
for n, w in mods.items():
    def f(n=n, w=w):
        async def h(m, u, c, *a): return c.split()[0] == w and not ran.append(n)
        return h
    setattr(sys.modules[n], "handle", f())
async def g(m, u, c): ran.append("게임:" + c); return True
real = G.handle; G.handle = g; holdem.touch = lambda *a: None
bot.KEYWORDS = {"출석": lambda m, u: asyncio.sleep(0, ran.append("출석")), "지갑": lambda m, u: asyncio.sleep(0, ran.append("지갑")), "낚시": lambda m, u: asyncio.sleep(0, ran.append("낚시"))}
for m in ("volcano", "fight", "loan", "party", "salary", "attend", "box", "newbok", "wins", "work", "who", "jo", "mission", "comp", "store", "delivery", "heist", "rain", "sports"):
    getattr(bot, m).handle = lambda *a: asyncio.sleep(0, False)
run = lambda i, c: asyncio.run(bot.run_command(M(), U(i), c, N(bot=None)))
run(1, "플 10000"); ok(ran[-1] == "게임:플 10000", "평소엔 게임 됨"); run(1, "게임끄기"); ok("방장만" in said[-1] and not P.closed(A), "회원은 못 끔")
import fx_misc
db.execute("DELETE FROM wallet"); G.balance(A, U(1)); st = holdem.new_table(A, 10000); holdem.sit(st, U(1)); b = G.balance(A, U(1))
run(9, "게임 끄기"); ok(P.closed(A) and "쉬어요" in said[-1], "방장이 끔"); ok(G.balance(A, U(1)) == b + 10000, "모집 중이던 홀덤은 돌려줌")
ran.clear(); said.clear()
for c in ("플 10000", "홀덤", "낚시", "번개 5만", "블랙잭", "프리스핀"): run(1, c)
run(9, "슬롯"); ok(not ran and sum("이벤트 시간" in x for x in said) == 1, "게임은 다 막고 안내는 한 번만")
for n, w in mods.items(): run(9, w)
ok(ran == list(mods), "이벤트·퀴즈·방장 명령은 됨"); ran.clear(); run(1, "출석"); run(1, "지갑"); ok(ran == ["출석", "지갑"], "출석·지갑은 됨")
def btn(d):
    a = []; q = N(data=d, message=N(chat=N(id=A)), answer=lambda t, **k: asyncio.sleep(0, a.append(t)))
    try: asyncio.run(P.on_update(N(callback_query=q), None)); return True
    except ApplicationHandlerStop: return False
ok(all(btn(x) for x in ("ev:3", "gt:ok", "ox:1", "oxa:2:O", "bj:h:1", "hl:c:1:1", "hd:c:aa:1", "hd:see:aa:1", "g:출석")) and not any(btn(x) for x in ("hd:again:1:0", "hd:join:a:1", "hd:go:a:1", "g:낚시", "bx:1", "rn:1", "vo:1", "hs:1", "sh:1", "pt:1")), "버튼: 이벤트와 하던 판만")
t = []; asyncio.run(P.quiet(lambda c: asyncio.sleep(0, t.append(1)))(N(job=N(data=A)))); ok(not t, "돈벼락·배달은 쉼")
run(9, "게임끄기"); ok("이미" in said[-1], "두 번 끄기"); run(9, "게임켜기"); ok(not P.closed(A) and "다시 열" in said[-1] and btn("hd:again:1:0"), "다시 켬"); ran.clear(); run(1, "플 10000"); ok(ran == ["게임:플 10000"], "켜면 바로 됨")
print("문제", len(bad), bad)
