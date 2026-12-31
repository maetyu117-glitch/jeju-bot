"""재산순위에 주식 포함 (텔레그램에 아무것도 안 보냄)."""
import os, sqlite3, sys
from types import SimpleNamespace as N
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
import bot as B, games as G, shop as S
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
ok("주식만 가진 사람도 1위", a[1].startswith("🥇 나") and "주식" in a[1] and "대표" not in a[1]); ok("물건 + 주식", a[2].startswith("🥈 가") and S.short(base + q // 3 * p) in a[2] and "대표 롤렉스" in a[2])
ok("없는 사람은 안 나옴", len(a) == 3); db.execute("UPDATE holdings SET qty=? WHERE user_id=2 AND chat_id=?", (890 * 10**16 // p, C)); ok("큰 금액", "889경" in S.rank_text(C) or "890경" in S.rank_text(C))
print("문제", len(bad), bad)
