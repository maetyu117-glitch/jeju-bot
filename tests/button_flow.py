"""상점 버튼: 폰 폭에서 안 잘리고, 버튼 하나하나가 그대로 있는지."""
import os, sqlite3, sys
from types import SimpleNamespace as N
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
import bot as B, games as G, shop as S
db = __import__("bigdb").connect(":memory:", check_same_thread=False); sqlite3.connect(os.path.join(ROOT, "jeju.db")).backup(db)
G.setup(db, None, B.mention, B.prem); u = N(id=1, full_name="회원", is_bot=False); db.execute("DELETE FROM assets")
ok = lambda c, n: print("OK " if c else "!!!", n)
def rows(kb): return [[b.text for b in r] for r in kb.inline_keyboard]
def fits(kb): return all(len(r) == 1 or max(S._wide(b.text) + (1.7 if (b.api_kwargs or {}).get("icon_custom_emoji_id") else 0) for b in r) <= S.FIT[len(r)] + .001 for r in kb.inline_keyboard)
for k, sh in S.SHELVES.items():
    kb = S.view_shelf(-7, u, k)[2]; acts = [b.callback_data for r in kb.inline_keyboard for b in r]
    ok(fits(kb) and all(f"sh:1:b.{S.ORDER.index(i[0])}" in acts for i in sh[3]), f"{k} {[len(r) for r in kb.inline_keyboard]}")
ok(fits(S.view_store(-7, u)[2]), f"상점 {[len(r) for r in S.view_store(-7, u)[2].inline_keyboard]}")
for i, n in enumerate(S.ORDER): db.execute("INSERT INTO assets VALUES(-7,1,?,?,0)", (n, 1 + i % 3))
kb = S.view_sell(-7, u)[2]; ok(fits(kb), f"팔기 {rows(kb)[-4:]}")
ok([S._tag(x) for x in (10**20, 10**24, 27600 * 10**8, 105 * 10**11, 4675 * 10**5, 2805 * 10**8)] == [f"{x:,}원" for x in (10**20, 10**24, 27600 * 10**8, 105 * 10**11, 4675 * 10**5, 2805 * 10**8)], "짧은 값")
