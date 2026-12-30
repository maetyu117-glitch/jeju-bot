"""소통방 이벤트 공지: 5시간마다 새로 올리고 예전 것은 지움. 이벤트가 끝나면 저절로 멈춤.
방장: .이벤트공지 (지금 올리기) · .이벤트공지 시간 밤 10시 · .이벤트공지 끔 / 켬"""
import datetime as dt
import html
import logging
import time

log = logging.getLogger("jejubot")
EVERY = 5 * 3600
END = dt.datetime(2027, 1, 2, tzinfo=dt.timezone(dt.timedelta(hours=9))).timestamp()  # 1월 1일 밤이 지나면 끝
L = "━━━━━━━━━━━━━━━━"
kv_get = kv_set = prem = kb = say = None
OWNER = GROUP = 0


def setup(_get, _set, _prem, _kb, _say, owner, group) -> None:
    global kv_get, kv_set, prem, kb, say, OWNER, GROUP
    kv_get, kv_set, prem, kb, say, OWNER, GROUP = _get, _set, _prem, _kb, _say, owner, group


def text() -> str:
    when = kv_get("evad_when")
    when = f"시작 시간은 <b>{html.escape(when)}</b>" if when else "시작 시간은 <b>추후 공지</b>"
    return (f"{L}\n🎉 <b>1월 1일 배민쿠폰 이벤트!</b> 🎉\n{L}\n\n"
            "✨ 새해 첫날, <b>1월 1일 밤</b>에\n🌴 제주유흥도감 소통방에서\n<b>여러 가지 이벤트</b>를 진행합니다! 🔥\n\n"
            "🎮 <b>이런 이벤트를 해요</b>\n"
            "<blockquote>🤔 <b>인물 맞추기 퀴즈</b>\n사진 속 인물이 누구인지 맞혀 보세요!\n\n"
            "✨ <b>그 밖에도 여러 이벤트</b>\n재밌는 이벤트를 준비하고 있어요!</blockquote>\n\n"
            "🍖 <b>상품은 배달의민족 쿠폰!</b>\n👑 주인공은 바로 여러분입니다 🎉\n\n"
            f"⏰ <b>1월 1일 밤</b> · {when}\n💬 이 방에서 함께해요!\n{L}")


async def post(bot) -> None:
    kv_set("evad_last", str(time.time()))  # 먼저 적어 둠 → 보내다 실패해도 도배되지 않음
    prev = kv_get("evad_mid")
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
    if not GROUP or now >= END or kv_get("evad_off") == "1" or now - float(kv_get("evad_last") or 0) < EVERY:
        return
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
