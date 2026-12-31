"""레벨에 따라 돈 버는 것 (가상 포인트): .월급 (하루 한 번) · 레벨업 보너스 · 월세 혜택 · 은행 한도"""
import datetime as dt
import logging

import games as G

log = logging.getLogger("jejubot")
KST = dt.timezone(dt.timedelta(hours=9))
만, 억 = 10**4, 10**8
#      직업          하루 월급    은행 한도   월세 혜택(%)
JOBS = (("백수", 5 * 만, 100 * 만, 0), ("귤 알바", 8 * 만, 200 * 만, 0), ("해녀", 10 * 만, 300 * 만, 0), ("횟집 사장", 12 * 만, 500 * 만, 0),
        ("선장", 15 * 만, 1000 * 만, 20), ("펜션 사장", 20 * 만, 2000 * 만, 20), ("호텔 사장", 25 * 만, 3000 * 만, 20),
        ("리조트 회장", 30 * 만, 5000 * 만, 20), ("항공사 회장", 40 * 만, 억, 20), ("제주 재벌", 50 * 만, 2 * 억, 50))
NEED_CHAT, STREAK, UP_DAYS = 10, 7, 3  # 오늘 채팅 몇 번 · 며칠 연속이면 2배 · 레벨업 보너스 = 월급 며칠 치
WORDS = {"월급": "pay", "월급받기": "pay", "급여": "pay", "월급표": "table", "직업": "table", "내직업": "table", "레벨표": "table", "레벨혜택": "table"}


def setup() -> None:
    G.db.execute("CREATE TABLE IF NOT EXISTS salary(chat_id INTEGER, user_id INTEGER, day TEXT, streak INTEGER, PRIMARY KEY(chat_id, user_id))")
    G.db.commit()


def level(chat, uid) -> int:
    r = G.db.execute("SELECT xp FROM users WHERE chat_id=? AND user_id=?", (chat, uid)).fetchone()
    return (r[0] or 0) // 100 + 1 if r else 1


def job(lv) -> tuple:
    return JOBS[max(1, min(len(JOBS), lv)) - 1]


def bank_limit(chat, uid) -> int:
    return job(level(chat, uid))[2]


def rent_bonus(chat, uid) -> int:
    return job(level(chat, uid))[3]


def today() -> dt.date:
    return dt.datetime.now(KST).date()


def table(lv=None) -> str:
    from duel import short
    out = ["💼 <b>레벨별 직업과 혜택</b>"]
    for i, (n, pay, bank, rent) in enumerate(JOBS, 1):
        me = lv and min(lv, len(JOBS)) == i
        s = f"Lv.{i} {n} · 월급 {short(pay)} · 은행 {short(bank)}" + (f" · 월세 +{rent}%" if rent else "")
        out.append(f"👉 <b>{s}</b>" if me else f"┣ {s}")
    return "\n".join(out) + f"\n\n<b>.월급</b> 하루 한 번 (오늘 채팅 {NEED_CHAT}번부터) · {STREAK}일 연속마다 2배\n레벨이 오르면 월급 {UP_DAYS}일 치 보너스!\n<i>레벨은 채팅과 .출석으로 올라요.</i>"


def level_up(chat, user, lv) -> str:
    """레벨이 오른 순간: 보너스를 넣고 축하 글에 붙일 줄을 돌려줌."""
    from duel import short
    n, pay, bank, rent = job(lv)
    G.balance(chat, user)
    G.change(chat, user.id, pay * UP_DAYS)
    log.info("level up %s lv%d bonus %d", user.id, lv, pay * UP_DAYS)
    new = lv <= len(JOBS)
    return (f"\n💰 보너스 <b>+{short(pay * UP_DAYS)}</b>" + (f"\n💼 직업 <b>{n}</b> · 월급 {short(pay)} · 은행 한도 {short(bank)}" if new else "")
            + (f"\n🏠 월세 <b>+{rent}%</b> 혜택" if new and rent > job(lv - 1)[3] else ""))


def take(chat, uid, day=None):
    """→ (금액, 연속 며칠) · 오늘 이미 받았으면 None (여기는 await 없음 → 두 번 못 받음)"""
    day = day or today()
    r = G.db.execute("SELECT day, streak FROM salary WHERE chat_id=? AND user_id=?", (chat, uid)).fetchone()
    if r and r[0] >= day.isoformat():
        return None
    streak = r[1] + 1 if r and r[0] == (day - dt.timedelta(days=1)).isoformat() else 1
    amt = job(level(chat, uid))[1] * (2 if streak % STREAK == 0 else 1)
    G.db.execute("INSERT OR REPLACE INTO salary VALUES(?,?,?,?)", (chat, uid, day.isoformat(), streak))
    G.change(chat, uid, amt)
    return amt, streak


async def handle(msg, user, cmd) -> bool:
    act = WORDS.get("".join(cmd.split()))
    if not act:
        return False
    chat = msg.chat_id
    lv = level(chat, user.id)
    if act == "table":
        await G.say(msg, table(lv))
        return True
    from duel import short
    G.balance(chat, user)
    r = G.db.execute("SELECT day FROM salary WHERE chat_id=? AND user_id=?", (chat, user.id)).fetchone()
    if r and r[0] >= today().isoformat():
        await G.say(msg, f"✅ 오늘 월급은 이미 받았어요. 내일 또 와요!\n<i>.월급표 로 레벨별 월급을 볼 수 있어요</i>")
        return True
    c = G.db.execute("SELECT n FROM talk WHERE day=? AND chat_id=? AND user_id=?", (today().isoformat(), chat, user.id)).fetchone()
    c = c[0] if c else 0
    if c < NEED_CHAT:
        await G.say(msg, f"💬 오늘 채팅을 <b>{NEED_CHAT - c}번</b> 더 하면 월급을 받을 수 있어요. ({c}/{NEED_CHAT})\n<i>한 글자, 같은 말 반복, 연달아 치기는 안 세요.</i>")
        return True
    got = take(chat, user.id)
    if not got:
        return True
    (amt, streak), (name, *_) = got, job(lv)
    log.info("salary %s lv%d %d streak=%d", user.id, lv, amt, streak)
    import fx_misc
    who, twice = fx_misc.clean(user.full_name), streak % STREAK == 0
    left = STREAK - streak % STREAK
    text = (f"💼 {G.mention(user)} 님 <b>월급날!</b>\n┣ Lv.{lv} <b>{name}</b>\n┣ 월급 <b>+{short(amt)}</b>" + (f" (🔥 {STREAK}일 연속 2배!)" if twice else "")
            + f"\n┣ 연속 {streak}일째" + ("" if twice else f" · {left}일 더 받으면 그날 2배") + f"\n┗ 💰 지갑 <b>{short(G.balance(chat, user))}</b>")
    await G.clip(msg, ("salary", who, amt), fx_misc.money, (f"{who}님 월급봉투", amt, f"Lv.{lv} {name}"), text)
    return True
