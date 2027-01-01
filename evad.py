"""소통방 이벤트 공지(사진): 2시간마다 새로 올리고 예전 것은 지움. 이벤트가 끝나면 저절로 멈춤.
방장: .이벤트공지 (지금 올리기) · .이벤트공지 시간 밤 10시 · .이벤트공지 끔 / 켬"""
import datetime as dt
import html
import logging
import os
import time

log = logging.getLogger("jejubot")
EVERY = 2 * 3600
PHOTO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "event", "newyear.jpg")
WHEN = "밤 8시"
END = dt.datetime(2027, 1, 1, 20, tzinfo=dt.timezone(dt.timedelta(hours=9))).timestamp()  # 시작하면 자동으로 올리는 것은 끝 (진행 중에 끼어들지 않게)
kv_get = kv_set = prem = kb = say = None
OWNER = GROUP = 0


def setup(_get, _set, _prem, _kb, _say, owner, group) -> None:
    global kv_get, kv_set, prem, kb, say, OWNER, GROUP
    kv_get, kv_set, prem, kb, say, OWNER, GROUP = _get, _set, _prem, _kb, _say, owner, group


def text() -> str:
    when = kv_get("evad_when")
    when = f"{html.escape(when or WHEN)} 시작"
    return ("🎉 <b>새해 첫날, 배민쿠폰 쏟아진다!</b>\n\n🍖 <b>총 20만원</b> · 2만원권 10명까지\n"
            f"⏰ <b>오늘 {when}!</b>\n💬 제주유흥도감 소통방에서 누구나 무료 참여!\n\n👑 새해 첫 행운의 주인공이 되어 보세요 🔥")


async def post(bot) -> None:
    kv_set("evad_last", str(time.time()))  # 먼저 적어 둠 → 보내다 실패해도 도배되지 않음
    prev = kv_get("evad_mid")
    try:
        with open(PHOTO, "rb") as f:
            m = await bot.send_photo(GROUP, f, caption=prem(text()), parse_mode="HTML", reply_markup=kb())
    except Exception as e:
        log.warning("event ad photo failed: %r", e)
        m = await bot.send_message(GROUP, prem(text()), parse_mode="HTML", reply_markup=kb())
    kv_set("evad_mid", str(m.message_id))
    log.info("event ad posted %s", m.message_id)
    if prev:
        try:
            await bot.delete_message(GROUP, int(prev))
        except Exception:
            pass


async def tick(context) -> None:
    now = time.time()
    if not GROUP or now >= END or kv_get("evad_off") == "1" or now - float(kv_get("evad_last") or 0) < EVERY and kv_get("evad_told") == WHEN:
        return
    kv_set("evad_told", WHEN)  # 시간이 정해지면 2시간을 안 기다리고 바로 한 번
    try:
        await post(context.bot)
    except Exception as e:
        log.warning("event ad failed: %r", e)


async def handle(msg, user, cmd, bot) -> bool:
    t = cmd.split(None, 2)
    if not t or t[0] != "이벤트공지":
        return False
    if user.id != OWNER:
        return True
    what = t[1] if len(t) > 1 else ""
    if what in ("끔", "끄기", "중지"):
        kv_set("evad_off", "1")
        await say(msg, "🔕 이벤트 공지 자동 올리기를 껐어요.")
    elif what == "시간" and len(t) > 2:
        kv_set("evad_when", t[2][:30])
        await say(msg, f"⏰ 시작 시간을 <b>{html.escape(t[2][:30])}</b> 로 바꿨어요. <b>.이벤트공지</b> 를 치면 바로 새로 올려요.")
    elif what in ("", "켬", "켜기"):
        kv_set("evad_off", "0")
        await post(bot)
    else:
        await say(msg, "📢 <b>.이벤트공지</b> · <b>.이벤트공지 시간 밤 10시</b> · <b>.이벤트공지 끔</b>")
    return True
