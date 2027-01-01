"""제주 일터 (가상 포인트): 낚시 · 물질 · 귤따기 · 고사리. 버는 돈 = 레벨 월급 × 잡은 것의 배율 × 장비."""
import logging
import random
import time

import games as G
import salary

log = logging.getLogger("jejubot")
만, 억 = 10**4, 10**8
COOL = 5 * 60  # 일터마다 따로 (좋은 장비면 더 짧음)
#       이름, 이모지, 월급 배율(천분의 몇), 가중치
JOBS = {
    "낚시": ("🎣", "찌를 보는 중…", (
        ("꽝", "💨", 0, 25), ("낡은 장화", "👢", 0, 8), ("멸치", "🐟", 10, 20), ("자리돔", "🐠", 20, 14), ("고등어", "🐟", 30, 12),
        ("한치", "🦑", 50, 8), ("옥돔", "🐡", 90, 6), ("은갈치", "🗡", 150, 4), ("참돔", "🎏", 300, 2), ("돌문어", "🐙", 500, .7), ("다금바리", "👑", 4000, .3))),
    "물질": ("🤿", "숨 참고 내려가는 중…", (
        ("꽝", "💨", 0, 15), ("미역", "🌿", 10, 25), ("소라", "🐚", 20, 22), ("성게", "🟣", 30, 16), ("해삼", "🥒", 50, 10),
        ("전복", "🦪", 100, 8), ("돌문어", "🐙", 200, 3), ("왕전복", "✨", 500, .8), ("진주", "👑", 3000, .2))),
    "귤따기": ("🍊", "귤나무를 흔드는 중…", (
        ("꽝", "🐛", 0, 10), ("파치귤", "🍊", 10, 26), ("감귤", "🍊", 20, 28), ("레드향", "🍊", 40, 16), ("천혜향", "🍊", 60, 11),
        ("한라봉", "🍊", 120, 7), ("귤 한 상자", "📦", 300, 1.8), ("황금 한라봉", "👑", 3500, .2))),
    "고사리": ("🌱", "오름을 뒤지는 중…", (
        ("꽝", "🐍", 0, 12), ("고사리", "🌱", 10, 28), ("달래", "🌿", 20, 24), ("두릅", "🌿", 40, 16), ("표고버섯", "🍄", 80, 12),
        ("영지버섯", "🍄", 180, 6), ("더덕", "🥕", 400, 1.8), ("산삼", "👑", 3500, .2))),
}
MISS = {"낚시": "물고기가 도망갔어요", "물질": "숨이 차서 빈손으로 올라왔어요", "귤따기": "벌레 먹은 귤이었어요", "고사리": "뱀이 나와서 도망쳤어요"}
#        장비, 값, 더 버는 %, 쉬는 시간(초), 대박 확률 배수
GEAR = (("맨손", 0, 0, 300, 1), ("목장갑", 10 * 만, 20, 300, 1), ("튼튼한 바구니", 50 * 만, 40, 300, 1), ("전문가 도구", 200 * 만, 60, 300, 1), ("황금 도구", 500 * 만, 80, 300, 1),
        ("용왕의 도구", 1000 * 만, 100, 300, 1), ("백록담 도구", 2000 * 만, 150, 270, 1.5), ("화산 도구", 4000 * 만, 200, 240, 2), ("설문대할망 도구", 8000 * 만, 300, 210, 2.5),
        ("은하수 도구", 15000 * 만, 400, 180, 3), ("창조신의 도구", 3 * 억, 500, 150, 4))
WORDS = {"일터": "menu", "일하기": "menu", "알바": "menu", "돈벌기": "menu", "물질": "물질", "해녀": "물질", "잠수": "물질",
         "귤따기": "귤따기", "감귤따기": "귤따기", "귤": "귤따기", "고사리": "고사리", "고사리따기": "고사리", "고사리꺾기": "고사리", "나물캐기": "고사리",
         "낚시": "낚시", "낚시하기": "낚시", "전부일하기": "all", "한꺼번에일하기": "all", "한번에일하기": "all", "다일하기": "all", "몰아일하기": "all", "일터전부": "all", "장비": "gear", "장비업": "up", "장비구매": "up", "장비업그레이드": "up", "일꾼순위": "rank", "일터순위": "rank"}


def setup() -> None:
    G.db.executescript("""CREATE TABLE IF NOT EXISTS work(chat_id INTEGER, user_id INTEGER, job TEXT, last REAL DEFAULT 0, n INTEGER DEFAULT 0,
        earned INTEGER DEFAULT 0, best TEXT, best_m INTEGER DEFAULT 0, PRIMARY KEY(chat_id, user_id, job));
        CREATE TABLE IF NOT EXISTS work_gear(chat_id INTEGER, user_id INTEGER, lv INTEGER DEFAULT 0, PRIMARY KEY(chat_id, user_id));""")
    G.db.commit()


def gear(chat, uid) -> int:
    r = G.db.execute("SELECT lv FROM work_gear WHERE chat_id=? AND user_id=?", (chat, uid)).fetchone()
    return r[0] if r else 0


def left(chat, uid, job) -> int:
    r = G.db.execute("SELECT last FROM work WHERE chat_id=? AND user_id=? AND job=?", (chat, uid, job)).fetchone()
    return max(0, int(GEAR[gear(chat, uid)][3] - (time.time() - r[0]) + .999)) if r else 0


def worth(chat, uid, m) -> int:
    return salary.job(salary.level(chat, uid))[1] * m * (100 + GEAR[gear(chat, uid)][2]) // 10**5


def _mmss(s):
    return f"{s // 60}분 {s % 60}초" if s >= 60 else f"{s}초"


def kb(rows):
    from telegram import InlineKeyboardButton as B, InlineKeyboardMarkup as K
    return K([[B(t, callback_data=f"g:{d}") for t, d in r] for r in rows])


def _jobs_kb(extra=()):
    j = [(f"{v[0]} {k}", k) for k, v in JOBS.items()]
    return kb([j[:2], j[2:], [("⚡ 한꺼번에 일하기", "전부일하기")], *extra])


def _using(g) -> str:
    return f"🧰 {GEAR[g][0]} <b>+{GEAR[g][2]}%</b>\n" if g else ""


VERB = {"낚시": "낚았다", "물질": "건졌다", "귤따기": "땄다", "고사리": "캤다"}
_doing = {}  # (방, 사람) → (하는 일, 언제까지) : 영상을 올리는 동안


def _earn(chat, uid, job, g):
    """한 번 일하고 바로 지급 (await 없음 → 두 번 못 받음) → 이름, 이모지, 배율, 번 돈, 전 최고 배율, 지갑"""
    table = JOBS[job][2]
    name, icon, m, _ = random.choices(table, [t[3] * (GEAR[g][4] if t is table[-1] else 1) for t in table])[0]
    pay = worth(chat, uid, m)
    G.db.execute("INSERT OR IGNORE INTO work(chat_id,user_id,job) VALUES(?,?,?)", (chat, uid, job))
    best = G.db.execute("SELECT best_m FROM work WHERE chat_id=? AND user_id=? AND job=?", (chat, uid, job)).fetchone()[0]
    G.db.execute("UPDATE work SET last=?, n=n+1, earned=MIN(?, earned+?), best=CASE WHEN ?>best_m THEN ? ELSE best END, best_m=MAX(best_m, ?) WHERE chat_id=? AND user_id=? AND job=?",
                 (time.time(), G.WALLET_MAX, pay, m, name, m, chat, uid, job))
    bal = G.change(chat, uid, pay)
    import mission
    mission.hit(chat, uid, job, "work")
    log.info("work %s %s %s %d", uid, job, name, pay)
    return name, icon, m, pay, best, bal


def tap(chat, uid, word):
    """버튼을 눌렀을 때 아직 못 하는 일이면 누른 사람에게만 보일 말 (방에 글을 안 쌓음). 할 수 있으면 None"""
    act = WORDS.get(word)
    if act not in JOBS and act != "all":
        return None
    d = _doing.get((chat, uid))
    if d and time.time() < d[1]:
        return f"{JOBS[d[0]][0]} 지금 {d[0]} 중이에요! 끝나면 눌러 주세요.\n네 군데를 한 번에 하려면 ⚡ 한꺼번에"
    ls = {k: left(chat, uid, k) for k in (JOBS if act == "all" else (act,))}
    if all(ls.values()):
        k = min(ls, key=ls.get)
        return f"⏳ {k}는 {_mmss(ls[k])} 뒤에 할 수 있어요!"
    return None


async def do_all(msg, user) -> None:
    """지금 되는 일터를 한꺼번에: 영상 없이 글 하나로 바로"""
    from duel import short
    chat, uid = msg.chat_id, user.id
    bal, g, total, rows = G.balance(chat, user), gear(chat, uid), 0, []
    wait = {k: left(chat, uid, k) for k in JOBS}
    if all(wait.values()):
        k = min(wait, key=wait.get)
        await G.say(msg, f"⏳ {G.mention(user)} 님, 일터가 모두 쉬는 중이에요. <b>{k}</b>가 <b>{_mmss(wait[k])}</b> 뒤에 제일 먼저 열려요.")
        return
    for k, (e, _w, _t) in JOBS.items():
        if wait[k]:
            rows.append(f"┣ {e} {k} · ⏳ {_mmss(wait[k])}")
            continue
        name, icon, m, pay, best, bal = _earn(chat, uid, k, g)
        total += pay
        rows.append(f"┣ {e} {k} · " + (f"{icon} <b>{name}</b> +{short(pay)}" + (" 🎉 <b>대박!!</b>" if m >= 3000 else " 🏆 최고 기록" if m > best else "") if m else f"{icon} {name} 😢"))
    await G.say(msg, f"⚡ {G.mention(user)} 님이 일터를 한 바퀴 돌았어요!\n" + "\n".join(rows) + f"\n┗ 💵 모두 <b>+{short(total)}</b>\n{_using(g)}💰 지갑 <b>{short(bal)}</b>", reply_markup=_jobs_kb())


async def do(msg, user, job) -> None:
    """한 번 일하기. 기록·지급까지 await 없음 → 두 번 못 받음."""
    chat, uid = msg.chat_id, user.id
    G.balance(chat, user)
    emo, wait, table = JOBS[job]
    s = left(chat, uid, job)
    if s:
        other = [k for k in JOBS if k != job and not left(chat, uid, k)]
        await G.say(msg, f"{emo} {G.mention(user)} 님, <b>{job}</b>는 <b>{_mmss(s)}</b> 뒤에 또 할 수 있어요." + (f"\n지금 되는 곳: <b>{' · '.join('.' + k for k in other)}</b>" if other else ""))
        return
    g = gear(chat, uid)
    name, icon, m, pay, best, bal = _earn(chat, uid, job, g)
    from duel import short
    import fx_misc
    import fx_work
    head, jack = f"{emo} {G.mention(user)} 님의 {job}", m >= 3000
    if not m:
        body = f"{icon} " + (f"<b>{name}</b>… 이건 못 팔아요 😢" if name != "꽝" else f"<b>꽝</b>… {MISS[job]} 😢")
    else:
        body = ("🎉🎉 <b>대박!!</b> 🎉🎉\n" if jack else "") + f"{icon} <b>{name}</b> 땄다! <b>+{short(pay)}</b>".replace("땄다", VERB[job])
        body += "\n🏆 개인 최고 기록!" if m > best else ""
    # 영상에는 이름·금액을 안 넣음 → 같은 것을 잡으면 전에 올린 영상을 바로 다시 씀 (새로 안 만들어서 빠름)
    word = f"{VERB[job]}!" if pay else ""
    fn, args = (fx_misc.fishing, ("제주 낚시", name, pay, g, word)) if job == "낚시" else (fx_work.video, (job, f"제주 {job}", name, word, jack, g))
    _doing[chat, uid] = job, time.time() + 20
    try:
        await G.clip(msg, ("work2", job, name, bool(pay), g), fn, args, f"{head}\n{body}\n{_using(g)}💰 지갑 <b>{short(bal)}</b>", pending=f"{head}\n🌊 {wait}" if job in ("낚시", "물질") else f"{head}\n{wait}",
                     reveal=fx_misc.FISH_REVEAL if job == "낚시" else fx_work.REVEAL)
    finally:
        _doing.pop((chat, uid), None)


async def menu(msg, user) -> None:
    import fx_gear
    from duel import short
    chat, uid = msg.chat_id, user.id
    G.balance(chat, user)
    g, lv = gear(chat, uid), salary.level(chat, uid)
    rows = []
    for k, (e, _w, t) in JOBS.items():
        s = left(chat, uid, k)
        rows.append(f"┣ {e} <b>.{k}</b> · {'⏳ ' + _mmss(s) if s else '✅ 지금 가능'} · 대박 <b>{t[-1][0]}</b> {short(worth(chat, uid, t[-1][2]))}")
    await G.say(msg, f"🏝 <b>제주 일터</b> · {G.mention(user)} 님\n" + "\n".join(rows) + f"\n┗ 🧰 장비 <b>{GEAR[g][0]}</b> ({fx_gear.perks(GEAR[g])}) · 직업 <b>{salary.job(lv)[0]}</b>\n\n"
                f"일터마다 {_mmss(GEAR[g][3]).replace(' 0초', '')}에 한 번, 공짜예요. 레벨과 장비가 좋을수록 많이 벌어요!\n⚡ <b>.전부일하기</b> 로 네 군데를 한 번에!", reply_markup=_jobs_kb([[("🧰 장비", "장비"), ("🏆 일꾼순위", "일꾼순위")]]))


async def show_gear(msg, user) -> None:
    """지금 장비와 다음 장비를 그림 한 장으로"""
    import fx_gear
    import fx_misc
    import shop
    g = gear(msg.chat_id, user.id)
    bal = G.balance(msg.chat_id, user)
    cap = f"🧰 {G.mention(user)} 님의 장비 <b>{GEAR[g][0]}</b> ({fx_gear.perks(GEAR[g])})\n"
    if g + 1 < len(GEAR):
        n = GEAR[g + 1]
        cap += f"⬆️ 다음 <b>{n[0]}</b> · {fx_gear.perks(n)} · <b>{shop.short(n[1])}</b>\n💰 지갑 {G.fmt(bal)}\n\n모든 일터에서 그만큼 더 벌어요. 한 단계씩 <b>.장비업</b>"
    else:
        cap += "👑 제일 좋은 장비예요!"
    await shop._send(msg, ((fx_gear.card, (fx_misc.clean(user.full_name), g, GEAR, shop.short)), cap,
                           kb([[(f"⬆️ {GEAR[g + 1][0]} 사기", "장비업")], [("🏝 일터", "일터")]] if g + 1 < len(GEAR) else [[("🏝 일터", "일터")]])))


async def upgrade(msg, user) -> None:
    import fx_gear
    import fx_misc
    import shop
    chat, uid = msg.chat_id, user.id
    bal, g = G.balance(chat, user), gear(chat, uid)
    if g + 1 >= len(GEAR):
        await G.say(msg, f"🧰 {G.mention(user)} 님은 이미 제일 좋은 <b>{GEAR[g][0]}</b>를 갖고 있어요!")
        return
    n, cost = GEAR[g + 1][:2]
    if bal < cost:
        await G.say(msg, f"🧰 {G.mention(user)} 님, <b>{n}</b>는 <b>{shop.short(cost)}</b>이에요. <b>{G.fmt(cost - bal)}</b> 더 모아 오세요!")
        return
    G.db.execute("INSERT OR REPLACE INTO work_gear VALUES(?,?,?)", (chat, uid, g + 1))
    bal = G.change(chat, uid, -cost)
    log.info("work gear %s %d", uid, g + 1)
    who = fx_misc.clean(user.full_name)
    await G.clip(msg, ("gear", who, g + 1), fx_gear.upgrade, (who, g + 1, GEAR),
                 f"🧰 {G.mention(user)} 님이 <b>{n}</b> 장만!\n일터에서 <b>{fx_gear.perks(GEAR[g + 1])}</b>\n💰 지갑 <b>{G.fmt(bal)}</b>",
                 pending=f"🧰 {G.mention(user)} 님의 장비가 빛나기 시작해요… ✨", reveal=fx_gear.UP_REVEAL + .5)


async def rank(msg, user) -> None:
    import html
    from duel import short
    rs = G.db.execute("SELECT w.user_id, MIN(9e18, SUM(CAST(w.earned AS REAL))) s, SUM(w.n), (SELECT name FROM wallet x WHERE x.chat_id=w.chat_id AND x.user_id=w.user_id) "
                      "FROM work w WHERE w.chat_id=? GROUP BY w.user_id HAVING s>0 ORDER BY s DESC LIMIT 10", (msg.chat_id,)).fetchall()
    if not rs:
        await G.say(msg, "🏆 아직 일한 사람이 없어요. <b>.일터</b> 로 첫 일꾼이 되어 보세요!")
        return
    await G.say(msg, "🏆 <b>제주 일꾼 순위</b> (일터에서 번 돈)\n" + "\n".join(f"{('🥇', '🥈', '🥉')[i] if i < 3 else f'{i + 1}.'} <b>{html.escape(n or '이름 없음')}</b> · {short(int(s))} · {c}번" for i, (_u, s, c, n) in enumerate(rs)))


async def handle(msg, user, cmd) -> bool:
    act = WORDS.get("".join(cmd.split()))
    if not act:
        return False
    f = {"menu": menu, "gear": show_gear, "up": upgrade, "rank": rank, "all": do_all}.get(act)
    await (f(msg, user) if f else do(msg, user, act))
    return True


def _key(w):
    async def run(msg, user):
        await handle(msg, user, w)
    return run


KEYS = {w: _key(w) for w in WORDS}  # 버튼·단어 목록용
