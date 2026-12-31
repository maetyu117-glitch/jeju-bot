"""숫자 맞추기: 방장이 .숫자맞추기 배민쿠폰 1만원 → 1~500 중 하나를 채팅으로 먼저 치는 사람이 상품. 1분마다 범위가 반으로 줄어듦."""
import asyncio
import html
import json
import logging
import random
import re
import time

import games as G
import quiz
import winners

log = logging.getLogger("jejubot")
OWNER = GROUP = 0
TOP, HINT, GAP, COOL = 500, 60, 8, 2  # 숫자 끝 · 힌트 간격(초) · 다음 문제까지(초) · 한 사람이 다시 칠 수 있는 간격(초)
_hit = {}


def setup(owner, group) -> None:
    global OWNER, GROUP
    OWNER, GROUP = owner, group


def _get(chat):
    r = G.db.execute("SELECT v FROM kv WHERE k=?", (f"number:{chat}",)).fetchone()
    return json.loads(r[0]) if r else None


def _put(chat, d):
    if d:
        G.db.execute("INSERT OR REPLACE INTO kv(k, v) VALUES(?, ?)", (f"number:{chat}", json.dumps(d, ensure_ascii=False)))
    else:
        G.db.execute("DELETE FROM kv WHERE k=?", (f"number:{chat}",))
    G.db.commit()


def active(chat) -> bool:
    return _get(chat) is not None


def _gift(d):
    return d["gift"] or quiz._short(d["prize"])


async def _ask(bot, chat, d) -> None:
    d.update(no=d["no"] + 1, phase="ask", at=time.time(), lo=1, hi=d["top"], tries=0)
    if d["own"] and d["no"] == 1:
        d["ans"] = d["own"]
    else:
        d["ans"] = random.SystemRandom().randint(1, d["top"])
    _put(chat, d)
    _hit.clear()
    log.info("number ask %s/%s", d["no"], d["rounds"])
    n = f" {d['no']}/{d['rounds']}" if d["rounds"] > 1 else ""
    await quiz._photo(bot, chat, ("???", f"숫자 맞추기{n}  ·  1 ~ {d['top']}", f"상품: {_gift(d)}"),
                      f"🔢 <b>숫자 맞추기!</b>{n}\n\n수빈이가 생각한 숫자는 <b>1 ~ {d['top']}</b> 중 하나예요.\n💬 <b>채팅으로 숫자만</b> 쳐 주세요!\n🎁 제일 먼저 맞힌 분께 <b>{html.escape(_gift(d))}</b>" + (f"\n👑 숫자 {d['rounds']}개, <b>딱 {d['rounds']}명만</b> 받아요! (한 사람당 한 번)" if d["rounds"] > 1 else "") + "\n\n"
                      f"<i>1분마다 범위가 줄어들어요 · 한 사람은 {COOL}초에 한 번</i>")


async def on_chat(msg, user) -> bool:
    """숫자를 찍은 채팅이면 True (채팅왕·용암에는 안 셈)."""
    s = (msg.text or "").strip()
    if not re.fullmatch(r"\d{1,4}\s*[!.?번]*", s):
        return False
    chat = msg.chat_id
    d = _get(chat)
    if not d:
        return False
    if d["phase"] != "ask" or user.is_bot:
        return True
    now, u = time.time(), str(user.id)
    if now - _hit.get(u, 0) < COOL:
        return True
    _hit[u] = now
    n = int(re.match(r"\d+", s)[0])
    # commit 까지 기다림(await) 없이: 한 문제에 한 명만
    if n != d["ans"]:
        d["tries"] += 1
        _put(chat, d)
        return True
    if u in d["won"] or (d["own"] and user.id == OWNER):
        return True  # 이미 받은 사람 · 정답을 아는 방장은 인정 안 됨
    d["won"].append(u)
    d["names"].append([user.id, user.full_name[:20], n])
    last = d["no"] >= d["rounds"]
    d.update(phase="gap", at=now)
    _put(chat, None if last else d)
    bal = ""
    if not d["gift"]:
        G.balance(chat, user)
        bal = f"\n💰 지갑 <b>{quiz._short(G.change(chat, user.id, d['prize']))}</b>"
    log.info("game number win %s no=%s ans=%s", user.id, d["no"], n)
    from fx_misc import clean
    names = "\n".join(f'{i}. <a href="tg://user?id={a}">{html.escape(b)}</a> · {c}' for i, (a, b, c) in enumerate(d["names"], 1))
    bot = msg.get_bot()
    await quiz._photo(bot, chat, (str(n), f"{clean(user.full_name)}님 정답!", _gift(d), True),
                      f"🎉 <b>정답!</b> {G.mention(user)} 님\n🔢 숫자는 <b>{n}</b> 이었어요 ({d['tries'] + 1}번 만에)\n🎁 <b>{html.escape(_gift(d))}</b>{' <i>(방장이 직접 드려요)</i>' if d['gift'] else ''}{bal}"
                      + (f"\n\n🏆 <b>숫자 맞추기 정답자</b>\n{names}" if d["rounds"] > 1 and not (last and d["gift"]) else "") + ("" if last else f"\n\n<i>잠시 뒤 다음 숫자가 나와요 ({d['no'] + 1}/{d['rounds']})</i>"),
                      reply_to_message_id=msg.message_id)
    if d["gift"]:
        await winners.won(bot, chat, user, "숫자 맞추기", d["gift"], last)
    return True


def narrow(ans, lo, hi):
    """정답이 든 채로 범위를 반으로. 정답 자리가 티 나지 않게 아무 데나 자름."""
    size = max(5, (hi - lo + 1) // 2)
    a = random.randint(max(lo, ans - size + 1), min(ans, hi - size + 1))
    return a, a + size - 1


async def tick(context) -> None:
    chat, bot = context.job.data, context.bot
    d = _get(chat)
    if not d:
        return
    t = time.time() - d["at"]
    if d["phase"] == "gap":
        if t >= GAP:
            await _ask(bot, chat, d)
    elif t >= HINT and d["hi"] - d["lo"] >= 5:
        d["lo"], d["hi"] = narrow(d["ans"], d["lo"], d["hi"])
        d["at"] = time.time()
        _put(chat, d)
        await bot.send_message(chat, G.prem_fn(f"💡 <b>범위가 줄었어요!</b>\n🔢 <b>{d['lo']} ~ {d['hi']}</b> 사이예요\n<i>지금까지 {d['tries']:,}번 도전 · 🎁 {html.escape(_gift(d))}</i>"), parse_mode="HTML")


HOW = ("🔢 <b>숫자 맞추기</b>\n<b>.숫자맞추기 배민쿠폰 1만원</b>  무작위 숫자 3개로 딱 3명 (한 사람당 한 번)\n<b>.숫자맞추기 배민쿠폰 1만원 5명</b>  인원 바꾸기 (10명까지)\n<b>.숫자맞추기 100000</b>  포인트로\n<b>.숫자그만</b>  멈추기\n\n"
       "정답을 직접 정하려면 <b>봇 1:1 대화</b>에서\n<b>.숫자맞추기 배민쿠폰 1만원 정답 237</b>")


async def handle(msg, user, cmd, bot) -> bool:
    m = re.fullmatch(r"(숫자\s*맞추기|숫자\s*맞히기|숫자\s*퀴즈|숫자\s*게임|숫자\s*그만|숫자\s*중지)\s*(.*)", cmd.strip())
    if not m:
        return False
    w, rest, home = "".join(m[1].split()), m[2].strip(), msg.chat_id == GROUP
    if user.id != OWNER:
        if home:
            await G.say(msg, "🔢 숫자 맞추기는 방장이 시작해요. 시작되면 채팅으로 숫자를 쳐 주세요!")
        return home
    d = _get(GROUP)
    if w in ("숫자그만", "숫자중지"):
        _put(GROUP, None)
        await G.say(msg, ("🛑 숫자 맞추기를 멈췄어요." + (f" 정답은 <b>{d['ans']}</b> 이었어요." if d["phase"] == "ask" else "")) if d else "🔢 지금 하는 숫자 맞추기가 없어요.")
        return True
    if d:
        await G.say(msg, "⏳ 지금 숫자 맞추기가 진행 중이에요. 멈추려면 <b>.숫자그만</b>")
        return True
    own = re.search(r"정답\s*(\d{1,3})", rest)
    if own:
        rest = (rest[:own.start()] + rest[own.end():]).strip()
        if home:  # 정답이 방에 보였으니 못 씀
            try:
                await msg.delete()
            except Exception:
                pass
            await bot.send_message(GROUP, G.prem_fn("🤫 정답을 직접 정할 때는 보이지 않게 <b>봇 1:1 대화</b>에서 해 주세요."), parse_mode="HTML")
            return True
    k = re.search(r"(\d{1,2})\s*(?:명|문제|번)$", rest)
    rest = " ".join((rest[:k.start()] if k else rest).split())
    gift = rest[:30] if quiz.gift_like(rest) else ""
    rounds = int(k[1]) if k else 3 if gift else 1  # 쿠폰은 따로 안 적으면 3명
    prize = 0 if gift else G.parse_amount("".join(rest.split()), 0) if rest else None
    num = int(own[1]) if own else 0
    if (not gift and (not prize or prize > 10 * 10**8)) or not 1 <= rounds <= 10 or (own and not 1 <= num <= TOP):
        await G.say(msg, HOW)
        return True
    await _ask(bot, GROUP, {"prize": prize, "gift": gift, "rounds": rounds, "no": 0, "own": num, "top": TOP, "won": [], "names": [], "phase": "gap", "at": 0})
    if not home:
        await G.say(msg, "✅ 방에서 숫자 맞추기를 시작했어요." + (f" 정답 <b>{num}</b>" if num else ""))
    return True
