"""게임방: 본방과 같은 지갑 (텔레그램에 아무것도 안 보냄)."""
import asyncio, os, sqlite3, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import bot, bigdb, games as G, rooms as R, comp, store, heist, mission, news9, sports, wins, work, party, box
bad = []
def ok(c, n): print("OK " if c else "!!!", n); c or bad.append(n)
G.db = db = bigdb.connect(":memory:"); bot.db = db
new = {"comp", "comp_out", "store", "heist", "heist_crew", "mission_cnt", "mission_done", "sports_game"}
for n, q in sqlite3.connect(f"file:{bot.BASE}/jeju.db?mode=ro", uri=True).execute("SELECT name, sql FROM sqlite_master WHERE type='table' AND sql NOT NULL AND name NOT LIKE 'sqlite%'"): n in new or db.execute(q)
for m in (comp, store, heist, mission): m.setup()
A, B, C = -1001, -1002, -1003; R.setup(A, 9); sports.setup(9, A); said = []
class O:
    def __init__(s, **k): s.__dict__.update(k)
async def say(m, t, **k): said.append((m.chat_id, t)); return O(chat_id=m.chat_id, message_id=7)
G.say = say; U = O(id=2, full_name="가나", is_bot=False); bot.GROUP_ID = A
up = lambda t, u=9, c=B, sc=None: O(message=O(chat_id=c, chat=O(type="supergroup"), text=t, sender_chat=sc), effective_user=O(id=u), effective_chat=O(id=c, type="supergroup"))
run = asyncio.run
ok(not bot.in_group(up("", c=B)), "연결 전엔 모르는 방"); run(R.outside(up(".게임방연결", 3))); ok(not R.game(), "방장만"); ok(run(R.outside(up(".게임방 연결"))) and R.game() == B and bot.in_group(up("", c=B)) and bot.in_group(up("", c=A)) and not bot.in_group(up("", c=C)), "연결")
ok(not run(sports.outside(up(".바카라", c=B), None)), "게임방 글은 스포츠가 안 가로챔")
b = G.balance(A, U); G.change(B, 2, 500); ok(G.balance(A, U) == G.balance(B, U) == b + 500 and db.execute("SELECT COUNT(*) FROM wallet").fetchone()[0] == 1, "같은 지갑")
news9.note(B, 2, "game", "바카라", -10000, bet=10000); ok(comp.get(A, 2)[0] == comp.get(B, 2)[0] == 10000 and mission.count(mission.today(), A, 2) == mission.count(mission.today(), B, 2), "콤프·미션 같이")
wins.pot(B, 777); ok(wins.pot(A) == 777, "잭팟 같이"); db.execute("INSERT INTO kv(k, v) VALUES(?, '1')", (f"reveal:{B}:5",)); ok(db.execute("SELECT 1 FROM kv WHERE k=?", (f"reveal:{B}:5",)).fetchone() and not db.execute("SELECT 1 FROM kv WHERE k=?", (f"reveal:{A}:5",)).fetchone(), "결과 글은 방마다 따로")
m = O(chat_id=B, get_bot=lambda: None); run(heist.handle(m, U, "은행털기 10000")); ok(heist._open(B) and not heist._open(A) and G.balance(A, U) == b + 500 - 10000, "은행 털기는 그 방에서, 돈은 같은 지갑"); heist.cancel(1); ok(G.balance(A, U) == b + 500, "환불")
R.seen(B, 2); ok(R.where(A, 2) == B and R.where(A, 3) == A and R.where(C, 2) == C, "축하 글은 게임한 방에")
run(R.outside(up(".게임방해제"))); ok(not R.game() and G.balance(A, U) == b + 500, "해제해도 본방 지갑 그대로"); R._kv("rooms:game", B); R.setup(A, 9); ok(R.game() == B, "다시 켜도 이어짐")
print("문제", len(bad), bad)
