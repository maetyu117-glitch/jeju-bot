"""단어를 치면 등록해 둔 영상·사진이 나옴. 방장이 그 영상에 답장으로 .영상등록 단어"""
import html
import logging
import re
import time

import games as G

log = logging.getLogger("jejubot")
OWNER = 0
COOL, COOL_IN = 10, 30  # 도배되지 않게 쉬는 초: 단어만 쳤을 때 · 문장 속에 들어 있을 때
KINDS = ("video", "animation", "video_note", "photo", "sticker", "voice", "audio", "document")  # 움직이는 그림은 document 로도 오니 순서 중요
_last, _reserved = {}, set()


def setup(owner, reserved=()) -> None:
    global OWNER, _reserved
    OWNER, _reserved = owner, {_key(w) for w in reserved}
    G.db.execute("CREATE TABLE IF NOT EXISTS clips(chat_id INTEGER, word TEXT, kind TEXT, file_id TEXT, PRIMARY KEY(chat_id, word))")
    G.db.commit()


def _key(t) -> str:
    return re.sub(r"[\s.!?~ㅋㅎㅠㅜ]+", "", t or "").lower()


def _media(m):
    for k in KINDS:
        v = getattr(m, k, None)
        if v:
            return k, (v[-1] if k == "photo" else v).file_id
    return None


async def play(msg, text, inside=False) -> bool:
    """글이 등록된 단어일 때. inside = 문장 속에 들어 있어도 (여러 개면 가장 긴 단어)."""
    t = _key(text)
    if not t or len(t) > (300 if inside else 30):
        return False
    r, w = None, t
    for word, *got in G.db.execute("SELECT word, kind, file_id FROM clips WHERE chat_id=? ORDER BY length(word) DESC", (msg.chat_id,)).fetchall():
        if word == t or (inside and len(word) > 1 and word in t):
            r, w = got, word
            break
    if not r:
        return False
    if time.time() - _last.get((msg.chat_id, w), 0) >= (COOL if w == t else COOL_IN):
        _last[(msg.chat_id, w)] = time.time()
        try:
            await getattr(msg, f"reply_{r[0]}")(r[1])
        except Exception as e:
            _last.pop((msg.chat_id, w), None)
            log.warning("clip %s failed: %r", w, e)
    return True


async def quick(msg, user, cmd) -> bool:
    """방장이 영상에 답장으로 모르는 단어 하나만 쳐도(.카리나) 등록."""
    if user.id != OWNER or not msg.reply_to_message or not _media(msg.reply_to_message) or not re.fullmatch(r"[가-힣A-Za-z0-9]{2,20}", cmd):
        return False
    return await handle(msg, user, f"영상등록 {cmd}")


async def handle(msg, user, cmd) -> bool:
    m = re.fullmatch(r"(?:영상|짤|사진|움짤)\s*(등록|추가|삭제|목록)(?:\s+(.+))?", cmd.strip())
    if not m:
        return await play(msg, cmd)
    if user.id != OWNER:
        await G.say(msg, "🎬 영상 등록은 방장만 할 수 있어요.")
        return True
    act, w = m[1], _key(m[2])
    if act == "목록":
        rows = [r[0] for r in G.db.execute("SELECT word FROM clips WHERE chat_id=? ORDER BY word", (msg.chat_id,))]
        await G.say(msg, "🎬 <b>단어를 치면 나오는 영상</b>\n" + (" · ".join(f"<b>{html.escape(x)}</b>" for x in rows) if rows else "아직 없어요."))
        return True
    if act == "삭제":
        n = G.db.execute("DELETE FROM clips WHERE chat_id=? AND word=?", (msg.chat_id, w)).rowcount
        G.db.commit()
        await G.say(msg, f"🗑 <b>{html.escape(w)}</b> 영상을 지웠어요." if n else "🤔 그 단어로 등록된 영상이 없어요. <b>.영상목록</b> 으로 확인해 보세요.")
        return True
    got = _media(msg.reply_to_message) if msg.reply_to_message else None
    if not got or not w:
        await G.say(msg, "🎬 나오게 할 <b>영상에 답장</b>으로 이렇게 보내 주세요.\n<b>.영상등록 카리나</b>\n그다음부터 누구나 <b>카리나</b> 라고 치면 그 영상이 나와요.")
        return True
    if len(w) > 20 or w in _reserved:
        await G.say(msg, "🤔 그 단어는 쓸 수 없어요. (20자까지, 이미 있는 명령어는 안 돼요)")
        return True
    G.db.execute("INSERT OR REPLACE INTO clips VALUES(?,?,?,?)", (msg.chat_id, w, *got))
    G.db.commit()
    log.info("clip set %s %s", w, got[0])
    await G.say(msg, f"✅ 이제 <b>{html.escape(w)}</b> 라고 치면 이 영상이 나와요!")
    return True
