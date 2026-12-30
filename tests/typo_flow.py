import asyncio, os, sys
from types import SimpleNamespace as N
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import typo, bot as B, games as G
ok = lambda c, n: print("OK " if c else "!!!", n)
typo.setup(None, B.KEYWORDS)
RUN = {"바카랴 플 1억": "바카라 플 1억", "qkzkfk 플 1억": "바카라 플 1억", "ㅂㅏ카라 뱅 1억": "바카라 뱅 1억", "블랙백 599조": "블랙잭 599조", "슬록500만": "슬롯 500만",
       "벵 5천억": "뱅 5천억", "겨마 1 1억": "경마 1 1억", "내 주식": "내주식", "출썩": "출석", "명렁어": "명령어", "wlrkq": "지갑", "롤스로이쓰": "롤스로이스"}
for a, b in RUN.items(): ok(typo.fix(a) == ([b], True), f"{a} → {b}")
for a, b in {"송긂 1경": "송금 1경", "플 옿인": "플 올인", "옿인": "올인", "메수 감귤바이오 10": "매수 감귤바이오 10"}.items():
    ok(typo.fix(a) == ([b], False), f"{a} → {b} 되물음")
for a in "안녕 안녕하세요 형님 뭐해 감사합니다 ㅋㅋㅋㅋ ㅇㅇ 배고파 진짜 대박 시발 hi ok hello 건물 집 환전 용돈 되팔기 ... 노래 사진 주소 오늘 내일 어디 이거 저거 좋아요 축하 화이팅 여자 남자 술집 맛집 언니 오빠 잘자 굿모닝 수빈아 수빈이".split():
    ok(typo.fix(a)[0] == [], f"그냥 하는 말 {a} {typo.fix(a)[0] or ''}")
for w in list(G.SIMPLE) + list(B.KEYWORDS): assert not typo.fix(w)[0], w
async def main():
    ran = []
    async def run(m, u, c, x): ran.append((c, m)); return True
    typo.setup(run, B.KEYWORDS)
    async def rep(*a, **k): return N(chat_id=-7, message_id=9)
    async def no(*a, **k): pass
    said = []
    async def ans(t="", **k): said.append(t)
    me = N(id=1); src = N(reply_text=rep, reply_to_message="받는 사람")
    await typo.ask(src, me, ["송금 1경"])
    q = lambda u: N(callback_query=N(message=N(chat_id=-7, message_id=9, delete=no), from_user=N(id=u), data="ty:0", answer=ans))
    await typo.on_button(q(2), None); ok(not ran, "남은 못 누름")
    await typo.on_button(q(1), None); ok(ran == [("송금 1경", src)], "본인이 누르면 원래 글 그대로 실행")
    await typo.on_button(q(1), None); ok(len(ran) == 1, "두 번 눌러도 한 번만")
    # 실제 on_message 를 거쳐서
    calls = []
    async def rc(m, u, c, x): calls.append(c); return c == "바카라 플 1억"
    B.run_command = rc; B.guard = lambda *a: asyncio.sleep(0, False); B.in_group = lambda u: True
    m = N(chat_id=-7, text=".바카랴 플 1억", is_automatic_forward=None, sender_chat=None)
    await B.on_message(N(message=m, effective_user=N(id=1)), None); ok(calls == ["바카랴 플 1억", "바카라 플 1억"], "오타 → 고쳐서 실행")
asyncio.run(main())
