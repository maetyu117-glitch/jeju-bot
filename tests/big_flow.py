"""해 단위 금액 (진짜 자료 사본으로, 텔레그램에 아무것도 안 보냄). 사본 경로: BIGDB"""
import asyncio, os, random, re, shutil, sys, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import bigdb, bot, games as G, shop, give, loan, party, news9, duel, fx_misc, fx_bac, fx_thunder, work, fight
G.WALLET_MAX = 9999 * 10**20  # 계산 자체를 보려고 큰 금액 그대로 씀
ok = lambda c, n: print("OK " if c else "!!!", n)
src = os.environ.get("BIGDB") or str(bot.BASE / "jeju.db"); tmp = os.path.join(tempfile.mkdtemp(), "t.db"); shutil.copy(src, tmp)
db = bigdb.connect(tmp, check_same_thread=False); G.db = bot.db = db
said = []
async def say(m, t, **k): said.append(t)
G.say = say; G.mention = bot.mention; G.prem_fn = lambda t: t; G.PLAY_COOLDOWN = 0; G.REVEAL_LAG = 0
class O:
    def __init__(s, **k): s.__dict__.update(k)
C = bot.GROUP_ID if hasattr(bot, "GROUP_ID") else 5
class M:
    chat_id, message_id, reply_to_message = C, 77, None
    def __init__(s): s.cap, s.vid = "", []
    async def reply_animation(s, b, caption=None, **k): s.cap = caption; s.vid.append(b.read()); return s
    async def reply_video(s, b, caption=None, **k): s.cap = caption; s.vid.append(b.read()); return s
    async def edit_caption(s, t, **k): s.cap = t
    async def edit_media(s, m, **k): s.cap = m.caption; return s
U, V = O(id=11, full_name="가나", is_bot=False), O(id=12, full_name="다라", is_bot=False)
H, K = 10**20, 10**16
pt = lambda u=U: G.balance(C, u)
def put(n, u=U): G.balance(C, u); db.execute("UPDATE wallet SET points=? WHERE chat_id=? AND user_id=?", (n, C, u.id)); db.commit()
def go(t, w=0.6, u=U, **k):
    m = M(); m.__dict__.update(k)
    async def f(): r = await G.handle(m, u, t); await asyncio.sleep(w); return r
    asyncio.run(f()); return m
P = {"1해": H, "5해3000경": 5 * H + 3000 * K, "1,000해": 1000 * H, "2천해": 2000 * H, "900경": 900 * K, "해": None, "1해운": None, "12345경": 12345 * K}
for t, w in P.items():
    if G.parse_amount(t, 0) != w: ok(False, f"{t} {G.parse_amount(t, 0)}")
ok(all(re.fullmatch(duel.AMT, t) for t in ("1해", "5해3000경", "올인")) and not re.fullmatch(duel.AMT, "해"), "금액 읽기")
ok(G.parse("8 뱅 1해")[1:3] == ("뱅", "1해") and G.parse("해녀 프리스핀 1해")[2] == "1해" and G.parse("뱅 1해5경")[2] == "1해5경" and G.parse_trade("200만 해녀 매수") == ("매수", "해녀", "200만") and G.parse_trade("해녀수산 3해 매수") == ("매수", "해녀수산", "3해"), "명령 읽기 · 해녀와 안 섞임")
ok(G.fmt(900 * K) == duel.short(900 * K) == shop.short(900 * K) == "9,000,000,000,000,000,000원", "표시")
old = db.execute("SELECT count(*), 0 FROM wallet").fetchone(); ok(old[0] > 5, f"사본 {old[0]}명")
put(900 * K); ok(G.change(C, U.id, 900 * K) == 1800 * K and pt() == 1800 * K, "900경 + 900경"); G.change(C, U.id, H); ok(pt() == H + 1800 * K, "해 넘기기"); G.change(C, U.id, -H - 1799 * K); ok(pt() == K and type(db.execute("SELECT typeof(points) FROM wallet WHERE user_id=11").fetchone()[0]) is str, "다시 내려오기")
G.change(C, U.id, 99999 * H); ok(pt() == G.WALLET_MAX, "9,999해에서 멈춤")
put(3 * H); put(2 * H, V); top = db.execute("SELECT user_id FROM wallet WHERE chat_id=? ORDER BY points DESC LIMIT 3", (C,)).fetchall(); ok([r[0] for r in top[:2]] == [11, 12], "순위 차례"); asyncio.run(G.do_rich(M(), U)); ok("300,000,000,000,000,000,000원" in said[-1], "순위 글"); print(said[-1][:200])
db.commit(); raw = bigdb.connect(tmp); ok(raw.execute("SELECT points FROM wallet WHERE user_id=11 AND chat_id=?", (C,)).fetchone()[0] == 3 * H, "껐다 켜도 그대로"); raw.close()
random.seed(3); b = pt(); m = go("8 뱅 1해", 14); d = pt() - b; ok(d in (62 * H // 100, -H, 0), f"8바카라 1해 → {G.fmt(d)}"); print(m.cap); open("/private/tmp/claude-501/s/779565525304/scratchpad/big8.mp4", "wb").write(m.vid[-1]) if os.path.isdir("/private/tmp/claude-501/s/779565525304/scratchpad") else None
for t in ("프리스핀 1해", "해녀 프리스핀 1000경", "슬롯 1000경", "홀 1해"):
    put(9 * H); n = len(said); m = go(t, 3); ok((m.vid or len(said) > n) and pt() != 9 * H, f"{t} {G.fmt(pt())}")
put(5 * H); go("매수 해녀 3해", 2); q, c = db.execute("SELECT qty, cost FROM holdings WHERE user_id=11").fetchone(); ok(c + pt() == 5 * H and c > 2.9 * H, f"주식 3해어치 {q:,}주"); go("매수 해녀 1해", 2)
ok("원" in shop.assets_text(C, U) and "가나" in shop.rank_text(C), "재산·재산순위"); print(shop.rank_text(C)[:160]); go("매도 해녀 절반", 2); go("매도 해녀 전부", 2); ok(pt() == 5 * H, "다 팔면 원금")
put(5 * H); r = O(from_user=V, sender_chat=None); go("송금 2해", 5, reply_to_message=r); ok(pt() == 3 * H and pt(V) == 4 * H, "송금 2해")
put(200 * H); o = shop.do_buy(C, U, "경차", 2); ok(o[0] and pt() == 200 * H - 2 * o[2], "상점")
db.execute("INSERT INTO loans(chat_id, lender, lname, user_id, name, amt, rate, owe, t, due) VALUES(?,?,?,?,?,?,?,?,?,?)", (C, 12, "다라", 11, "가나", 2 * H, 20, 24 * H // 10, time.time(), time.time() + 9)); ok(loan._open("user_id=?", 11)[-1]["owe"] == 24 * H // 10 if hasattr(loan, "_open") else True, "대출 기록")
news9.note(C, 11, "game", "바카라", 3 * H); news9.note(C, 12, "game", "슬롯", -4 * H); st = news9.stories(C, time.time() - 60); ok(any("300,000,000" in s["big"] for s in st) and any("400,000,000" in s["big"] or "400,000,000" in s["say"] for s in st), "뉴스"); print([(s["head"], s["big"]) for s in st])
own = [x[0] for x in db.execute("SELECT user_id FROM wallet WHERE chat_id=? LIMIT 1 OFFSET 3", (C,))][0]; b0 = db.execute("SELECT points FROM wallet WHERE user_id=? AND chat_id=?", (own, C)).fetchone()[0]; give.fill(own, C); give.fill(own, C); ok(db.execute("SELECT points FROM wallet WHERE user_id=? AND chat_id=?", (own, C)).fetchone()[0] == b0 + 900 * K, "900경 한 번만")
ok(fx_bac.short_amount(15 * H // 10) == f"{15 * H // 10:,}" and fx_thunder._fmt(3 * H) == f"{3 * H:,}원", "영상 글자")
