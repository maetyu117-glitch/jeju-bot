"""연승 업적 · 바카라·홀짝 연승/연패 이벤트 · 잭팟 이벤트 (가상 포인트): 게임마다 이어서 이긴 횟수를 세고, 처음 도달한 단계마다 메달과 상금을 한 번씩 줌.
승패는 news9.note 한 곳에서 들어옴. 축하 영상은 그 판의 결과가 방에 공개된 뒤에 올림."""
import asyncio
import datetime as dt
import html
import io
import json
import logging
import random
import time

import fast
import games as G

log = logging.getLogger("jejubot")
KST = dt.timezone(dt.timedelta(hours=9))
rng = random.SystemRandom()
만, 억 = 10**4, 10**8
# 연승: (메달 이름, 상금)
TIER = {3: ("불붙은 손", 만), 5: ("제주 타짜", 5 * 만), 7: ("한라산 호랑이", 20 * 만),
        10: ("용왕의 후계자", 100 * 만), 15: ("백록담 신선", 500 * 만), 20: ("신의 손", 1000 * 만)}
ICON = {3: "🥉", 5: "🥈", 7: "🥇", 10: "💚", 15: "❤️", 20: "💎"}
EVENT = ("바카라", "홀짝")   # 연승·연패·잭팟 이벤트 게임 (타이·페어·8바카라는 잭팟만)
WIN = {5: 10 * 만, 7: 30 * 만, 10: 100 * 만, 15: 500 * 만}    # 단계마다 하루 한 번
LOSE = {5: 5 * 만, 7: 15 * 만, 10: 50 * 만, 15: 300 * 만}
ODDS, POT_FIRST, POT_SEED, POT_MAX = 300, 100 * 만, 50 * 만, 억  # 터질 확률 1/300 · 처음 · 터진 뒤 · 최대
TRACKS = ("바카라", "홀짝", "블랙잭", "드래곤타이거", "하이로우", "대결", "격투", "미니게임")
MIN_BET = 만    # 이보다 작게 건 판은 안 셈
MIN_GAIN = 60      # 건 돈의 60% 이상 벌어야 1승 (거의 지지 않는 곳만 골라 연승 쌓기 막음). 덜 벌었으면 세지도 끊지도 않음
LOST = 45          # 결과 글을 못 찾으면 이만큼 뒤에 올림(초)
BOARD = {"업적", "메달", "메달판", "내업적", "연승", "내연승", "업적판", "연승업적"}
RULE = {"연승이벤트", "연패이벤트", "연승연패", "연승연패이벤트", "연패", "위로금", "바카라이벤트", "홀짝이벤트"}
POT = {"잭팟이벤트", "이벤트잭팟"}
KING = {"연승왕", "연승순위", "연승랭킹", "업적왕", "업적순위", "업적랭킹"}
_seen = {}


def setup() -> None:
    G.db.execute("CREATE TABLE IF NOT EXISTS wins(chat_id INTEGER, user_id INTEGER, game TEXT, cur INTEGER DEFAULT 0, best INTEGER DEFAULT 0, cold INTEGER DEFAULT 0, foes TEXT DEFAULT '[]', PRIMARY KEY(chat_id, user_id, game))")
    G.db.execute("CREATE TABLE IF NOT EXISTS feats(chat_id INTEGER, user_id INTEGER, game TEXT, tier INTEGER, day TEXT DEFAULT '', ts REAL, amt INTEGER, posted INTEGER DEFAULT 0, PRIMARY KEY(chat_id, user_id, game, tier, day))")
    G.db.commit()


def track(name) -> str:
    return "바카라" if name.endswith("바카라") else name if name in TRACKS else "미니게임"


def _reveals(chat, uid) -> set:
    """이 사람의 아직 공개 안 된 결과 글들."""
    r = G.db.execute("SELECT name FROM wallet WHERE chat_id=? AND user_id=?", (chat, uid)).fetchone()
    name = (r and r[0]) or ""
    return {k for k, v in G.db.execute("SELECT k, v FROM kv WHERE k LIKE ?", (f"reveal:{chat}:%",))
            if f"user?id={uid}\\\"" in v or f"user?id={uid}\"" in v or len(name) > 1 and name in json.loads(v)["text"]}


def _pay(chat, uid, g, tier, day, amt, shown) -> bool:
    """상금을 한 번만 주고 축하 줄에 세움. day = '' 면 평생 한 번(메달), 날짜면 하루 한 번(이벤트)."""
    if not G.db.execute("INSERT OR IGNORE INTO feats(chat_id, user_id, game, tier, day, ts, amt) VALUES(?,?,?,?,?,?,?)", (chat, uid, g, tier, day, time.time(), amt)).rowcount:
        return False
    G.add_points(chat, uid, amt)
    import rooms
    _seen.setdefault((rooms.MAIN if chat == rooms.game() else chat, uid, g, tier), (_reveals(chat, uid), None, shown))
    log.info("feat %s %s %d %s +%d", uid, g, tier, day or "medal", amt)
    return True


def today() -> str:
    return dt.datetime.now(KST).date().isoformat()


def add(chat, uid, name, net, bet=0, foe=0, shown=False, even=True) -> None:
    """한 판 결과를 셈. await 없음 → 상금이 두 번 나가지 않음.
    foe = 대결 상대 (한 연승 안에서 같은 상대는 한 번만), shown = 결과가 이미 공개됨,
    even = False 면 반반 승부가 아니라서 (타이·페어·8바카라) 연승·연패에 세지도 끊지도 않음. 잭팟은 그대로"""
    g = track(name)
    if bet and bet < MIN_BET:
        return
    if g in EVENT and bet:
        jackpot(chat, uid, bet, shown)
    if net == 0 or not even:
        return
    at = (chat, uid, g)
    G.db.execute("INSERT OR IGNORE INTO wins(chat_id, user_id, game) VALUES(?,?,?)", at)
    if net < 0:
        G.db.execute("UPDATE wins SET cur=0, foes='[]', cold=cold+1 WHERE chat_id=? AND user_id=? AND game=?", at)
        n = G.db.execute("SELECT cold FROM wins WHERE chat_id=? AND user_id=? AND game=?", at).fetchone()[0]
        if g in EVENT and n in LOSE:
            _pay(*at, -n, today(), LOSE[n], shown)
        return
    G.db.execute("UPDATE wins SET cold=0 WHERE chat_id=? AND user_id=? AND game=?", at)  # 조금이라도 벌었으면 연패는 끝
    if bet and net * 100 < bet * MIN_GAIN:
        return
    cur, best, foes = G.db.execute("SELECT cur, best, foes FROM wins WHERE chat_id=? AND user_id=? AND game=?", at).fetchone()
    foes = json.loads(foes)
    if foe:
        if foe in foes:
            return
        foes.append(foe)
    cur += 1
    G.db.execute("UPDATE wins SET cur=?, best=?, foes=?, cold=0 WHERE chat_id=? AND user_id=? AND game=?", (cur, max(cur, best), json.dumps(foes), *at))
    if cur in TIER:
        _pay(*at, cur, "", TIER[cur][1], shown)
    if g in EVENT and cur in WIN:
        _pay(*at, cur, today(), WIN[cur], shown)


# ---------------------------------------------------------------- 잭팟
def pot(chat, v=None) -> int:
    k = f"event_pot:{chat}"
    if v is not None:
        G.db.execute("INSERT OR REPLACE INTO kv(k, v) VALUES(?,?)", (k, str(v)))
        return v
    r = G.db.execute("SELECT v FROM kv WHERE k=?", (k,)).fetchone()
    return int(r[0]) if r else POT_FIRST


def jackpot(chat, uid, bet, shown=False) -> int:
    """판마다 베팅의 1%만큼 더 쌓이고 (건 사람 돈에서 빼지 않음), 1/300 로 전부 가져감. 이기든 지든, 얼마를 걸든 확률은 같음."""
    now = min(POT_MAX, pot(chat) + bet // 100)
    if rng.randrange(ODDS):
        pot(chat, now)
        return 0
    pot(chat, POT_SEED)
    _pay(chat, uid, "잭팟", 1, f"{time.time():.3f}", now, shown)
    return now


def pot_text(chat) -> str:
    r = G.db.execute("SELECT f.amt, f.ts, (SELECT name FROM wallet x WHERE x.chat_id=f.chat_id AND x.user_id=f.user_id) FROM feats f WHERE f.chat_id=? AND f.game='잭팟' AND f.posted=1 ORDER BY f.ts DESC LIMIT 3", (chat,)).fetchall()
    return (f"🎰 <b>잭팟 이벤트</b>\n지금 쌓인 잭팟 <b>{_short(pot(chat))}</b>\n\n"
            f"<b>.바카라</b> · <b>.8 뱅</b> · <b>.홀짝</b> 을 할 때마다 <b>{ODDS}분의 1</b> 확률로 터져서 전부 가져가요!\n"
            f"┣ 이기든 지든 상관없어요\n┣ {_short(MIN_BET)} 이상이면 얼마를 걸든 확률은 똑같아요\n┗ 누가 걸 때마다 베팅의 1%만큼 더 쌓여요 <i>(내 돈에서 안 빠져요)</i>"
            + ("\n\n🏆 <b>최근 당첨</b>\n" + "\n".join(f"┣ {html.escape((n or '회원')[:14])} <b>+{_short(a)}</b> · {dt.datetime.fromtimestamp(t, KST):%m월 %d일}" for a, t, n in r) if r else ""))


def line(chat, uid, name) -> str:
    """결과 글 밑에 붙이는 한 줄. 실패해도 게임 결과는 나감."""
    try:
        return _line(chat, uid, name)
    except Exception as e:
        log.warning("streak line failed: %r", e)
        return ""


def _line(chat, uid, name) -> str:
    g = track(name)
    r = G.db.execute("SELECT cur, cold FROM wins WHERE chat_id=? AND user_id=? AND game=?", (chat, uid, g)).fetchone()
    jp = f"\n🎰 잭팟 <b>{_short(pot(chat))}</b>" if g in EVENT else ""
    if r and g in EVENT and r[1] > 1:
        nx = next((t for t in LOSE if t > r[1]), 0)
        return f"\n🥶 <b>{g} {r[1]}연패…</b>" + (f" <i>{nx}연패면 위로금 {_short(LOSE[nx])}</i>" if nx else "") + jp
    if not r or r[0] < 2:
        return jp
    nx = next((t for t in TIER if t > r[0] and not G.db.execute("SELECT 1 FROM feats WHERE chat_id=? AND user_id=? AND game=? AND tier=? AND day=''", (chat, uid, g, t)).fetchone()), 0)
    return f"\n🔥 <b>{g} {r[0]}연승 중!</b>" + (f" <i>{nx}연승이면 +{_short(TIER[nx][1])}</i>" if nx else "") + jp


def _short(n):
    from duel import short
    return short(n)


def summary(chat, uid) -> str:
    n = G.db.execute("SELECT COUNT(*) FROM feats WHERE chat_id=? AND user_id=? AND day=''", (chat, uid)).fetchone()[0]
    b = G.db.execute("SELECT game, best FROM wins WHERE chat_id=? AND user_id=? AND best>0 ORDER BY best DESC LIMIT 1", (chat, uid)).fetchone()
    return f"메달 <b>{n}개</b>" + (f" · 최고 <b>{b[0]} {b[1]}연승</b>" if b else "")


def ready(key, now, ts) -> bool:
    """그 판의 결과가 공개됐는지: 새로 생긴 결과 대기 글이 사라지면 공개된 것."""
    old, mid, shown = _seen.get(key, (set(), None, False))
    if shown or now - ts > LOST and not mid or now - ts > LOST * 3:
        return True
    import rooms
    have = _reveals(rooms.where(key[0], key[1]), key[1])
    if mid:
        return mid not in have
    new = have - old
    if new:
        _seen[key] = (old, min(new), shown)
    return False


def cheer(uid, name, g, t, parts, stock=0) -> str:
    """parts: [(메달인지, 금액)]"""
    who = f"<a href=\"tg://user?id={uid}\">{html.escape(name)}</a> 님"
    amt = _short(sum(a for _, a in parts))
    if g == "잭팟":
        return f"🎰🎊 <b>잭팟이 터졌다!!!</b>\n{who}\n┗ 💰 <b>+{amt}</b>\n\n<i>잭팟은 {_short(stock)}부터 다시 쌓여요 · <b>.잭팟이벤트</b></i>"
    if t < 0:
        return f"😭 <b>{g} {-t}연패 위로금</b>\n{who}, 너무하네 진짜… 이거 받고 힘내요\n┗ 💰 <b>+{amt}</b>\n\n<i>연패할수록 위로금이 커져요 · <b>.연승이벤트</b></i>"
    medal = any(m for m, _ in parts)
    return (f"{ICON[t]} <b>{'업적 달성' if medal else '연승 이벤트'}!</b> {who}\n┣ 🔥 <b>{g} {t}연승</b>\n"
            + (f"┣ 🏅 새 메달 <b>「{TIER[t][0]}」</b>\n" if medal else "")
            + "".join(f"┣ {'메달 상금' if m else '오늘의 연승 상금'} +{_short(a)}\n" for m, a in parts if len(parts) > 1)
            + f"┗ 💰 <b>+{amt}</b>\n\n<i>내 메달은 <b>.업적</b> · 순위는 <b>.연승왕</b></i>")


async def tick(context) -> None:
    now, groups = time.time(), {}
    for chat, uid, g, t, day, ts, amt in G.db.execute("SELECT chat_id, user_id, game, tier, day, ts, amt FROM feats WHERE posted=0 ORDER BY ts").fetchall():
        groups.setdefault((chat, uid, g, t), []).append((day, ts, amt))
    for key, rows in groups.items():
        if not ready(key, now, rows[0][1]):
            continue
        for day, _, _ in rows:  # 먼저 적어 둠 → 두 번 안 올라감
            G.db.execute("UPDATE feats SET posted=1 WHERE chat_id=? AND user_id=? AND game=? AND tier=? AND day=?", (*key, day))
        G.db.commit()
        _seen.pop(key, None)
        asyncio.ensure_future(_post(context.bot, *key, [(not day, amt) for day, _, amt in rows]))


_gate = None


async def _post(bot, chat, uid, g, t, parts) -> None:
    global _gate
    import fx_medal
    from fx_misc import clean
    _gate = _gate or asyncio.Semaphore(1)
    r = G.db.execute("SELECT name FROM wallet WHERE chat_id=? AND user_id=?", (chat, uid)).fetchone()
    name = (r and r[0]) or "회원"
    text = G.prem_fn(cheer(uid, name, g, t, parts, POT_SEED))
    import rooms
    chat = rooms.where(chat, uid)  # 게임한 방에 올림
    try:
        async with _gate:
            vid = await asyncio.to_thread(fx_medal.video, clean(name) or "회원", g, t, _title(t, parts) if g != "잭팟" else "전부 가져갑니다", _short(sum(a for _, a in parts)))
        await fast.patient(lambda: bot.send_animation(chat, io.BytesIO(vid), filename="medal.mp4", width=960, height=640, caption=text, parse_mode="HTML"))
    except Exception as e:
        log.warning("medal failed: %r", e)
        try:
            await fast.patient(lambda: bot.send_message(chat, text, parse_mode="HTML"))
        except Exception as e2:
            log.warning("medal text failed: %r", e2)


def _title(t, parts) -> str:
    return "연패 위로금" if t < 0 else f"「{TIER[t][0]}」" if any(m for m, _ in parts) else "오늘의 연승 상금"


def event_rules() -> str:
    row = lambda T, w: "\n".join(f"{'┗' if t == 15 else '┣'} {t}{w} <b>+{_short(a)}</b>" for t, a in T.items())
    return (f"🔥 <b>바카라 · 홀짝 연승/연패 이벤트</b>\n\n🏆 <b>연승하면 상금</b>\n{row(WIN, '연승')}\n\n😭 <b>연패해도 위로금</b>\n{row(LOSE, '연패')}\n\n"
            f"<i>게임마다 단계별로 하루 한 번씩, 매일 0시에 다시 받을 수 있어요. {_short(MIN_BET)} 이상 건 판만 세고 무승부는 안 끊겨요.\n바카라는 플·뱅에 건 판만 세요. 타이·페어·8바카라는 연승·연패에 안 들어가요.</i>\n"
            "🎰 <b>.잭팟이벤트</b> · 🏅 <b>.업적</b> · 👑 <b>.연승왕</b>")


def rules() -> str:
    return ("🏅 <b>연승 업적</b> · 게임마다 따로 세요\n"
            + "\n".join(f"{ICON[t]} <b>{t}연승</b> 「{n}」 +{_short(a)}" for t, (n, a) in TIER.items())
            + f"\n\n<i>메달 상금은 게임마다 한 번씩. 무승부는 연승이 안 끊겨요.\n{_short(MIN_BET)} 이상 걸고 건 돈의 {MIN_GAIN}% 이상 벌어야 1승. 대결은 서로 다른 사람을 이겨야 쌓여요. 타이·페어·8바카라는 안 세요.</i>")


def king(chat) -> str:
    rows = G.db.execute("SELECT w.user_id, w.game, w.best, (SELECT COUNT(*) FROM feats f WHERE f.chat_id=w.chat_id AND f.user_id=w.user_id AND f.day=''), "
                        "(SELECT name FROM wallet x WHERE x.chat_id=w.chat_id AND x.user_id=w.user_id) FROM wins w WHERE w.chat_id=? AND w.best>1 ORDER BY w.best DESC, 4 DESC", (chat,)).fetchall()
    out, had = ["🔥 <b>연승왕</b> · 최고 연승 순위"], set()
    for u, g, b, n, name in rows:
        if u in had:
            continue
        had.add(u)
        i = len(had)
        out.append(f"{('🥇', '🥈', '🥉')[i - 1] if i < 4 else f'{i}.'} <b>{html.escape((name or '회원')[:14])}</b> · {g} <b>{b}연승</b>" + (f" · 🏅 {n}개" if n else ""))
        if i == 10:
            break
    if not had:
        return "🔥 아직 연승 기록이 없어요. 첫 연승왕이 되어 보세요!\n\n" + rules()
    return "\n".join(out) + "\n\n<i>내 메달은 <b>.업적</b></i>"


async def handle(msg, user, cmd) -> bool:
    w = "".join(cmd.split())
    if w in KING:
        await G.say(msg, king(msg.chat_id))
        return True
    if w in POT or w in RULE:
        await G.say(msg, pot_text(msg.chat_id) if w in POT else event_rules())
        return True
    if w in ("업적상금", "연승상금", "업적설명"):
        await G.say(msg, rules())
        return True
    if w not in BOARD:
        return False
    import fx_medal
    from fx_misc import clean
    chat = msg.chat_id
    G.balance(chat, user)
    rec = {g: (c, b) for g, c, b in G.db.execute("SELECT game, cur, best FROM wins WHERE chat_id=? AND user_id=?", (chat, user.id))}
    have = {(g, t) for g, t in G.db.execute("SELECT game, tier FROM feats WHERE chat_id=? AND user_id=? AND day=''", (chat, user.id))}
    cap = f"🏅 {G.mention(user)} 님 · {summary(chat, user.id)}\n\n" + rules()
    try:
        img = await asyncio.to_thread(fx_medal.board, clean(user.full_name) or "회원", TRACKS, list(TIER), rec, have)
        await fast.patient(lambda: msg.reply_photo(io.BytesIO(img), caption=G.prem_fn(cap), parse_mode="HTML"))
    except Exception as e:
        log.warning("medal board failed: %r", e)
        await G.say(msg, cap)
    return True
