"""홀덤 (텔레그램에 아무것도 안 보냄)"""
import asyncio, io, json, os, random, sqlite3, sys, time
from types import SimpleNamespace as N
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import bot, bigdb, games as G, holdem as H, jo, news9, rooms, mission
bad = []
def ok(c, n): print("OK " if c else "!!!", n); c or bad.append(n)
G.db = db = bigdb.connect(":memory:"); bot.db = db; G.prem_fn = lambda t: t
for n, q in sqlite3.connect(f"file:{bot.BASE}/jeju.db?mode=ro", uri=True).execute("SELECT name, sql FROM sqlite_master WHERE type='table' AND sql NOT NULL AND name NOT LIKE 'sqlite%'"): db.execute(q)
A = -1001; rooms.setup(A, 9); jo.setup(9, A); db.execute("CREATE TABLE IF NOT EXISTS game_rec(chat_id INTEGER, user_id INTEGER, game TEXT, win INTEGER DEFAULT 0, lose INTEGER DEFAULT 0, tie INTEGER DEFAULT 0, PRIMARY KEY(chat_id, user_id, game))")
mission.played = lambda *a: None
U = {i: N(id=i, full_name=f"회원{i}", is_bot=False) for i in range(1, 12)}
S = {"s": "♠", "h": "♥", "d": "♦", "c": "♣"}; R = dict(T=10, J=11, Q=12, K=13, A=14)
C = lambda t: [[R.get(x[0]) or int(x[0]), S[x[1]]] for x in t.split()]
for t, want in (("As Ks Qs Js Ts 2h 3d", 9), ("9s 8s 7s 6s 5s As Kd", 8), ("5s 4s 3s 2s As Kd Kh", 8), ("7s 7h 7d 7c 2s 3h 4d", 7), ("7s 7h 7d 4c 4s 3h 3d", 6), ("7s 7h 7d 4c 4s 4h 3d", 6), ("2s 5s 9s Js Ks Kh Kd", 5), ("5s 4h 3d 2c As Kd Kh", 4), ("As Kh Qd Jc 9s 3h 2d", 0), ("Qs Kh Ad 2c 3s 9h 8d", 0), ("7s 7h 7d 4c 2s 9h Kd", 3), ("7s 7h 4d 4c 2s 2h Kd", 2), ("7s 7h 4d Jc 2s 9h Kd", 1)):
    ok(H.best(C(t))[0] == want, f"{H.NAMES[want]}: {t}")
ok(H.best(C("7s 7h 4d 4c 2s 2h Kd")) > H.best(C("7s 7h 4d 4c 2s 2h Qd")), "남은 카드로 가름"); ok(H.best(C("6s 5h 4d 3c 2s 9h 9d")) > H.best(C("As 5h 4d 3c 2s 9h 9d")), "A-5 줄이 가장 낮음")
bal = lambda i: G.balance(A, U[i])
def rich(x=10**6):
    db.execute("DELETE FROM wallet"); db.execute("DELETE FROM jo_gift"); db.execute("DELETE FROM kv WHERE k LIKE 'holdem:%'")
    for i in U: bal(i); db.execute("UPDATE wallet SET points=?", (x,))
def table(k, buy=100000):
    rich(); st = H.new_table(A, buy)
    for i in range(1, k + 1): H.sit(st, U[i])
    H.begin(st); return st
# 무작위로 많이
random.seed(5); worst = 0; done = 0; t0 = time.time()
for g in range(1500):
    k = random.randint(2, 7); st = table(k, random.choice([10000, 100001, 99999])); step = 0
    while st["phase"] == "play":
        step += 1; assert step < 400, "안 끝남"
        tot = H.pot(st) + sum(p["stack"] for p in st["ps"]); assert tot == k * st["buyin"] and all(p["stack"] >= 0 for p in st["ps"])
        if st["turn"] < 0: H._street(st); continue
        p = st["ps"][st["turn"]]; assert not p["fold"] and p["stack"] > 0
        m = random.choice("ffccccccc" + "".join(x for x, _ in H.raises(st, p)) * 2); H.act(st, m)
    cards = [tuple(c) for p in st["ps"] for c in p["cards"]] + [tuple(c) for c in st["board"]]; assert len(set(cards)) == len(cards)
    assert sum(bal(i) for i in U) == 11 * 10**6 and sum(p["net"] for p in st["ps"]) == 0; done += 1; worst = max(worst, step)
ok(done == 1500, f"무작위 1500판: 돈이 안 새고 다 끝남 (가장 긴 판 {worst}번, {time.time() - t0:.0f}초)")
# 두 명 차례
st = table(2); ok(st["turn"] == 0 and st["ps"][0]["put"] == 2500 and st["ps"][1]["put"] == 5000, "둘이면 딜러가 스몰이고 먼저"); H.act(st, "c"); ok(st["turn"] == 1 and st["street"] == 0, "빅 블라인드도 한 번 더 고름"); H.act(st, "c"); ok(st["street"] == 1 and len(st["board"]) == 3 and st["turn"] == 1, "플랍부터는 딜러가 나중")
H.act(st, "c"); H.act(st, "r"); ok(st["turn"] == 1 and H.need(st, st["ps"][1]) == 5000 and st["ps"][0]["last"] == "베팅", "베팅하면 상대가 응답"); H.act(st, "f"); ok(st["phase"] == "done" and not st["show"] and not any(p["cards"] for p in st["ps"]) and [p["net"] for p in st["ps"]] == [5000, -5000], "폴드로 끝나면 카드 비공개")
# 나뉜 팟
def fixed(puts, cards, board, fold=()):
    st = table(len(puts)); 
    for i, p in enumerate(st["ps"]): p.update(put=puts[i], stack=100000 - puts[i], cards=C(cards[i]), fold=i in fold)
    st["board"] = C(board); H._finish(st); return [p["got"] for p in st["ps"]]
ok(fixed([20000, 60000, 100000], ["As Ah", "Ks Kh", "Qs Qh"], "2c 3d 7h 8s 9c") == [60000, 80000, 40000], "올인 금액이 다르면 팟을 나눔, 남는 돈은 돌려줌")
ok(fixed([50000, 50000, 10001], ["As 4h", "Ad 4c", "7s 2h"], "Ac Kd Qh 9s 8c", {2}) == [55000, 55001, 0], "비기면 똑같이, 남는 1원은 딜러 왼쪽")
ok(fixed([30000, 30000], ["2s 3h", "4d 5c"], "As Ks Qs Js Ts") == [30000, 30000], "바닥 족보면 비김")
# 모자란 올인은 다시 못 올림
st = table(3); a, b, c = st["ps"]; st["turn"] == 0 or bad.append("셋"); b["stack"] = 12500; H.act(st, "r"); ok(st["cur"] == 10000, "최소 레이즈"); H.act(st, "r") if 0 else H.act(st, "a"); ok(b["bet"] == 15000 and st["cur"] == 15000, "올인")
b2 = st["ps"][st["turn"]]; H.act(st, "c"); ok(st["ps"][st["turn"]] is a and H.raises(st, a) != [], "제대로 된 올인이면 다시 올릴 수 있음")
st = table(3); a, b, c = st["ps"]; b["stack"] = 9500; H.act(st, "r"); H.act(st, "a"); H.act(st, "c"); ok(st["cur"] == 12000 and st["ps"][st["turn"]] is a and H.raises(st, a) == [] and H.need(st, a) == 2000, "모자란 올인 뒤엔 콜이나 폴드만")
# 버튼
H._last.clear(); rich(); st = H.new_table(A, 100000); H.sit(st, U[1]); g = st["id"]; P = lambda i, k, n=0: H.press(A, U[i], k, g, n)
ok("한 명 더" in P(1, "go")[0] and "먼저" in P(2, "go")[0], "혼자는 시작 못 함"); P(2, "join"); P(2, "join"); P(3, "join"); ok(len(H._load(g)["ps"]) == 3 and bal(2) == 900000, "한 번만 앉음"); P(3, "out"); ok(bal(3) == 10**6, "나가면 참가비 돌려줌")
db.execute("UPDATE wallet SET points=5 WHERE user_id=4"); ok(P(4, "join")[1] and bal(4) == 5, "돈이 모자라면 못 앉음"); P(1, "go"); st = H._load(g); who = st["ps"][st["turn"]]["id"]; other = 3 - who
s = P(who, "see"); mine = H.seat(st, who)["cards"]; ok(s[1] and all(H.face(x) in s[0] for x in mine) and not all(H.face(x) in s[0] for x in H.seat(st, other)["cards"]) and len(s[0]) <= 200, "내 카드는 나만 (창)"); print(s[0])
ok("앉은 사람만" in P(7, "see")[0] and "차례가" in P(other, "c", st["n"])[0] and "바뀌었" in P(who, "c", st["n"] - 1)[0], "구경꾼·남의 차례·늦은 버튼"); allc = [H.face(x) for p in st["ps"] for x in p["cards"]] + [H.face(x) for x in st["deck"][-5:]]; t = H.text(st) + str(H.kb(st).to_dict()); ok(not any(x in t for x in allc), "방에 올라가는 글에 카드가 없음"); print(H.text(st))
P(who, "a", st["n"]); st = H._load(g); ok(len([x for r in H.kb(st).inline_keyboard for x in r]) == 3, "상대 올인엔 콜·폴드만"); P(other, "c", st["n"]); st = H._load(g); ok(st["turn"] == -1 and st["run"], "올인 승부"); t = H.text(st); ok(all(H.face(x) in t for p in st["ps"] for x in p["cards"]), "올인이면 패 모두 공개"); print(t)
x = table(3); H.act(x, "f"); H.act(x, "a"); H.act(x, "c"); t = H.text(x); f = next(p for p in x["ps"] if p["fold"]); ok(x["run"] and not any(H.face(c) in t for c in f["cards"]), "폴드한 사람 패는 비공개"); H._street(x); open(os.environ.get("OUT", "/tmp") + "/hd_run.jpg", "wb").write(__import__("fx_holdem").table(x)) if os.environ.get("OUT") else 0
rich(); db.execute("UPDATE wallet SET points=5 WHERE user_id=4"); db.execute("UPDATE wallet SET points=points-100000 WHERE user_id<3"); H._save(st)
# 화면과 시간
import fx_holdem
log_ = []
class B:
    n = 100
    async def send_photo(s, c, f, **k): B.n += 1; log_.append(("보냄", k["caption"])); return N(message_id=B.n)
    async def edit_message_media(s, m, **k): log_.append(("고침", m.caption, k["message_id"]))
    async def delete_message(s, c, m): log_.append(("지움", m))
H.RUN = 0
async def play():
    ctx = N(bot=B()); H.touch(ctx.bot, g)
    for _ in range(12):
        await H.tick(ctx); await asyncio.sleep(.9)
        if not H._load(g): break
    ok(log_[-1][0] == "고침" and "🏆" in log_[-1][1] or "+" not in log_[-1][1], "끝나면 결과로 바뀜"); print(log_[-1][1]); ok(not H._load(g) and sum(bal(i) for i in U) == 10 * 10**6 + 5, "판 정리")
    msg = N(chat_id=A, get_bot=lambda: ctx.bot); said = []; G.say = lambda m, t, **k: asyncio.sleep(0, said.append(t))
    await H.handle(msg, U[5], "홀덤방법"); ok("족보" in said[-1], "방법"); await H.handle(msg, U[5], "홀덤 5"); ok("부터예요" in said[-1], "너무 적은 참가비"); ok(not await H.handle(msg, U[5], "홀덤 재밌다 진짜"), "잡담은 통과")
    await H.handle(msg, U[5], "홀덤 5만"); await asyncio.sleep(1.5); st = H._table(A); ok(st["mid"] == B.n and st["buyin"] == 50000, "자리 열림"); await H.handle(msg, U[6], "홀덤"); await asyncio.sleep(1.5); ok(log_[-1] == ("지움", st["mid"]) and H._table(A)["mid"] == B.n, "다시 치면 맨 아래로")
    st = H._table(A); st["end"] = 0; H._save(st); await H.tick(ctx); await asyncio.sleep(1.5); ok(bal(5) == 10**6 and "돌려" in log_[-1][1] and not H._table(A), "혼자면 닫고 돌려줌")
    H.press(A, U[5], "again", "50000", 0); H.press(A, U[6], "again", "50000", 0); st = H._table(A); ok(len(st["ps"]) == 2, "한 판 더"); st["end"] = 0; H._save(st); await H.tick(ctx); st = H._table(A); ok(st["phase"] == "play", "시간 되면 자동 시작"); st["end"] = 0; H._save(st); H.setup(); ok(H._table(A)["end"] > time.time() + 20, "봇이 다시 켜지면 시간을 더 줌"); st = H._table(A); st["end"] = 0; H._save(st); await H.tick(ctx); await asyncio.sleep(2); ok(not H._table(A) and sum(bal(i) for i in (5, 6)) == 2 * 10**6, "시간이 지나면 폴드")
asyncio.run(play())
async def slide():
    ctx = N(bot=B()); rich(); H._seen.clear(); H._moved.clear(); st = H.new_table(A, 100000); H.sit(st, U[1]); H.sit(st, U[2]); H.begin(st); g = st["id"]; H.touch(ctx.bot, g); await asyncio.sleep(1.2); m = H._load(g)["mid"]
    async def chat(k):
        B.n += k; await bot.log_update(N(effective_chat=N(id=A, type="supergroup"), message=N(message_id=B.n)), None); await H.tick(ctx); await asyncio.sleep(1.2)
    await chat(3); ok(H._load(g)["mid"] == m, "조금 밀린 건 그대로"); await chat(2); m2 = H._load(g)["mid"]; ok(m2 > m and log_[-1] == ("지움", m), "많이 밀리면 맨 아래로, 옛 화면은 지움"); await chat(9); ok(H._load(g)["mid"] == m2, "너무 자주는 안 내림"); H._moved.clear(); await H.tick(ctx); await asyncio.sleep(1.2); ok(H._load(g)["mid"] > m2, "잠시 뒤 내림")
    B.n += 1; H.seen(A, B.n); st = H._load(g); w = st["ps"][st["turn"]]["id"]; H.press(A, U[w], "f", g, st["n"]); H.touch(ctx.bot, g); await asyncio.sleep(1.2); ok([x[0] for x in log_[-2:]] == ["보냄", "지움"] and "팟" in log_[-2][1] and not H._load(g), "결과는 맨 아래에 새로")
asyncio.run(slide())
# 1조 이벤트에서 빼기
rich(6 * 10**11); st = H.new_table(A, 6 * 10**11); H.sit(st, U[1]); H.sit(st, U[2]); H.begin(st); H.act(st, "a"); H.act(st, "c")
while st["phase"] == "play": H._street(st)
w = next((p for p in st["ps"] if p["win"]), None); ok(not w or (bal(w["id"]) == 12 * 10**11 and not jo.rows()), "몰아준 돈으로는 1조 달성 안 됨")
# 수빈이 멘트
st = table(3); ok(any(H.dealer(st) == x for x in H.LINES["0"]), "시작 멘트"); nm = st["ps"][st["turn"]]["name"]; H.act(st, "r"); ok(nm in H.dealer(st) and H.dealer(st) in [x.format(n=nm, h="") for x in H.LINES["레이즈"]], "레이즈한 사람 이름 부름"); H.act(st, "c"); H.act(st, "c"); ok(H.dealer(st) in H.LINES["1"], "플랍 멘트"); ok(H.dealer(st) == H.dealer(st), "다시 그려도 같은 말")
H.act(st, "c"); ok("님" in H.dealer(st), "체크 멘트"); [v.format(n="a", h="b") for l in H.LINES.values() for v in l]
# 그림
D = os.environ.get("OUT")
if D:
    for k, nm in ((7, "a"), (3, "b"), (2, "c")):
        st = table(k); [p.update(name=x) for p, x in zip(st["ps"], ["제주도민", "한라산호랑이", "김수빈", "바다가좋아요정말로요", "Zi존", "돌하르방", "귤따는사람"])]
        if k == 7: H.act(st, "r"); H.act(st, "f"); H.act(st, "a"); H.act(st, "c"); [H.act(st, "f") for _ in range(2)]
        if k == 3: [H.act(st, "c") for _ in range(4)]
        open(f"{D}/hd_{nm}.jpg", "wb").write(fx_holdem.table(st))
        while st["phase"] == "play": H._street(st) if st["turn"] < 0 else H.act(st, "c")
        open(f"{D}/hd_{nm}2.jpg", "wb").write(fx_holdem.table(st))
    st = H.new_table(A, 100000); H.sit(st, U[1]); H.sit(st, U[2]); H.sit(st, U[3]); open(f"{D}/hd_l.jpg", "wb").write(fx_holdem.table(st))
db.execute("DELETE FROM kv WHERE k LIKE 'holdem:%'"); rich(); H._last[A] = ({1, 2}, time.time())
H.press(A, U[1], "again", "100000", 0); ok(H._table(A)["phase"] == "lobby", "한 명만 누르면 기다림"); H.press(A, U[3], "again", "100000", 0); ok(H._table(A)["phase"] == "lobby", "다른 사람이 섞이면 기다림")
db.execute("DELETE FROM kv WHERE k LIKE 'holdem:%'"); H.press(A, U[1], "again", "100000", 0); H.press(A, U[2], "again", "100000", 0); st = H._table(A); ok(st["phase"] == "play", "같이 친 사람이 다 누르면 바로 시작")
p = st["ps"][st["turn"]]; u = next(x for x in U.values() if x.id == p["id"]) if isinstance(U, dict) else next(x for x in U if x and x.id == p["id"]); n0 = st["n"]
ok("화면이" in H.press(A, u, "c", st["id"], n0 - 1)[0] and H._load(st["id"])["n"] == n0, "늦은 화면의 콜은 안 받음"); ok(H.press(A, u, "f", st["id"], n0 - 1)[0] == "폴드", "늦은 화면의 폴드는 받음")
for s_ in range(4):
    ps = [{"id": 1, "fold": False, "cards": [[14, "♠"], [14, "♥"]]}, {"id": 2, "fold": False, "cards": [[7, "♣"], [2, "♦"]]}, {"id": 3, "fold": True, "cards": [[9, "♣"], [9, "♦"]]}]
    o = H.odds({"id": "x", "street": s_, "ps": ps, "board": [[10, "♠"], [9, "♥"], [3, "♣"], [5, "♦"], [13, "♣"]][:[0, 3, 4, 5][s_]]}); ok((o == {}) if s_ == 3 else (o[1] > 75 and 99 <= o[1] + o[2] <= 101 and 3 not in o), f"이길 확률 {o}")
db.execute("DELETE FROM kv WHERE k LIKE 'holdem:%'"); rich(200 * 10**8); H._last.clear()
ok([b.callback_data for b in H.picks()] == ["hd:again:100000000:0", "hd:again:1000000000:0", "hd:again:5000000000:0"], "1억·10억·50억 버튼")
H.press(A, U[1], "again", str(50 * 10**8), 0); ok(H._table(A)["buyin"] == 50 * 10**8 and bal(1) == 150 * 10**8, "50억 판 열림"); ok("열려 있어요" in H.press(A, U[2], "again", str(10**8), 0)[0] and bal(2) == 200 * 10**8, "1억 눌렀는데 50억 판에 앉지 않음")
H.press(A, U[2], "again", str(50 * 10**8), 0); ok(len(H._table(A)["ps"]) == 2, "같은 금액이면 같이 앉음")
print("문제", len(bad), bad)
