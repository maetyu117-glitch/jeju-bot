"""스스로 나간 사람은 다시 못 들어오게 차단. 방장은 .입장허용 으로 풀 수 있음."""
import datetime as dt
import html
import logging
import time

from telegram import InlineKeyboardButton, InlineKeyboardMarkup

log = logging.getLogger("jejubot")
db = say = prem = None
GROUP = OWNER = 0
SHOW = 20  # 목록에 한 번에 보이는 사람 수


def setup(_db, _say, _prem, group, owner) -> None:
    global db, say, prem, GROUP, OWNER
    db, say, prem, GROUP, OWNER = _db, _say, _prem, group, owner
    db.execute("CREATE TABLE IF NOT EXISTS left_ban(chat_id INTEGER, user_id INTEGER, name TEXT, ts REAL, PRIMARY KEY(chat_id, user_id))")
    db.commit()


async def on_member(update, context) -> None:
    c = update.chat_member
    if not GROUP or c.chat.id != GROUP:
        return
    old, new, u = c.old_chat_member, c.new_chat_member, c.new_chat_member.user
    was_in = old.status == "member" or (old.status == "restricted" and old.is_member)  # 관리자·방장은 빠짐
    if not was_in or new.status != "left" or c.from_user.id != u.id or u.is_bot or u.id == OWNER:
        return  # 스스로 나간 일반 멤버만
    try:
        now = await context.bot.get_chat_member(GROUP, u.id)
        if now.status != "left":  # 봇이 꺼진 사이 이미 다시 들어온 사람은 그대로 둠
            log.info("leave skip %s (now %s)", u.id, now.status)
            return
        await context.bot.ban_chat_member(GROUP, u.id)
    except Exception as e:
        log.warning("leave ban failed %s: %r", u.id, e)
        return
    db.execute("INSERT OR REPLACE INTO left_ban VALUES(?,?,?,?)", (GROUP, u.id, u.full_name, time.time()))
    db.commit()
    log.info("leave ban %s", u.id)


def _rows():
    return db.execute("SELECT user_id, name, ts FROM left_ban WHERE chat_id=? ORDER BY ts DESC", (GROUP,)).fetchall()


def _view(top=""):
    rows = _rows()
    if not rows:
        return top + "🚪 나가서 차단된 사람이 없어요.", None
    day = lambda ts: dt.datetime.fromtimestamp(ts).strftime("%m/%d %H:%M")
    text = (top + f"🚪 <b>나가서 차단된 사람 {len(rows)}명</b>\n"
            + "\n".join(f"· {html.escape(n)} <i>({day(t)})</i>" for _, n, t in rows[:SHOW])
            + (f"\n<i>… 최근 {SHOW}명만 보여요</i>" if len(rows) > SHOW else "")
            + "\n\n다시 들어오게 할 사람을 눌러 주세요 👇\n<i>한 번에 풀기: .입장허용 전부</i>")
    b = [InlineKeyboardButton(f"🔓 {n[:14]}", callback_data=f"lv:{i}") for i, n, _ in rows[:SHOW]]
    return text, InlineKeyboardMarkup([b[k:k + 2] for k in range(0, len(b), 2)])


async def _free(bot, uid) -> bool:
    try:
        await bot.unban_chat_member(GROUP, uid, only_if_banned=True)
    except Exception as e:
        log.warning("leave unban failed %s: %r", uid, e)
        return False
    db.execute("DELETE FROM left_ban WHERE chat_id=? AND user_id=?", (GROUP, uid))
    db.commit()
    log.info("leave unban %s", uid)
    return True


async def handle(msg, user, cmd, bot) -> bool:
    t = cmd.split(None, 1)
    if not t or t[0] not in ("입장허용", "재입장허용", "입장풀기"):
        return False
    if user.id != OWNER:
        await say(msg, "🔒 입장 허용은 방장만 할 수 있어요.")
        return True
    top, want = "", t[1].strip() if len(t) > 1 else ""
    if want:
        hit = [(i, n) for i, n, _ in _rows() if want in ("전부", "모두", "전체") or n.strip() == want]
        if not hit:
            top = f"🤔 <b>{html.escape(want)}</b> 님은 목록에 없어요.\n\n"
        elif len(hit) > 1 and want not in ("전부", "모두", "전체"):
            top = "🤔 같은 이름이 여러 명이에요. 아래에서 골라 주세요.\n\n"
        else:
            ok = [n for i, n in hit if await _free(bot, i)]
            top = f"🔓 {len(ok)}명 풀었어요. 초대 링크로 다시 들어올 수 있어요.\n" + (f"⚠️ {len(hit) - len(ok)}명은 풀지 못했어요.\n" if len(ok) < len(hit) else "") + "\n"
    text, kb = _view(top)
    await say(msg, text, reply_markup=kb)
    return True


async def on_button(update, context) -> None:
    q = update.callback_query
    if q.from_user.id != OWNER:
        await q.answer("방장만 누를 수 있어요 🙅")
        return
    uid = int(q.data.split(":")[1])
    name = next((n for i, n, _ in _rows() if i == uid), None)
    ok = name is not None and await _free(context.bot, uid)
    await q.answer("풀었어요 🔓" if ok else "이미 풀린 사람이에요" if name is None else "풀지 못했어요. 잠시 뒤 다시 눌러 주세요", show_alert=not ok)
    text, kb = _view(f"🔓 <b>{html.escape(name)}</b> 님을 풀었어요. 초대 링크로 다시 들어올 수 있어요.\n\n" if ok else "")
    try:
        await q.message.edit_text(prem(text), parse_mode="HTML", reply_markup=kb)
    except Exception:
        pass
