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


def where(chat, uid) -> int:
    """이 사람에게 할 말을 올릴 방"""
    return last.get(uid, chat) if chat == MAIN and ours(last.get(uid, chat)) else chat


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
        _apply()
        log.info("game room linked")
        await G.say(msg, "✅ <b>게임방 연결 완료!</b>\n┣ 💰 지갑·콤프·가게·등급이 <b>본방과 똑같이</b> 이어져요\n┣ 🎰 <b>.게임</b> 게임 목록\n┗ 👛 <b>.지갑</b> 내 지갑")
    elif msg.chat_id == game():
        _kv("rooms:game", 0)
        _apply()
        await G.say(msg, "🔌 게임방 연결을 풀었어요. 지갑은 본방에 그대로 있어요.")
    return True
