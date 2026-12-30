"""초성 퀴즈: 방장이 .초성퀴즈 (봇 문제) 또는 1:1 에서 .출제 정답, 힌트, 상품 (직접 낸 문제) → 먼저 맞힌 사람이 상품."""
import asyncio
import html
import io
import json
import logging
import random
import re
import time

from PIL import Image, ImageDraw

import games as G

log = logging.getLogger("jejubot")
OWNER = GROUP = 0
PRIZE = 100 * 10**12  # 문제당 기본 상금 100조
HINT1, HINT2, LIMIT, GAP = 30, 60, 100, 7  # 첫 글자 · 글자 하나 더 · 시간 끝 · 다음 문제까지 (초)
CHO = "ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ"
BANK = [(a, h) for h, names in {
    "제주 바닷가": "협재해수욕장 함덕해수욕장 이호테우해변 월정리해변 김녕해수욕장 곽지해수욕장 중문색달해변 표선해수욕장 삼양해수욕장 광치기해변",
    "제주 오름·산·숲": "한라산 백록담 새별오름 다랑쉬오름 용눈이오름 산굼부리 사려니숲길 비자림 절물자연휴양림 어승생악 물영아리오름 거문오름 산방산 송악산 곶자왈",
    "제주 명소": "성산일출봉 섭지코지 용두암 주상절리 천지연폭포 정방폭포 만장굴 외돌개 쇠소깍 오설록 카멜리아힐 에코랜드 천왕사 도깨비도로 제주목관아 관덕정 이중섭거리 한림공원 협재굴 새연교 삼성혈 용연구름다리",
    "제주 섬": "우도 마라도 가파도 비양도 추자도 차귀도 문섬",
    "제주 먹거리": "흑돼지 고기국수 갈치조림 옥돔구이 전복죽 성게미역국 몸국 보말칼국수 한치물회 자리물회 오메기떡 빙떡 한라봉 천혜향 감귤초콜릿 땅콩아이스크림 돔베고기 딱새우회 고등어회 갈치국 해물뚝배기 한라산소주 우도땅콩막걸리",
    "제주 동네·시장": "애월 서귀포 성산 중문 한림 조천 구좌 대정 노형동 연동 이도이동 탑동광장 동문시장 서귀포올레시장 누웨마루거리 칠성로",
    "제주 하면 떠오르는 것": "돌하르방 해녀 조랑말 감귤밭 유채꽃 올레길 현무암 돌담 정낭 삼다수 테우 갈옷 수국 동백꽃 억새 제주공항 설문대할망",
    "술자리": "소맥 폭탄주 건배 안주 해장국 숙취해소제 대리운전 노래방 포장마차 하이볼 막걸리 이차 막차 골든벨",
    "이 방에 있는 것": "바카라 블랙잭 사다리 번개신전 롤스로이스 에르메스 롤렉스 제우스의왕좌 올림포스산 파르테논신전 한라산분화 오늘의뉴스 다금바리",
}.items() for a in names.split()]


def setup(owner, group) -> None:
    global OWNER, GROUP
    OWNER, GROUP = owner, group


def cho(w):
    return "".join(CHO[(ord(c) - 0xAC00) // 588] if 0 <= ord(c) - 0xAC00 < 11172 else c for c in w)


def norm(s):
    return re.sub(r"[^0-9a-z가-힣]", "", (s or "").lower())


def _get(chat):
    r = G.db.execute("SELECT v FROM kv WHERE k=?", (f"quiz:{chat}",)).fetchone()
    return json.loads(r[0]) if r else None


def _put(chat, d):
    if d:
        G.db.execute("INSERT OR REPLACE INTO kv(k, v) VALUES(?, ?)", (f"quiz:{chat}", json.dumps(d, ensure_ascii=False)))
    else:
        G.db.execute("DELETE FROM kv WHERE k=?", (f"quiz:{chat}",))
    G.db.commit()


def active(chat) -> bool:
    d = _get(chat)
    return bool(d and d["phase"] == "ask")


def _short(n):
    import duel
    return duel.short(n)


def _gift(d):
    return d["gift"] or _short(d["prize"])


# ---------------------------------------------------------------- 그림
def card(letters, top, bottom, won=False) -> bytes:
    import fx
    from fx_misc import _rays
    from fx_park import _add, _glow
    W, H = 960, 640
    y = Image.linear_gradient("L").resize((W, H))
    a, b = ((255, 170, 60), (214, 72, 34)) if not won else ((70, 190, 130), (12, 88, 84))
    im = Image.composite(Image.new("RGB", (W, H), b), Image.new("RGB", (W, H), a), y)
    from PIL import ImageChops
    im = ImageChops.screen(im, _rays(W / 2, H * .5, .3, (255, 220, 140), .28))
    _add(im, _glow(900, (255, 236, 180), .35), W / 2, H / 2)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((60, 36, W - 60, 116), 40, fill=(60, 26, 14) if not won else (6, 50, 48))
    size = 42
    while fx.ko(size).getlength(top) > W - 170:
        size -= 2
    d.text((W / 2, 77), top, font=fx.ko(size), fill=(255, 240, 210), anchor="mm")
    units = sum(.45 if c == " " else 1 for c in letters)
    s = min(190, int((W - 80) / max(1, units) - 12))
    x = W / 2 - (units * (s + 12) - 12) / 2
    for c in letters:
        if c == " ":
            x += .45 * (s + 12)
            continue
        d.rounded_rectangle((x + 4, H / 2 - s * .56 + 12, x + s + 4, H / 2 + s * .56 + 12), s * .16, fill=(110, 40, 16) if not won else (4, 60, 58))
        d.rounded_rectangle((x, H / 2 - s * .56, x + s, H / 2 + s * .56), s * .16, fill=(255, 252, 242), outline=(255, 214, 120), width=max(3, s // 32))
        d.text((x + s / 2, H / 2 + s * .02), c, font=fx.ko(int(s * .72)), fill=(52, 30, 24), anchor="mm")
        x += s + 12
    size = 50
    while fx.ko(size).getlength(bottom) > W - 90:
        size -= 2
    d.text((W / 2, H - 82), bottom, font=fx.ko(size), fill=(255, 255, 255), anchor="mm", stroke_width=4, stroke_fill=(80, 30, 12) if not won else (4, 50, 48))
    d.text((W - 24, H - 20), "제주유흥도감", font=fx.ko(18), fill=(255, 240, 210), anchor="rm")
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=90)
    return buf.getvalue()


async def _photo(bot, chat, args, text, **kw):
    try:
        await bot.send_photo(chat, io.BytesIO(await asyncio.to_thread(card, *args)), caption=G.prem_fn(text), parse_mode="HTML", **kw)
    except Exception as e:
        log.warning("quiz card failed: %r", e)
        await bot.send_message(chat, G.prem_fn(text), parse_mode="HTML", **kw)


# ---------------------------------------------------------------- 진행
def _draw():
    """최근에 안 나온 문제 하나."""
    r = G.db.execute("SELECT v FROM kv WHERE k='quiz_used'").fetchone()
    used = json.loads(r[0]) if r else []
    left = [q for q in BANK if q[0] not in used] or BANK
    a, h = random.choice(left)
    used = (used + [a])[-(len(BANK) - 20):]
    G.db.execute("INSERT OR REPLACE INTO kv(k, v) VALUES('quiz_used', ?)", (json.dumps(used, ensure_ascii=False),))
    G.db.commit()
    return a, h


async def _ask(bot, chat, d) -> None:
    d.update(no=d["no"] + 1, phase="ask", stage=0, at=time.time())
    if not d["own"]:
        d["ans"], d["hint"] = _draw()
    _put(chat, d)
    log.info("quiz ask no=%s/%s", d["no"], d["rounds"])
    n = f"{d['no']}/{d['rounds']} · " if d["rounds"] > 1 else ""
    c = cho(d["ans"])
    await _photo(bot, chat, (c, f"초성 퀴즈  {n}{_gift(d)}", f"힌트: {d['hint']}" if d["hint"] else "정답을 채팅으로!"),
                 f"🧩 <b>초성 퀴즈!</b> {n}\n\n<b>{html.escape(' '.join(c))}</b>\n" + (f"💡 {html.escape(d['hint'])}\n" if d["hint"] else "")
                 + f"🎁 먼저 맞힌 사람에게 <b>{html.escape(_gift(d))}</b>\n<i>정답을 그냥 채팅으로 쳐 주세요 · {LIMIT}초</i>")
    now = _get(chat)  # 그림이 올라간 때부터 시간을 잼 (그 사이 맞혔으면 그대로 둠)
    if now and now["phase"] == "ask" and now["no"] == d["no"]:
        now["at"] = time.time()
        _put(chat, now)


def _after(chat, d):
    """이번 문제 끝. 남은 문제가 있으면 잠시 뒤 다음 문제."""
    d.update(phase="gap", at=time.time())
    _put(chat, d if d["no"] < d["rounds"] else None)


def _final(d):
    if d["rounds"] < 2:
        return ""
    top = sorted(d["score"].values(), key=lambda v: -v[1])[:5]
    return "\n\n🏁 <b>퀴즈 끝! 최종 순위</b>\n" + ("\n".join(f"{('🥇', '🥈', '🥉')[k] if k < 3 else f'{k + 1}.'} {html.escape(n)} {c}문제" for k, (n, c) in enumerate(top)) or "맞힌 사람이 없어요")


async def on_chat(msg, user) -> None:
    """정답인지 봄."""
    d = _get(msg.chat_id)
    if not d or d["phase"] != "ask" or user.is_bot:
        return
    a, said = norm(d["ans"]), norm(msg.text)
    if a not in said if len(a) > 2 else said not in (a, "정답" + a, a + "정답"):  # 두 글자 답은 우연히 섞여 맞지 않게 똑같을 때만
        return
    if (d["own"] or d.get("peek") == d["no"]) and user.id == OWNER:
        return  # 직접 낸 문제는 낸 사람이 못 맞힘
    # commit 까지 기다림(await) 없이: 한 문제에 한 명만
    u = str(user.id)
    d["score"][u] = [user.full_name[:20], d["score"].get(u, ["", 0])[1] + 1]
    last = d["no"] >= d["rounds"]
    bal = ""
    if not d["gift"]:
        G.balance(msg.chat_id, user)
        bal = f"\n💰 지갑 <b>{G.fmt(G.change(msg.chat_id, user.id, d['prize']))}</b>"
    _after(msg.chat_id, d)
    log.info("game quiz win %s no=%s prize=%s", user.id, d["no"], d["gift"] or d["prize"])
    from fx_misc import clean
    text = (f"🎉 <b>정답!</b> {G.mention(user)} 님\n✅ <b>{html.escape(d['ans'])}</b>\n🎁 <b>{html.escape(_gift(d))}</b>"
            + (" <i>(방장이 직접 드려요)</i>" if d["gift"] else " 획득!") + bal + (_final(d) if last else f"\n\n<i>잠시 뒤 다음 문제가 나와요 ({d['no'] + 1}/{d['rounds']})</i>"))
    await _photo(msg.get_bot(), msg.chat_id, (d["ans"], f"{clean(user.full_name)}님 정답!", f"+{_gift(d)}" if not d["gift"] else d["gift"], True), text, reply_to_message_id=msg.message_id)
    if d["gift"]:
        await tell(msg.get_bot(), user, "초성 퀴즈", d["gift"])


async def tell(bot, user, what, gift) -> None:
    """진짜 상품은 방장이 보내야 하니 받을 사람을 1:1 로 알려 줌."""
    at = f" @{user.username}" if getattr(user, "username", None) else ""
    try:
        await bot.send_message(OWNER, G.prem_fn(f"🎁 <b>상품 보낼 분</b>\n{what} · {G.mention(user)}{at}\n<b>{html.escape(gift)}</b>"), parse_mode="HTML")
    except Exception as e:
        log.warning("prize note failed: %r", e)


async def tick(context) -> None:
    """몇 초마다: 힌트 · 시간 끝 · 다음 문제. 봇이 다시 켜져도 이어짐."""
    chat, bot = context.job.data, context.bot
    d = _get(chat)
    if not d:
        return
    t = time.time() - d["at"]
    say = lambda s: bot.send_message(chat, G.prem_fn(s), parse_mode="HTML")
    if d["phase"] == "gap":
        if t >= GAP:
            await _ask(bot, chat, d)
        return
    a, c = d["ans"], cho(d["ans"])
    if t >= LIMIT:
        last = d["no"] >= d["rounds"]
        _after(chat, d)
        await say(f"⏰ <b>시간 끝!</b> 정답은 <b>{html.escape(a)}</b> 였어요." + (_final(d) if last else f"\n<i>잠시 뒤 다음 문제가 나와요 ({d['no'] + 1}/{d['rounds']})</i>"))
    elif len(a) > 2 and ((t >= HINT2 and d["stage"] < 2 and len(a) > 3) or (t >= HINT1 and d["stage"] < 1)):
        d["stage"] = 2 if t >= HINT2 else 1
        _put(chat, d)
        show = a[0] + c[1:-1] + (a[-1] if d["stage"] == 2 else c[-1])
        await say(f"💡 <b>힌트!</b>  <b>{html.escape(' '.join(show))}</b>\n<i>남은 시간 {int(LIMIT - t)}초</i>")


HOW = ("🧩 <b>초성 퀴즈</b>\n<b>.초성퀴즈</b>  정답을 직접 정하기 (봇이 1:1로 물어봐요)\n\n🎲 <b>봇이 대신 내기</b>\n<b>.초성퀴즈 랜덤</b>  한 문제 (상금 100조)\n"
       "<b>.초성퀴즈 1경 5문제</b>  상금과 문제 수 정하기 (10문제까지)\n<b>.초성퀴즈 배민쿠폰 5천원 5문제</b>  맞힌 문제마다 쿠폰 한 장\n\n<b>.정답</b>  1:1로 정답 보기 · <b>.퀴즈그만</b>  멈추기")


def gift_like(s) -> bool:
    """포인트가 아니라 진짜 상품인지."""
    return bool(re.search(r"쿠폰|배민|기프티콘|상품권|교환권|커피|치킨|[\d천만]원$", s or ""))


def _new(prize=PRIZE, gift="", rounds=1, own=False, ans="", hint=""):
    return {"prize": prize, "gift": gift, "rounds": rounds, "no": 0, "own": own, "ans": ans, "hint": hint, "score": {}, "phase": "gap", "stage": 0, "at": 0}


async def _own(msg, line, bot) -> bool:
    """방장이 정한 '정답, 힌트, 상품' 으로 방에 문제를 냄."""
    p = [x.strip() for x in line.split(",", 2)]
    ans = p[0]
    if not (2 <= len(norm(ans)) <= 12 and re.fullmatch(r"[가-힣0-9A-Za-z ]+", ans) and cho(ans) != ans):
        await G.say(msg, "⚠️ 정답은 한글이 든 2~12글자로 적어 주세요.\n예) <b>성산일출봉</b>  또는  <b>성산일출봉, 해 뜨는 곳, 1경</b>")
        return False
    prize, gift = PRIZE, ""
    if len(p) > 2 and p[2]:
        n = None if p[2].endswith("원") else G.parse_amount("".join(p[2].split()), 0)
        prize, gift = (min(n, 100 * 10**16), "") if n else (0, p[2][:30])
    q = _new(prize, gift, 1, True, ans, p[1][:40] if len(p) > 1 else "")
    await _ask(bot, GROUP, q)
    await G.say(msg, f"✅ 방에 문제를 냈어요.\n정답 <b>{html.escape(ans)}</b> · 상품 <b>{html.escape(_gift(q))}</b>")
    return True


def _waiting(on=None):
    """정답을 기다리는 중인지 (10분)."""
    if on is None:
        r = G.db.execute("SELECT v FROM kv WHERE k='quizwait'").fetchone()
        return bool(r and time.time() - float(r[0]) < 600)
    G.db.execute("DELETE FROM kv WHERE k='quizwait'")
    if on:
        G.db.execute("INSERT INTO kv(k, v) VALUES('quizwait', ?)", (str(time.time()),))
    G.db.commit()


async def _wait(msg, bot) -> None:
    try:
        await bot.send_message(OWNER, G.prem_fn(
            "✍️ <b>초성 퀴즈 정답을 보내 주세요</b>\n\n단어만 보내셔도 돼요 (상금 100조)\n<b>성산일출봉</b>\n\n힌트와 상품도 정하려면 쉼표로\n<b>성산일출봉, 해 뜨는 곳, 1경</b>\n"
            "<b>흑돼지, 제주 고기, 배민쿠폰 1만원</b>\n\n<i>10분 안에 보내시면 바로 방에 문제가 나가요. 그만두려면 '취소'</i>"), parse_mode="HTML")
        _waiting(True)
    except Exception as e:
        log.warning("quiz ask owner failed: %r", e)
        await G.say(msg, "📩 봇과의 1:1 대화를 먼저 열어 주세요. 봇 프로필에서 '시작'을 누르시면 돼요.")


async def on_private(msg, user, bot) -> bool:
    """1:1 에서 방장이 보낸 정답."""
    text = (msg.text or "").strip()
    if user.id != OWNER or not text or text[0] in "./" or not _waiting():
        return False
    if text == "취소":
        _waiting(False)
        await G.say(msg, "↩️ 출제를 그만뒀어요.")
    elif _get(GROUP):
        await G.say(msg, "⏳ 지금 방에서 퀴즈가 진행 중이에요. 끝난 뒤 다시 보내 주세요.")
    else:
        _waiting(False)
        if not await _own(msg, text, bot):
            _waiting(True)  # 잘못 적으면 다시 받음
    return True


async def handle(msg, user, cmd, bot) -> bool:
    t = cmd.split()
    if not t:
        return False
    w = t[0]
    m = re.fullmatch(r"(초성퀴즈|초성|퀴즈|출제|퀴즈그만|퀴즈중지|퀴즈끝|정답|정답보기)", w)
    if w == "초성" and len(t) > 1 and t[1] == "퀴즈":
        w, t = "초성퀴즈", t[1:]
    elif not m:
        return False
    boss, home = user.id == OWNER, msg.chat_id == GROUP
    if not boss:
        if home and w.startswith("정답"):
            await on_chat(msg, user)  # '.정답 성산일출봉' 처럼 점을 붙여 맞힌 사람
        elif home:
            await G.say(msg, "🧩 초성 퀴즈는 방장이 시작해요. 문제가 나오면 정답을 채팅으로 쳐 주세요!")
        return home
    d = _get(GROUP)
    if w.startswith("정답"):  # 방장에게만 1:1 로
        ask = d and d["phase"] == "ask"
        if ask and not d["own"] and d.get("peek") != d["no"]:
            d["peek"] = d["no"]  # 정답을 본 문제는 방장이 맞힐 수 없음
            _put(GROUP, d)
        if home:
            try:
                await msg.delete()
            except Exception:
                pass
        await bot.send_message(OWNER, G.prem_fn(f"🤫 지금 문제의 정답은 <b>{html.escape(d['ans'])}</b> 예요.\n<i>정답을 보셨으니 이 문제는 주인님이 맞혀도 인정되지 않아요.</i>" if ask else "🧩 지금 나와 있는 문제가 없어요."), parse_mode="HTML")
        return True
    if w in ("퀴즈그만", "퀴즈중지", "퀴즈끝"):
        _put(GROUP, None)
        await G.say(msg, "🛑 퀴즈를 멈췄어요." + (f" 정답은 <b>{html.escape(d['ans'])}</b> 였어요." if d and d["phase"] == "ask" else "") if d else "🧩 지금 하는 퀴즈가 없어요.")
        return True
    if d:
        await G.say(msg, "⏳ 지금 퀴즈가 진행 중이에요. 멈추려면 <b>.퀴즈그만</b>")
        return True
    if w == "출제":
        if home:
            try:
                await msg.delete()  # 정답이 방에 남지 않게
            except Exception:
                pass
            await bot.send_message(GROUP, G.prem_fn("🤫 문제 출제는 정답이 보이지 않게 <b>봇 1:1 대화</b>에서 해 주세요."), parse_mode="HTML")
            return True
        if len(t) < 2:
            await _wait(msg, bot)
        else:
            await _own(msg, cmd.split(None, 1)[1], bot)
        return True
    if len(t) < 2:  # 정답은 방장이 정함: 1:1 로 물어봄
        await _wait(msg, bot)
        if home:
            try:
                await msg.delete()
            except Exception:
                pass
        return True
    rest, rounds = " ".join(t[1:]), 1
    rest = re.sub(r"랜덤|자동|봇", "", rest)
    rounds = 1
    rest = rest.strip()
    m = re.search(r"(\d{1,2})\s*(?:문제|개|판)", rest)
    if m:
        rounds, rest = int(m[1]), rest[:m.start()] + rest[m.end():]
    if gift_like(rest) and 1 <= rounds <= 10:  # '배민쿠폰 5천원' → 맞힌 문제마다 한 장
        await _ask(bot, GROUP, _new(0, " ".join(rest.split())[:30], rounds))
        if not home:
            await G.say(msg, "✅ 방에서 퀴즈를 시작했어요.")
        return True
    rest = "".join(rest.split())
    n = G.parse_amount(rest, 0) if rest else PRIZE
    if not n or not 1 <= rounds <= 10 or n > 100 * 10**16:
        await G.say(msg, HOW)
        return True
    await _ask(bot, GROUP, _new(n, "", rounds))
    if not home:
        await G.say(msg, "✅ 방에서 퀴즈를 시작했어요.")
    return True
