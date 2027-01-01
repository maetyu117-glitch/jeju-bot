"""게임 잠깐 닫기: 방장이 .게임끄기 → 이벤트·퀴즈·출석 같은 것만 되고 게임은 모두 쉼 · .게임켜기 → 다시 엶.
하고 있던 판(블랙잭·하이로우·홀덤)은 끝까지 할 수 있고, 새 판만 막음. kv 에 적어서 봇이 다시 켜져도 그대로."""
import asyncio
import logging
import time

from telegram.ext import ApplicationHandlerStop

import games as G

log = logging.getLogger("jejubot")
OWNER = 0
OFF = {"게임끄기", "게임닫기", "게임정지", "게임중지", "게임종료", "게임꺼", "게임오프"}
ON = {"게임켜기", "게임열기", "게임재개", "게임오픈", "게임시작", "게임켜", "게임온"}
MOVE = {"게임방으로", "게임은게임방", "게임은게임방에서", "방나누기", "본방게임끄기"}   # 본방은 수다, 게임은 게임방에서만
FREE = {"방", "방안내", "방목록", "게임방", "스포츠방", "방링크", "경기", "오늘경기", "점수", "출석", "출석체크", "출첵", "운세", "내정보", "랭킹", "뉴스", "채널", "지갑", "정보", "회원정보", "상대정보", "누구", "1조", "일조", "1조순위"}   # 꺼져 있어도 되는 것
PASS = ("ev", "gt", "ox", "oxa", "oxj", "lv", "bj", "hl", "ln")     # 꺼져 있어도 되는 버튼 (이벤트·퀴즈·하던 판)
SHOW, GAP = 10, 15
_told = {}


def setup(owner) -> None:
    global OWNER
    OWNER = owner


def _v(chat) -> str:
    r = G.db.execute("SELECT v FROM kv WHERE k=?", (f"games_off:{chat}",)).fetchone()
    return r[0] if r else "0"


def moved(chat) -> int:
    """게임을 게임방으로 옮긴 상태면 게임방 번호"""
    import rooms
    g = rooms.game()
    return g if g and g != chat and _v(chat) == "2" else 0


def closed(chat) -> bool:
    return _v(chat) == "1" or bool(moved(chat))


def _set(chat, v) -> None:
    G.db.execute("INSERT OR REPLACE INTO kv(k, v) VALUES(?,?)", (f"games_off:{chat}", v))
    G.db.commit()


def _lobby(msg, chat, why) -> None:
    """아직 시작 안 한 홀덤 자리는 닫고 참가비를 돌려줌"""
    import holdem
    st = holdem._table(chat)
    if st and st["phase"] == "lobby":
        holdem._refund(st, why)
        holdem.touch(msg.get_bot(), st["id"])


async def handle(msg, user, cmd) -> bool:
    """방장 명령"""
    w = "".join(cmd.split())
    if w not in OFF | ON | MOVE:
        return False
    chat = msg.chat_id
    if user.id != OWNER:
        await G.say(msg, "🔒 게임 끄고 켜기는 방장만 할 수 있어요.")
        return True
    off = w in OFF
    if w in MOVE:
        import rooms
        if not rooms.game():
            await G.say(msg, "🎰 게임방이 아직 연결되지 않았어요. 게임방에서 <b>.게임방연결</b> 을 먼저 쳐 주세요.")
        elif chat != rooms.MAIN:
            await G.say(msg, "🏝 이 명령은 소통방(본방)에서 쳐 주세요.")
        else:
            _set(chat, "2")
            log.info("games moved to the game room")
            _lobby(msg, chat, "게임이 게임방으로 옮겨 갔어요.")
            kb = await rooms.doors(msg.get_bot(), rooms.game())
            await G.say(msg, "🎰 <b>이제 게임은 게임방에서 해요!</b>\n\n🏝 <b>소통방</b>  수다 · 이벤트 · 퀴즈 · 출석\n🎰 <b>게임방</b>  바카라 · 슬롯 · 홀덤 · 일터\n\n💰 지갑·등급·물건은 <b>그대로 이어져요</b>"
                        + ("" if kb else "\n\n<i>게임방 버튼이 안 나오면 게임방에서 봇의 '초대 링크' 권한을 켜 주세요.</i>"), **({"reply_markup": kb} if kb else {}))
        return True
    if off == (_v(chat) == "1" if off else closed(chat)):
        await G.say(msg, "🔒 게임은 이미 꺼져 있어요. <b>.게임켜기</b> 로 다시 열 수 있어요." if off else "🎮 게임은 지금 열려 있어요.")
        return True
    _set(chat, "1" if off else "0")
    log.info("games %s %s", "off" if off else "on", chat)
    if off:
        _lobby(msg, chat, "이벤트 시간이라 게임을 잠깐 닫았어요.")
        await G.say(msg, "🔒 <b>지금부터 게임을 잠깐 쉬어요!</b>\n\n🎁 곧 <b>이벤트</b>가 시작돼요. 모두 이벤트에 집중해 주세요 🔥\n┣ 하고 있던 판은 끝까지 할 수 있어요\n┗ 이벤트가 끝나면 게임을 다시 열게요!")
    else:
        await G.say(msg, "🎮 <b>게임을 다시 열었어요!</b>\n\n이벤트 함께해 주셔서 고마워요 💕 이제 마음껏 놀아요~\n<i>놀거리 보기는 .게임</i>")
    return True


def free(cmd) -> bool:
    return (cmd.split() or [""])[0] in FREE


async def tell(msg) -> None:
    """막힌 명령에 짧은 안내 (몰리면 한 번만, 잠시 뒤 지움)"""
    if time.time() - _told.get(msg.chat_id, 0) < GAP:
        return
    _told[msg.chat_id] = time.time()
    g, kb = moved(msg.chat_id), None
    if g:
        import rooms
        kb = await rooms.doors(msg.get_bot(), g)
    m = await G.say(msg, "🎰 게임은 <b>게임방</b>에서 해요! 지갑은 똑같이 이어져요.", **({"reply_markup": kb} if kb else {})) if g else await G.say(msg, "🔒 지금은 <b>이벤트 시간</b>이라 게임을 쉬고 있어요. 끝나면 바로 다시 열게요!")

    async def clean():
        await asyncio.sleep(SHOW)
        try:
            await m.delete()
        except Exception:
            pass
    asyncio.ensure_future(clean())


def passes(data) -> bool:
    k = (data or "").split(":")
    if k[0] == "hd":
        return len(k) > 1 and k[1] not in ("again", "join", "go")
    if k[0] == "g":
        return len(k) > 1 and k[1] in FREE
    return k[0] in PASS


async def on_update(update, context) -> None:
    """버튼으로 새 게임을 시작하는 것도 막음"""
    q = update.callback_query
    if q and q.message and closed(q.message.chat.id) and not passes(q.data):
        await q.answer("🎰 게임은 이제 게임방에서 해요! 채팅에 .방 을 치면 들어가는 버튼이 나와요." if moved(q.message.chat.id) else "🔒 이벤트 시간이라 게임을 쉬고 있어요. 끝나면 다시 열게요!", show_alert=True)
        raise ApplicationHandlerStop


def quiet(tick):
    """저절로 나오는 것(돈벼락·배달 주문)은 꺼져 있는 동안 안 나오게. 게임을 게임방으로 옮겼으면 거기서 나옴"""
    async def run(context) -> None:
        g = moved(context.job.data)
        if g:
            if not closed(g):
                from types import SimpleNamespace as N
                await tick(N(bot=context.bot, job=N(data=g)))
            return
        if not closed(context.job.data):
            await tick(context)
    return run
