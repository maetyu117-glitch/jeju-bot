"""새로 시작: 모두 백만원, 물건·주식·빚 비움, 한 번만, 원본 남김."""
import os, sqlite3, sys, logging, json, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
import bot as B, games as G, shop as S, season as X, wins, pearl, volcano, loan, work, party, fight
logging.disable(logging.CRITICAL)
db = __import__("bigdb").connect(":memory:", check_same_thread=False); sqlite3.connect(sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "jeju.db")).backup(db)
G.setup(db, None, B.mention, B.prem); S.init(db); loan.setup(); party.setup(); work.setup(); fight.setup(1); volcano.setup(1)
bad = []
def ok(c, n):
    print("OK " if c else "!!!", n)
    if not c: bad.append(n)
one = lambda q, *a: db.execute(q, a).fetchone()[0]
db.execute("DELETE FROM kv WHERE k=?", (X.MARK,))
for t in X.COPY + ("kv",): db.execute(f"DROP TABLE IF EXISTS s1_{t}")
db.execute("INSERT OR REPLACE INTO wallet(chat_id,user_id,name,points) VALUES(-9,1,'가',?)", (5000 * 10**20,)); db.execute("INSERT OR REPLACE INTO assets VALUES(-9,1,'티라노사우루스',2,0)")
db.execute("INSERT OR REPLACE INTO holdings VALUES(-9,1,'감귤바이오',5,5)"); db.execute("INSERT OR REPLACE INTO kv VALUES('event_pot:-9','99999999999999999999')")
n, users = one("SELECT COUNT(*) FROM wallet"), one("SELECT COUNT(*) FROM users"); a = one("SELECT COUNT(*) FROM assets")
ok(X.start(), "처음 한 번 바꿈")
ok({r[0] for r in db.execute("SELECT points FROM wallet")} == {1_000_000} and one("SELECT COUNT(*) FROM wallet") == n, f"{n}명 모두 백만원")
ok(not any(one(f"SELECT COUNT(*) FROM {t}") for t in ("assets", "holdings", "work_gear")) and not one("SELECT COUNT(*) FROM loans WHERE done=0"), "물건·주식·장비·빚 비움")
ok(one("SELECT COUNT(*) FROM users") == users, "레벨·출석은 그대로")
ok(int(one("SELECT points FROM s1_wallet WHERE chat_id=-9 AND user_id=1")) == 5000 * 10**20 and one("SELECT COUNT(*) FROM s1_assets") == a, "원본 남김")
ok(wins.pot(-9) == wins.POT_FIRST and S.left_of(-9, "티라노사우루스") == 1, "잭팟 처음부터 · 상점 수량 처음부터")
ok(all(json.loads(v)["prize"] == volcano.PRIZE for v, in db.execute("SELECT v FROM kv WHERE k LIKE 'volcano:%'")), "한라산 상금")
G.change(-9, 1, 500); ok(not X.start() and one("SELECT points FROM wallet WHERE chat_id=-9 AND user_id=1") == 1_000_500, "두 번은 안 바꿈")
print("끝 실패", len(bad))
