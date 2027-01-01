"""대출 (텔레그램에 아무것도 안 보냄)."""
import asyncio, os, sqlite3, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import games as G, loan as L
G.WALLET_MAX = 9999 * 10**20; L.MAX_AMT = G.WALLET_MAX * 2 // 3  # 큰 금액으로 계산만 봄
ok = lambda c, n: print("OK " if c else "!!!", n)
G.db = __import__("bigdb").connect(":memory:")
G.db.execute("CREATE TABLE kv(k TEXT PRIMARY KEY, v TEXT)"); G.db.execute("CREATE TABLE wallet(chat_id INTEGER, user_id INTEGER, name TEXT, points INTEGER, last_claim REAL DEFAULT 0, last_lotto TEXT, PRIMARY KEY(chat_id,user_id))"); L.setup(); G.db.execute("CREATE TABLE users(chat_id, user_id, xp, PRIMARY KEY(chat_id,user_id))")
lv = lambda u, n: G.db.execute("INSERT OR REPLACE INTO users VALUES(5,?,?)", (u, n * 100 - 100))
G.prem_fn, G.mention = (lambda t: t), (lambda u: u.full_name)
said, kbs, ans, edits = [], [], [], []
async def say(m, t, reply_markup=None, **k): said.append(t); kbs.append(reply_markup)
G.say = say
class O:
    def __init__(s, **k): s.__dict__.update(k)
U = {i: O(id=i, full_name=n, is_bot=False) for i, n in ((1, "가"), (2, "나"), (3, "다"))}
C = 5
def put(u, n): G.balance(C, U[u]); G.db.execute("UPDATE wallet SET points=? WHERE user_id=?", (n, u))
pt = lambda u: L._points(C, u)
def cmd(u, c, to=None): return asyncio.run(L.handle(O(chat_id=C, reply_to_message=O(from_user=U[to], sender_chat=None) if to else None), U[u], c))
def press(u, i, kb=None):
    kb = kb or kbs[-1]; data = [b for r in kb.inline_keyboard for b in r][i].callback_data; assert len(data.encode()) <= 64
    async def answer(t="", **k): ans.append(t)
    async def edit_text(t, reply_markup=None, **k): edits.append(t); kbs.append(reply_markup)
    ans.append(""); asyncio.run(L.on_button(O(callback_query=O(data=data, from_user=U[u], message=O(chat_id=C, edit_text=edit_text, reply_markup=kb), answer=answer)), None))
조, 억 = 10**12, 10**8
for a, w in (("1조 20%", ("1조", 20, None)), ("1경 5000조 이자 40% 3일", ("1경5000조", 40, 259200)), ("5억 무이자 6시간", ("5억", 0, 21600)), ("30프로 1억", ("1억", 30, None)), ("1억 이자 20", ("1억", 20, None)), ("이자 5 2억 1일", ("2억", 5, 86400)), ("이자 0% 1000", ("1000", 0, None)), ("100억", ("100억", None, None))):
    ok(L.parse(a) == w, f"읽기 {a} {L.parse(a)}")
def bad(a):
    try: L.parse(a)
    except ValueError: return True
ok(bad("1조 50%") and bad("1조 10%") and bad("1조 20% 30일"), "정한 이자·기간만")
put(1, 0); put(2, 10 * 조); put(3, 0)
ok(cmd(1, "대출") and "은행 대출" in said[-1], "안내"); cmd(1, "은행대출 700억"); ok("한도 <b>1,000,000원" in said[-1] and "Lv.2이 되면 2,000,000원" in said[-1], "레벨 한도"); lv(1, 5); cmd(1, "은행대출 1000만"); ok("골라" in said[-1] and "14,000,000원" in said[-1], "5레벨 1000조"); cmd(1, "은행대출 1001조"); ok("한도" in said[-1], "넘으면 거절"); lv(1, 1)
cmd(1, "대출 100만"); kb = kbs[-1]; press(2, 2, kb); ok("신청한 사람만" in ans[-1] and pt(1) == 0, "남이 못 누름")
press(1, 2, kb); ok(pt(1) == 100 * 10**4 and "1,150,000원" in edits[-1], "은행 1일 15%"); press(1, 2, kb); ok(pt(1) == 100 * 10**4, "두 번 눌러도 한 번")
cmd(1, "갚기"); ok(pt(1) == 0 and L._rows("1=1")[0]["owe"] == 15 * 10**4, "있는 만큼 갚음"); put(1, 20 * 10**4); cmd(1, "갚기"); ok(pt(1) == 5 * 10**4 and "다 갚음" in said[-1], "다 갚음")
cmd(1, "대출 100만"); press(1, 0); cmd(1, "갚기"); ok(pt(1) == 5 * 10**4 and not L._rows("1=1"), "이자 0%")
cmd(3, "빌려줘 1조 20%"); ok("답장" in said[-1], "답장 안내"); cmd(3, "빌려줘 20조 20%", 2); ok("모자라" in said[-1], "상대 잔액")
cmd(3, "빌려줘 1조 20% 2일", 2); kb = kbs[-1]; press(3, 0, kb); ok("상대가 수락" in ans[-1] and pt(3) == 0, "빌리는 사람은 수락 못함"); press(1, 0, kb); ok(pt(3) == 0, "남도 못함")
press(2, 0, kb); ok(pt(3) == 조 and pt(2) == 9 * 조, "수락하면 이체"); press(2, 0, kb); ok(pt(2) == 9 * 조, "두 번 안 나감")
cmd(2, "빌려줄게 2조 40%", 3); press(3, 0); ok(pt(3) == 3 * 조 and pt(2) == 7 * 조, "빌려주기 제안"); cmd(2, "빌려줄게 1조 0%", 3); press(3, 1); ok("거절" in edits[-1] and pt(2) == 7 * 조, "거절")
cmd(3, "빚"); ok("1,200,000,000,000원" in said[-1] and "2,800,000,000,000원" in said[-1], "빚 목록"); cmd(2, "내빚"); ok("받을 돈" in said[-1] and "다" in said[-1], "받을 돈 목록")
now = time.time(); r = L.collect(now + 90000); ok(len(r) == 1 and "✅" in r[0][1] and pt(3) == 2 * 10**11 and pt(2) == 98 * 10**11, "만기 자동 상환")
r = L.collect(now + 180000); ok("연체" in r[0][1] and pt(3) == 0 and pt(2) == 10 * 조, "모자라면 연체"); cmd(3, "대출 1억"); ok("연체" in said[-1], "연체 중 새 대출 금지"); cmd(2, "빌려줄게 1조", 3); ok("연체" in said[-1], "연체자에게 못 빌려줌")
put(3, 조); ok(not L.collect(now + 180100) and pt(3) == 조, "10분 전엔 안 가져감"); L.collect(now + 180700); ok(pt(3) == 5 * 10**11, "절반만"); put(3, 10 * 조); r = L.collect(now + 181400); ok("모두 갚" in r[0][1] and pt(3) == 95 * 10**11, "다 갚으면 끝"); ok(not L._rows("1=1"), "남은 빚 없음")
put(3, 0); cmd(3, "대출 1조 20%", 2); ok("빌려 달래요" in said[-1], "답장 .대출 = 회원끼리"); cmd(3, "대출 1조 20%"); ok("답장" in said[-1], "답장 빠뜨리면 안내"); cmd(3, "은행대출 10만", 2); ok("은행 대출" in said[-1], ".은행대출 = 은행")
ok(not cmd(1, "대결 1조") and not cmd(1, "수빈이 켜"), "다른 명령과 안 겹침")
# 이자 고르는 버튼: 0~5 이자, 6~9 기간, 10 취소
put(1, 0); put(2, 10 * 조); G.db.execute("DELETE FROM loans"); cmd(2, "빌려줄게 1조", 1); k0 = kbs[-1]; n = len(edits)
ok("이자를 골라" in said[-1] and "1,400,000,000,000원" in said[-1] and [b.text for b in k0.inline_keyboard[2]] == ["⏰ 6시간", "✅ 1일", "⏰ 3일", "⏰ 7일"], "이자 버튼")
press(1, 3, k0); ok("신청한 사람만" in ans[-1] and len(edits) == n, "빌리는 사람은 이자 못 고름"); press(3, 3, k0); ok(len(edits) == n, "남도 못 고름")
press(2, 8, k0); k1 = kbs[-1]; ok("3일" in edits[-1] and k1.inline_keyboard[2][2].text == "✅ 3일" and pt(1) == 0, "기간 고르기")
press(2, 3, k1); k2 = kbs[-1]; ok("이자 <b>20%" in edits[-1] and "가 님만 수락" in edits[-1] and len(k2.inline_keyboard) == 1 and pt(1) == 0, "이자 고르면 수락 단계")
n = len(edits); press(2, 5, k1); press(2, 6, k1); ok(len(edits) == n, "고른 뒤에는 조건이 안 바뀜"); press(2, 0, k2); ok(pt(1) == 0, "빌려주는 사람은 수락 못함")
press(1, 0, k2); z = L._rows("1=1")[0]; ok(pt(1) == 조 and pt(2) == 9 * 조 and z["rate"] == 20 and z["owe"] == 12 * 10**11 and round(z["due"] - z["t"]) == 259200, "수락하면 고른 이자로")
cmd(3, "빌려줘 1조", 2); ok("빌려 달래요" in said[-1] and "다 님만 고를" in said[-1], "빌려줘도 버튼"); press(3, 10); ok("취소" in edits[-1] and pt(2) == 9 * 조, "취소")
cmd(3, "빌려줘 1조 무이자", 2); ok("이자 <b>0%" in said[-1] and "수락" in said[-1], "이자를 쓰면 바로 수락 단계")
