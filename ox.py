"""서바이벌 OX 퀴즈: 방장이 .OX → 참가 버튼으로 명단 받기 → 방장이 1:1 로 첫 문제를 보내면 참가 마감 → 명단에 있는 사람만 버튼으로 O/X → 틀리면 탈락 → 마지막 한 명이 상품을 가짐. 상태는 DB 에 있어 재시작돼도 이어짐."""
import asyncio
import html
import io
import json
import logging
import random
import re
import time

from PIL import Image, ImageDraw, ImageFilter
from telegram import InlineKeyboardButton, InlineKeyboardMarkup

import games as G

log = logging.getLogger("jejubot")
OWNER = GROUP = 0
PRIZE = 10 * 10**4
ASK, GAP, IDLE = 60, 7, 24 * 3600   # 고르는 시간, 다음 문제까지, 문제가 없으면 저절로 끝나는 시간 (초)
TIME = f"{ASK // 60}분" if ASK % 60 == 0 else f"{ASK}초"
# 방장이 1:1 에서 '랜덤' 이라고 보내면 나가는 문제
# 어려운 정도 | 정답 | 문제 | 풀이
BANK = [(int(a), b == "O", q, w) for a, b, q, w in (ln.split("|") for ln in """
1|O|한라산은 남한에서 가장 높은 산이다|높이 1,947m로 남한에서 가장 높아요
1|O|제주도는 우리나라에서 가장 큰 섬이다|두 번째로 큰 섬은 거제도예요
1|X|한라산은 백두산보다 높다|백두산은 2,744m, 한라산은 1,947m예요
1|O|문어의 다리는 8개다|오징어는 10개예요
1|X|오징어의 다리는 8개다|긴 촉완 2개까지 모두 10개예요
1|X|거미는 곤충이다|곤충은 다리가 6개, 거미는 8개라 거미류예요
1|X|야생 펭귄은 북극에 산다|야생 펭귄은 주로 남반구에 살아요
1|X|1년 중 낮이 가장 긴 날은 동지다|낮이 가장 긴 날은 하지예요
1|O|땅콩은 땅속에서 여문다|꽃이 진 뒤 씨방 자루가 땅속으로 들어가 여물어요
1|X|돌고래는 물고기다|새끼에게 젖을 먹이는 포유류예요
1|X|박쥐는 새다|날 수 있는 포유류예요
1|O|달에서 몸무게를 재면 지구보다 가볍다|달의 중력은 지구의 약 6분의 1이에요
1|O|태양계에서 가장 큰 행성은 목성이다|지름이 지구의 약 11배예요
1|O|세계에서 가장 작은 나라는 바티칸이다|넓이가 약 0.44㎢예요
1|O|세계에서 땅이 가장 넓은 나라는 러시아다|두 번째는 캐나다예요
1|O|세계에서 가장 넓은 바다는 태평양이다|두 번째는 대서양이에요
1|O|100원 동전의 인물은 이순신 장군이다|50원에는 벼 이삭이 있어요
1|X|만원 지폐의 인물은 율곡 이이다|만원은 세종대왕, 이이는 오천원이에요
1|O|오만원 지폐의 인물은 신사임당이다|율곡 이이의 어머니예요
1|O|첨성대는 신라 시대에 만들어졌다|경주에 있어요
1|X|고려를 세운 사람은 이성계다|고려는 왕건, 조선이 이성계예요
1|X|2002년 월드컵은 한국 혼자 열었다|한국과 일본이 함께 열었어요
1|O|축구는 한 팀에 11명이 뛴다|골키퍼까지 11명이에요
1|X|농구는 한 팀에 6명이 뛴다|농구는 5명이에요
1|X|올림픽 오륜기의 고리는 6개다|다섯 대륙을 뜻하는 5개예요
1|X|소리는 빛보다 빠르다|그래서 번개가 먼저 보이고 천둥이 나중에 들려요
1|X|타조는 하늘을 날 수 있다|대신 시속 70km로 달려요
1|O|제주 삼다는 돌, 바람, 여자다|그래서 제주를 삼다도라고 불러요
1|X|돌하르방은 '돌할머니'라는 뜻이다|하르방은 할아버지예요
1|X|한라산 꼭대기의 호수는 천지다|한라산은 백록담, 천지는 백두산이에요
1|O|우리나라에서 가장 남쪽에 있는 섬은 마라도다|서귀포시에 있어요
1|O|우도라는 이름은 소를 닮아서 붙었다|소가 누워 있는 모습이라 우도예요
1|X|제주 해녀는 산소통을 메고 물질한다|산소통 없이 숨을 참고 들어가요
1|X|맥주의 주재료는 포도다|맥주는 보리, 포도는 와인이에요
1|O|블랙잭은 21에 가까운 쪽이 이긴다|21을 넘으면 져요
1|O|트럼프 카드는 조커를 빼면 52장이다|무늬 4개 × 13장이에요
1|O|우리나라 로또 번호는 1부터 45까지다|그중 6개를 맞히면 1등이에요
1|X|피사의 사탑은 스페인에 있다|이탈리아에 있어요
1|X|모나리자를 그린 사람은 피카소다|레오나르도 다빈치예요
1|O|초콜릿은 카카오로 만든다|카카오나무 열매의 씨앗이에요
1|O|1시간은 3,600초다|60분 × 60초예요
2|X|바나나는 나무에서 열린다|바나나는 나무가 아니라 커다란 풀이에요
2|O|문어의 심장은 3개다|피도 푸른색이에요
2|X|고래상어는 고래다|세상에서 가장 큰 물고기, 상어예요
2|X|태양에 가장 가까운 행성은 금성이다|가장 가까운 행성은 수성이에요
2|X|호주의 수도는 시드니다|캔버라예요
2|X|캐나다의 수도는 토론토다|오타와예요
2|X|튀르키예의 수도는 이스탄불이다|앙카라예요
2|X|브라질 사람들은 주로 스페인어를 쓴다|포르투갈어를 써요
2|X|오천원 지폐의 인물은 퇴계 이황이다|이황은 천원, 오천원은 율곡 이이예요
2|O|2002년 월드컵에서 한국은 4위를 했다|3·4위전에서 튀르키예에 졌어요
2|O|배구는 한 팀에 6명이 코트에 선다|비치발리볼은 2명이에요
2|O|골프에서 버디는 기준보다 1타 적게 친 것이다|이글은 2타 적게 친 거예요
2|O|높은 산 위에서는 물이 100도보다 낮은 온도에서 끓는다|기압이 낮아서예요
2|O|다이아몬드와 연필심은 같은 원소로 되어 있다|둘 다 탄소예요
2|X|소리는 물속보다 공기 중에서 더 빠르다|물속에서 4배쯤 더 빨라요
2|X|낙타의 혹에는 물이 들어 있다|지방이 들어 있어요
2|X|코알라는 곰의 한 종류다|캥거루처럼 주머니에 새끼를 키우는 유대류예요
2|O|사람 피를 빠는 모기는 암컷뿐이다|알을 만드는 데 피가 필요해요
2|O|해마는 수컷이 새끼를 낳는다|수컷 배의 주머니에서 알을 품어요
2|O|벌새는 뒤로도 날 수 있다|1초에 수십 번 날갯짓을 해요
2|X|제주 정낭 세 개가 다 걸려 있으면 집에 사람이 있다는 뜻이다|세 개 다 걸리면 멀리 나갔다는 뜻이에요
2|O|성산일출봉은 유네스코 세계자연유산이다|2007년에 한라산, 거문오름 용암동굴계와 함께 올랐어요
2|O|제주 해녀 문화는 유네스코 인류무형문화유산이다|2016년에 올랐어요
2|X|제주 만장굴은 석회동굴이다|용암이 흘러 생긴 용암동굴이에요
2|O|천지연폭포는 서귀포시에 있다|밤에도 볼 수 있는 폭포예요
2|O|데킬라는 용설란으로 만든다|아가베라고도 부르는 멕시코 식물이에요
2|X|위스키의 주재료는 포도다|보리나 옥수수 같은 곡물이에요
2|X|바카라에서 K는 10점이다|10, J, Q, K는 모두 0점이에요
2|O|주사위에서 마주 보는 두 면을 더하면 7이다|1과 6, 2와 5, 3과 4예요
2|O|포커에서 플러시는 스트레이트보다 높다|같은 무늬 5장이 더 나오기 어려워요
2|X|고추는 원래 우리나라에서만 자라던 식물이다|고향은 아메리카 대륙이에요
2|O|자유의 여신상은 프랑스가 미국에 준 선물이다|미국 독립 100주년을 기념한 선물이에요
2|X|피라미드는 이집트에만 있다|수단과 멕시코에도 있어요
2|X|달에서 만리장성이 맨눈으로 보인다|너무 가늘어서 보이지 않아요
2|O|0은 짝수다|2로 나누어떨어져서 짝수예요
2|X|1은 소수다|가장 작은 소수는 2예요
2|O|일본에서는 자동차가 왼쪽 길로 다닌다|운전석은 오른쪽에 있어요
2|X|미국 국기의 별은 52개다|주의 수와 같은 50개예요
2|X|지금 세계에서 인구가 가장 많은 나라는 중국이다|2023년에 인도가 앞질렀어요
2|O|판다는 곰과 동물이다|대나무를 먹지만 곰이에요
3|X|태양계에서 가장 뜨거운 행성은 수성이다|두꺼운 대기가 열을 가둔 금성이 가장 뜨거워요
3|O|금성에서는 해가 서쪽에서 뜬다|대부분의 행성과 반대로 돌아요
3|X|스위스는 유럽연합(EU) 회원국이다|유럽 한가운데 있지만 회원국이 아니에요
3|X|골프에서 이글은 기준보다 3타 적게 친 것이다|이글은 2타, 3타는 앨버트로스예요
3|O|갓난아기의 뼈는 어른보다 많다|자라면서 여러 뼈가 하나로 붙어요
3|O|북극곰의 피부는 검은색이다|털은 투명한데 빛 때문에 하얗게 보여요
3|O|기린의 목뼈 수는 사람과 같다|둘 다 7개예요
3|O|달팽이에게는 이빨이 있다|혀처럼 생긴 치설에 아주 많이 나 있어요
3|O|꿀을 모으는 일벌은 모두 암컷이다|수벌은 꿀을 모으지 않아요
3|O|상어에게는 부레가 없다|커다란 간의 기름으로 떠 있어요
3|O|와인을 증류하면 브랜디가 된다|코냑도 브랜디의 하나예요
3|X|포커에서 플러시는 풀하우스보다 높다|풀하우스가 플러시보다 높아요
3|X|감자는 식물의 뿌리다|감자는 덩이줄기, 고구마가 뿌리예요
3|X|커피콩은 콩의 한 종류다|커피나무 열매의 씨앗이에요
3|X|2100년은 윤년이다|100으로 나누어떨어지고 400으로는 안 떨어져 평년이에요
3|O|딸기의 겉에 박힌 씨 같은 것이 진짜 열매다|빨간 부분은 꽃받침이 자란 거예요
3|X|브라질의 수도는 상파울루다|브라질리아예요
3|X|에베레스트산은 네팔 땅에만 있다|네팔과 중국 국경에 걸쳐 있어요
3|O|사람의 가장 작은 뼈는 귀 안에 있다|등자뼈로 약 3mm예요
""".strip().splitlines())]


def setup(owner, group) -> None:
    global OWNER, GROUP
    OWNER, GROUP = owner, group


def _get(chat):
    r = G.db.execute("SELECT v FROM kv WHERE k=?", (f"ox:{chat}",)).fetchone()
    return json.loads(r[0]) if r else None


def _put(chat, d) -> None:
    if d:
        G.db.execute("INSERT OR REPLACE INTO kv(k, v) VALUES(?, ?)", (f"ox:{chat}", json.dumps(d, ensure_ascii=False)))
    else:
        G.db.execute("DELETE FROM kv WHERE k=?", (f"ox:{chat}",))
    G.db.commit()


def _short(n):
    import duel
    return duel.short(n)


# ---------------------------------------------------------------- 그림
def _wrap(text, f, width):
    out, cur = [], ""
    for w in text.split():
        while f.getlength(w) > width:   # 띄어쓰기 없이 긴 말
            k = max(1, int(len(w) * width / f.getlength(w)) - 1)
            out, cur, w = out + ([cur] if cur else []) + [w[:k]], "", w[k:]
        if cur and f.getlength(cur + " " + w) > width:
            out.append(cur)
            cur = w
        else:
            cur = (cur + " " + w).strip()
    return out + [cur]


def card(top, text, answer=None) -> bytes:
    """answer 가 없으면 문제, 있으면 정답 쪽만 환하게"""
    import fx
    from fx_misc import _rays
    from fx_park import _add, _glow
    from PIL import ImageChops
    S, W, H = 2, 1920, 1280
    y = Image.linear_gradient("L").resize((W, H))
    im = Image.composite(Image.new("RGB", (W, H), (26, 14, 66)), Image.new("RGB", (W, H), (104, 58, 196)), y)
    im = ImageChops.screen(im, _rays(W / S / 2, H / S * .62, .3, (190, 150, 255), .22).resize((W, H), Image.BICUBIC))
    for k, (x, c, dark) in enumerate(((W * .27, (46, 132, 255), (14, 52, 150)), (W * .73, (255, 72, 84), (146, 16, 40)))):
        on = answer is None or answer == (k == 0)
        cy, r = H * .685, 300
        if on:
            _add(im, _glow(1100, c, .75 if answer is not None else .4), x, cy)
        sh = Image.new("L", (W, H))
        ImageDraw.Draw(sh).rounded_rectangle((x - 390, cy - 330, x + 390, cy + 350), 80, fill=130)
        im.paste((8, 4, 26), (0, 0), sh.filter(ImageFilter.GaussianBlur(22)))
        d = ImageDraw.Draw(im)
        if not on:
            c, dark = (74, 68, 100), (44, 40, 66)
        d.rounded_rectangle((x - 380, cy - 320, x + 380, cy + 330), 76, fill=dark)
        d.rounded_rectangle((x - 380, cy - 330, x + 380, cy + 300), 76, fill=c, outline=(255, 226, 130) if on and answer is not None else tuple(min(255, v + 60) for v in c), width=16 if on and answer is not None else 6)
        ink = (255, 255, 255) if on else (120, 114, 146)
        cy -= 15
        for off, col in ((14, dark), (0, ink)):
            if k == 0:
                q = r - 90
                d.ellipse((x - q, cy - q + off, x + q, cy + q + off), outline=col, width=78)
            else:
                q = 158
                for s in (1, -1):
                    d.line((x - q, cy - q * s + off, x + q, cy + q * s + off), fill=col, width=80)
                    for e in (1, -1):
                        d.ellipse((x - q * e - 40, cy - q * s * e + off - 40, x - q * e + 40, cy - q * s * e + off + 40), fill=col)
        if on and answer is not None:
            d.rounded_rectangle((x - 150, cy - 372, x + 150, cy - 262), 55, fill=(255, 214, 60), outline=(120, 70, 0), width=6)
            d.text((x, cy - 316), "정답", font=fx.ko(74), fill=(74, 40, 0), anchor="mm")
    d = ImageDraw.Draw(im)
    f = fx.ko(46)
    w = f.getlength(top) + 90
    d.rounded_rectangle((W / 2 - w / 2, 26, W / 2 + w / 2, 106), 40, fill=(255, 214, 60))
    d.text((W / 2, 67), top, font=f, fill=(70, 34, 0), anchor="mm")
    size = 92
    while True:
        f = fx.ko(size)
        ls = _wrap(text, f, W - 220)
        if len(ls) <= 2 or size < 50:
            break
        size -= 4
    d.rounded_rectangle((60, 130, W - 60, 460), 56, fill=(255, 253, 246), outline=(255, 214, 60), width=8)
    for i, ln in enumerate(ls):
        d.text((W / 2, 295 + (i - (len(ls) - 1) / 2) * size * 1.28), ln, font=f, fill=(36, 22, 70), anchor="mm")
    d.text((W - 40, H - 28), "제주유흥도감", font=fx.ko(32), fill=(226, 212, 255), anchor="rm")
    b = io.BytesIO()
    im.resize((W // S, H // S), Image.LANCZOS).save(b, "JPEG", quality=91)
    return b.getvalue()


async def _photo(bot, chat, args, text, **kw):
    try:
        return await bot.send_photo(chat, io.BytesIO(await asyncio.to_thread(card, *args)), caption=G.prem_fn(text), parse_mode="HTML", **kw)
    except Exception as e:
        log.warning("ox card failed: %r", e)
        return await bot.send_message(chat, G.prem_fn(text), parse_mode="HTML", **kw)


# ---------------------------------------------------------------- 진행
def pick():
    """최근에 안 나온 봇 문제 하나 → [문제, 정답, 풀이]"""
    r = G.db.execute("SELECT v FROM kv WHERE k='ox_used'").fetchone()
    used = json.loads(r[0]) if r else []
    q = random.choice([q for q in BANK if q[2] not in used] or BANK)
    G.db.execute("INSERT OR REPLACE INTO kv(k, v) VALUES('ox_used', ?)", (json.dumps((used + [q[2]])[-(len(BANK) - 20):], ensure_ascii=False),))
    G.db.commit()
    return [q[2], q[1], q[3]]


def _gift(d):
    return html.escape(d["gift"]) or _short(d["prize"])


def _prize(rest):
    """'1경' → (금액, '') · '배민쿠폰 2만원' → (0, 글) · 너무 크면 None"""
    n = None if rest.endswith("원") else G.parse_amount("".join(rest.split()), 0)
    if n is not None and not 0 < n <= 10 * 10**8:
        return None
    return (n, "") if n else (0, rest[:30])


def _default():
    """.OX 만 쳤을 때 상품 (.OX상품 으로 정한 것)"""
    r = G.db.execute("SELECT v FROM kv WHERE k='ox_prize'").fetchone()
    return tuple(json.loads(r[0])) if r else (PRIZE, "")


def _kb(d, n=0):
    return InlineKeyboardMarkup([[InlineKeyboardButton("⭕ 맞다", callback_data=f"ox:{d['id']}:{d['no']}:1", api_kwargs={"style": "primary"}),
                                  InlineKeyboardButton("❌ 아니다", callback_data=f"ox:{d['id']}:{d['no']}:0", api_kwargs={"style": "danger"})]]
                                + ([[InlineKeyboardButton(f"✋ {n}명이 골랐어요", callback_data=f"ox:{d['id']}:{d['no']}:n")]] if n else []))


async def _tell(bot, text, **kw) -> bool:
    """방장에게 1:1"""
    try:
        await bot.send_message(OWNER, G.prem_fn(text), parse_mode="HTML", **kw)
        return True
    except Exception as e:
        log.warning("ox tell owner failed: %r", e)
        return False


def _roster(d):
    """참가 신청 글"""
    p = d["players"]
    n = [f'{i}. <a href="tg://user?id={u}">{html.escape(" ".join(v.split())[:12]) or "이름 없음"}</a>' for i, (u, v) in enumerate(p.items(), 1)]
    t = f"⭕❌ <b>서바이벌 OX 퀴즈</b>\n\n🎁 최후의 1인에게 <b>{_gift(d)}</b>\n💀 틀리거나 {TIME} 안에 안 고르면 탈락\n👑 <b>마지막 한 명이 남을 때까지!</b>\n\n"
    t += "🔒 <b>참가 마감!</b> 명단에 있는 분만 풀 수 있어요\n" if d["started"] else "👇 버튼을 누르면 참가돼요 <i>(무료 · 첫 문제가 나오면 마감)</i>\n"
    t += f"\n🙋 <b>참가자 {len(p)}명</b>\n" + ("\n".join(n[:80]) or "<i>아직 없어요. 첫 번째로 참가해 보세요!</i>") + (f"\n<i>… 외 {len(n) - 80}명</i>" if len(n) > 80 else "")
    kb = None if d["started"] else InlineKeyboardMarkup([[InlineKeyboardButton(f"🙋 참가하기 ({len(p)}명)", callback_data=f"oxj:{d['id']}", api_kwargs={"style": "success"})]])
    return t, kb


async def _show_roster(bot, chat, d) -> None:
    """참가 신청 글을 지금 명단으로 고침"""
    if not d.get("rid"):
        return
    t, kb = _roster(d)
    try:
        await bot.edit_message_text(G.prem_fn(t), chat_id=chat, message_id=d["rid"], parse_mode="HTML", reply_markup=kb)
    except Exception as e:
        if "not modified" not in str(e):
            log.warning("ox roster edit failed: %r", e)


async def _post_roster(bot, chat, d) -> None:
    """참가 신청 글을 맨 아래에 새로 올리고 예전 글은 지움"""
    old = d.get("rid")
    t, kb = _roster(d)
    m = await bot.send_message(chat, G.prem_fn(t), parse_mode="HTML", reply_markup=kb)
    now = _get(chat)
    if now and now["id"] == d["id"]:
        now["rid"] = m.message_id
        _put(chat, now)
    if old:
        try:
            await bot.delete_message(chat, old)
        except Exception:
            pass


def _got(chat):
    import winners
    return winners.got(chat)


async def _join(q) -> None:
    chat, u, d = q.message.chat_id, str(q.from_user.id), _get(q.message.chat_id)
    if not d or str(d["id"]) != q.data[4:] or d["phase"] != "join":
        await q.answer("참가 신청이 마감됐어요 ⏰")
    elif int(u) == OWNER:
        await q.answer("문제를 내는 방장은 참가할 수 없어요 🙅", show_alert=True)
    elif u in d["players"]:
        await q.answer("이미 참가하셨어요! 첫 문제를 기다려 주세요 🙌")
    elif d["gift"] and int(u) in _got(chat):
        await q.answer("오늘 이미 상품을 받으셨어요 🎁 이번엔 다른 분께 양보해 주세요!", show_alert=True)
    else:
        d["players"][u] = q.from_user.full_name[:20]
        _put(chat, d)
        await q.answer(f"{len(d['players'])}번째로 참가했어요! 🎉")


async def _ask(bot, chat, d) -> None:
    first = not d["started"]
    if first:   # 첫 문제: 참가 마감, 명단 확정 (쿠폰이면 오늘 이미 받은 사람은 뺌)
        got = _got(chat) if d["gift"] else ()
        d["players"] = {u: n for u, n in d["players"].items() if int(u) not in got} or d["players"]
        d.update(started=True, alive=dict(d["players"]), joined=len(d["players"]))
    d.update(no=d["no"] + 1, phase="ask", ans={}, shown=0, mid=0, ask=ASK, full=0, cur=d["queue"].pop(0), at=time.time() + 25)
    _put(chat, d)
    q = d["cur"]
    log.info("ox ask %s alive=%s", d["no"], len(d["alive"]))
    who = f"🙋 {'참가자' if first else '생존자'} <b>{len(d['alive'])}명</b>만 누를 수 있어요"
    if first:
        await _show_roster(bot, chat, d)
    m = await _photo(bot, chat, (f"OX 퀴즈  {d['no']}번 문제", q[0]),
                     f"⭕❌ <b>서바이벌 OX 퀴즈</b> · {d['no']}번\n\n<b>{html.escape(q[0])}</b>\n\n{who}\n🎁 최후의 1인에게 <b>{_gift(d)}</b>\n"
                     f"⏰ <b>{TIME}</b> · 모두 고르면 바로 정답 공개\n💀 틀리거나 안 누르면 탈락!", reply_markup=_kb(d))
    now = _get(chat)   # 글이 올라간 때부터 시간을 잼
    if now and now["id"] == d["id"] and now["no"] == d["no"] and now["phase"] == "ask":
        now.update(at=time.time(), mid=m.message_id)
        _put(chat, now)


def _span(d):
    """이 문제를 고르는 시간 (적혀 있지 않은 것은 3분이던 때 나간 문제)"""
    return d.get("ask", 180)


def judge(d):
    """이번 문제 채점 (기다림 없이). → (맞힌 사람, 탈락 수, 상황)  go 계속 / back 전원 부활 / win 한 명 남음"""
    was = d["alive"]
    ok = {u: n for u, n in was.items() if u in d["ans"] and d["ans"][u][1] == d["cur"][1]}
    if not ok:
        return ok, 0, "back"
    d["alive"] = ok
    return ok, len(was) - len(ok), "win" if len(ok) == 1 else "go"


def _names(p, k=20):
    n = [f'<a href="tg://user?id={u}">{html.escape(" ".join(v.split())[:12]) or "이름 없음"}</a>' for u, v in p.items()]
    return ", ".join(n[:k]) + (f" 외 {len(n) - k}명" if len(n) > k else "")


def _award(chat, d) -> str:
    """남은 사람에게 상품. 포인트는 여기서 지급 (commit 은 부르는 쪽) → 우승 글"""
    n = len(d["alive"])
    each = d["prize"] // n
    if not d["gift"]:
        for u, name in d["alive"].items():
            G.db.execute("INSERT OR IGNORE INTO wallet(chat_id,user_id,name,points) VALUES(?,?,?,?)", (chat, int(u), name, G.START_POINTS))
            G.add_points(chat, int(u), each)
    else:
        import types
        import winners
        for u, name in d["alive"].items():
            winners.add(chat, types.SimpleNamespace(id=int(u), full_name=name), "OX 퀴즈", d["gift"])
    log.info("game ox end no=%s joined=%s win=%s", d["no"], d["joined"], list(d["alive"]))
    t = f"🏆 <b>{'최후의 1인!' if n == 1 else f'공동 우승 {n}명!'}</b>\n👑 {_names(d['alive'], 30)}\n🎁 "
    t += f"<b>{_gift(d)}</b> <i>(방장이 직접 드려요)</i>" if d["gift"] else f"{'한 사람당 ' if n > 1 else ''}<b>+{_short(each)}</b>"
    return t + f"\n<i>참가 {d['joined']}명 · {d['no']}문제</i>"


NEXT = "✍️ <b>다음 문제를 보내 주세요.</b>"


async def _close(bot, chat, d) -> None:
    q = d["cur"]
    ok, out, how = judge(d)
    win = _award(chat, d) if how == "win" else ""
    d.update(phase="wait", at=time.time())
    _put(chat, None if win else d)   # 지급과 마감을 한 번에 저장
    if d["mid"]:
        try:
            await bot.edit_message_reply_markup(chat_id=chat, message_id=d["mid"], reply_markup=None)
        except Exception as e:
            log.warning("ox buttons off failed: %r", e)
    t = f"정답은 <b>{'⭕ 맞다' if q[1] else '❌ 아니다'}</b>\n" + (f"💡 {html.escape(q[2])}\n" if q[2] else "") + "\n"
    if how == "back":
        t += f"😱 <b>전원 오답!</b> 남아 있던 <b>{len(d['alive'])}명 모두 부활</b>해요!\n{_names(d['alive'])}"
    elif how == "go":
        t += f"✅ 생존 <b>{len(ok)}명</b> · 💀 탈락 <b>{out}명</b>\n{_names(ok)}"
    else:
        t += win
    if not win:
        t += "\n\n<i>다음 문제를 기다려 주세요!</i>"
    await _photo(bot, chat, (f"{d['no']}번 정답", q[0], q[1]), t)
    if win:
        await _tell(bot, f"🏁 <b>OX 퀴즈 끝!</b>\n{win}")
    else:
        await _tell(bot, f"📊 {d['no']}번 끝 · 생존 <b>{len(d['alive'])}명</b>\n" + (f"📥 준비된 문제 {len(d['queue'])}개가 이어서 나가요." if d["queue"] else NEXT))


async def tick(context) -> None:
    """몇 초마다: 다음 문제 · 마감 · 고른 사람 수. 봇이 다시 켜져도 이어짐."""
    chat, bot = context.job.data, context.bot
    d = _get(chat)
    if not d:
        return
    t = time.time() - d["at"]
    if d["phase"] == "join" and not d["queue"] and len(d["players"]) != d["shown"]:   # 명단은 몇 초에 한 번만 고침
        d["shown"] = len(d["players"])
        _put(chat, d)
        await _show_roster(bot, chat, d)
        return
    if d["phase"] in ("wait", "join"):
        if d["queue"]:
            if t >= GAP or d["phase"] == "join":
                await _ask(bot, chat, d)
        elif t >= IDLE:
            _put(chat, None)
            await _tell(bot, "⌛ 문제가 오래 없어서 OX 퀴즈를 닫았어요. (상품은 나가지 않았어요)")
    elif t >= _span(d) or (d.get("full") and time.time() - d["full"] >= 3):
        await _close(bot, chat, d)
    elif not d.get("full") and d["mid"] and all(u in d["ans"] for u in d["alive"]):   # 모두 골랐으면 3초만 더 기다림
        d["full"] = time.time()
        _put(chat, d)
    elif d["mid"] and len(d["ans"]) != d["shown"] and t < _span(d) - 3:
        d["shown"] = len(d["ans"])
        _put(chat, d)
        try:
            await bot.edit_message_reply_markup(chat_id=chat, message_id=d["mid"], reply_markup=_kb(d, d["shown"]))
        except Exception as e:
            log.warning("ox count failed: %r", e)


async def on_button(update, context) -> None:
    q = update.callback_query
    if q.data.startswith("oxa:"):
        await _on_draft(q)
        return
    if q.data.startswith("oxj:"):
        await _join(q)
        return
    _, gid, no, a = q.data.split(":")
    chat, u = q.message.chat_id, str(q.from_user.id)
    d = _get(chat)
    if not d or d["id"] != int(gid) or d["no"] != int(no) or d["phase"] != "ask" or time.time() - d["at"] >= _span(d):
        await q.answer("이미 마감된 문제예요 ⏰")
        return
    if a == "n":
        await q.answer(f"지금까지 {len(d['ans'])}명이 골랐어요")
        return
    if int(u) == OWNER:
        await q.answer("문제를 낸 방장은 참가할 수 없어요 🙅", show_alert=True)
        return
    if u not in d["alive"]:
        await q.answer("탈락했거나 참가 명단에 없으세요 💀 다음 판에 도전해 주세요!", show_alert=True)
        return
    again = u in d["ans"]
    d["ans"][u] = [q.from_user.full_name[:20], a == "1"]
    _put(chat, d)
    await q.answer(f"{'⭕ 맞다' if a == '1' else '❌ 아니다'} 로 {'바꿨어요' if again else '골랐어요'}! 마감 전까지 바꿀 수 있어요")


# ---------------------------------------------------------------- 방장이 1:1 로 내는 문제
O_, X_ = "OoＯㅇ⭕", "XxＸ❌✖"


def parse_q(line):
    """'문제 O' · '문제, X, 풀이' → [문제, 정답 또는 None, 풀이]"""
    s = " ".join(line.replace("\ufe0f", "").split())
    m = re.fullmatch(f"(.+?)\\s*[,/]\\s*([{O_}{X_}])\\s*[,/]\\s*(.+)", s) or re.fullmatch(f"(.+?)(?:\\s*[,/]\\s*|\\s+)([{O_}{X_}])", s)
    if not m:
        return [s, None, ""]
    return [m[1].strip(), m[2] in O_, m[3].strip()[:120] if m.lastindex > 2 else ""]


HELP = ("1️⃣ 방에서 멤버들이 <b>참가하기</b> 버튼을 눌러요\n2️⃣ 다 모이면 <b>첫 문제를 여기(1:1)로</b> 보내 주세요. 그때 참가가 마감돼요!\n\n✍️ <b>문제 보내는 법</b>\n문제만 보내시면 정답을 버튼으로 물어봐요\n<b>한라산은 백두산보다 높다</b>\n\n정답까지 한 번에 보내셔도 돼요\n<b>한라산은 백두산보다 높다 X</b>\n"
        "<b>한라산은 백두산보다 높다, X, 백두산이 더 높아요</b>\n\n여러 줄로 보내면 차례대로 나가요\n<b>랜덤</b> 이라고 보내면 봇이 하나 내요\n\n"
        "<b>.OX마감</b>  지금 남은 사람끼리 상품 나누고 끝내기\n<b>.OX그만</b>  상품 없이 멈추기")


async def _queued(bot, d, n) -> None:
    now = d["phase"] != "ask" and len(d["queue"]) == n
    await _tell(bot, f"✅ 문제 {n}개 받았어요. " + ("곧 방에 올라가요!" if now else f"차례대로 나가요. (기다리는 문제 {len(d['queue'])}개)"))


async def on_private(msg, user, bot) -> bool:
    text = (msg.text or "").strip()
    if user.id != OWNER or not text or text[0] in "./":
        return False
    d = _get(GROUP)
    if not d:
        return False
    if d["phase"] == "join" and len(d["players"]) < 2:
        await _tell(bot, f"🙋 아직 참가자가 <b>{len(d['players'])}명</b>이에요. 2명 이상 모이면 첫 문제를 보내 주세요.\n<i>방에서 <b>.OX</b> 를 치면 참가 신청 글을 맨 아래로 다시 올려요.</i>")
        return True
    if text in ("랜덤", "봇", "자동"):
        d["queue"].append(pick())
        _put(GROUP, d)
        await _queued(bot, d, 1)
        return True
    qs = [parse_q(x) for x in text.splitlines() if x.strip()]
    if any(not 2 <= len(q[0]) <= 60 for q in qs):
        await _tell(bot, "⚠️ 문제는 한 줄에 2~60글자로 적어 주세요.")
        return True
    if len(qs) > 1 and any(q[1] is None for q in qs):
        await _tell(bot, "⚠️ 여러 문제를 한 번에 보낼 때는 줄마다 끝에 <b>O</b> 나 <b>X</b> 를 붙여 주세요.\n정답이 없는 줄: " + html.escape(next(q[0] for q in qs if q[1] is None)))
        return True
    if qs[0][1] is None:   # 정답을 버튼으로 물어봄
        d["draft"] = qs[0][0]
        _put(GROUP, d)
        await _tell(bot, f"❓ <b>{html.escape(qs[0][0])}</b>\n\n정답이 뭐예요? <i>누르면 방에 문제가 나가요.</i>" + (f"\n🔒 첫 문제라서 참가가 마감돼요 (지금 <b>{len(d['players'])}명</b>)" if d["phase"] == "join" else ""), reply_markup=InlineKeyboardMarkup([[
            InlineKeyboardButton("⭕ 맞다", callback_data="oxa:1", api_kwargs={"style": "primary"}), InlineKeyboardButton("❌ 아니다", callback_data="oxa:0", api_kwargs={"style": "danger"})],
            [InlineKeyboardButton("🗑 안 낼래요", callback_data="oxa:n")]]))
        return True
    d["queue"] += qs
    _put(GROUP, d)
    await _queued(bot, d, len(qs))
    return True


async def _on_draft(q) -> None:
    d = _get(GROUP)
    if q.from_user.id != OWNER or not d or not d.get("draft") or d["draft"] not in (q.message.text or ""):
        await q.answer("이미 지나간 문제예요")
        return
    text, a = d.pop("draft"), q.data[4:]
    if a != "n":
        d["queue"].append([text, a == "1", ""])
    _put(GROUP, d)
    await q.answer("문제를 버렸어요" if a == "n" else "방에 문제를 낼게요!")
    try:
        await q.message.edit_text(G.prem_fn(f"🗑 버린 문제: {html.escape(text)}" if a == "n" else f"✅ <b>{html.escape(text)}</b>\n정답 {'⭕ 맞다' if a == '1' else '❌ 아니다'} · " + ("곧 방에 올라가요!" if d["phase"] != "ask" and len(d["queue"]) == 1 else "차례가 되면 나가요.")), parse_mode="HTML")
    except Exception as e:
        log.warning("ox draft edit failed: %r", e)


async def resume(msg, bot) -> None:
    """방금 마감한 OX 를 되돌림: 그때 한꺼번에 당첨 처리된 사람들을 생존자로 놓고 다음 문제부터"""
    if _get(GROUP):
        await G.say(msg, "⏳ 지금 하는 OX 퀴즈가 있어요.")
        return
    last = G.db.execute("SELECT MAX(ts) FROM winners WHERE chat_id=? AND what='OX 퀴즈'", (GROUP,)).fetchone()[0] or 0
    rows = G.db.execute("SELECT id, user_id, name, gift FROM winners WHERE chat_id=? AND what='OX 퀴즈' AND ts>=? ORDER BY id", (GROUP, last - 5)).fetchall()
    if len(rows) < 2 or time.time() - last > 3 * 3600:
        await G.say(msg, "🤔 이어서 할 OX 퀴즈가 없어요. <b>.OX</b> 로 새로 시작해 주세요.")
        return
    alive = {str(u): n for _, u, n, _ in rows}
    for i, *_ in rows:
        G.db.execute("DELETE FROM winners WHERE id=?", (i,))
    _put(GROUP, {"id": int(time.time()), "prize": 0, "gift": rows[0][3], "no": 1, "queue": [], "cur": None, "alive": alive, "joined": len(alive), "started": True,
                 "players": dict(alive), "shown": 0, "rid": 0, "phase": "wait", "at": time.time(), "mid": 0, "ans": {}})   # _put 이 같이 저장
    log.info("ox resume alive=%s", len(alive))
    await bot.send_message(GROUP, G.prem_fn(f"⭕❌ <b>OX 퀴즈, 이어서 할게요!</b>\n\n앞의 마감은 취소됐고 아직 우승자는 없어요.\n🙋 <b>생존자 {len(alive)}명</b>\n{_names(alive, 60)}\n\n🎁 최후의 1인에게 <b>{html.escape(rows[0][3])}</b>\n<i>곧 다음 문제가 나가요!</i>"), parse_mode="HTML")
    await _tell(bot, f"✅ 생존자 <b>{len(alive)}명</b>으로 이어가요. 당첨 기록은 취소했어요.\n" + NEXT)


async def handle(msg, user, cmd, bot) -> bool:
    d, t = _get(GROUP), cmd.split()
    c = "".join(t).lower()
    if d and c in ("퀴즈그만", "퀴즈중지", "퀴즈끝"):
        c = "ox그만"
    if re.fullmatch(r"(?:ox|오엑스)(?:퀴즈)?(?:이어하기|이어서|이어가기|재개|마감취소)", c) and user.id == OWNER:
        await resume(msg, bot)
        return True
    m = re.fullmatch(r"(?:ox|오엑스)(?:퀴즈)?(그만|중지|취소|마감|끝|상품)?", c)
    rest = ""
    if not m:
        k = re.fullmatch(r"(?:ox|오엑스)(?:\s*퀴즈)?(?:\s+|(?=상품\s))(.+)", " ".join(t), re.I)
        if not k:
            return False
        rest = k[1]
    home = msg.chat_id == GROUP
    if user.id != OWNER:
        if home:
            await G.say(msg, "⭕❌ OX 퀴즈는 방장이 시작해요. 문제가 나오면 버튼을 눌러 참가해 주세요!")
        return home
    act = m[1] if m else None
    k = re.fullmatch(r"(?:ox|오엑스)(?:\s*퀴즈)?\s*상품(?:\s+(.+))?", " ".join(t), re.I)
    if k:   # 상품 바꾸기: 열려 있는 퀴즈와 다음부터 모두
        p = _prize(k[1]) if k[1] else _default()
        if not p:
            await G.say(msg, "⚠️ 상금은 1,000,000,000원까지 정할 수 있어요.")
            return True
        if k[1]:
            G.db.execute("INSERT OR REPLACE INTO kv(k, v) VALUES('ox_prize', ?)", (json.dumps(p, ensure_ascii=False),))
            if d:
                d["prize"], d["gift"] = p
                _put(GROUP, d)
            G.db.commit()
        await G.say(msg, f"🎁 OX 퀴즈 최후의 1인 상품은 <b>{_gift({'prize': p[0], 'gift': p[1]})}</b>" + ("(으)로 정했어요!" if k[1] else " 이에요."))
        return True
    if act in ("마감", "끝"):
        if not d:
            await G.say(msg, "⭕❌ 지금 하는 OX 퀴즈가 없어요.")
        elif d["phase"] == "ask":
            await G.say(msg, "⏳ 지금 나온 문제가 끝난 뒤에 마감해 주세요.")
        elif not d["alive"]:
            await G.say(msg, "🙋 아직 참가자가 없어요. 멈추려면 <b>.OX그만</b>")
        elif len(d["alive"]) > 3 and time.time() - d.get("sure", 0) > 30:   # 실수로 여러 명이 한꺼번에 당첨되지 않게
            d["sure"] = time.time()
            _put(GROUP, d)
            await G.say(msg, f"⚠️ 아직 <b>{len(d['alive'])}명</b>이 남아 있어요. 지금 마감하면 <b>모두 당첨</b>돼요!\n정말 끝내려면 30초 안에 <b>.OX마감</b> 을 한 번 더, 계속하려면 1:1로 다음 문제를 보내 주세요.")
        else:
            win = _award(GROUP, d)
            _put(GROUP, None)
            await bot.send_message(GROUP, G.prem_fn(f"⭕❌ <b>서바이벌 OX 퀴즈 마감!</b>\n\n{win}"), parse_mode="HTML")
        return True
    if act:
        _put(GROUP, None)
        await G.say(msg, "🛑 OX 퀴즈를 멈췄어요. (상품은 나가지 않았어요)" if d else "⭕❌ 지금 하는 OX 퀴즈가 없어요.")
        return True
    import quiz
    if d and d["phase"] == "join" and not rest:   # 참가 신청 글을 맨 아래로
        await _post_roster(bot, GROUP, d)
        return True
    if d or quiz._get(GROUP):
        await G.say(msg, "⏳ 지금 퀴즈가 진행 중이에요. 멈추려면 <b>.퀴즈그만</b>")
        return True
    p = _prize(rest) if rest else _default()
    if not p:
        await G.say(msg, "⚠️ 상금은 1,000,000,000원까지 정할 수 있어요.")
        return True
    d = {"id": int(time.time()), "prize": p[0], "gift": p[1], "no": 0, "queue": [], "cur": None, "alive": {}, "joined": 0, "started": False, "players": {}, "shown": 0, "rid": 0, "phase": "join", "at": time.time()}
    _put(GROUP, d)
    if not await _tell(bot, f"⭕❌ <b>OX 퀴즈를 열었어요!</b> 상품 <b>{_gift(d)}</b>\n\n{HELP}"):
        _put(GROUP, None)
        await G.say(msg, "📩 봇과의 1:1 대화를 먼저 열어 주세요. 봇 프로필에서 '시작'을 누르시면 돼요.")
        return True
    log.info("ox open prize=%s", d["gift"] or d["prize"])
    await _post_roster(bot, GROUP, d)
    return True
