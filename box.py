"""랜덤박스 (가상 포인트): 나무·은·황금 상자를 열면 상점 물건이나 포인트가 나옴. 확률은 .랜덤박스 확률 에 그대로 공개, 누구에게나 같음."""
import asyncio
import datetime as dt
import io
import logging
import random
import time

import fast
import fx_box
import games as G

log = logging.getLogger("jejubot")
KST = dt.timezone(dt.timedelta(hours=9))
조, 경, 해 = 10**12, 10**16, 10**20
MISS, ALL = .1, 100_000
# 상자 → (표시, 값, [(나올 것, 10만 번에 몇 번)]). 숫자 = 상자 값의 몇 배 포인트, 글자 = 상점 물건. 남는 몫은 꽝(10% 돌려줌)
BOXES = {
    "나무": ("🪵", 100 * 조, [(.5, 20000), (1, 12000), (2, 6000), ("요트", 7000), ("부가티", 4000), ("비행기", 3000), ("할리데이비슨", 2000), ("두카티", 1400),
                            ("가와사키", 1000), ("크루즈", 600), ("전투기", 400), ("로켓", 200), ("항공모함", 100)]),
    "은": ("🥈", 10 * 경, [(.5, 16000), (1, 9000), (2, 5000), ("파르테논신전", 9000), ("올림포스산", 6000), ("포세이돈의바다", 5000), ("아테나의방패", 4000),
                          ("제우스의왕좌", 3000), (5, 3800), (20, 800), ("벨로시랩터", 20)]),
    "황금": ("🥇", 해, [(.5, 16000), (1, 8000), (2, 4500), ("벨로시랩터", 8000), ("프테라노돈", 4000), ("스테고사우루스", 3000), ("트리케라톱스", 2000), ("모사사우루스", 1000),
                      ("스피노사우루스", 400), ("아르젠티노사우루스", 150), ("티라노사우루스", 50)]),
}
NAMES = ("랜덤박스", "박스", "상자", "럭키박스", "랜박", "뽑기상자")
SOLO = {"나무상자": "나무", "은상자": "은", "황금상자": "황금", "금상자": "황금", "나무박스": "나무", "은박스": "은", "황금박스": "황금", "금박스": "황금"}
FREE = ("무료상자", "무료박스", "공짜상자")
WORDS = set(NAMES) | set(SOLO) | set(FREE)
_last, _busy = {}, set()
rng = random.SystemRandom()


def worth(tier, what) -> int:
    """되팔았을 때 값 (포인트면 그대로)."""
    import shop
    return int(BOXES[tier][1] * what) if not isinstance(what, str) else shop.ITEMS[what]["price"] * shop.SELL[shop.ITEMS[what]["cat"]] // 100


def table(tier) -> list:
    """[(나올 것, 몫)] 흔한 것부터, 꽝 포함."""
    t = BOXES[tier][2]
    return [(MISS, ALL - sum(w for _, w in t))] + t


def rate(tier) -> float:
    return sum(worth(tier, a) * w for a, w in table(tier)) / ALL / BOXES[tier][1]


def draw(tier):
    n = rng.randrange(ALL)
    for a, w in table(tier):
        n -= w
        if n < 0:
            return a


def grade(tier, what) -> int:
    """0 꽝 · 1 본전 아래 · 2 이득 · 3 대박(8배↑) · 4 전설(40배↑)"""
    x = worth(tier, what) / BOXES[tier][1]
    return 0 if what == MISS else 4 if x >= 39 else 3 if x >= 7 else 2 if x >= .95 or isinstance(what, str) and x >= .75 else 1


def label(tier, what) -> str:
    from duel import short
    import shop
    if what == MISS:
        return "꽝"
    return f"{shop.ITEMS[what]['emoji']} {what}" if isinstance(what, str) else f"💰 {short(worth(tier, what))}"


def _give(chat, uid, item) -> None:
    """물건 주기. 상점 한정 수량은 그대로 두고 상자 몫을 따로 하나 더 만듦."""
    import shop
    shop._collect(chat, uid)  # 쌓인 월세부터 정산
    if shop.ITEMS[item]["limit"]:
        k = f"stock:{chat}:{item}"
        r = G.db.execute("SELECT v FROM kv WHERE k=?", (k,)).fetchone()
        G.db.execute("INSERT OR REPLACE INTO kv(k, v) VALUES(?, ?)", (k, str((int(r[0]) if r else 0) + 1)))
    G.db.execute("INSERT INTO assets VALUES(?,?,?,1,?) ON CONFLICT(chat_id,user_id,item) DO UPDATE SET qty=qty+1, rent_from=excluded.rent_from", (chat, uid, item, time.time()))


def today() -> str:
    return dt.datetime.now(KST).date().isoformat()


def free_left(chat, uid) -> bool:
    r = G.db.execute("SELECT v FROM kv WHERE k=?", (f"box_free:{chat}:{uid}",)).fetchone()
    return not r or r[0] != today()


def unbox(chat, user, tier, n, free=False):
    """값을 내고 n개 열기 → 나온 것들, 못 열면 글. (await 없음 → 두 번 못 빠짐)"""
    from duel import short
    bal, cost = G.balance(chat, user), 0 if free else BOXES[tier][1] * n
    if free and not free_left(chat, user.id):
        return "🎁 오늘 무료 상자는 이미 열었어요. 내일 0시에 또 열 수 있어요!"
    if cost > bal:
        return f"💸 {BOXES[tier][0]} {tier}상자 {n}개는 <b>{short(cost)}</b> 이에요.\n💰 지갑 {G.fmt(bal)} · 하루 한 번 <b>.무료상자</b>"
    if free:
        G.db.execute("INSERT OR REPLACE INTO kv(k, v) VALUES(?, ?)", (f"box_free:{chat}:{user.id}", today()))
    got = [draw(tier) for _ in range(n)]
    G.add_points(chat, user.id, sum(worth(tier, a) for a in got if not isinstance(a, str)) - cost)
    for a in got:
        if isinstance(a, str):
            _give(chat, user.id, a)
    G.db.commit()
    log.info("box %s %s x%d cost=%d -> %s", user.id, tier, n, cost, got)
    return got


def result(chat, user, tier, got, free=False) -> str:
    from duel import short
    who, cost = G.mention(user), 0 if free else BOXES[tier][1] * len(got)
    val = sum(worth(tier, a) for a in got)
    if len(got) == 1:
        a, g = got[0], grade(tier, got[0])
        head = ("💨 <b>꽝!</b>", "📦 <b>열렸다!</b>", "🎉 <b>당첨!</b>", "🔥 <b>대박!!</b>", "👑 <b>전설 등장!!!</b>")[g]
        t = f"{head} {who} 님의 {tier}상자\n"
        t += f"┣ 위로금 <b>{short(val)}</b>\n" if a == MISS else f"┣ <b>{label(tier, a)}</b> 획득\n"
        if isinstance(a, str):
            t += f"┣ 되팔면 {short(val)} · <b>.자랑 {a}</b>\n"
    else:
        t = f"📦 <b>{tier}상자 {len(got)}개!</b> {who} 님\n"
        seen = sorted(set(got), key=lambda a: -worth(tier, a))
        t += "".join(f"┣ {('💨', '📦', '🎉', '🔥', '👑')[grade(tier, a)]} {label(tier, a)}" + (f" ×{got.count(a)}" if got.count(a) > 1 else "") + "\n" for a in seen)
        t += f"┣ 다 합치면 <b>{short(val)}</b> (상자 값 {short(cost)})\n"
    return t + f"┗ 💰 지갑 <b>{short(G.balance(chat, user))}</b>"


def kb(chat=None):
    from telegram import InlineKeyboardButton as B, InlineKeyboardMarkup
    from duel import short
    rows = [[B(f"{e} {k} {short(p)}", callback_data=f"bx:{k}:1", api_kwargs={"style": "primary"}), B(f"10개 {short(p * 10)}", callback_data=f"bx:{k}:10", api_kwargs={"style": "danger"})] for k, (e, p, _) in BOXES.items()]
    return InlineKeyboardMarkup([[B("🎁 오늘의 무료 상자", callback_data="bx:무료:1", api_kwargs={"style": "success"})]] + rows)


def menu() -> str:
    from duel import short
    best = {"나무": "로켓·항공모함까지", "은": "제우스의왕좌 · 벨로시랩터", "황금": "공룡 8종 · 티라노사우루스"}
    return ("📦 <b>랜덤박스</b>\n버튼을 누르면 바로 열려요! 👇\n\n"
            + "\n".join(f"{e} <b>{k}상자</b> {short(p)}\n┗ {best[k]}" for k, (e, p, _) in BOXES.items())
            + "\n\n🎁 <b>.무료상자</b> 하루 한 번 나무상자 공짜\n📊 <b>.랜덤박스 확률</b> · <b>.황금상자 10</b>\n<i>나온 물건은 진짜 내 재산이 돼요. 방 포인트 전용이에요.</i>")


def odds() -> str:
    out = ["📊 <b>랜덤박스 확률</b> <i>(누구에게나 똑같아요)</i>"]
    for k, (e, p, _) in BOXES.items():
        rows = sorted(table(k), key=lambda r: worth(k, r[0]))
        out.append(f"\n{e} <b>{k}상자</b>\n<blockquote expandable>" + "\n".join(f"{label(k, a)}{' (10% 돌려줌)' if a == MISS else ''} · {w / ALL * 100:g}%" for a, w in rows) + "</blockquote>")
    return "\n".join(out)


async def go(msg, user, tier, n, free=False) -> None:
    key = (msg.chat_id, user.id)
    if key in _busy or time.time() - _last.get(key, 0) < 2:
        return
    _last[key] = time.time()
    _busy.add(key)
    try:
        got = unbox(msg.chat_id, user, tier, n, free)
        if isinstance(got, str):
            await G.say(msg, got)
            return
        text = result(msg.chat_id, user, tier, got, free)
        wait = f"📦 {G.mention(user)} 님이 <b>{'무료 ' if free else ''}{tier}상자</b>{f' {n}개' if n > 1 else ''}를 엽니다… 두구두구 🥁"
        cards = tuple((a if isinstance(a, str) else "꽝" if a == MISS else label(tier, a)[2:], isinstance(a, str), grade(tier, a)) for a in got)
        if n == 1:
            await G.clip(msg, ("box", tier, cards[0]), fx_box.one, (tier, *cards[0]), text, pending=wait, reveal=fx_box.POP + .4)
        else:
            await G.clip(msg, ("box10", tier, cards), fx_box.ten, (tier, cards), text, pending=wait, reveal=fx_box.TEN_END)
    finally:
        _busy.discard(key)


async def on_button(update, context) -> None:
    q = update.callback_query
    try:
        _, tier, n = q.data.split(":")
        free = tier == "무료"
        tier, n = "나무" if free else tier, int(n)
        BOXES[tier]
    except (ValueError, KeyError):
        await q.answer()
        return
    if n not in (1, 10):
        await q.answer()
        return
    if free and not free_left(q.message.chat.id, q.from_user.id):
        await q.answer("오늘 무료 상자는 이미 열었어요. 내일 또 와요!", show_alert=True)
        return
    if not free and BOXES[tier][1] * n > G.balance(q.message.chat.id, q.from_user):
        await q.answer("지갑에 돈이 모자라요 💸  하루 한 번 무료 상자가 있어요!", show_alert=True)
        return
    await q.answer("상자를 엽니다! 🥁")
    await go(q.message, q.from_user, tier, n, free)


async def handle(msg, user, cmd) -> bool:
    t = cmd.split()
    if not t or len(t) > 3:
        return False
    one = "".join(t)
    if one in FREE:
        await go(msg, user, "나무", 1, True)
        return True
    if t[0] in SOLO:
        tier, rest = SOLO[t[0]], t[1:]
    elif t[0] in NAMES:
        if len(t) == 1:
            try:
                img = await asyncio.to_thread(fx_box.shelf)
                await fast.patient(lambda: msg.reply_photo(io.BytesIO(img), caption=G.prem_fn(menu()), parse_mode="HTML", reply_markup=kb()))
            except Exception as e:
                log.warning("box menu failed: %r", e)
                await G.say(msg, menu(), reply_markup=kb())
            return True
        if t[1] in ("확률", "표"):
            await G.say(msg, odds())
            return True
        tier = {"나무": "나무", "은": "은", "황금": "황금", "금": "황금", "무료": "무료"}.get(t[1], SOLO.get(t[1]))
        rest = t[2:]
        if tier == "무료":
            await go(msg, user, "나무", 1, True)
            return True
    else:
        return False
    n = rest[0].rstrip("개연차") if rest else "1"
    if not tier or n not in ("1", "10") or len(rest) > 1:
        await G.say(msg, "📦 이렇게 써 주세요.\n<b>.황금상자</b> · <b>.황금상자 10</b> · <b>.은상자</b> · <b>.나무상자</b> · <b>.무료상자</b>\n한 번에 1개나 10개만 열 수 있어요.")
        return True
    await go(msg, user, tier, int(n))
    return True
