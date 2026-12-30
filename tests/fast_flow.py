"""글 먼저 → 영상 붙이기 시험 (가짜 텔레그램)."""
import asyncio, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import games
from fast import Fast
from telegram.error import BadRequest, RetryAfter, TimedOut
bad = []
def ok(n, c):
    print("OK " if c else "!!!", n)
    if not c: bad.append(n)
class M:
    message_id = 1
    def __init__(s, errs=()): s.log, s.errs = [], list(errs)
    async def edit_media(s, m, reply_markup=None):
        if s.errs: raise s.errs.pop(0)
        s.log.append(("바꿈", type(m).__name__, m.caption, reply_markup)); return s
    async def edit_text(s, t, **k): s.log.append(("글바꿈", t)); return s
    async def reply_animation(s, b, caption=None, **k): s.log.append(("새로", caption, b if isinstance(b, str) else b.read())); return s
    reply_video = reply_photo = reply_animation
async def say(m, t, **k):
    if getattr(m, "dead", 0): raise BadRequest("x")
    m.log.append(("글", t)); return m
games.say, games.prem_fn = say, lambda t: t
async def go():
    m = M(); a = Fast(m, "기다려"); await asyncio.sleep(0.01)
    ok("글이 먼저", m.log == [("글", "기다려")])
    await a.reply_animation(b"v", filename="a.mp4", caption="c", width=1, height=1, reply_markup="kb")
    ok("그 자리에 영상", m.log[1:] == [("바꿈", "InputMediaAnimation", "c", "kb")])
    m = M([RetryAfter(0)]); await Fast(m, "가").reply_video(b"v", caption="c"); ok("제한 걸리면 다시", [x[0] for x in m.log] == ["글", "바꿈"])
    m = M([BadRequest("gone")]); await Fast(m, "가").reply_photo(b"vv", caption="c"); ok("지워졌으면 새로", m.log[-1] == ("새로", "c", b"vv"))
    m = M(); m.dead = 1; await Fast(m, "가").reply_animation(b"v", caption="c"); ok("글을 못 띄워도 영상은 감", m.log == [("새로", "c", b"v")])
    m = M([TimedOut()]); a = Fast(m, "가")
    try: await a.reply_animation(b"v", caption="c"); ok("시간초과", False)
    except TimedOut: await a.fail("결과"); ok("시간초과면 결과 글로", m.log[-1] == ("글바꿈", "결과"))
    m = M(); a = Fast(m, "같음"); await a.fail("같음"); ok("같은 글은 두 번 안 보냄", len(m.log) == 1)
asyncio.run(go()); print("문제", len(bad), bad)
