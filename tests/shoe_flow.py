"""바카라 60판마다 새 슈 (텔레그램에 아무것도 안 보냄)."""
import asyncio, os, random, sqlite3, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import fx_bac, games as G, news9
ok = lambda c, n: print("OK " if c else "!!!", n)
G.db = __import__("bigdb").connect(":memory:", check_same_thread=False)
G.db.execute("CREATE TABLE kv(k TEXT PRIMARY KEY, v TEXT)")
for i in range(59): G.shoe_step(5, "P")
ok(G.shoe_now(5) == ("P" * 59, 1), "59판까지는 1번째 슈")
ok(G.shoe_step(5, "B") == ("P" * 59, 1), "60번째 판도 1번째 슈")
ok(G.shoe_now(5) == ("", 2), "60판이 차면 2번째 슈, 그림장 비움")
ok(G.shoe_step(5, "T") == ("", 2) and G.shoe_now(5) == ("T", 2), "새 슈 첫 판")
G.db.execute("INSERT INTO kv VALUES('bacroad:6', ?)", ("PB" * 60,))
ok(G.shoe_now(6) == ("", 2), "예전 기록 120판은 다음 판부터 새 슈")
# 실제 play(): 동시에 쳐도 안 빠지고, 60번째에 새 슈 영상이 결과 뒤에 나감
G.db.execute("CREATE TABLE IF NOT EXISTS reveal(a)")
log = []
class V(bytes): reveal = .01
def fake(*a, road=(), shoe=None, **k): log.append(("hand", len(road), shoe)); return V(b"x")
fx_bac.baccarat_video = fake
fx_bac.shoe_video = lambda road, no: (log.append(("shoe", len(road), no)), b"y")[1]
G.balance = lambda c, u: 10 ** 9; G.change = lambda *a: 1; news9.note = lambda *a, **k: None
G._reveal_save = lambda *a: None
async def cap(*a): pass
G._reveal_caption = cap; G.PLAY_COOLDOWN = 0; G.prem_fn = lambda t: t; G.mention = lambda u: "가"; G.REVEAL_LAG = -3
class S: chat_id, message_id = 7, 1
class Bot:
    async def send_video(self, c, f, **k): log.append(("sent", k["caption"]))
class M:
    chat_id = 7
    def get_bot(self): return Bot()
    async def reply_video(self, *a, **k): return S()
class U:
    full_name = "가"
    def __init__(s, i): s.id = i
async def main():
    G.db.execute("INSERT INTO kv VALUES('bacroad:7', ?)", ("P" * 57,))
    p = G.parse("플 1000")
    await asyncio.gather(*(G.play(M(), U(i), p) for i in range(4)))
    await asyncio.sleep(.5)
asyncio.run(main())
ok(sorted(x[1:] for x in log if x[0] == "hand") == [(0, (2, 60)), (57, (1, 60)), (58, (1, 60)), (59, (1, 60))], "넷이 동시에 쳐도 한 판도 안 빠짐")
ok([x[1:] for x in log if x[0] == "shoe"] == [(60, 1)] and sum(x[0] == "sent" for x in log) == 1, "새 슈 영상은 딱 한 번")
ok(G.shoe_now(7)[1] == 2 and len(G.shoe_now(7)[0]) == 1, "넘친 한 판은 2번째 슈 첫 판")
m = [G.g_baccarat("플")[0] for _ in range(200000)]
ok(abs(sum(m) / len(m) - .9876) < .01, f"확률 그대로 {sum(m) / len(m):.3f}")
