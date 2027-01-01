"""내 가게 (가상 포인트): 가게를 차리면 재료가 있는 동안 매출이 쌓임. .장사 로 수금하고 재료를 채움. 단계마다 더 큰 가게."""
import html
import logging
import random
import re
import time

import games as G

log = logging.getLogger("jejubot")
만, 억 = 10**4, 10**8
FULL = 6 * 3600   # 재료가 버티는 시간
MIN = 600         # 이만큼은 지나야 수금
#         이름, 값, 시간당 매출, 그림
STORES = (("붕어빵 노점", 50 * 만, 8000), ("분식집", 300 * 만, 3 * 만), ("카페", 1000 * 만, 9 * 만), ("횟집", 3000 * 만, 24 * 만), ("흑돼지 맛집", 1 * 억, 70 * 만), ("호텔 레스토랑", 3 * 억, 180 * 만))
#         이름, 확률(%), 매출 몇 %, 한마디
EVENTS = (("방송 출연", 1, 500, "📺 맛집 방송에 나와서 줄이 끝이 없어요!!"), ("단체 손님", 10, 200, "🚌 관광버스 단체 손님이 몰려왔어요!"),
          ("진상 손님", 10, 50, "😤 진상 손님 때문에 손해를 봤어요…"), ("보통 날", 79, 100, "🙂 손님들이 맛있게 먹고 갔어요"))
WORDS = {"가게": "show", "내가게": "show", "가게보기": "show", "장사": "work", "장사하기": "work", "수금": "work", "재료": "work", "재료채우기": "work",
         "가게차리기": "up", "가게열기": "up", "창업": "up", "가게키우기": "up", "가게확장": "up", "가게순위": "rank", "사장순위": "rank", "사장님순위": "rank"}


def setup() -> None:
    G.db.execute("CREATE TABLE IF NOT EXISTS store(chat_id INTEGER, user_id INTEGER, lv INTEGER, title TEXT, since REAL, total INTEGER DEFAULT 0, n INTEGER DEFAULT 0, PRIMARY KEY(chat_id, user_id))")
    G.db.commit()


def get(chat, uid):
    r = G.db.execute("SELECT lv, title, since, total, n FROM store WHERE chat_id=? AND user_id=?", (chat, uid)).fetchone()
    return dict(zip(("lv", "title", "since", "total", "n"), r)) if r else None


def sales(s, now=None) -> int:
    """지금까지 쌓인 매출"""
    return int(STORES[s["lv"]][2] * max(0, min(FULL, (now or time.time()) - s["since"])) / 3600)


def _left(sec) -> str:
    m = max(1, int(sec // 60))
    return f"{m // 60}시간 {m % 60}분" if m >= 60 else f"{m}분"


def _kb(s):
    from work import kb
    rows = [[("💰 장사하기", "장사")]] if s else []
    nxt = s["lv"] + 1 if s else 0
    if nxt < len(STORES):
        rows.append([(f"{'⬆️' if s else '🏪'} {STORES[nxt][0]} {'키우기' if s else '차리기'}", "가게키우기")])
    return kb(rows + [[("🏆 가게순위", "가게순위")]])


def _view(chat, user, s):
    """가게 그림 + 글 + 버튼"""
    import fx_earn
    import fx_misc
    import shop
    bal = G.balance(chat, user)
    if not s:
        cap = (f"🏪 <b>내 가게 차리기</b> · {G.mention(user)} 님\n" + "\n".join(f"┣ <b>{n}</b> {shop.short(c)} · 1시간 {G.fmt(r)}" for n, c, r in STORES)
               + f"\n\n재료를 채우면 {FULL // 3600}시간 동안 매출이 쌓여요. <b>.장사</b>로 수금하고 재료도 채워요!\n💰 지갑 {G.fmt(bal)}")
        return (fx_earn.store, (0, "내 가게", 0.0, "0원", G.fmt(STORES[0][2]))), cap, _kb(None)
    n, _, rate = STORES[s["lv"]]
    used = min(FULL, time.time() - s["since"])
    cap = (f"🏪 <b>{html.escape(s['title'])}</b> ({n}) · {G.mention(user)} 사장님\n┣ 💰 쌓인 매출 <b>{G.fmt(sales(s))}</b>\n┣ ⏱ 1시간 {G.fmt(rate)}\n"
           + (f"┣ 📦 재료 {_left(FULL - used)} 남음\n" if used < FULL else "┣ 📦 <b>재료가 떨어졌어요!</b> 지금은 매출이 안 쌓여요\n") + f"┗ 🧾 지금까지 번 돈 {G.fmt(s['total'])} · 장사 {s['n']}번\n")
    if s["lv"] + 1 < len(STORES):
        x = STORES[s["lv"] + 1]
        cap += f"\n⬆️ 다음 <b>{x[0]}</b> {shop.short(x[1])} · 1시간 {G.fmt(x[2])}"
    return (fx_earn.store, (s["lv"], fx_misc.clean(s["title"], 12), 1 - used / FULL, G.fmt(sales(s)), G.fmt(rate))), cap + "\n<i>이름 바꾸기 .가게이름 수빈이네</i>", _kb(s)


async def show(msg, user) -> None:
    import shop
    await shop._send(msg, _view(msg.chat_id, user, get(msg.chat_id, user.id)))


def collect(chat, user, rng=random, now=None):
    """수금 + 재료 채우기 (await 없음 → 두 번 못 받음) → (사건, 받은 돈) · 너무 이르면 None"""
    now, s = now or time.time(), get(chat, user.id)
    if not s or now - s["since"] < MIN:
        return None
    ev = rng.choices(EVENTS, [e[1] for e in EVENTS])[0]
    got = sales(s, now) * ev[2] // 100
    G.balance(chat, user)
    G.db.execute("UPDATE store SET since=?, total=?, n=n+1 WHERE chat_id=? AND user_id=?", (now, s["total"] + got, chat, user.id))
    G.change(chat, user.id, got)
    log.info("store %s lv%s %s +%s", user.id, s["lv"], ev[0], got)
    return ev, got


async def run(msg, user) -> None:
    chat, s = msg.chat_id, get(msg.chat_id, user.id)
    if not s:
        await show(msg, user)
        return
    r = collect(chat, user)
    if not r:
        await G.say(msg, f"🏪 {G.mention(user)} 사장님, 방금 문을 열었어요! <b>{_left(MIN - (time.time() - s['since']) + 59)}</b> 뒤에 수금할 수 있어요.")
        return
    import mission
    mission.hit(chat, user.id, "work")
    ev, got = r
    await G.say(msg, f"🏪 <b>{html.escape(s['title'])}</b> · {G.mention(user)} 사장님\n{ev[3]}" + (f" <b>매출 {ev[2] / 100:g}배</b>" if ev[2] != 100 else "")
                + f"\n💰 매출 <b>+{G.fmt(got)}</b>\n📦 재료를 가득 채웠어요. {FULL // 3600}시간 안에 또 오세요!\n💰 지갑 <b>{G.fmt(G.balance(chat, user))}</b>", reply_markup=_kb(get(chat, user.id)))


async def up(msg, user) -> None:
    import shop
    chat, s = msg.chat_id, get(msg.chat_id, user.id)
    bal, lv = G.balance(chat, user), s["lv"] + 1 if s else 0
    if lv >= len(STORES):
        await G.say(msg, f"👑 {G.mention(user)} 사장님은 이미 제일 큰 <b>{STORES[-1][0]}</b> 사장님이에요!")
        return
    n, cost, rate = STORES[lv]
    if bal < cost:
        await G.say(msg, f"🏪 {G.mention(user)} 님, <b>{n}</b> 차리는 데 <b>{shop.short(cost)}</b>이 들어요. <b>{G.fmt(cost - bal)}</b> 더 모아 오세요!")
        return
    due = sales(s) if s else 0  # 쌓여 있던 매출은 챙겨 줌
    now = time.time()
    if s:
        G.db.execute("UPDATE store SET lv=?, since=?, total=? WHERE chat_id=? AND user_id=?", (lv, now, s["total"] + due, chat, user.id))
    else:
        G.db.execute("INSERT INTO store(chat_id, user_id, lv, title, since) VALUES(?,?,?,?,?)", (chat, user.id, lv, f"{user.full_name[:8]}네 가게", now))
    G.change(chat, user.id, due - cost)
    log.info("store up %s lv%s", user.id, lv)
    fn, cap, kb = _view(chat, user, get(chat, user.id))
    await shop._send(msg, (fn, f"🎉 {G.mention(user)} 님 <b>{n}</b> {'확장' if s else '개업'}을 축하해요!" + (f"\n쌓여 있던 매출 +{G.fmt(due)}" if due else "") + "\n\n" + cap, kb))


async def rename(msg, user, t) -> None:
    if not get(msg.chat_id, user.id):
        await G.say(msg, "🏪 먼저 가게를 차려 주세요. <b>.가게</b>")
        return
    t = re.sub(r"[\x00-\x1f<>&@/]", "", " ".join(t.split()))[:12].strip()
    if not t or "http" in t.lower() or ".com" in t.lower():
        await G.say(msg, "🏪 이렇게 써 주세요 <b>.가게이름 수빈이네</b> (12글자까지)")
        return
    G.db.execute("UPDATE store SET title=? WHERE chat_id=? AND user_id=?", (t, msg.chat_id, user.id))
    G.db.commit()
    await G.say(msg, f"🏪 간판을 <b>{html.escape(t)}</b>(으)로 바꿨어요!")


async def rank(msg, user) -> None:
    rows = G.db.execute("SELECT title, lv, total, user_id FROM store WHERE chat_id=?", (msg.chat_id,)).fetchall()
    rows = sorted(rows, key=lambda r: (-int(r[2]), -r[1]))[:10]
    await G.say(msg, "🏆 <b>제주 사장님 순위</b> (가게로 번 돈)\n" + "\n".join(f"{('🥇', '🥈', '🥉')[i] if i < 3 else f'{i + 1}.'} <b>{html.escape(t)}</b> · {STORES[lv][0]} · {G.fmt(s)}" for i, (t, lv, s, _) in enumerate(rows))
                if rows else "🏪 아직 가게가 없어요. <b>.가게</b>로 첫 사장님이 되어 보세요!")


DO = {"show": show, "work": run, "up": up, "rank": rank}


async def handle(msg, user, cmd) -> bool:
    t = cmd.split(maxsplit=1)
    if t and t[0] in ("가게이름", "간판"):
        await rename(msg, user, t[1] if len(t) > 1 else "")
        return True
    act = WORDS.get("".join(cmd.split()))
    if not act:
        return False
    await DO[act](msg, user)
    return True


KEYS = {w: DO[a] for w, a in WORDS.items()}
