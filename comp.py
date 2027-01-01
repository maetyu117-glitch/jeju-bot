"""콤프 (가상 포인트): 봇 게임에 건 돈의 일부가 이기든 지든 쌓이고, .콤프 로 지갑에 옮김. 많이 걸수록 등급·적립률이 올라감.
사람끼리 하는 대결은 둘이 짜고 쌓을 수 있어서 빼고, 무승부(원금 돌려받음)도 뺌."""
import datetime as dt
import html
import logging
import time

import games as G

log = logging.getLogger("jejubot")
만, 억 = 10**4, 10**8
#         이름, 지금까지 건 돈, 적립률(만분의), 승급 축하금, 그림
TIERS = (("브론즈", 0, 30, 0, "🥉"), ("실버", 1000 * 만, 50, 10 * 만, "🥈"), ("골드", 1 * 억, 60, 50 * 만, "🥇"),
         ("플래티넘", 10 * 억, 80, 300 * 만, "💠"), ("다이아", 100 * 억, 100, 2000 * 만, "💎"))
MIN = 1000
WORDS = {"콤프": "show", "콤프보기": "show", "내콤프": "show", "콤프등급": "show", "등급": "show", "vip": "show", "VIP": "show",
         "콤프받기": "take", "콤프찾기": "take", "콤프전환": "take", "콤프출금": "out", "콤프빼기": "out", "콤프내역": "log", "콤프출금내역": "log", "콤프순위": "rank", "콤프랭킹": "rank"}


def setup() -> None:
    G.db.execute("CREATE TABLE IF NOT EXISTS comp(chat_id INTEGER, user_id INTEGER, roll INTEGER DEFAULT 0, pot INTEGER DEFAULT 0, got INTEGER DEFAULT 0, lv INTEGER DEFAULT 0, PRIMARY KEY(chat_id, user_id))")
    G.db.execute("CREATE TABLE IF NOT EXISTS comp_out(chat_id INTEGER, user_id INTEGER, ts REAL, amt INTEGER, rest INTEGER)")
    G.db.commit()


def get(chat, uid) -> tuple:
    """(지금까지 건 돈, 쌓인 콤프, 받아 간 콤프, 등급)"""
    r = G.db.execute("SELECT roll, pot, got, lv FROM comp WHERE chat_id=? AND user_id=?", (chat, uid)).fetchone()
    return tuple(int(x) for x in r) if r else (0, 0, 0, 0)


def add(chat, uid, bet, net) -> None:
    """한 판 끝 (news9.note 에서 부름, commit 은 거기서). 실패해도 다른 기록은 안 멈춤."""
    try:
        _add(chat, uid, int(bet), net)
    except Exception as e:
        log.warning("comp add failed: %r", e)


def _add(chat, uid, bet, net) -> None:
    if bet <= 0 or not net:
        return
    roll, pot, got, lv = get(chat, uid)
    roll, pot = roll + bet, pot + bet * TIERS[lv][2] // 10000
    while lv + 1 < len(TIERS) and roll >= TIERS[lv + 1][1]:
        lv += 1
        pot += TIERS[lv][3]
        log.info("comp up %s lv%s", uid, lv)
    G.db.execute("INSERT OR REPLACE INTO comp VALUES(?,?,?,?,?,?)", (chat, uid, roll, pot, got, lv))


def line(chat, uid) -> str:
    """지갑에 붙는 한 줄"""
    _, pot, _, lv = get(chat, uid)
    return f"\n🎁 콤프 <b>{G.fmt(pot)}</b> ({TIERS[lv][4]} {TIERS[lv][0]}) · 출금 <b>.콤프출금</b>" if pot else ""


def _pct(lv) -> str:
    return f"{TIERS[lv][2] / 100:g}%"


def _kb(pot):
    from work import kb
    return kb(([[("🎁 전부 받기", "콤프받기"), ("🏧 콤프 출금", "콤프출금")]] if pot >= MIN else []) + [[("🧾 출금내역", "콤프내역"), ("🏆 콤프순위", "콤프순위")]])


async def show(msg, user) -> None:
    import fx_earn
    import fx_misc
    import shop
    G.balance(msg.chat_id, user)
    roll, pot, got, lv = get(msg.chat_id, user.id)
    nxt = TIERS[lv + 1] if lv + 1 < len(TIERS) else None
    p = (roll - TIERS[lv][1]) / (nxt[1] - TIERS[lv][1]) if nxt else 1
    cap = (f"🎁 <b>콤프</b> · {G.mention(user)} 님\n┣ {TIERS[lv][4]} 등급 <b>{TIERS[lv][0]}</b> · 건 돈의 <b>{_pct(lv)}</b> 적립\n┣ 💰 쌓인 콤프 <b>{G.fmt(pot)}</b>\n"
           f"┣ 🎰 지금까지 건 돈 {G.fmt(roll)}\n┗ 🧾 받아 간 콤프 {G.fmt(got)}\n"
           + (f"\n⬆️ <b>{nxt[0]}</b>까지 {G.fmt(nxt[1] - roll)} 더 걸면 {_pct(lv + 1)} 적립 + 축하금 {shop.short(nxt[3])}\n" if nxt else "\n👑 제일 높은 등급이에요!\n")
           + "\n" + " · ".join(f"{t[4]}{t[2] / 100:g}%" for t in TIERS) + "\n<i>이기든 지든 봇 게임을 하면 쌓여요. (사람끼리 대결·무승부는 안 쌓임)</i>")
    await shop._send(msg, ((fx_earn.comp_card, (lv, TIERS[lv][0], fx_misc.clean(user.full_name), G.fmt(pot), _pct(lv), p, nxt[0] if nxt else "")), cap, _kb(pot)))


def claim(chat, user, want=None) -> int:
    """쌓인 콤프를 지갑으로 (want 가 없으면 전부, 모자라면 0) (await 없음 → 두 번 못 받음)"""
    bal = G.balance(chat, user)
    roll, pot, got, lv = get(chat, user.id)
    if want is not None and want > pot:
        return 0
    n = min(pot if want is None else want, G.WALLET_MAX - int(bal))
    if n < MIN:
        return 0
    G.db.execute("UPDATE comp SET pot=?, got=? WHERE chat_id=? AND user_id=?", (pot - n, got + n, chat, user.id))
    G.db.execute("INSERT INTO comp_out VALUES(?,?,?,?,?)", (chat, user.id, time.time(), n, pot - n))
    G.change(chat, user.id, n)
    log.info("comp claim %s +%s", user.id, n)
    return n


async def take(msg, user) -> None:
    n = claim(msg.chat_id, user)
    if not n:
        await G.say(msg, f"🎁 {G.mention(user)} 님, 콤프가 <b>{G.fmt(MIN)}</b>부터 받을 수 있어요. (지금 {G.fmt(get(msg.chat_id, user.id)[1])})\n게임을 하면 건 돈의 일부가 쌓여요!")
        return
    await G.say(msg, f"🎁 {G.mention(user)} 님 콤프 <b>+{G.fmt(n)}</b> 받았어요!\n💰 지갑 <b>{G.fmt(G.balance(msg.chat_id, user))}</b>")


def _out_kb(pot):
    from telegram import InlineKeyboardButton as B, InlineKeyboardMarkup as K
    b = [B(f"{t}원", callback_data=f"cp:{n}", api_kwargs={"style": "primary"}) for t, n in (("1만", 만), ("10만", 10 * 만), ("100만", 100 * 만), ("1천만", 1000 * 만)) if n <= pot]
    return K([x for x in (b[:2], b[2:]) if x] + [[B("🏧 전부 출금", callback_data="cp:all", api_kwargs={"style": "success"})]])


def paid(chat, user, n) -> str:
    return (f"🏧 <b>콤프 출금 완료</b> · {G.mention(user)} 님\n┣ 출금 <b>+{G.fmt(n)}</b>\n┣ 남은 콤프 {G.fmt(get(chat, user.id)[1])}\n"
            f"┗ 💰 지갑 <b>{G.fmt(G.balance(chat, user))}</b>")


async def out(msg, user, raw="") -> None:
    """금액이 없으면 고르는 버튼, 있으면 그만큼 출금"""
    chat, pot = msg.chat_id, get(msg.chat_id, user.id)[1]
    if pot < MIN:
        await G.say(msg, f"🏧 {G.mention(user)} 님, 콤프가 <b>{G.fmt(MIN)}</b>부터 출금돼요. (지금 {G.fmt(pot)})")
        return
    if not raw:
        await G.say(msg, f"🏧 <b>콤프 출금</b> · {G.mention(user)} 님\n쌓인 콤프 <b>{G.fmt(pot)}</b>\n얼마를 지갑으로 옮길까요?\n<i>직접 쓰기 .콤프출금 50000</i>", reply_markup=_out_kb(pot))
        return
    want = G.parse_amount(raw, pot)
    if not want or want < MIN:
        await G.say(msg, f"🏧 이렇게 써 주세요 <b>.콤프출금 50000</b> · <b>.콤프출금 전부</b> ({G.fmt(MIN)}부터)")
        return
    n = claim(chat, user, want)
    await G.say(msg, paid(chat, user, n) if n else f"🏧 {G.mention(user)} 님, 콤프가 모자라거나 지갑이 가득 찼어요. (쌓인 콤프 {G.fmt(pot)})")


async def on_button(update, context) -> None:
    """출금 버튼: 누른 사람 자기 콤프에서 나감"""
    q = update.callback_query
    u, chat, a = q.from_user, q.message.chat_id, q.data.split(":")[1]
    n = 0 if u.is_bot else claim(chat, u, None if a == "all" else int(a))
    if not n:
        await q.answer(f"출금할 콤프가 모자라요 (내 콤프 {G.fmt(get(chat, u.id)[1])})")
        return
    await q.answer(f"🏧 {G.fmt(n)} 출금했어요!")
    await G.say(q.message, paid(chat, u, n))


async def history(msg, user) -> None:
    rows = G.db.execute("SELECT ts, amt FROM comp_out WHERE chat_id=? AND user_id=? ORDER BY ts DESC LIMIT 10", (msg.chat_id, user.id)).fetchall()
    kst = dt.timezone(dt.timedelta(hours=9))
    _, pot, got, _ = get(msg.chat_id, user.id)
    await G.say(msg, f"🧾 <b>콤프 출금내역</b> · {G.mention(user)} 님\n" + ("\n".join(f"┣ {dt.datetime.fromtimestamp(t, kst):%m/%d %H:%M} · +{G.fmt(a)}" for t, a in rows) or "┣ 아직 없어요")
                + f"\n┗ 모두 <b>{G.fmt(got)}</b> 출금 · 남은 콤프 {G.fmt(pot)}")


async def rank(msg, user) -> None:
    rows = G.db.execute("SELECT c.roll, c.lv, w.name FROM comp c JOIN wallet w ON w.chat_id=c.chat_id AND w.user_id=c.user_id WHERE c.chat_id=?", (msg.chat_id,)).fetchall()
    rows = sorted(rows, key=lambda r: -int(r[0]))[:10]
    await G.say(msg, "🏆 <b>콤프 순위</b> (지금까지 건 돈)\n" + "\n".join(f"{i + 1}. {TIERS[lv][4]} <b>{html.escape((n or '회원')[:16])}</b> · {G.fmt(r)}" for i, (r, lv, n) in enumerate(rows))
                if rows else "🎁 아직 콤프가 쌓인 사람이 없어요. 게임을 하면 바로 쌓여요!")


DO = {"show": show, "take": take, "out": out, "log": history, "rank": rank}


async def handle(msg, user, cmd) -> bool:
    t = cmd.split()
    if len(t) > 1 and WORDS.get(t[0]) == "out" or len(t) > 2 and t[:2] == ["콤프", "출금"]:  # .콤프출금 50000 · .콤프 출금 50000
        await out(msg, user, "".join(t[2:] if t[0] == "콤프" else t[1:]))
        return True
    act = WORDS.get("".join(t))
    if not act:
        return False
    await DO[act](msg, user)
    return True


KEYS = {w: DO[a] for w, a in WORDS.items()}
