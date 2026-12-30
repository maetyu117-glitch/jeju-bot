import asyncio, os, sys, time
from types import SimpleNamespace as N
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import bot as B
kv, n = {}, []
B.kv_get, B.kv_set, B.GROUP_ID = kv.get, kv.__setitem__, -7
async def banner(*a): n.append(1); return N(message_id=len(n))
async def nop(*a, **k): pass
B.send_banner = banner; c = N(bot=N(pin_chat_message=nop, delete_message=nop))
ok = lambda x, t: print("OK " if x else "!!!", t)
async def main():
    await B.notice_job(c); ok(not n, "켜자마자는 안 올림")
    kv["notice_last"] = str(time.time() - 4.9 * 3600); await B.notice_job(c); ok(not n, "5시간 전에는 안 올림")
    kv["notice_last"] = str(time.time() - 5.01 * 3600); await B.notice_job(c); await B.notice_job(c); ok(len(n) == 1, "5시간 지나면 한 번")
asyncio.run(main())
