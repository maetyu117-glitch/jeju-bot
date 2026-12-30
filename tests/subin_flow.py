"""수빈이 수다 (텔레그램에 아무것도 안 보냄)."""
import asyncio, os, sqlite3, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import subin as A, games as G
ok = lambda c, n: print("OK " if c else "!!!", n)
G.db = sqlite3.connect(":memory:"); G.db.execute("CREATE TABLE kv(k TEXT PRIMARY KEY, v TEXT)"); A.setup(1)
said = []
async def say(m, t, **k): said.append(t)
async def nap(s): pass
G.say, A.asyncio = say, type("X", (), {"sleep": staticmethod(nap)})
class O:
    def __init__(s, **k): s.__dict__.update(k)
class M:
    chat_id = 5
    def __init__(s, r=None): s.reply_to_message = r
    def get_bot(s): return O(id=99)
def chat(u, t, r=None):
    A._last_user.clear(); n = len(said); asyncio.run(A.on_chat(M(r), O(id=u, first_name="<가나>"), t)); return said[-1] if len(said) > n else ""
cmd = lambda u, c: asyncio.run(A.handle(M(), O(id=u), c))
bot = lambda i: O(from_user=O(id=i))
ok(all(chat(2, t) for t in ("수빈아", "수빈아 뭐해", "수빈이 바보", "수빈아 이거 맞나?", "수빈 ㅁㄴㅇ")), "부르면 늘 대답")
ok("109" in chat(2, "요즘 죽고 싶다") and not chat(2, "죽고 싶다"), "힘든 말은 챙김 (도배는 안 함)")
ok("봇" in chat(2, "수빈아 너 사람이야?"), "봇이라고 솔직하게"); ok("공지" in "".join(chat(2, "수빈아 이벤트 언제야") for _ in range(3)), "모르는 건 안 지어냄")
ok(any(x in chat(2, "수빈아 짜장 vs 짬뽕") for x in ("짜장", "짬뽕")), "둘 중 고르기")
ok(all("<가나>" not in s for s in said), "이름 안전하게"); ok(chat(2, "뭐해", bot(99)) and not chat(2, "음 그래요", bot(7)), "수빈이 글에 답장하면 대답")
A.random.random = lambda: 0; A._last_in.clear(); ok(chat(3, "아 배고프다 점심 뭐먹지") and not chat(3, "배고파"), "아는 얘기에 끼어들고 바로 또는 안 함")
A._last_in.clear(); ok(not chat(3, "그 파일 확인했습니다") and not chat(3, "안녕하세요"), "모르는 얘기엔 조용")
A.random.random = lambda: 0.99; ok(not chat(3, "배고파"), "가끔만")
r = [A.answer(8, "수빈아 메뉴 추천", "a") for _ in range(9)]; ok(len(set(r)) == 9, "같은 말 반복 안 함"); [A.answer(8, "수빈아 메뉴", "a") for _ in range(60)]
for p, _, ls in A.TALK: [x.format(n="a", t="b") for x in ls]
ok(cmd(2, "수빈이 꺼") and A.level(5) == "보통", "방장만"); ok(cmd(1, "수빈이 꺼") and not chat(2, "수빈아"), "끄기"); ok(cmd(1, "수빈이 많이") and chat(2, "수빈아"), "켜기"); ok(not cmd(1, "수빈이 뉴스"), "뉴스와 안 겹침")
print("--- 대화 예시")
for t in ("수빈아 안녕", "수빈아 배고파", "수빈아 사랑해", "수빈아 돈좀줘", "수빈아 나 털렸어", "수빈아 갈까 말까", "수빈아 오늘 피곤하다", "수빈아 플 뱅 어디", "수빈아 카리나 알아?", "수빈아 나 강아지 샀어", "수빈아 대답해"): print(" ", t, "→", A.answer(5, t, "주인"))
