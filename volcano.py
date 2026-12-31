"""한라산 분화: 여럿이 채팅하면 용암이 차고, 가득 차면 상금을 먼저 줍는 사람부터 가져감."""
import asyncio
import html
import io
import json
import logging
import time

from telegram import InlineKeyboardButton, InlineKeyboardMarkup

import games as G

log = logging.getLogger("jejubot")
OWNER = 0
PRIZE, GOAL = 100 * 10**4, 2000  # 상금 100만 · 가득 차는 채팅 수 (.한라산 상금 / .한라산 목표 로 바꿈)
GAP_H = 12                 # 저절로 터지는 최소 간격(시간). 그 전에 가득 차면 기다렸다가 터짐 (.한라산 텀)
ONE_MAX = .30              # 한 사람이 채울 수 있는 최대 몫 → 적어도 4명이 떠들어야 참
COOL = 15                  # 같은 사람 글은 이 초에 한 번만 셈
SHARE = (30, 20, 13, 10, 8, 6, 5, 4, 2, 2)  # 줍는 순서대로 상금의 %
OPEN = 600                 # 줍기 마감(초)
_seen = {}                 # (방, 사람) → (시각, 글)
_edit_wait = set()


def setup(owner) -> None:
    global OWNER
    OWNER = owner
    G.db.executescript("""
    CREATE TABLE IF NOT EXISTS volcano(id INTEGER PRIMARY KEY AUTOINCREMENT, chat_id INTEGER, prize INTEGER, ts REAL);
    CREATE TABLE IF NOT EXISTS volcano_pick(vid INTEGER, user_id INTEGER, name TEXT, amt INTEGER, PRIMARY KEY(vid, user_id));
    """)
    have = {r[1] for r in G.db.execute("PRAGMA table_info(volcano)")}
    for c in ("gift TEXT DEFAULT ''", "slots INTEGER DEFAULT 10"):  # 쿠폰 분화: 상품 이름과 받을 사람 수
        if c.split()[0] not in have:
            G.db.execute(f"ALTER TABLE volcano ADD COLUMN {c}")
    G.db.commit()
    # 2026-12-29 방장 요청: 채팅 2000번 · 12시간 간격 · 상금 200조 (한 번만)
    if not G.db.execute("SELECT 1 FROM kv WHERE k='volcano_set:1229'").fetchone():
        for k, v in G.db.execute("SELECT k, v FROM kv WHERE k LIKE 'volcano:%'").fetchall():
            d = {**json.loads(v), "goal": GOAL, "gap": GAP_H}
            if d.get("prize") == 2 * 10**16:
                d["prize"] = PRIZE
            G.db.execute("UPDATE kv SET v=? WHERE k=?", (json.dumps(d), k))
        G.db.execute("INSERT INTO kv(k, v) VALUES('volcano_set:1229', '1')")
        G.db.commit()


def _get(chat):
    r = G.db.execute("SELECT v FROM kv WHERE k=?", (f"volcano:{chat}",)).fetchone()
    return {"heat": {}, "said": 0, "prize": PRIZE, "goal": GOAL, "gap": GAP_H, **(json.loads(r[0]) if r else {})}


def _put(chat, d):
    G.db.execute("INSERT OR REPLACE INTO kv(k, v) VALUES(?, ?)", (f"volcano:{chat}", json.dumps(d)))
    G.db.commit()


def _wait(chat, d):
    """저절로 터질 수 있을 때까지 남은 초 (0이면 지금 가능)."""
    last = G.db.execute("SELECT MAX(ts) FROM volcano WHERE chat_id=?", (chat,)).fetchone()[0] or 0
    return max(0, last + d["gap"] * 3600 - time.time())


def _left(sec):
    m = int(sec // 60) + 1
    return f"{m // 60}시간 {m % 60}분" if m >= 60 else f"{m}분"


def _pct(d):
    return min(100, int(sum(d["heat"].values()) * 100 / d["goal"]))


def _bar(p):
    n = p // 10
    return "🟥" * n + "⬜" * (10 - n) + f" <b>{p}%</b>"


def _short(n):
    import duel
    return duel.short(n)


async def on_chat(msg, user) -> None:
    """명령이 아닌 채팅 한 번."""
    text = (msg.text or msg.caption or "").strip()
    if msg.text and len(text) < 2:
        return
    key, now = (msg.chat_id, user.id), time.time()
    at, prev = _seen.get(key, (0, None))
    if now - at < COOL or (text and text == prev):
        return
    _seen[key] = (now, text)
    d = _get(msg.chat_id)
    u = str(user.id)
    full = d["heat"].get(u, 0) >= max(1, int(d["goal"] * ONE_MAX))
    if full and _pct(d) < 100:
        return
    if not full:
        d["heat"][u] = d["heat"].get(u, 0) + 1
    p, wait = _pct(d), _wait(msg.chat_id, d)
    if p >= 100 and not wait:
        n = len(d["heat"])
        d["heat"], d["said"] = {}, 0
        _put(msg.chat_id, d)  # 먼저 비워서 두 번 터지지 않게
        await erupt(msg.get_bot(), msg.chat_id, d["prize"], n)
        return
    step = 80 if p >= 80 else 50 if p >= 50 else 0
    say = step > d["said"] and not (step == 80 and wait)  # 아직 못 터지는데 '곧 터진다'고 하지 않음
    d["said"] = step if say else d["said"]
    _put(msg.chat_id, d)
    if say:
        await msg.get_bot().send_message(msg.chat_id, G.prem_fn(
            f"🌋 <b>한라산이 {'곧 터질 것 같아요!' if step == 80 else '흔들리기 시작했어요…'}</b>\n{_bar(p)}\n"
            f"💰 터지면 <b>{_short(d['prize'])}</b>! 계속 떠들면 용암이 차올라요"), parse_mode="HTML")


def _post(vid, prize, crowd=0):
    rows = G.db.execute("SELECT user_id, name, amt FROM volcano_pick WHERE vid=? ORDER BY rowid", (vid,)).fetchall()
    ts, gift, slots = G.db.execute("SELECT ts, gift, slots FROM volcano WHERE id=?", (vid,)).fetchone()
    left = slots - len(rows)
    live = left > 0 and time.time() - ts < OPEN
    text = f"🌋 <b>한라산 분화!</b> {'상품' if gift else '상금'} <b>{html.escape(gift) if gift else _short(prize)}</b>\n"
    text += f"👇 먼저 줍는 {slots}명이 {'한 장씩 ' if gift else ''}가져가요 <i>({OPEN // 60}분 안에)</i>" if live else "🔒 <b>줍기 끝!</b>"
    for k, (i, n, a) in enumerate(rows, 1):
        text += f'\n{("🥇", "🥈", "🥉")[k - 1] if k < 4 else f"{k}."} <a href="tg://user?id={i}">{html.escape(n[:20])}</a> ' + (f"🎁 {html.escape(gift)}" if gift else f"+{_short(a)}")
    if gift and rows:
        text += "\n<i>상품은 방장이 직접 드려요</i>"
    kb = InlineKeyboardMarkup([[InlineKeyboardButton(f"💰 줍기! (남은 자리 {left})", callback_data=f"vo:{vid}", api_kwargs={"style": "danger"})]]) if live else None
    return text, kb


async def erupt(bot, chat, prize, crowd=0, gift="", slots=len(SHARE)) -> None:
    vid = G.db.execute("INSERT INTO volcano(chat_id, prize, ts, gift, slots) VALUES(?,?,?,?,?)", (chat, prize, time.time(), gift, slots)).lastrowid
    G.db.commit()
    log.info("game volcano erupt id=%s prize=%s crowd=%s", vid, prize, crowd)
    try:
        import fx_volcano
        vid_file = await asyncio.to_thread(fx_volcano.video, gift or _short(prize), slots)
    except Exception as e:
        log.warning("volcano video failed: %r", e)
        vid_file = None
    G.db.execute("UPDATE volcano SET ts=? WHERE id=?", (time.time(), vid))
    G.db.commit()
    text, kb = _post(vid, prize)
    if vid_file:
        m = await bot.send_animation(chat, io.BytesIO(vid_file), filename="hallasan.mp4", width=960, height=640, caption=G.prem_fn(text), parse_mode="HTML", reply_markup=kb)
    else:
        m = await bot.send_message(chat, G.prem_fn(text), parse_mode="HTML", reply_markup=kb)

    async def close():
        await asyncio.sleep(OPEN + 1)
        await _show(m, vid, prize)
    asyncio.ensure_future(close())
    if gift:
        return
    try:
        import news9
        news9.note(chat, 0, "volcano", amt=prize)
    except Exception as e:
        log.warning("volcano note failed: %r", e)


async def _show(message, vid, prize) -> None:
    text, kb = _post(vid, prize)
    try:
        if message.text:
            await message.edit_text(G.prem_fn(text), parse_mode="HTML", reply_markup=kb)
        else:
            await message.edit_caption(G.prem_fn(text), parse_mode="HTML", reply_markup=kb)
    except Exception as e:
        if "not modified" not in str(e):
            log.warning("volcano edit failed: %r", e)


async def on_button(update, context) -> None:
    q = update.callback_query
    vid, u, chat = int(q.data.split(":")[1]), q.from_user, q.message.chat_id
    r = G.db.execute("SELECT prize, ts, gift, slots FROM volcano WHERE id=? AND chat_id=?", (vid, chat)).fetchone()
    if not r or u.is_bot:
        await q.answer()
        return
    prize, ts, gift, slots = r
    # 아래 commit 까지 기다림(await) 없이: 자리·상금이 겹치지 않음
    n = G.db.execute("SELECT count(*) FROM volcano_pick WHERE vid=?", (vid,)).fetchone()[0]
    had = G.db.execute("SELECT amt FROM volcano_pick WHERE vid=? AND user_id=?", (vid, u.id)).fetchone()
    if had:
        await q.answer(f"이미 {gift or _short(had[0])} 주웠어요 👍")
        return
    if n >= slots or time.time() - ts >= OPEN:
        await q.answer("앗, 다 식었어요… 다음 분화를 노려 보세요 🌋")
        await _show(q.message, vid, prize)
        return
    amt = 0 if gift else prize * SHARE[n] // 100
    G.balance(chat, u)
    G.db.execute("INSERT INTO volcano_pick VALUES(?,?,?,?)", (vid, u.id, u.full_name, amt))
    G.add_points(chat, u.id, amt)
    G.db.commit()
    log.info("game volcano pick id=%s %s no=%s amt=%s", vid, u.id, n + 1, amt)
    await q.answer(f"{n + 1}등으로 {gift or _short(amt)} 주웠어요! {'🎁' if gift else '💰'}")
    if gift:
        import winners
        await winners.won(context.bot, chat, u, "한라산 분화", gift, False)  # 줍기 글에 명단이 이미 있음
    if vid not in _edit_wait:  # 한꺼번에 눌러도 글은 모아서 고침
        _edit_wait.add(vid)
        try:
            await asyncio.sleep(1.5)
        finally:
            _edit_wait.discard(vid)
        await _show(q.message, vid, prize)


async def handle(msg, user, cmd) -> bool:
    t = cmd.split()
    if not t or t[0] not in ("한라산", "화산", "분화"):
        return False
    d = _get(msg.chat_id)
    if len(t) > 1:
        if user.id != OWNER:
            await G.say(msg, "🔒 한라산 설정은 방장만 바꿀 수 있어요.")
            return True
        val = "".join(t[2:])
        if t[1] in ("분화", "쿠폰", "터트려", "터뜨려") and val:  # .한라산 분화 배민쿠폰 1만원 3명
            import re
            from quiz import gift_like
            s = " ".join(t[2:])
            m = re.search(r"(\d{1,2})\s*(?:명|장|개)$", s)
            gift, k = (s[:m.start()].strip() if m else s)[:20], int(m[1]) if m else 1
            if not gift_like(gift) or not 1 <= k <= 10:
                await G.say(msg, "🌋 이렇게 써 주세요\n<b>.한라산 분화 배민쿠폰 1만원 3명</b>  (먼저 줍는 3명에게 한 장씩, 10명까지)")
                return True
            await erupt(msg.get_bot(), msg.chat_id, 0, gift=gift, slots=k)
            return True
        if t[1] == "상금" and (n := G.parse_amount(val, 0) if val else None) and 0 < n <= 10 * 10**8:
            d["prize"] = n
        elif t[1] == "목표" and val.isdigit() and 10 <= int(val) <= 5000:
            d["goal"] = int(val)
        elif t[1] in ("텀", "간격") and val.removesuffix("시간").isdigit() and int(val.removesuffix("시간")) <= 168:
            d["gap"] = int(val.removesuffix("시간"))
        elif t[1] in ("분화", "터트려", "터뜨려") and not val:
            d["heat"], d["said"] = {}, 0
            _put(msg.chat_id, d)
            await erupt(msg.get_bot(), msg.chat_id, d["prize"])
            return True
        else:
            await G.say(msg, "🌋 이렇게 써 주세요\n<b>.한라산 상금 2000000</b> (1,000,000,000원까지) · <b>.한라산 목표 200</b> (채팅 수 10~5000) · <b>.한라산 텀 12</b> (저절로 터지는 최소 간격, 시간) · <b>.한라산 분화</b> (바로 터뜨리기)")
            return True
        _put(msg.chat_id, d)
    p, wait = _pct(d), _wait(msg.chat_id, d)
    gap = f" ({d['gap']}시간에 한 번까지)" if d["gap"] else ""
    await G.say(msg, f"🌋 <b>한라산 용암</b>\n{_bar(min(p, 99))}\n💰 상금 <b>{_short(d['prize'])}</b> · 지금 <b>{len(d['heat'])}명</b>이 채우는 중\n"
                     + (f"⏳ 빨라도 <b>{_left(wait)}</b> 뒤에 터져요\n\n" if wait else "\n") +
                     f"<i>채팅 {d['goal']:,}번이면 터져요{gap}. 한 사람은 {int(ONE_MAX * 100)}%까지만 채울 수 있어서 여럿이 떠들어야 해요. (명령어·같은 말 반복은 안 셈)</i>")
    return True
