"""깃허브 컴퓨터에서 텔레그램까지의 속도와 게임 영상 만드는 시간 (텔레그램에 아무것도 안 보냄)."""
import os, sys, time, asyncio, statistics as st
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import httpx
async def main():
    for label, wait, n in (("연속", 0, 40), ("쉬었다가", 8, 20)):
        a, bad = [], 0
        async with httpx.AsyncClient(timeout=30) as c:
            for i in range(n):
                t = time.time()
                try: await c.get("https://api.telegram.org/")
                except Exception as e: bad += 1; print(repr(e))
                a.append(time.time() - t); await asyncio.sleep(wait)
        print("텔레그램", label, f"중간 {st.median(a):.2f}초 가장 느림 {max(a):.2f}초 실패 {bad}", flush=True)
    async with httpx.AsyncClient(timeout=120) as c:   # 올리는 속도 (텔레그램이 거절하는 가짜 토큰)
        for mb in (1, 3):
            t = time.time()
            try: r = await c.post("https://api.telegram.org/bot1:probe/sendAnimation", files={"animation": ("a.mp4", os.urandom(mb << 20))}); print("올리기", mb, "MB", r.status_code, f"{time.time() - t:.2f}초", flush=True)
            except Exception as e: print("올리기", mb, repr(e)[:90], f"{time.time() - t:.2f}초", flush=True)
asyncio.run(main())
