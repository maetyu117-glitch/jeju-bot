"""채널 구독 필수: 본방에서 공식 채널을 구독하지 않은 사람의 채팅은 지우고 구독 안내를 띄움 (관리자·봇은 예외).
봇이 채널 관리자라서 구독하거나 나간 소식이 바로 옴. 확인이 안 될 때(텔레그램 오류)는 막지 않음.
방장: .채널필수 (상태) · .채널필수 끄기 / 켜기"""
import asyncio
import html
import logging
import time

from telegram.ext import ApplicationHandlerStop

log = logging.getLogger("jejubot")
MAIN = CHANNEL = OWNER = 0
kv_get = kv_set = prem = kb = is_admin = None
KEEP, GAP, SHOWN = 1800, 5, 60    # 구독 확인을 기억하는 시간 · 안내 사이 간격 · 구독 안 해도 안내를 지우는 시간(초)
_ok = {}        # 사람 → 구독을 확인한 시각
_wait = {}      # 안내를 기다리는 사람 → 이름
_told = {}      # 사람 → 마지막 안내 시각
_open = {}      # 방에 떠 있는 안내: 글 번호 → (글, {사람: 이름})
_busy = False


def setup(main, channel, owner, _get, _set, _prem, _kb, _is_admin) -> None:
    global MAIN, CHANNEL, OWNER, kv_get, kv_set, prem, kb, is_admin
    MAIN, CHANNEL, OWNER, kv_get, kv_set, prem, kb, is_admin = main, channel, owner, _get, _set, _prem, _kb, _is_admin


use_link = None   # 버튼에 쓰는 채널 주소를 바꾸는 함수 (bot.py)


async def open_link(bot) -> None:
    """요청·승인 없이 바로 들어오는 채널 링크를 하나 만들어 두고 계속 씀. 실패하면 원래 주소 그대로"""
    if not CHANNEL or use_link is None:
        return
    u = kv_get("channel_open_link")
    if not u:
        try:
            u = (await bot.create_chat_invite_link(CHANNEL, name="바로 입장", creates_join_request=False)).invite_link
        except Exception as e:
            log.warning("open link failed: %r", e)
            return
        kv_set("channel_open_link", u)
        log.info("open link made")
    use_link(u)


async def on_request(update, context) -> None:
    """예전 링크(승인 필요)로 온 채널 입장 요청은 바로 승인. 다른 방의 요청은 건드리지 않음"""
    q = update.chat_join_request
    if not CHANNEL or q.chat.id != CHANNEL:
        return
    try:
        await q.approve()
        log.info("channel join approved %s", q.from_user.id)
    except Exception as e:
        log.warning("channel join approve failed: %r", e)


def on() -> bool:
    return bool(MAIN and CHANNEL) and kv_get("gate_off") != "1"


def inside(m) -> bool:
    return m.status in ("member", "administrator", "creator") or m.status == "restricted" and bool(getattr(m, "is_member", False))


async def joined(bot, uid, fresh=False) -> bool:
    if not fresh and time.time() - _ok.get(uid, 0) < KEEP:
        return True
    try:
        yes = inside(await bot.get_chat_member(CHANNEL, uid))
    except Exception as e:
        t = str(e).lower()
        if not any(w in t for w in ("user not found", "member not found", "participant_id_invalid", "user_not_participant")):
            log.warning("gate check failed, letting through: %r", e)
            return True
        yes = False
    if yes:
        _ok[uid] = time.time()
    else:
        _ok.pop(uid, None)
    return yes


async def _tell(bot) -> None:
    """막힌 사람이 몰리면 한 글로 묶어서 안내"""
    global _busy
    if _busy:
        return
    _busy = True
    try:
        while _wait:
            await asyncio.sleep(1)
            who = list(_wait.items())[:10]
            for u, _ in who:
                _wait.pop(u, None)
            who = {u: n for u, n in who if time.time() - _ok.get(u, 0) > KEEP}  # 그사이 구독한 사람은 뺌
            if not who:
                continue
            try:
                m = await bot.send_message(MAIN, prem(_text(who)), parse_mode="HTML", reply_markup=kb(), disable_notification=True)
                _open[m.message_id] = (m, who)
                for u in [u for u in who if time.time() - _ok.get(u, 0) < KEEP]:  # 보내는 사이에 구독한 사람
                    await passed(u)
                asyncio.ensure_future(_clean(m))
            except Exception as e:
                log.warning("gate notice failed: %r", e)
            await asyncio.sleep(GAP)
    finally:
        _busy = False


def _text(who) -> str:
    names = ", ".join(f'<a href="tg://user?id={u}">{html.escape(n[:20])}</a>' if u > 0 else f"<b>{html.escape(n[:20])}</b>" for u, n in who.items())
    return (f"🔒 {names} 님, <b>공식 채널을 구독하면 바로 채팅할 수 있어요!</b>\n\n"
            "┣ 1️⃣ <b>채널 들어가기</b> 누르고 참여하기\n┗ 2️⃣ 돌아와서 <b>구독 확인</b> 누르고 채팅하기")


async def passed(uid) -> None:
    """구독한 사람의 안내를 없앰. 여러 명을 묶은 글이면 이름만 빼고, 다 구독했으면 글을 지움"""
    _wait.pop(uid, None)
    _told.pop(uid, None)
    for mid, (m, who) in list(_open.items()):
        if who.pop(uid, None) is None:
            continue
        try:
            if who:
                await m.edit_text(prem(_text(who)), parse_mode="HTML", reply_markup=kb())
            else:
                _open.pop(mid, None)
                await m.delete()
        except Exception as e:
            log.warning("gate notice clear failed: %r", e)


async def _clean(m) -> None:
    await asyncio.sleep(SHOWN)
    if _open.pop(m.message_id, None) is None:  # 이미 지움
        return
    try:
        await m.delete()
    except Exception:
        pass


async def on_update(update, context) -> None:
    """다른 처리보다 먼저 봄. 막으면 그 글은 아무 데도 안 감 (경험치·게임 없음)"""
    c = update.chat_member
    if c is not None and CHANNEL and c.chat.id == CHANNEL:
        uid = c.new_chat_member.user.id
        if inside(c.new_chat_member):
            _ok[uid] = time.time()
            await passed(uid)
        else:
            _ok.pop(uid, None)
        return
    msg = update.message
    if msg is None or not MAIN or msg.chat_id != MAIN:
        return
    user, who = update.effective_user, msg.sender_chat
    w = (msg.text or "").split()
    if w and w[0] in (".채널필수", ".구독필수") and who is None and user and user.id == OWNER:
        if len(w) > 1 and w[1] in ("끄기", "끔", "켜기", "켬"):
            kv_set("gate_off", "1" if w[1] in ("끄기", "끔") else "0")
        await context.bot.send_message(MAIN, prem("🔒 <b>채널 구독 필수</b> 켜져 있어요\n구독한 사람만 채팅할 수 있어요 · <b>.채널필수 끄기</b>" if on() else "🔓 <b>채널 구독 필수</b> 꺼져 있어요\n누구나 채팅할 수 있어요 · <b>.채널필수 켜기</b>"), parse_mode="HTML")
        raise ApplicationHandlerStop
    if not on() or msg.is_automatic_forward or _service(msg):
        return
    if who is not None:
        if who.id in (MAIN, CHANNEL):  # 익명 관리자 · 공식 채널
            return
        uid, name = who.id, who.title or "채널"   # 개인 채널 이름으로 쓰면 구독을 확인할 수 없음
    elif user is None or user.is_bot or user.id == 777000 or user.id == OWNER:
        return
    else:
        uid, name = user.id, user.full_name
        try:
            if await is_admin(context, MAIN, uid):
                return
        except Exception as e:
            log.warning("gate admin check failed: %r", e)
            return
        if await joined(context.bot, uid):
            if any(uid in w for _, w in _open.values()):
                asyncio.ensure_future(passed(uid))
            return
    try:
        await msg.delete()
    except Exception as e:
        log.warning("gate delete failed: %r", e)
        return
    log.info("gate blocked %s", uid)
    if time.time() - _told.get(uid, 0) > SHOWN:
        _told[uid] = time.time()
        _wait[uid] = name
        asyncio.ensure_future(_tell(context.bot))
    raise ApplicationHandlerStop


async def on_button(update, context) -> None:
    """구독 확인: 누른 사람한테만 보이는 창으로 알려 줌"""
    q = update.callback_query
    if await joined(context.bot, q.from_user.id, fresh=True):
        await q.answer("✅ 구독 확인! 이제 바로 채팅할 수 있어요 🎉", show_alert=True)
        await passed(q.from_user.id)
    else:
        await q.answer("❌ 아직 채널에 안 들어오셨어요.\n위의 [채널 들어가기]를 누르고 참여한 뒤 다시 눌러 주세요!", show_alert=True)


def _service(m) -> bool:
    return bool(m.new_chat_members or m.left_chat_member or m.pinned_message or m.new_chat_title or m.new_chat_photo or m.video_chat_started or m.video_chat_ended or m.video_chat_participants_invited)
