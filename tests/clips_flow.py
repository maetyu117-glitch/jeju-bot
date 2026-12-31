"""단어 영상 (텔레그램에 아무것도 안 보냄)."""
import asyncio, os, sqlite3, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import clips as C, games as G
ok = lambda c, n: print("OK " if c else "!!!", n)
G.db = __import__("bigdb").connect(":memory:"); C.setup(1, ["지갑"])
said, sent = [], []
async def say(m, t, **k): said.append(t)
G.say = say
class F: file_id = "abc"
class M:
    chat_id = 5; reply_to_message = None; video = None
    async def reply_video(s, f): sent.append(f)
class U:
    def __init__(s, i): s.id = i
def h(u, c, r=None):
    m = M(); m.reply_to_message = r; return asyncio.run(C.handle(m, U(u), c))
v = M(); v.video = F()
ok(not h(1, "카리나"), "등록 전에는 반응 없음")
ok(h(2, "영상등록 카리나", v) and "방장" in said[-1], "방장만")
ok(h(1, "영상등록 카리나") and "답장" in said[-1], "답장 아니면 안내")
ok(h(1, "영상등록 지갑", v) and "쓸 수 없" in said[-1], "명령어와 겹치면 거절")
ok(h(1, "영상등록 카리나", v) and "✅" in said[-1], "등록")
ok(asyncio.run(C.play(M(), "카리나!!")) and sent == ["abc"], "점 없이 쳐도 나옴")
ok(h(2, "카리나") and len(sent) == 1, "10초 안에 또 치면 조용히")
C._last.clear(); ok(h(2, "카리나") and len(sent) == 2, "점 찍어도 나옴")
C._last.clear(); ok(asyncio.run(C.play(M(), "오늘 카리나 예쁘다 ㅋㅋ", True)) and len(sent) == 3, "문장 속에 있어도 나옴")
ok(asyncio.run(C.play(M(), "카리나 또 봐", True)) and len(sent) == 3, "문장은 30초에 한 번만")
ok(not asyncio.run(C.play(M(), "안녕하세요", True)), "없으면 조용히")
m = M(); m.reply_to_message = v; ok(asyncio.run(C.quick(m, U(1), "윈터")) and h(2, "윈터") and not asyncio.run(C.quick(m, U(2), "닝닝")) and not asyncio.run(C.quick(M(), U(1), "닝닝")), "영상에 답장으로 단어만 쳐도 등록 (방장만)")
ok(h(1, "영상목록") and "카리나" in said[-1], "목록"); ok(h(1, "영상삭제 카리나") and not h(1, "카리나"), "삭제")
