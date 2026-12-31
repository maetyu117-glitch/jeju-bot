"""주식: 금액·주 수로 사고팔기 (텔레그램에 아무것도 안 보냄)."""
import re, asyncio, os, random, sqlite3, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import bot, games as G, news9
G.WALLET_MAX = 9999 * 10**20  # 계산 자체를 보려고 큰 금액 그대로 씀
ok = lambda c, n: print("OK " if c else "!!!", n)
db = __import__("bigdb").connect(":memory:")
for (q,) in sqlite3.connect(f"file:{bot.BASE}/jeju.db?mode=ro", uri=True).execute("SELECT sql FROM sqlite_master WHERE type='table' AND sql NOT NULL AND name NOT LIKE 'sqlite%'"): db.execute(q)
said = []
async def say(m, t, **k): said.append(t)
G.db = db; bot.db = db; G.say = say; G.mention = bot.mention; G.prem_fn = lambda t: t; G.PLAY_COOLDOWN = 0; G.REVEAL_LAG = 0
class O:
    def __init__(s, **k): s.__dict__.update(k)
class M:
    chat_id, message_id = 5, 77
    def __init__(s): s.cap, s.kb, s.vid = "", None, []
    async def reply_animation(s, b, caption=None, reply_markup=None, **k): s.cap, s.kb = caption, reply_markup; s.vid.append(b.read()); return s
    async def reply_video(s, b, caption=None, **k): s.cap = caption; s.vid.append(b.read()); return s
    async def edit_media(s, m, reply_markup=None): s.cap, s.kb = m.caption, reply_markup; s.vid.append(1)
    async def edit_caption(s, t, reply_markup=None, **k): s.cap, s.kb = t, reply_markup
U, V = O(id=1, full_name="가나", is_bot=False), O(id=2, full_name="다라", is_bot=False)
pt = lambda: db.execute("SELECT points FROM wallet WHERE user_id=1").fetchone()[0]
put = lambda n: (G.balance(5, U), db.execute("UPDATE wallet SET points=? WHERE user_id=1", (n,)))
K = 10**16
for n_, p_ in G.STOCK_START.items(): db.execute("INSERT INTO stocks VALUES(?,?,?,?)", (n_, p_, p_, time.time()))
P = {"매수 감귤바이오 1경": ("매수", "감귤바이오", "1경"), "돌하르방건설 매수 올인": ("매수", "돌하르방건설", "올인"), "매수 흑돼지 푸드 2경": ("매수", "흑돼지푸드", "2경"), "해녀수산 200경 매수": ("매수", "해녀수산", "200경"), "매수 해녀수산 200경": ("매수", "해녀수산", "200경"), "매수 200경 해녀": ("매수", "해녀", "200경"), "매수 감귤 5": ("매수", "감귤", "5"), "매도 감귤 5주": ("매도", "감귤", "5주"), "매도 감귤": ("매도", "감귤", None), "매도 감귤 전부": ("매도", "감귤", "전부"), "풀매수 감귤": ("매수", "감귤", "올인"), "매수 감귤 풀매수": None, "매수": ("매수", "", None), "주식 매수 해녀 1억5천만": ("매수", "해녀", "1억5천만"), "대결 1조": None}
for t, w in P.items():
    g = G.parse_trade(t)
    if w and g != w: ok(False, f"{t} {g}")
ok(G._find_stock("돌하르반건설") == "돌하르방건설" and G._find_stock("삼성전자") is None, "읽기와 이름 오타")
G._tick_stocks(); G._tick_stocks = lambda: None
pr = lambda n: db.execute("SELECT price FROM stocks WHERE name=?", (n,)).fetchone()[0]
hold = lambda n: (db.execute("SELECT qty, cost FROM holdings WHERE name=?", (n,)).fetchone() or (0, 0))
def go(t, w=1.0):
    m = M()
    async def f():
        r = await G.handle(m, U, t); await asyncio.sleep(w); return r
    r = asyncio.run(f()); return r, m
put(300 * K); p = pr("해녀수산"); r, m = go("매수 해녀수산 200경"); q = 200 * K // p
ok(r and hold("해녀수산") == (q, q * p) and pt() == 300 * K - q * p and 200 * K - q * p < p, f"200경어치 {q:,}주"); print(m.cap)
open("/private/tmp/claude-501/s/779565525304/scratchpad/trade.mp4", "wb").write(m.vid[-1])
b = pt(); go("매수 해녀 200경"); ok("더 필요" in said[-1] and pt() == b, said[-1])
go("해녀수산 50경 매도"); ok(hold("해녀수산")[0] == q - 50 * K // p and pt() == b + 50 * K // p * p, "50경어치 팔기")
go("매도 해녀 900경"); ok("전부" in said[-1], said[-1]); h = hold("해녀수산")[0]; go("매도 해녀 절반"); ok(hold("해녀수산")[0] == h // 2, "절반"); go("매도 해녀"); ok(hold("해녀수산") == (0, 0) and pt() == 300 * K, "전부 팔면 원금 그대로")
go("매수 감귤 5"); go("매수 감귤 3주"); ok(hold("감귤바이오")[0] == 8, "숫자만 쓰면 몇 주 (전과 같음)"); go("매도 감귤 전부")
go("매수 감귤 100"); go("매도 감귤 전부"); go("매수 감귤 1원"); ok("1주 값" in said[-1], said[-1]); go("매도 감귤 1억"); ok("없어요" in said[-1], said[-1])
put(9999 * 10**20); go("한라봉 풀매수"); go("매수 한라봉 1경") ; a = hold("한라봉전자")[1]; put(9999 * 10**20); go("매수 한라봉 500해"); ok("까지만" in said[-1] and hold("한라봉전자")[1] == a and isinstance(a, int), said[-1])
b = pt(); put(9998 * 10**20); go("매도 한라봉 전부"); ok("넘쳐서" in said[-1] and hold("한라봉전자")[1] == a and pt() == 9998 * 10**20, said[-1])
go("매수"); ok("이렇게" in said[-1], "사용법"); ok(go("매수 삼성전자 1억")[0] and "못 찾" in said[-1], "없는 종목")
ok(len(re.sub("<[^>]+>", "", G.GAME_HELP).encode("utf-16-le")) // 2 < 4096, "도움말 길이")
