"""출석 이벤트 (가상 포인트): 선착순 상금 · 연속 출석 보너스 · 이번 달 귤 도장판 · .출석왕"""
import asyncio
import calendar
import datetime as dt
import functools
import html
import io
import logging
import os

import fast
import games as G

log = logging.getLogger("jejubot")
KST = dt.timezone(dt.timedelta(hours=9))
경, 해 = 10**16, 10**20
START = dt.date(2027, 1, 1)  # 이날 0시부터 상금이 붙음. 그 전 출석은 경험치만
BASE = 100 * 경
FIRST = {1: 해, 2: 5000 * 경, 3: 3000 * 경, **{n: 1000 * 경 for n in range(4, 11)}}  # 그날 몇 번째
STREAK = {3: 해, 7: 5 * 해, 14: 10 * 해, 21: 20 * 해, 30: 100 * 해}  # 며칠 연속 (30일마다 처음부터 다시) · 100해 = 티라노 값
WORDS = {"출석이벤트": "rule", "출석상금": "rule", "출석보상": "rule", "출석판": "card", "출석도장": "card", "도장판": "card", "출첵": "go", "출석체크": "go",
         "출석왕": "king", "출석랭킹": "king", "출석순위": "king"}


def setup() -> None:
    G.db.execute("CREATE TABLE IF NOT EXISTS attend_log(chat_id INTEGER, user_id INTEGER, day TEXT, nth INTEGER, PRIMARY KEY(chat_id, user_id, day))")
    G.db.commit()


def today() -> dt.date:
    return dt.datetime.now(KST).date()


def _short(n):
    from duel import short
    return short(n)


def streak(chat, uid, day) -> int:
    """day 까지 며칠 연속인지 (이벤트 시작부터 셈)."""
    have = {r[0] for r in G.db.execute("SELECT day FROM attend_log WHERE chat_id=? AND user_id=? ORDER BY day DESC LIMIT 400", (chat, uid))}
    n = 0
    while (day - dt.timedelta(days=n)).isoformat() in have:
        n += 1
    return n


def bonus(s) -> int:
    return STREAK.get((s - 1) % 30 + 1, 0)


def next_bonus(s) -> tuple:
    """→ (며칠 더, 얼마)"""
    k = 1
    while not bonus(s + k):
        k += 1
    return k, bonus(s + k)


def mark(chat, user, day):
    """오늘 도장 찍고 상금 넣기 → (몇 번째, 연속, [(이름, 금액)]) · 시작 전이거나 이미 찍었으면 None (await 없음 → 두 번 못 받음)"""
    if day < START or G.db.execute("SELECT 1 FROM attend_log WHERE chat_id=? AND user_id=? AND day=?", (chat, user.id, day.isoformat())).fetchone():
        return None
    G.balance(chat, user)
    nth = G.db.execute("SELECT COUNT(*) FROM attend_log WHERE chat_id=? AND day=?", (chat, day.isoformat())).fetchone()[0] + 1
    G.db.execute("INSERT INTO attend_log VALUES(?,?,?,?)", (chat, user.id, day.isoformat(), nth))
    s = streak(chat, user.id, day)
    got = [("출석", BASE)] + ([(f"선착순 {nth}등", FIRST[nth])] if nth in FIRST else []) + ([(f"{s}일 연속", bonus(s))] if bonus(s) else [])
    G.change(chat, user.id, sum(a for _, a in got))
    G.db.commit()
    log.info("attend %s nth=%d streak=%d +%d", user.id, nth, s, sum(a for _, a in got))
    return nth, s, got


def month(chat, uid, day) -> dict:
    """이번 달 찍은 날 → 그날 몇 번째"""
    return {int(d[8:]): n for d, n in G.db.execute("SELECT day, nth FROM attend_log WHERE chat_id=? AND user_id=? AND day LIKE ?", (chat, uid, f"{day:%Y-%m}-%"))}


def rules() -> str:
    top = " · ".join(f"{m} {_short(FIRST[i])}" for i, m in ((1, "🥇"), (2, "🥈"), (3, "🥉")))
    return (f"🍊 <b>출석 이벤트</b> · {START.month}월 {START.day}일 0시부터\n"
            f"하루 한 번 <b>.출석</b> 만 치면 끝!\n\n"
            f"💰 매일 <b>{_short(BASE)}</b>\n"
            f"🏁 <b>그날 선착순</b>\n┣ {top}\n┗ 4~10등 {_short(FIRST[4])}\n\n"
            "🔥 <b>연속 출석 보너스</b>\n" + "\n".join(f"{'┗' if d == 30 else '┣'} {d}일 연속 <b>{_short(a)}</b>" + (" 🦖 티라노 한 마리 값!" if d == 30 else "") for d, a in STREAK.items())
            + "\n\n<i>하루 빠지면 연속은 1일부터 다시예요. 매일 0시에 새로 열려요.</i>\n"
            "🗓 <b>.출석판</b> 내 귤 도장판 · 👑 <b>.출석왕</b> 이번 달 순위")


def king(chat, day) -> str:
    rows = G.db.execute("SELECT a.user_id, COUNT(*) c, SUM(a.nth) s, SUM(a.nth=1) f, (SELECT name FROM users u WHERE u.chat_id=a.chat_id AND u.user_id=a.user_id) "
                        "FROM attend_log a WHERE a.chat_id=? AND a.day LIKE ? GROUP BY a.user_id ORDER BY c DESC, s LIMIT 10", (chat, f"{day:%Y-%m}-%")).fetchall()
    if not rows:
        return "👑 아직 도장을 찍은 분이 없어요.\n\n" + rules()
    out = [f"👑 <b>{day.month}월 출석왕</b>"]
    for i, (u, c, _, f, n) in enumerate(rows):
        out.append(f"{('🥇', '🥈', '🥉')[i] if i < 3 else f'{i + 1}.'} <b>{html.escape((n or '회원')[:14])}</b> · {c}일" + (f" · 1등 {f}번" if f else ""))
    return "\n".join(out) + "\n\n<i>날수가 같으면 더 일찍 출석한 분이 위예요.</i>"


# ---------------------------------------------------------------- 귤 도장판
@functools.lru_cache(8)
def _fruit(name, size):
    from PIL import Image
    im = Image.open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "work", name + ".webp")).convert("RGBA")
    im = im.crop(im.getbbox())
    im.thumbnail((size, size), Image.LANCZOS)
    return im


def card(who, day, days, s, nth=None, total=0) -> bytes:
    """이번 달 달력에 귤 도장. 10등 안에 든 날은 황금 한라봉."""
    from PIL import Image, ImageDraw
    import fx
    W, H = 1200, 800
    im = fx.radial_bg(W, H, (255, 190, 92), (226, 104, 30)).convert("RGBA")
    d = ImageDraw.Draw(im)
    d.text((44, 58), f"{who}님의 {day.month}월 도장판", font=fx.ko(42), fill=(255, 252, 240), anchor="lm", stroke_width=4, stroke_fill=(120, 48, 10))
    d.text((W - 44, 58), "제주유흥도감", font=fx.ko(26), fill=(255, 244, 206), anchor="rm", stroke_width=3, stroke_fill=(120, 48, 10))
    pane = Image.new("RGBA", (W, H))
    p = ImageDraw.Draw(pane)
    p.rounded_rectangle((36, 118, 836, 764), 30, fill=(255, 251, 240, 255))
    p.rounded_rectangle((860, 118, 1164, 764), 30, fill=(86, 36, 14, 235))
    im.alpha_composite(pane)
    d = ImageDraw.Draw(im)
    weeks = calendar.Calendar(6).monthdayscalendar(day.year, day.month)
    cw, y0 = 784 / 7, 176
    ch = (752 - y0) / len(weeks)
    for i, w in enumerate("일월화수목금토"):
        d.text((44 + cw * (i + .5), 148), w, font=fx.ko(26), fill=((214, 60, 50) if i == 0 else (50, 100, 200) if i == 6 else (120, 92, 70)), anchor="mm")
    for r, wk in enumerate(weeks):
        for c, n in enumerate(wk):
            if not n:
                continue
            x, y = 44 + cw * c, y0 + ch * r
            now = n == day.day
            d.rounded_rectangle((x + 4, y + 4, x + cw - 4, y + ch - 4), 16, fill=(255, 226, 160) if now else (250, 240, 220), outline=(236, 120, 30) if now else None, width=5)
            if n in days:
                f = _fruit("hallabong_gold" if days[n] <= 10 else "citrus", int(min(cw, ch) - 20))
                im.alpha_composite(f, (int(x + cw / 2 - f.width / 2 + 6), int(y + ch / 2 - f.height / 2 + 4)))
            d.text((x + 14, y + 12), str(n), font=fx.ko(20), fill=(150, 110, 80), anchor="lt", stroke_width=3, stroke_fill=(255, 251, 240))
    cx = 1012
    k, amt = next_bonus(s)
    big = [("오늘", f"{nth}등" if nth else "출석 완료" if day.day in days else "출석 전"), ("연속", f"{s}일"), ("이번 달", f"{len(days)}일")]
    y = 160
    for a, b in big:
        d.text((cx, y), a, font=fx.ko(24), fill=(255, 206, 150), anchor="mm")
        fnt = fx.ko(62)
        while d.textlength(b, font=fnt) > 270:
            fnt = fx.ko(fnt.size - 4)
        d.text((cx, y + 54), b, font=fnt, fill=(255, 236, 150), anchor="mm", stroke_width=3, stroke_fill=(50, 18, 4))
        y += 128
    if total:
        d.text((cx, y), "오늘 받은 상금", font=fx.ko(24), fill=(255, 206, 150), anchor="mm")
        t, fnt = "+" + _short(total), fx.ko(44)
        while d.textlength(t, font=fnt) > 276:
            fnt = fx.ko(fnt.size - 2)
        d.text((cx, y + 46), t, font=fnt, fill=(170, 255, 170), anchor="mm", stroke_width=3, stroke_fill=(50, 18, 4))
    d.line((890, 660, 1134, 660), fill=(160, 90, 50), width=2)
    d.text((cx, 690), f"{k}일 더 오면", font=fx.ko(24), fill=(255, 230, 200), anchor="mm")
    d.text((cx, 728), f"+{_short(amt)}", font=fx.ko(34), fill=(255, 200, 90), anchor="mm")
    b = io.BytesIO()
    im.convert("RGB").save(b, "JPEG", quality=90)
    return b.getvalue()


async def _show(msg, user, day, cap, nth=None, total=0):
    import fx_misc
    chat = msg.chat_id
    days = month(chat, user.id, day)
    s = streak(chat, user.id, day) or streak(chat, user.id, day - dt.timedelta(days=1))
    try:
        img = await asyncio.to_thread(card, fx_misc.clean(user.full_name), day, days, s, nth, total)
        await fast.patient(lambda: msg.reply_photo(io.BytesIO(img), caption=G.prem_fn(cap), parse_mode="HTML"))
    except Exception as e:
        log.warning("attend card failed: %r", e)
        await G.say(msg, cap)


async def paid(msg, user, day, got, xp) -> None:
    """.출석 결과: 도장판 한 장."""
    nth, s, parts = got
    k, amt = next_bonus(s)
    total = sum(a for _, a in parts)
    cap = (f"🍊 <b>출석 도장 쾅!</b> {G.mention(user)} 님\n┣ 오늘 <b>{nth}번째</b> · 🔥 연속 <b>{s}일</b>\n"
           + "".join(f"┣ {n} <b>+{_short(a)}</b>\n" for n, a in parts)
           + f"┣ ✨ +{xp} XP\n┗ 💰 지갑 <b>{_short(G.balance(msg.chat_id, user))}</b>\n\n<i>{k}일 더 연속으로 오면 +{_short(amt)}</i>")
    await _show(msg, user, day, cap, nth, total)


async def handle(msg, user, cmd, go=None) -> bool:
    act = WORDS.get("".join(cmd.split()))
    if not act:
        return False
    day = today()
    if act == "go":
        await go(msg, user)
    elif act == "rule" or day < START:
        await G.say(msg, rules())
    elif act == "king":
        await G.say(msg, king(msg.chat_id, day))
    else:
        await _show(msg, user, day, f"🗓 {G.mention(user)} 님의 <b>{day.month}월 도장판</b>\n" + ("오늘 도장을 찍었어요!" if day.day in month(msg.chat_id, user.id, day) else "아직 오늘 도장이 없어요. <b>.출석</b> 을 쳐 보세요!"))
    return True
