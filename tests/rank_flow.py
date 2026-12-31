"""재산순위에 주식 포함 (텔레그램에 아무것도 안 보냄)."""
import os, sqlite3, sys
from types import SimpleNamespace as N
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
import bot as B, games as G, shop as S
G.WALLET_MAX = 9999 * 10**20  # 계산 자체를 보려고 큰 금액 그대로 씀
db = __import__("bigdb").connect(":memory:"); sqlite3.connect(os.path.join(ROOT, "jeju.db")).backup(db); db.row_factory = B.db.row_factory
G.setup(db, None, B.mention, B.prem); S.init(db); C = -7; bad = []
def ok(n, c): print("OK " if c else "!!!", n); c or bad.append(n)
ok("아무도 없으면 안내", "아무도" in S.rank_text(C))
for i, n in ((1, "가"), (2, "나"), (3, "다")): G.balance(C, N(id=i, full_name=n))
db.execute("INSERT INTO assets(chat_id,user_id,item,qty) VALUES(?,1,'롤렉스',1)", (C,))
G._tick_stocks(); p = db.execute("SELECT price FROM stocks WHERE name='감귤바이오'").fetchone()[0]
base = S.price_of("롤렉스"); q = base * 3 // p
db.execute("INSERT INTO holdings VALUES(?,2,'감귤바이오',?,1)", (C, q)); db.execute("INSERT INTO holdings VALUES(?,1,'감귤바이오',?,1)", (C, q // 3))
t = S.rank_text(C); print(t); a = t.split("\n")
ok("주식만 가진 사람도 1위", a[1].startswith("🥇 나") and "주식" in a[1] and "대표" not in a[1]); ok("물건 + 주식", a[2].startswith("🥈 가") and G.fmt(base + q // 3 * p + G.balance(C, N(id=1, full_name="가"))) in a[2] and "대표 롤렉스" in a[2])
ok("지갑만 가진 사람도 나옴", len(a) == 4 and "💰" in a[3]); db.execute("UPDATE holdings SET qty=? WHERE user_id=2 AND chat_id=?", (890 * 10**16 // p, C)); ok("큰 금액", "8,89" in S.rank_text(C) or "8,900,000" in S.rank_text(C))
G.add_points(C, 3, 5000 * 10**20); db.commit(); t = S.rank_text(C).split("\n"); ok("지갑 5,000해면 1위", t[1].startswith("🥇 다 <b>500,0") and "💰 500,0" in t[1])
ok("금액 모양", [G.fmt(x) for x in (0, 3000, 12345, 10**8, 56389416 * 10**11, 10**20 + 778 * 10**16 + 5 * 10**15, -3 * 10**12)] == ["0원", "3,000원", "12,345원", "100,000,000원", "5,638,941,600,000,000,000원", "107,785,000,000,000,000,000원", "-3,000,000,000,000원"])
import news9
db.execute("DELETE FROM kv WHERE k='game_rec:from_daylog'"); db.execute("DROP TABLE IF EXISTS game_rec"); news9.setup(3)
n = db.execute("SELECT count(*) FROM daylog WHERE kind='game'").fetchone()[0]; m = db.execute("SELECT sum(win+lose+tie) FROM game_rec WHERE game!='대결'").fetchone()[0]; ok(f"지난 {n}판 옮김", n == m)
news9.setup(3); ok("두 번 안 옮김", m == db.execute("SELECT sum(win+lose+tie) FROM game_rec WHERE game!='대결'").fetchone()[0])
for g, v in (("바카라", 5), ("8바카라", 5), ("바카라", -5), ("바카라", 0), ("슬롯", -1)): news9.note(C, 1, "game", g, v)
news9.note(C, 1, "duel", "주사위", 10, 2)
ok("바카라 승률", news9.record(C, 1, "바카라") == "승률 <b>66.7%</b> · 2승 1패 1무"); ok("전체 승률", news9.record(C, 1) == "승률 <b>60.0%</b> · 3승 2패 1무"); ok("대결 진 사람", news9.record(C, 2) == "승률 <b>0.0%</b> · 0승 1패" and "없음" in news9.record(C, 9))
import asyncio
said = []
async def say(m, x, **k): said.append(x)
B.say = say; B.db = db; asyncio.run(B.do_myinfo(N(chat_id=C), N(id=1, full_name="가"))); print(said[-1]); ok(".내정보", "💰 지갑 <b>1,000,000원</b>" in said[-1] and "🃏 바카라" in said[-1])
print("문제", len(bad), bad)
