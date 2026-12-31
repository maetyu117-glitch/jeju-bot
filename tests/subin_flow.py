"""수빈이 수다 (텔레그램에 아무것도 안 보냄)."""
import asyncio, os, sqlite3, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import subin as A, games as G
ok = lambda c, n: print("OK " if c else "!!!", n)
G.db = __import__("bigdb").connect(":memory:"); G.db.execute("CREATE TABLE kv(k TEXT PRIMARY KEY, v TEXT)"); A.setup(1)
said = []
async def say(m, t, **k): said.append(t); return O(message_id=len(said))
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
bot = lambda i, t='이리 와', n=-1: O(from_user=O(id=i), text=t, chat_id=5, message_id=n, entities=())
ok(all(chat(2, t) for t in ("수빈아", "수빈아 뭐해", "수빈이 바보", "수빈아 이거 맞나?", "수빈 ㅁㄴㅇ")), "부르면 늘 대답")
ok("109" in chat(2, "요즘 죽고 싶다") and not chat(2, "죽고 싶다"), "힘든 말은 챙김 (도배는 안 함)")
ok("봇" in chat(2, "수빈아 너 사람이야?"), "봇이라고 솔직하게"); ok("공지" in "".join(chat(2, "수빈아 이벤트 언제야") for _ in range(2)), "모르는 건 안 지어냄")
c = chat(2, "수빈아 짜장 vs 짬뽕"); ok("짜장" in c or "짬뽕" in c, "둘 중 고르기")
ok(all("<가나>" not in s for s in said), "이름 안전하게"); ok(chat(2, "뭐해", bot(99)) and not chat(2, "음 그래요", bot(7)), "수빈이 글에 답장하면 대답")
A.random.random = lambda: 0; A._last_in.clear(); ok(chat(3, "아 배고프다 점심 뭐먹지") and not chat(3, "배고파"), "아는 얘기에 끼어들고 바로 또는 안 함")
A._last_in.clear(); ok(not chat(3, "그 파일 확인했습니다") and not chat(3, "안녕하세요"), "모르는 얘기엔 조용")
A.random.random = lambda: 0.99; ok(not chat(3, "배고파"), "가끔만")
r = [A.answer(8, "수빈아 메뉴 추천", "a") for _ in range(9)]; ok(len(set(r)) == 9, "같은 말 반복 안 함"); [A.answer(8, "수빈아 메뉴", "a") for _ in range(60)]
ok(all(any(p.fullmatch(w) for p, _ in A.SHORT) for w in ("응", "ㅇㅇ", "왜?", "왜", "ㅋㅋㅋ", "ㅠㅠ", "진짜?", "아니", "헐", "몰라", "뭐", "그니까 ㅋㅋ", "네")) and not any(p.fullmatch(w) for p, _ in A.SHORT for w in ("왜 안 와", "응원해줘", "진짜 피곤해", "뭐 먹지")), "짧은 대꾸")
A._mine.append((5, 777)); ok(chat(2, "왜", bot(99, "아무거나\n길게", 777)) and not chat(2, "왜", bot(99, "결과\n지갑 100P")) and not chat(2, "ㅋㅋ", bot(99, None)) and not chat(2, "왜", bot(99, "잔액이 부족해요.")), "게임 글에 답장하면 조용")
ok(A.answer(5, "수빈아 기술 배우는 중이더라", "a") in A.ANY + ["a 은근 귀여운 데가 있어"], "단어 일부에 안 걸림")
ALL = [x for p in A.TALK for x in p[2]] + [x for p in A.ASK + A.FIRST for x in p[1]] + A.ANY + A.ONLY_NAME + A.UNKNOWN + A.YES + A.NO + A.MENU + A.WHAT + [x for d in A.DOING.values() for x in d] + [x for p in A.SHORT for x in p[1]]
[x.format(n="a", t="b") for x in ALL]; import re
bad = [x for x in ALL if re.search("[\u2600-\u27bf\U0001F000-\U0001FAFF\u200d]", x) or "?" in x]; ok(not bad, f"이모티콘·되묻기 없음 {bad}"); k = sum("ㅎㅎ" in x or "ㅋㅋ" in x for x in ALL) / len(ALL); ok(k < .4, f"ㅎㅎ·ㅋㅋ 붙은 말 {k:.0%}")
G.db.execute("CREATE TABLE wallet(chat_id, user_id, name, points)"); G.db.execute("INSERT INTO wallet VALUES(5,2,'부자왕',30000000000000)")
G.db.execute("CREATE TABLE talk(day, chat_id, user_id, name, n)")
ok(cmd(2, "수빈이 꺼") and A.level(5) == "보통", "방장만"); ok(cmd(1, "수빈이 꺼") and not chat(2, "수빈아"), "끄기"); ok(cmd(1, "수빈이 많이") and chat(2, "수빈아"), "켜기"); ok(not cmd(1, "수빈이 뉴스"), "뉴스와 안 겹침")
print("--- 대화 예시")
for t in ("응", "왜", "ㅋㅋ", "진짜?", "아니", "ㅠㅠ", "보고싶다", "애교 부려줘", "뽀뽀해줘", "자기야", "사랑해", "너 섹시하다", "나랑 데이트하자", "안아줘", "벗어봐",
          "너 봇이지", "나 차 샀어", "안녕", "뭐해", "밥 먹었어?", "뭐 먹지", "내 돈 얼마 있어", "누가 제일 부자야",
          "오늘 무슨 요일", "35 곱하기 12", "짜장 짬뽕 중에 뭐", "짜장이랑 짬뽕 중에 뭐가 나아", "나 오늘 이길까?", "지금 갈까 말까", "왜 이렇게 안 터져", "언제 퇴근해",
          "제주도 어디 놀러가지", "플 뱅 어디", "쿠폰 언제 줘", "강아지 좋아해?", "이거 어때", "너 몇살이야", "어디 살아", "1부터 10 중에 하나 골라", "로또 번호 추천", "재밌는 얘기 해줘", "나 강아지 샀어", "피곤하다", "누가 사기꾼이야", "비트코인 오를까", "그치?", "이게 무슨 뜻이야", "노래 불러줘", "돈 좀 줘", "남친 있어?", "그대로 있어"): print("  수빈아", t, "→", A.answer(5, "수빈아 " + t, "주인", 2))
