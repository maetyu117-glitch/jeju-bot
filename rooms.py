"""방 여러 개: 게임방에서도 본방과 같은 지갑·등급·가게·콤프를 씀.
사람에게 딸린 표(아래 SHARED)를 게임방 번호로 읽고 쓰면 본방 번호로 바꿔 줌 → 다른 파일은 그대로 msg.chat_id 를 쓰면 됨.
진행 중인 판(격투·은행 털기·배달 등)은 글이 올라간 방에 묶여 있어야 해서 바꾸지 않음."""
import logging
import re

import bigdb
import games as G

log = logging.getLogger("jejubot")
MAIN = OWNER = 0
SHARED = re.compile(r"\b(users|wallet|fishing|holdings|assets|loans|salary|work|work_gear|attend_log|newbok|wins|feats|comp|comp_out|member|store|mission_cnt|mission_done|daylog|daychat|talk|talk_king|game_rec|winners|clips)\b")
KEYS = re.compile(r"^(box_free|stock|event_pot|pearlpot):(-\d+)")
last = {}   # 사람 → 마지막으로 게임한 방 (축하 글을 그 방에 올리려고)


def setup(main, owner) -> None:
    global MAIN, OWNER
    MAIN, OWNER = main, owner
    _apply()


def _kv(k, v=None):
    if v is not None:
        G.db.execute("INSERT OR REPLACE INTO kv(k, v) VALUES(?,?)", (k, str(v)))
        G.db.commit()
    r = G.db.execute("SELECT v FROM kv WHERE k=?", (k,)).fetchone()
    return r[0] if r else ""


def game() -> int:
    return bigdb.alias[0]


def _apply() -> None:
    g = int(_kv("rooms:game") or 0)
    bigdb.alias = (g, _map) if g and MAIN and g != MAIN else (0, None)


def _map(sql, params):
    g = bigdb.alias[0]
    if SHARED.search(sql):
        return [MAIN if type(v) is int and v == g else v for v in params]
    return [KEYS.sub(lambda m: f"{m[1]}:{MAIN}" if int(m[2]) == g else m[0], v) if type(v) is str else v for v in params]


def ours(chat) -> bool:
    """봇이 게임을 받아 주는 방"""
    return not MAIN or chat == MAIN or bool(game()) and chat == game()


def seen(chat, uid) -> None:
    last[uid] = chat


def play(chat) -> int:
    """저절로 나오는 게임 글(미션·대출·업적)을 올릴 방: 게임을 게임방으로 옮겼으면 게임방"""
    import pause
    return pause.moved(chat) or chat


def where(chat, uid) -> int:
    """이 사람에게 할 말을 올릴 방"""
    if play(chat) != chat:
        return play(chat)
    return last.get(uid, chat) if chat == MAIN and ours(last.get(uid, chat)) else chat


async def link(bot, chat) -> str:
    """그 방에 들어가는 주소. 한 번 만들면 DB 에 적어 두고 계속 씀 (봇에 '초대 링크' 관리자 권한이 있어야 함)"""
    u = _kv(f"rooms:link:{chat}")
    if u or not chat or bot is None:
        return u
    try:
        c = await bot.get_chat(chat)
        u = f"https://t.me/{c.username}" if c.username else (await bot.create_chat_invite_link(chat, name="방 안내 버튼")).invite_link
    except Exception as e:
        log.warning("room link failed: %r", e)
        return ""
    return _kv(f"rooms:link:{chat}", u)


def button(text, u, emoji, style):
    """색 버튼 + 프리미엄 이모지 아이콘 (등록된 이모지가 아니면 그냥 글자로)"""
    from telegram import InlineKeyboardButton
    m = re.search(r'emoji-id="(\d+)"', G.prem_fn(emoji) if G.prem_fn else "")
    return InlineKeyboardButton(text if m else f"{emoji} {text}", url=u, api_kwargs=dict({"style": style}, **({"icon_custom_emoji_id": m[1]} if m else {})))


def url(which) -> str:
    """적어 둔 들어가는 주소 (기다림 없음). which = 'game' | 'sports'"""
    chat = game() if which == "game" else int(_kv("sports:room") or 0)
    return _kv(f"rooms:link:{chat}") if chat else ""


async def links(bot) -> None:
    """연결된 방의 들어가는 주소를 미리 만들어 둠"""
    for chat in (game(), int(_kv("sports:room") or 0)):
        if chat:
            await link(bot, chat)


async def doors(bot, only=None):
    """방 들어가기 버튼 (연결된 방만)"""
    from telegram import InlineKeyboardMarkup as K
    got = []
    for name, chat in ((("게임방 들어가기", "🎮", "danger"), game()), (("스포츠방 들어가기", "⚽", "success"), int(_kv("sports:room") or 0))):
        if chat and (only is None or chat == only):
            u = await link(bot, chat)
            if u:
                got.append([button(name[0], u, *name[1:])])
    return K(got) if got else None


async def handle(msg, user, cmd) -> bool:
    """.방 : 어느 방에서 뭘 하는지 안내"""
    if "".join(cmd.split()) not in ("방", "방안내", "방목록", "게임방", "스포츠방", "방링크"):
        return False
    g, s = game(), int(_kv("sports:room") or 0)
    rows = ["🏝 <b>소통방</b>  수다 · 이벤트 · 퀴즈 · 출석"] + (["🎰 <b>게임방</b>  바카라 · 슬롯 · 홀덤 · 일터 <i>(지갑은 똑같이 이어져요)</i>"] if g else []) + (["⚽ <b>스포츠방</b>  오늘 경기 · 실시간 점수 · 골 알림"] if s else [])
    kb = await doors(msg.get_bot())
    await G.say(msg, "🚪 <b>제주유흥도감 방 안내</b>\n\n" + "\n".join(rows) + ("" if g or s else "\n\n<i>다른 방은 준비 중이에요!</i>"), **({"reply_markup": kb} if kb else {}))
    return True


async def outside(update) -> bool:
    """게임방 연결·해제 (방장만)"""
    msg, user = update.message, update.effective_user
    if msg is None or user is None or not MAIN or msg.chat_id == MAIN or msg.chat.type not in ("group", "supergroup"):
        return False
    w = "".join((msg.text or "").split())
    if w[:1] not in (".", "/") or w[1:] not in ("게임방연결", "게임방해제"):
        return False
    if msg.sender_chat is not None:
        await G.say(msg, "🙅 익명 관리자로는 연결할 수 없어요. 익명을 끄고 다시 쳐 주세요.")
    elif user.id != OWNER:
        await G.say(msg, "🔒 방장만 연결할 수 있어요.")
    elif w[1:] == "게임방연결":
        _kv("rooms:game", msg.chat_id)
        _kv(f"rooms:link:{msg.chat_id}", "")   # 다시 연결하면 들어가는 주소도 새로
        _apply()
        log.info("game room linked")
        await G.say(msg, "✅ <b>게임방 연결 완료!</b>\n┣ 💰 지갑·콤프·가게·등급이 <b>본방과 똑같이</b> 이어져요\n┣ 🎰 <b>.게임</b> 게임 목록\n┗ 👛 <b>.지갑</b> 내 지갑")
    elif msg.chat_id == game():
        _kv("rooms:game", 0)
        _apply()
        await G.say(msg, "🔌 게임방 연결을 풀었어요. 지갑은 본방에 그대로 있어요.")
    return True
