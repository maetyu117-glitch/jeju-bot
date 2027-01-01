import asyncio, os, sys, time
from types import SimpleNamespace as N
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import evad as E
kv, sent, gone, said = {}, [], [], []
class Bot:
    async def send_message(s, c, t, **k): sent.append(t); return N(message_id=len(sent))
    async def send_photo(s, c, f, caption=None, **k): assert f.read(2) == b"\xff\xd8"; sent.append(caption); return N(message_id=len(sent))
    async def delete_message(s, c, m): gone.append(m)
async def say(m, t): said.append(t)
E.setup(kv.get, kv.__setitem__, lambda t: t, lambda: None, say, 1, -7)
ok = lambda c, n: print("OK " if c else "!!!", n)
async def main():
    c = N(bot=Bot()); E.END = time.time() + 9e5
    await E.tick(c); await E.tick(c); ok(len(sent) == 1, "처음 한 번만"); ok("밤 8시 시작" in sent[0], "시간은 밤 8시")
    kv["evad_last"] = str(time.time() - 1.9 * 3600); await E.tick(c); ok(len(sent) == 1, "2시간 전에는 안 올림")
    kv["evad_last"] = str(time.time() - 2.01 * 3600); await E.tick(c); ok(len(sent) == 2 and gone == [1], "2시간 뒤 새로 올리고 예전 것 지움")
    await E.handle(N(), N(id=2), "이벤트공지", c.bot); ok(len(sent) == 2, "멤버는 못 씀")
    await E.handle(N(), N(id=1), "이벤트공지 시간 밤 10시", c.bot); await E.handle(N(), N(id=1), "이벤트공지", c.bot); ok("밤 10시" in sent[-1] and len(sent) == 3, "시간 넣고 바로 올림")
    await E.handle(N(), N(id=1), "이벤트공지 끔", c.bot); kv["evad_last"] = "0"; await E.tick(c); ok(len(sent) == 3, "끄면 안 올림")
    kv["evad_off"] = "0"; E.END = time.time() - 1; await E.tick(c); ok(len(sent) == 3, "이벤트가 끝나면 멈춤")
    ok(not await E.handle(N(), N(id=1), "이벤트 배민", c.bot), "다른 이벤트 명령은 그대로")
asyncio.run(main())
