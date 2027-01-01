"""제주유흥도감 포인트 게임 (현금 아님: 방 안에서만 쓰는 재미용 포인트).

채팅창에 . 이나 / 를 붙여서 칩니다 (예: .지갑). 금액을 안 쓰면 1만.
  지갑 · 돈받기 · 부자랭킹 · 선물 금액(답장으로) · 로또
  홀/짝 금액 · 바카라 플/뱅/타이 금액 · 룰렛 빨강/검정/숫자 금액
  슬롯 금액 · 주사위 금액 · 가위/바위/보 금액
"""
import logging
_glog = logging.getLogger("jejubot")
import random
import io
import re
import time

START_POINTS = 1_000_000  # 모두 백만원으로 시작
DEFAULT_BET = 10_000
CLAIM_AMOUNT = 10_000
CLAIM_COOLDOWN = 60 * 60  # 돈받기: 1시간에 한 번
PLAY_COOLDOWN = 4.0       # 같은 사람 연속 베팅 간격(초) - 텔레그램 전송 제한 때문에

db = None
say = None
prem_fn = lambda t: t  # bot.prem (프리미엄 이모지)
mention = None
_last_play: dict = {}
_mine: dict = {}   # 사람마다 영상 만드는 줄

GAME_HELP = ("🎰 <b>제주유흥도감 포인트 게임</b>\n"
             "<i>앞에 <b>.</b> 이나 <b>/</b> 를 붙여 주세요 · 금액 안 쓰면 10,000원 · 올인 가능 · 현금 아님</i>\n\n"
             "💰 <b>.지갑</b> (남의 글에 답장하면 그 사람 지갑) · <b>.돈받기</b>(1시간마다 10,000원) · <b>.부자랭킹</b>\n"
             "🥺 <b>.구걸</b> (10분마다 · 지갑이 1억원보다 적을 때 · 방 사람들이 버튼으로 적선) · <b>.구걸왕</b>\n"
             "🍊 <b>.출석</b> (하루 한 번 상금 · 선착순·연속 보너스) · <b>.출석판</b> · <b>.출석왕</b> · <b>.출석이벤트</b>\n"
             "🧧 <b>.세배</b> (1월 1일 하루, 세뱃돈 10,000원~10,000,000원) · <b>.세뱃돈 확률</b> · <b>.세뱃돈순위</b>\n"
             "💼 <b>.월급</b> (하루 한 번, 레벨이 높을수록 많이) · <b>.월급표</b> (레벨별 직업·은행 한도·월세 혜택)\n"
             "📦 <b>.랜덤박스</b> (나무 100,000원 · 은 1,000,000원 · 황금 10,000,000원) · <b>.황금상자 10</b> · <b>.무료상자</b> (하루 한 번) · <b>.랜덤박스 확률</b>\n"
             "🏅 <b>.업적</b> (게임마다 3·5·7·10·15·20연승 메달과 상금) · <b>.연승왕</b>\n"
             "🔥 <b>.연승이벤트</b> (바카라·홀짝 연승 상금 · 연패 위로금, 매일) · 🎰 <b>.잭팟이벤트</b> (바카라·홀짝 할 때마다 1/300)\n"
             "🎊 <b>.500000 파티</b> (버튼 누른 사람끼리 똑같이 나눠 갖기)\n"
             "🎁 <b>.송금 금액</b> · <b>.선물 금액</b> (받을 사람 글에 답장)\n"
             "🏦 <b>.은행대출 100000</b> · <b>.빌려줘 100000</b> · <b>.빌려줄게 100000</b> (상대 글에 답장, 이자는 버튼) · <b>.갚기</b> · <b>.빚</b>\n"
             "🎟 <b>.로또</b> (하루 한 번 무료 · 6개 1,000,000,000원 · 5개 30,000,000원 · 4개 500,000원 · 3개 50,000원)\n\n"
             "<blockquote>🎲 .홀 10000 · .짝 10000  (x1.95)\n"
             "🃏 .플 10000 · .뱅 10000 · .타이 10000  (x2 / x1.95 / x8)\n"
             "🎱 .8 플 1000 · .8 뱅 1000 · .8 타이 · .8 플페어 · .8 뱅페어  (8바카라: 뱅커 첫 장이 항상 8 · x2.48 / x1.62 / x10 / x12 / x11)\n"
             "🐉 .드래곤 10000 · .타이거 10000 · .드타 타이 10000  (x2 / 타이 x12)\n"
             "🎴 .하이로우 10000  (다음 카드 높을까 낮을까, 맞힐수록 배수가 쌓임)\n"
             "🃏 .홀덤 100000  (여러 명이 같이 치는 텍사스 홀덤 · .홀덤방법)\n"
             "🎡 .룰렛 빨강 10000 · .룰렛 검정 · .룰렛 7  (x2 / 숫자 x36)\n"
             "🎰 .슬롯 10000  (최대 x50)\n"
             "🌊 .해녀 100000  (해녀 대박 슬롯: 당첨 길 최대 7,776개 · 연쇄 · 배수 해녀 최대 x50 · 진주 5개면 진주 모으기)\n"
             "🤿 .해녀 프리스핀 500000  (해녀 프리스핀 7번 구매 · 가격=1회 베팅의 50배 · 끝나면 꼭 진주 모으기)\n"
             "💎 .잭팟  (15칸을 다 채우면 가져가는 공동 잭팟 보기)\n"
             "🃏 .그림장 · .8 그림장  (바카라 본매·빅로드·통계)\n"
             "💥 .올인  (마지막 게임 같은 선택으로 전 재산) · .올인 플 · .올인 번개\n"
             "⚡ .번개 10000  (번개신전: 같은 그림 5~8개↑ 당첨·연쇄·번개 배수, 최대 x25,000)\n"
             "🌩 .프리스핀 10만  (번개신전 프리스핀 15회 구매 · 가격=1회 베팅의 100배 · 번개 배수 계속 쌓임)\n"
             "🎲 .주사위 10000  (봇이랑 대결 x1.95)\n"
             "✊ .가위 10000 · .바위 · .보  (x1.95)\n"
             "🏇 .경마 3 10000  (1~5번 말, x4.7)\n"
             "🂡 .블랙잭 10000  (히트·스탠드·더블·스플릿 버튼, 블랙잭 x2.5)\n"
             "🪜 .사다리 좌 10000 · 우 · 3줄 · 4줄 · 홀 · 짝  (x1.95)\n"
             "     .사다리 좌3 10000 · 좌4 · 우3 · 우4  (x3.8)</blockquote>\n"
             "⚔️ <b>.대결 100000</b> (겨룰 사람 글에 답장 · 상대가 수락하면 시작)\n"
             "┗ 종목: <b>주사위 · 카드 · 가위바위보 · 경마 · 돌림판 · 양궁 · 폭탄 · 격투 · 랜덤</b>  예) <b>.대결 양궁 100000</b>\n"
             "💬 <b>수빈아</b> 하고 부르기 – 수빈이랑 수다 (수빈이 글에 답장해도 대답해요)\n"
             "🥊 <b>.격투</b> (만화 격투! 60초 동안 다 같이 <b>.홍 100000</b> · <b>.청 100000</b> · <b>.KO 100000</b> · <b>.홍 KO 100000</b>)\n"
             "🌋 <b>.한라산</b> (채팅으로 용암을 채우면 분화, 먼저 줍는 10명이 상금!)\n"
             "👑 <b>.채팅왕</b> (하루·일주일 채팅 1등에게 상품!)\n"
             "📺 <b>오늘의 뉴스</b> (매일 밤 9시, 오늘 방에서 있었던 일)\n"
             "📋 <b>.미션</b> – 매일 미션 3개, 깰 때마다 상금 · 다 깨면 보너스\n"
             "🎁 <b>.콤프</b> – 게임하면 건 돈의 0.3~1%가 쌓여요 · <b>.콤프출금 50000</b> · <b>.콤프순위</b>\n"
             "🏪 <b>.가게</b> – 내 가게 차리기 · <b>.장사</b> 수금하고 재료 채우기 · <b>.가게순위</b>\n"
             "🛵 <b>.배달</b> – 주문이 뜨면 먼저 잡은 사람이 배달\n"
             "🥷 <b>.은행털기 100000</b> – 1분 동안 팀 모아서 금고 털기 (2명부터)\n"
             "💸 <b>.돈벼락</b> – 예고 없이 수빈이가 뿌리는 돈 줍기\n"
             "🏝 <b>.일터</b> – 제주에서 돈 벌기 (공짜, 일터마다 5분에 한 번)\n"
             "┗ 🎣 <b>.낚시</b> · 🤿 <b>.물질</b> · 🍊 <b>.귤따기</b> · 🌱 <b>.고사리</b> · 🧰 <b>.장비</b> · <b>.일꾼순위</b>\n"
             "📈 <b>.주식</b> 시세 · <b>.매수 감귤 100000</b> (금액) · <b>.매수 감귤 5</b> (주) · <b>.매도 감귤 전부</b> · <b>.내주식</b>\n"
             "\n🛍 <b>상점</b> · 포인트로 사고팔기\n"
             "<blockquote>🛍 .쇼핑  (전부 모아 보기)\n"
             "🏠 .부동산 · .분양 · .땅 · .랜드마크  (사 두면 월세)\n"
             "🌍 .우주 · .신의영역  (로켓·행성 / 그리스 신화)\n"
             "🦖 .공룡시대  (해 단위 전설의 공룡 8마리)\n"
             "🚗 .자동차 · .오토바이 · .명품관 · .가방 · .시계보석 · .요트비행기\n"
             "🛒 .구매 롤렉스 · .로켓  (이름만 쳐도 구매 화면)\n"
             "💸 .판매 · .판매 롤렉스 · .판매 전부\n"
             "💵 .월세 · .내재산 · .재산순위</blockquote>\n"
             "🎬 <b>산 물건 영상으로 보기</b>\n"
             "<blockquote>🎬 .자랑  (내 물건 이어서 보기) · .자랑 화성  (하나만)\n"
             "🚀 .발사  (로켓이 우주로)\n"
             "⚡ .신의권능  (제우스의왕좌 주인 전용 · 남의 글에 답장하면 천벌)\n"
             "🏍 .탑승  (내 것 직접 몰기, 1인칭) · .탑승 할리 · .탑승 요트 · .탑승 비행기 · .탑승 랩터\n"
             "🦖 .포효  (티라노 주인 전용 · 답장하면 그 사람을 꿀꺽)\n"
             "🚗 .주차  (내 차고) · 🛥 .정박  (요트·크루즈·항공모함) · ✈️ .격납고  (비행기·헬기·전투기)</blockquote>")


def setup(_db, _say, _mention, _prem=None) -> None:
    global db, say, mention, prem_fn
    db, say, mention = _db, _say, _mention
    if _prem:
        prem_fn = _prem
    db.executescript("""
    CREATE TABLE IF NOT EXISTS wallet(
      chat_id INTEGER, user_id INTEGER, name TEXT, points INTEGER,
      last_claim REAL DEFAULT 0, last_lotto TEXT, PRIMARY KEY(chat_id, user_id));
    CREATE TABLE IF NOT EXISTS fishing(chat_id INTEGER, user_id INTEGER, last REAL, caught INTEGER DEFAULT 0,
      best TEXT, best_pts INTEGER DEFAULT 0, PRIMARY KEY(chat_id, user_id));
    CREATE TABLE IF NOT EXISTS stocks(name TEXT PRIMARY KEY, price INTEGER, prev INTEGER, updated REAL);
    CREATE TABLE IF NOT EXISTS holdings(chat_id INTEGER, user_id INTEGER, name TEXT, qty INTEGER, cost INTEGER,
      PRIMARY KEY(chat_id, user_id, name));
    """)
    for name, price in STOCK_START.items():
        db.execute("INSERT OR IGNORE INTO stocks VALUES(?,?,?,?)", (name, price, price, time.time()))
    db.commit()
    import wins
    wins.setup()


# ---------------------------------------------------------------- 영상 붙이기
async def clip(msg, key, fn, args, text, pending=None, reveal=0.0, **kw) -> None:
    """영상 + 글. key 가 같으면 전에 올린 영상을 다시 씀. pending 이 있으면 결과 장면까지 글을 숨김. 실패하면 글만 보냄."""
    import asyncio, shop
    from fast import Fast
    plan = (fn, args, key)
    at = None if shop._parked.get(key) else Fast(msg, pending or text, **kw)  # 전에 만든 영상이면 바로 보냄
    try:
        media = await shop.busy(lambda _m: shop._make(plan))(msg)
        m = await (at or msg).reply_animation(io.BytesIO(media) if isinstance(media, bytes) else media, filename="clip.mp4", width=960, height=640,
                                      caption=prem_fn(pending or text), parse_mode="HTML", **kw)
    except Exception as e:
        shop._parked.pop(key, None)
        _glog.warning("clip failed: %r", e)
        await (at.fail(text, **kw) if at else say(msg, text, **kw))
        return
    if getattr(m, "animation", None):
        shop._parked[key] = m.animation.file_id
    if pending:
        _reveal_save(m.chat_id, m.message_id, text, time.time() + reveal + REVEAL_LAG)
        asyncio.ensure_future(_reveal_caption(m, text, reveal))


# ---------------------------------------------------------------- 지갑
def balance(chat_id: int, user) -> int:
    db.execute("INSERT OR IGNORE INTO wallet(chat_id,user_id,name,points) VALUES(?,?,?,?)",
               (chat_id, user.id, user.full_name, START_POINTS))
    db.execute("UPDATE wallet SET name=? WHERE chat_id=? AND user_id=?", (user.full_name, chat_id, user.id))
    db.commit()
    return db.execute("SELECT points FROM wallet WHERE chat_id=? AND user_id=?", (chat_id, user.id)).fetchone()[0]


WALLET_MAX = 9999 * 10**12  # 9,999조 (1조 이벤트가 있어서 그보다 넉넉히)


def add_points(chat_id: int, user_id: int, delta: int) -> None:
    """지갑에 더하기·빼기 (commit 은 부르는 쪽에서). 상한에서 멈춤. 계산은 파이썬에서 (해 단위는 SQL 로 못 더함)."""
    r = db.execute("SELECT points FROM wallet WHERE chat_id=? AND user_id=?", (chat_id, user_id)).fetchone()
    if r:
        now = min(WALLET_MAX, int(r[0] or 0) + int(delta))
        db.execute("UPDATE wallet SET points=? WHERE chat_id=? AND user_id=?", (now, chat_id, user_id))
        if delta > 0 and now >= 10**12:
            try:
                import jo
                jo.check(chat_id, user_id, now)
            except Exception as e:  # 이벤트가 잘못돼도 돈은 그대로
                logging.getLogger("jejubot").warning("jo check failed: %r", e)


def change(chat_id: int, user_id: int, delta: int) -> int:
    add_points(chat_id, user_id, delta)
    db.commit()
    return db.execute("SELECT points FROM wallet WHERE chat_id=? AND user_id=?", (chat_id, user_id)).fetchone()[0]


HAE = 10**20


def fmt(n: int) -> str:
    """금액은 어디서나 숫자 그대로: 1000000 → '1,000,000원'"""
    return f"{int(n):,}원"


UNIT_BIG = {"조": 10**12, "억": 10**8, "만": 10**4}
UNIT_SMALL = {"천": 1000, "백": 100}


_last_game = {}  # (방, 사람) → (게임 함수, 선택, 이름): .올인 용


def parse_amount(tok, bal: int):
    """'1000', '1,000', '5만', '5억', '1조', '1억5천만', '올인' → 정수. 없으면 기본값, 잘못되면 None."""
    if tok is None:
        return DEFAULT_BET
    t = tok.replace(",", "").replace("P", "").replace("p", "").replace("원", "")
    if t in ("올인", "올", "all", "ALL", "전부"):
        return bal
    head = 0
    if "해" in t:
        m = re.fullmatch(r"([\d천백만]+)해(.*)", t)
        g = parse_amount(m[1], bal) if m else None
        if g is None:
            return None
        rest = parse_amount(m[2], bal) if m[2] else 0
        return None if rest is None else g * HAE + rest
    if "경" in t:
        m = re.fullmatch(r"([\d천백만]*)경(.*)", t)
        g = parse_amount(m[1] or "1", bal) if m else None
        if g is None:
            return None
        head, t = g * 10**16, m[2]
        if not t:
            return head
    if not t or not re.fullmatch(r"(\d+(조|억|만|천|백)?|(조|억|만|천|백))+", t):
        return None
    total = section = 0
    for num, unit in re.findall(r"(\d*)(조|억|만|천|백)?", t):
        if not num and not unit:
            continue
        n = int(num) if num else 0
        if not unit:
            section += n
        elif unit in UNIT_SMALL:
            section += (n or 1) * UNIT_SMALL[unit]
        else:
            total += (section + n or 1) * UNIT_BIG[unit]
            section = 0
    return head + total + section


# ---------------------------------------------------------------- 게임 판정
def g_oddeven(pick: str):
    d1, d2 = sorted((random.randint(1, 6), random.randint(1, 6)))
    s = d1 + d2
    res = "홀" if s % 2 else "짝"
    mult = 1.95 if res == pick else 0
    line = f"🎲 {d1} + {d2} = <b>{s}</b> → <b>{res}</b>"

    def video(top, footer_res, chat_id, bet, win):
        import fx_dice
        return fx_dice.oddeven_video(d1, d2, s % 2 == 1, mult > 0, top, footer_res)
    return mult, line, video


CARD_NAMES = {1: "A", 11: "J", 12: "Q", 13: "K"}


def _card():
    r = random.randint(1, 13)
    return r, CARD_NAMES.get(r, str(r)), (0 if r >= 10 else r), random.choice("♠♥♦♣")


SHOE = 60  # 한 슈의 판 수. 다 차면 그림장을 비우고 새 슈


def shoe_now(chat, table=""):
    """→ (이번 슈 그림장, 몇 번째 슈). table="8" 은 8바카라 (슈가 따로)"""
    kv = dict(db.execute("SELECT k, v FROM kv WHERE k IN (?, ?)", (f"bacroad{table}:{chat}", f"bacshoe{table}:{chat}")).fetchall())
    road, no = kv.get(f"bacroad{table}:{chat}") or "", int(kv.get(f"bacshoe{table}:{chat}") or 1)
    return ("", no + 1) if len(road) >= SHOE else (road, no)


def shoe_step(chat, key, table=""):
    """한 판 적기 → (이 판 전까지의 그림장, 몇 번째 슈). 결과가 나온 자리에서 바로 적어서 동시에 쳐도 안 빠짐."""
    road, no = shoe_now(chat, table)
    db.executemany("INSERT OR REPLACE INTO kv(k, v) VALUES(?, ?)", ((f"bacroad{table}:{chat}", road + key), (f"bacshoe{table}:{chat}", str(no))))
    db.commit()
    return road, no


async def _new_shoe(msg, road, no, wait, table="") -> None:
    """마지막 판 결과가 나온 뒤 새 슈 영상."""
    import asyncio
    try:
        import fx_bac
        vid, _ = await asyncio.gather(asyncio.to_thread(fx_bac.shoe_video, road, no, *([table] if table else [])), asyncio.sleep(wait))
        cap = (f"🃏 {'<b>8바카라</b> ' if table else ''}<b>{no}번째 슈 끝!</b> · {len(road)}판\n🔵 플 {road.count('P')} · 🔴 뱅 {road.count('B')} · 🟢 타이 {road.count('T')}\n\n"
               f"✨ <b>{no + 1}번째 슈를 시작해요.</b> 그림장도 새로 시작!")
        await msg.get_bot().send_video(msg.chat_id, io.BytesIO(vid), filename="shoe.mp4", caption=prem_fn(cap) if prem_fn else cap,
                                       parse_mode="HTML", supports_streaming=True)
        _glog.info("bac shoe %d done, new shoe", no)
    except Exception as e:
        _glog.warning("new shoe failed: %r", e)


def _bac_deal(eight=False):
    """바카라 한 판 뽑기 → (플 카드, 뱅 카드, 플 점수, 뱅 점수). eight = 뱅커 첫 장이 항상 8"""
    p = [_card(), _card()]
    b = [(8, "8", 8, random.choice("♠♥♦♣")) if eight else _card(), _card()]
    pv = sum(c[2] for c in p) % 10
    bv = sum(c[2] for c in b) % 10
    if pv < 8 and bv < 8:
        p3 = None
        if pv <= 5:
            p3 = _card()
            p.append(p3)
            pv = sum(c[2] for c in p) % 10
        if p3 is None:
            if bv <= 5:
                b.append(_card())
        else:
            t = p3[2]
            draw = (bv <= 2 or (bv == 3 and t != 8) or (bv == 4 and 2 <= t <= 7)
                    or (bv == 5 and 4 <= t <= 7) or (bv == 6 and t in (6, 7)))
            if draw:
                b.append(_card())
        bv = sum(c[2] for c in b) % 10
    return p, b, pv, bv


def g_baccarat(pick: str):
    p, b, pv, bv = _bac_deal()
    res = "플" if pv > bv else "뱅" if bv > pv else "타이"
    mult = {"플": 2, "뱅": 1.95, "타이": 8}[pick] if pick == res else 0
    if res == "타이" and pick in ("플", "뱅"):
        mult = 1  # 타이면 플·뱅은 원금 돌려줌
    name = {"플": "플레이어", "뱅": "뱅커", "타이": "타이"}
    line = (f"🔵 플레이어 [{' '.join(c[3] + c[1] for c in p)}] = <b>{pv}</b>\n"
            f"🔴 뱅커 [{' '.join(c[3] + c[1] for c in b)}] = <b>{bv}</b>\n"
            f"→ <b>{name[res]}</b> 승")
    pc, bc = [(c[1], c[3]) for c in p], [(c[1], c[3]) for c in b]
    pv_, bv_ = [c[2] for c in p], [c[2] for c in b]

    def render(top, footer_res, chat_id=0, bet=0, payout=0):  # 고급 영상 (소리·딜러·쪼기·칩·그림장)
        import farm
        road, no = render.shoe
        return farm.run("fx_bac", "baccarat_video", pc, bc, pv_, bv_, res, top, footer_res,
                                     pick=pick, bet=bet, payout=payout, road=road, shoe=(no, SHOE))
    render.key, render.shoe = {"플": "P", "뱅": "B", "타이": "T"}[res], ("", 1)
    return mult, line, render


# 8바카라: 뱅커 첫 장이 항상 8, 수수료 없음. 배당은 실제 테이블과 같음 (원금 포함: 플 2.48 · 뱅 1.62 · 타이 10 · 페어 12 / 11)
BAC8_PAY = {"플": 2.48, "뱅": 1.62, "타이": 10, "플페어": 12, "뱅페어": 11}
BAC8_NAMES = {"플레이어페어": "플페어", "뱅커페어": "뱅페어", "플페어": "플페어", "뱅페어": "뱅페어", "플레이어": "플", "플레": "플", "뱅커": "뱅", "무승부": "타이", "플": "플", "뱅": "뱅", "타이": "타이"}
_BAC8 = re.compile(r"(?:올웨이즈8?|8?웨이즈|8|팔)(?:바카라)?(" + "|".join(BAC8_NAMES) + r")((?:[\d,]|(?<=[\d,천백만])해(?!녀)|경|조|억|만|천|백)+[Pp원]?|올인|전부)?")


def g_bac8(pick: str):
    p, b, pv, bv = _bac_deal(True)
    res = "플" if pv > bv else "뱅" if bv > pv else "타이"
    pair = {"플페어": p[0][0] == p[1][0], "뱅페어": b[0][0] == b[1][0]}
    if pick in pair:
        mult = BAC8_PAY[pick] if pair[pick] else 0
    else:
        mult = BAC8_PAY[pick] if pick == res else 1 if res == "타이" else 0  # 타이면 플·뱅은 원금 돌려줌
    line = (f"🔵 플레이어 [{' '.join(c[3] + c[1] for c in p)}] = <b>{pv}</b>{' · 👯 페어!' if pair['플페어'] else ''}\n"
            f"🔴 뱅커 [{' '.join(c[3] + c[1] for c in b)}] = <b>{bv}</b>{' · 👯 페어!' if pair['뱅페어'] else ''}\n"
            f"→ <b>{ {'플': '플레이어', '뱅': '뱅커', '타이': '타이'}[res]}</b> 승")
    pc, bc, pv_, bv_ = [(c[1], c[3]) for c in p], [(c[1], c[3]) for c in b], [c[2] for c in p], [c[2] for c in b]

    def render(top, footer_res, chat_id=0, bet=0, payout=0):
        import farm
        road, no = render.shoe
        return farm.run("fx_bac", "baccarat_video", pc, bc, pv_, bv_, res, top, footer_res, pick=pick, bet=bet, payout=payout, road=road, shoe=(no, SHOE), table="8")
    render.key, render.shoe = {"플": "P", "뱅": "B", "타이": "T"}[res], ("", 1)
    return mult, line, render


DT_ALIAS = {"드래곤": "드래곤", "용": "드래곤", "타이거": "타이거", "호랑이": "타이거", "호": "타이거", "범": "타이거", "타이": "타이", "무승부": "타이", "무": "타이"}
DT_WORDS = {"드래곤타이거", "드래곤타이커", "드타", "용호", "용호전"}


def g_dragon(pick: str):
    """카드 한 장씩, 높은 쪽이 이김 (A 가 가장 낮고 K 가 가장 높음). 타이면 드래곤·타이거는 절반을 돌려받음."""
    d, t = _card(), _card()
    res = "드래곤" if d[0] > t[0] else "타이거" if t[0] > d[0] else "타이"
    mult = (12 if pick == "타이" else 2) if pick == res else .5 if res == "타이" else 0
    line = (f"🐉 드래곤 <b>{d[3]}{d[1]}</b>  vs  🐯 타이거 <b>{t[3]}{t[1]}</b>\n→ <b>{res}</b>{'' if res == '타이' else ' 승'}"
            + (" (절반 돌려받음)" if mult == .5 else ""))
    key = {"드래곤": "D", "타이거": "T", "타이": "X"}

    def render(top, footer_res, chat_id=0, bet=0, payout=0):
        import farm
        return farm.run("fx_dt", "dt_video", (d[1], d[3]), (t[1], t[3]), key[res], key[pick], bet, top, footer_res, render.road)
    render.key, render.road = key[res], ""
    return mult, line, render


def dt_step(chat, key) -> str:
    """드래곤타이거 지난 결과에 한 판 더하기 → 이 판 전까지의 결과."""
    r = db.execute("SELECT v FROM kv WHERE k=?", (f"dtroad:{chat}",)).fetchone()
    road = r[0] if r else ""
    db.execute("INSERT OR REPLACE INTO kv(k, v) VALUES(?, ?)", (f"dtroad:{chat}", (road + key)[-60:]))
    db.commit()
    return road


def g_thunder(_pick):
    import thunder
    res = thunder.spin()
    mult = res["total"]
    if res["steps"]:
        chain = len(res["steps"])
        line = (f"⚡ <b>번개신전</b> · 연쇄 {chain}번 · 당첨 x{res['base']:.2f}"
                + (f" × 번개 x{res['orb_sum']}" if res["orb_sum"] and res["base"] else "") + f"\n→ <b>x{mult:,.2f}</b>")
    else:
        line = "⚡ <b>번개신전</b> · 같은 그림 8개가 안 모였어요"

    def render(top, footer_res, chat_id=0, bet=0, payout=0):
        import farm
        return farm.run("fx_thunder", "thunder_video", res, bet, top, footer_res)
    return mult, line, render


def g_pearl(_pick):
    """해녀 대박 슬롯: 왼쪽부터 3줄 이어지면 당첨·연쇄, 배수 해녀, 진주 5개면 진주 모으기, 다 채우면 공동 잭팟."""
    import pearl
    r = pearl.spin()
    out = [f"🌊 당첨 길 <b>{r['ways']:,}개</b>"]
    if r["steps"]:
        s, n, ways, m, _p = max((w for st in r["steps"] for w in st["wins"]), key=lambda w: w[4])
        out.append(f"🐚 <b>{s} {n}줄</b> · {ways}길" + (f" · 해녀 배수 x{m}" if m > 1 else "") + (f" · <b>{len(r['steps'])}연쇄</b>" if len(r["steps"]) > 1 else "") + f" → x{r['base']:,.2f}")
    if r["bonus"]:
        n = len(r["vals"]) + sum(map(len, r["rounds"]))
        out.append(f"🦪 <b>진주 모으기</b> · 진주 {n}/{pearl.CELLS}개 → x{r['total'] - r['base']:,.1f}")
    if not r["total"]:
        out.append(f"같은 해산물이 3줄 이어지지 않았어요 (진주 {r['pearls']}개)")
    line = "\n".join(out)

    def render(top, footer_res, chat_id=0, bet=0, payout=0):
        import farm
        return farm.run("fx_pearl", "video", r, bet, render.pot, render.got, payout, top, footer_res)
    render.full, render.pot, render.got = r["full"], 0, 0
    return r["total"], line, render


def g_pearlfree(_pick):
    """해녀 무료 스핀 구매: 적은 금액이 구매 가격(= 1회 베팅의 50배)."""
    import pearl
    r = pearl.free_spins()
    n = len(r["vals"]) + sum(map(len, r["rounds"]))
    most = max(r["spins"], key=lambda q: q["base"])
    line = (f"🌊 <b>프리스핀 {pearl.FREE}번</b> · 당첨 {sum(1 for q in r['spins'] if q['steps'])}번 → x{r['base']:,.1f}"
            + (f" (제일 큰 판 x{most['base']:,.1f})" if most["base"] else "")
            + f"\n🦪 <b>진주 모으기</b> · 진주 {n}/{pearl.CELLS}개 → x{r['total'] - r['base']:,.1f}"
            + f"\n합계 1회 베팅의 <b>x{r['total']:,.1f}</b> (구매가의 x{r['total'] / pearl.BUY:,.2f})")

    def render(top, footer_res, chat_id=0, bet=0, payout=0):
        import farm
        return farm.run("fx_pearl", "video", r, bet, render.pot, render.got, payout, top.replace("베팅", "구매"), footer_res, pearl.BUY)
    render.full, render.pot, render.got = r["full"], 0, 0
    return r["total"], line, render


def g_freespin(_pick):
    """번개신전 프리스핀 구매: 적은 금액이 구매 가격(= 1회 베팅의 100배), 15회 무료 스핀."""
    import thunder
    fs = thunder.free_spins()
    mult = fs["total"] / thunder.BUY_COST
    wins = sum(1 for s in fs["spins"] if s["win"] > 0)
    line = (f"⚡ <b>번개 프리스핀 15회</b> · 당첨 {wins}번 · 번개 배수 x{fs['total_mult']}\n"
            f"→ 1회 베팅의 <b>x{fs['total']:,.1f}</b> (구매가의 x{mult:,.2f})")

    def render(top, footer_res, chat_id=0, bet=0, payout=0):
        import farm
        return farm.run("fx_thunder", "freespin_video", fs, bet / thunder.BUY_COST, top.replace("베팅", "구매"), footer_res)
    return mult, line, render


RED = {1, 3, 5, 7, 9, 12, 14, 16, 18, 19, 21, 23, 25, 27, 30, 32, 34, 36}


def g_roulette(pick: str):
    n = random.randint(0, 36)
    color = "초록" if n == 0 else "빨강" if n in RED else "검정"
    dot = {"빨강": "🔴", "검정": "⚫", "초록": "🟢"}[color]
    if pick.isdigit():
        mult = 36 if int(pick) == n else 0
    else:
        mult = 2 if pick == color else 0
    try:
        import cards
        gif = cards.roulette_gif(n)
    except Exception as e:
        import logging
        logging.getLogger("jejubot").warning("gif build failed: %r", e)
        gif = None
    return mult, f"🎡 {dot} <b>{n}</b> ({color})", gif


SLOT = ["🍒", "🍋", "🍊", "🍉", "⭐", "💎", "7️⃣"]
SLOT_W = [26, 22, 20, 14, 9, 6, 3]


def g_slot(_pick):
    r = random.choices(SLOT, SLOT_W, k=3)
    if r[0] == r[1] == r[2]:
        mult = {"7️⃣": 50, "💎": 20, "⭐": 10}.get(r[0], 5)
    elif r[0] == r[1] or r[1] == r[2] or r[0] == r[2]:
        mult = 1.5
    else:
        mult = 0
    def render(top, footer_res, chat_id=0, bet=0, payout=0):  # 고급 영상 (한 번만 돌고 결과에서 멈춤)
        import farm
        return farm.run("fx_slot", "slot_video", r, mult, top, footer_res)
    return mult, f"🎰 [ {' | '.join(r)} ]", render


def g_dice(_pick):
    me, bot = random.randint(1, 6), random.randint(1, 6)
    mult = 1.95 if me > bot else 1 if me == bot else 0
    line = f"🎲 나 <b>{me}</b> vs 수빈이 <b>{bot}</b>"

    def video(top, res, chat_id, bet, win):
        import fx_dice
        name = top.split(" · ")[0].strip() or "나"
        return fx_dice.dice_video(me, bot, name, top, res)
    return mult, line, video


RPS_BEATS = {"가위": "보", "바위": "가위", "보": "바위"}
RPS_ICON = {"가위": "✌️", "바위": "✊", "보": "🖐"}


def g_rps(pick: str):
    bot = random.choice(list(RPS_BEATS))
    mult = 1 if bot == pick else 1.95 if RPS_BEATS[pick] == bot else 0
    line = f"{RPS_ICON[pick]} 나 <b>{pick}</b> vs 수빈이 <b>{bot}</b> {RPS_ICON[bot]}"
    try:
        import cards
        txt, col = (("승리!", (200, 30, 50)) if mult > 1 else ("비김", (120, 90, 20)) if mult == 1
                    else ("패배", (60, 60, 70)))
        return mult, line, cards.rps_gif(pick, bot, txt, col)
    except Exception as e:
        import logging
        logging.getLogger("jejubot").warning("gif build failed: %r", e)
        return mult, line


HORSES = ["🐎", "🏇", "🐴", "🦄", "🐆"]


def g_horse(pick: str):
    # 1~5번 말이 무작위 속도로 달림. 결승 순서를 보여줌.
    speed = {i: random.random() for i in range(1, 6)}
    order = sorted(speed, key=speed.get, reverse=True)
    lanes = []
    for i in range(1, 6):
        pos = 10 - order.index(i) * 2
        lanes.append(f"{i}번 {'·' * pos}{HORSES[i - 1]}{' 🏁' if order[0] == i else ''}")
    mult = 4.7 if order[0] == int(pick) else 0
    try:
        import cards
        gif = cards.horse_gif(order, int(pick))
        return mult, f"🏁 순위: " + " → ".join(f"{h}번" for h in order) + f"\n→ <b>{order[0]}번 말</b> 우승!", gif
    except Exception:
        return mult, "\n".join(lanes) + f"\n→ <b>{order[0]}번 말</b> 우승!"


def g_ladder(pick: str):
    start = random.choice(["좌", "우"])
    lines = random.choice([3, 4])
    end = "짝" if (start == "좌") == (lines == 3) else "홀"  # 좌3짝 좌4홀 우3홀 우4짝
    combo = f"{start}{lines}"
    if pick in ("좌3", "좌4", "우3", "우4"):
        mult = 3.8 if pick == combo else 0
    else:
        mult = 1.95 if pick in (start, f"{lines}줄", end) else 0
    line = f"🪜 출발 <b>{start}</b> → <b>{lines}줄</b> → 도착 <b>{end}</b>"
    try:
        import cards
        return mult, line, cards.ladder_gif(start, lines, end)
    except Exception as e:
        import logging
        logging.getLogger("jejubot").warning("gif build failed: %r", e)
        return mult, line


PICK_LABEL = {"플": "플레이어", "뱅": "뱅커", "타이": "타이", "플페어": "플레이어 페어", "뱅페어": "뱅커 페어"}


def _result_word(detail: str, pick=None) -> str:
    """바카라는 '뱅커 승 · ' 처럼 결과를 앞에 붙임."""
    if pick in ("플페어", "뱅페어"):
        return f"{PICK_LABEL[pick]} · "
    m = re.search(r"→ <b>(플레이어|뱅커|타이)</b>", detail)
    return f"{m.group(1)}{' 승' if m.group(1) != '타이' else ''} · " if m else ""


# ---------------------------------------------------------------- 명령 해석
def parse(text: str):
    """(게임함수, 선택, 금액토큰, 게임이름) 또는 None."""
    t = text.split()
    if not t:
        return None
    m = _BAC8.fullmatch("".join(t))  # '.8뱅 1억' '.8 뱅 1억' '.올웨이즈 뱅 1억' '.8바카라 뱅 1억'
    if m:
        return g_bac8, BAC8_NAMES[m[1]], m[2], "8바카라"
    m = re.fullmatch(r"([가-힣]+)(\d[\d,]*(?:조|억|만|천|백)?.*)", t[0])
    if m and m.group(1) in GAME_WORDS:  # '슬롯500만' 처럼 붙여 써도 됨
        t = [m.group(1), m.group(2)] + t[1:]
    # 사다리는 '사다리' 없이 '.좌 1만', '.우4짝 500만' 처럼 써도 됨
    t[0] = BAC_ALIAS.get(t[0], t[0])  # '.플레이어 5억', '.뱅커 1만' 도 됨
    if t[0] in LADDER_ALIAS or t[0] in LADDER_PICKS:
        t = ["사다리"] + t
    w = t[0]
    if w in ("홀", "짝") and len(t) <= 2:
        return g_oddeven, w, (t[1] if len(t) > 1 else None), "홀짝"
    if w in ("플", "뱅", "타이") and len(t) <= 2:
        return g_baccarat, w, (t[1] if len(t) > 1 else None), "바카라"
    if w == "바카라" and len(t) in (2, 3):
        pick = BAC_ALIAS.get(t[1], t[1])
        if pick in ("플", "뱅", "타이"):
            return g_baccarat, pick, (t[2] if len(t) > 2 else None), "바카라"
    if w in DT_WORDS and len(t) in (2, 3) and t[1] in DT_ALIAS:
        return g_dragon, DT_ALIAS[t[1]], (t[2] if len(t) > 2 else None), "드래곤타이거"
    if w in ("드래곤", "용", "타이거", "호랑이") and len(t) <= 2:
        return g_dragon, DT_ALIAS[w], (t[1] if len(t) > 1 else None), "드래곤타이거"
    if w == "룰렛" and len(t) in (2, 3):
        pick = {"빨": "빨강", "레드": "빨강", "검": "검정", "블랙": "검정"}.get(t[1], t[1])
        if pick in ("빨강", "검정") or (pick.isdigit() and 0 <= int(pick) <= 36):
            return g_roulette, pick, (t[2] if len(t) > 2 else None), "룰렛"
    if w == "프리스핀구매" or w == "프리스핀" and len(t) == 3 and t[1] == "구매":  # 이름을 안 붙이면 번개신전
        t = ["프리스핀"] + (t[2:] if t[0] == "프리스핀" else t[1:])
        w = t[0]
    if w in FREESPIN_WORDS and len(t) <= 2:
        return g_freespin, None, (t[1] if len(t) > 1 else None), "번개 프리스핀"
    if w in THUNDER_WORDS and len(t) == 3 and t[1] in ("구매", "프리스핀", "프리"):
        return g_freespin, None, t[2], "번개 프리스핀"
    if w in THUNDER_WORDS and len(t) <= 2:
        return g_thunder, None, (t[1] if len(t) > 1 else None), "번개신전"
    m = re.fullmatch(r"(?:해녀|진주)(?:슬롯)?(?:무료스핀|무료|프리스핀|프리|구매)(?:구매)?(.*)", "".join(t)) or re.fullmatch(r"무료(?:스핀)?(?:구매)?(.*)", "".join(t)) \
        or re.fullmatch(r"(?:무료스핀|프리스핀|프리)(?:구매)?(?:해녀|진주)(?:슬롯)?(?:구매)?(.*)", "".join(t))
    if m and (not m[1] or re.fullmatch(r"(?:[\d,]|(?<=[\d,천백만])해(?!녀)|경|조|억|만|천|백)+[Pp원]?|올인|전부", m[1])):  # '.무료스핀 10억' '.해녀 무료스핀 구매 10억' '.진주구매 10억'
        return g_pearlfree, None, m[1] or None, "해녀 프리스핀"
    if w in ("해녀", "진주") and len(t) in (2, 3) and t[1] in ("슬롯", "대박"):
        t = ["해녀슬롯"] + t[2:]
        w = t[0]
    if w in PEARL_WORDS and len(t) <= 2 or w == "해녀" and len(t) == 2:  # '.해녀' 만 치면 물질(일터)
        return g_pearl, None, (t[1] if len(t) > 1 else None), "해녀 슬롯"
    if w == "슬롯" and len(t) <= 2:
        return g_slot, None, (t[1] if len(t) > 1 else None), "슬롯"
    if w == "주사위" and len(t) <= 2:
        return g_dice, None, (t[1] if len(t) > 1 else None), "주사위"
    if w in RPS_BEATS and len(t) <= 2:
        return g_rps, w, (t[1] if len(t) > 1 else None), "가위바위보"
    if w == "경마" and len(t) in (2, 3):
        pick = t[1].replace("번", "")
        if pick in ("1", "2", "3", "4", "5"):
            return g_horse, pick, (t[2] if len(t) > 2 else None), "경마"
    if w == "사다리" and len(t) in (2, 3):
        pick = LADDER_ALIAS.get(t[1], t[1])
        if pick in LADDER_PICKS or pick in ("홀", "짝"):
            return g_ladder, pick, (t[2] if len(t) > 2 else None), "사다리"
    return None


FREESPIN_WORDS = {"프리스핀", "프리", "번개구매", "프리구매", "보너스구매"}
PEARL_WORDS = {"해녀슬롯", "해녀대박", "진주", "진주슬롯"}
THUNDER_WORDS = {"번개", "번개신전", "신전", "제우스", "올림포스"}
BAC_ALIAS = {"플레이어": "플", "플레": "플", "뱅커": "뱅", "무승부": "타이", "타": "타이"}
GAME_WORDS = {"프리스핀구매", "무료스핀", "무료스핀구매", "해녀무료스핀", "해녀프리스핀", "해녀구매", "진주구매", "해녀", "해녀슬롯", "해녀대박", "진주", "진주슬롯", "드래곤", "용", "타이거", "호랑이", "하이로우", "하이로", "드래곤타이거", "드타", "용호", "프리스핀", "프리", "번개구매", "프리구매", "보너스구매", "번개", "번개신전", "신전", "제우스", "올림포스", "홀", "짝", "플", "뱅", "타이", "플레이어", "뱅커", "바카라", "룰렛", "슬롯", "주사위", "가위", "바위", "보", "경마", "사다리"}
LADDER_PICKS = {"좌", "우", "3줄", "4줄", "좌3", "좌4", "우3", "우4"}
# 좌3짝 좌4홀 우3홀 우4짝 은 조합(좌3 등)과 같은 뜻
LADDER_ALIAS = {"왼": "좌", "왼쪽": "좌", "오": "우", "오른쪽": "우", "3": "3줄", "4": "4줄",
                "좌3짝": "좌3", "좌4홀": "좌4", "우3홀": "우3", "우4짝": "우4",
                "좌삼짝": "좌3", "좌사홀": "좌4", "우삼홀": "우3", "우사짝": "우4"}


async def play(msg, user, parsed) -> None:
    fn, pick, amt_tok, name = parsed
    bal = balance(msg.chat_id, user)
    bet = parse_amount(amt_tok, bal)
    if bet is None:
        return  # 금액이 아닌 말이면 그냥 대화로 둠
    key = (msg.chat_id, user.id)
    now = time.time()
    if now - _last_play.get(key, 0) < PLAY_COOLDOWN:
        return
    _last_play[key] = now
    if bet <= 0:
        await say(msg, "💸 걸 금액이 없어요! <b>.돈받기</b>로 충전하세요.")
        return
    if bet > bal:
        await say(msg, f"💸 잔액이 부족해요. (지갑 {fmt(bal)})\n<b>.돈받기</b>로 충전하거나 금액을 줄여 보세요.")
        return
    out = fn(pick)
    mult, detail = out[0], out[1]
    media = out[2] if len(out) > 2 else None
    win = bet * round(mult * 10**6) // 10**6  # 큰 금액도 1P 까지 맞게 정수로
    if name in ("해녀 슬롯", "해녀 프리스핀"):  # 베팅의 2%가 방 잭팟에 쌓이고, 다 채운 사람이 가져감 (기다림 없이 한 번에)
        import pearl
        free = name != "해녀 슬롯"
        win, media.pot = bet * round(mult * 100) // (100 * (pearl.BUY if free else 1)), pearl.pot(db, msg.chat_id)
        media.got, left = pearl.pot_step(db, msg.chat_id, bet, media.full, pearl.FREE_POT if free else pearl.POT_MAX)
        win += media.got
        mult = win / bet
        if media.got:
            detail += f"\n🎊🎊 <b>공동 잭팟!!</b> +{fmt(media.got)}"
        detail += f"\n💎 공동 잭팟 <b>{fmt(left)}</b>"
    if name == "8바카라":
        win = bet * round(mult * 100) // 100
    new = change(msg.chat_id, user.id, win - bet)
    ended = None
    table = "8" if name == "8바카라" else ""
    if name in ("바카라", "8바카라"):
        media.shoe = shoe_step(msg.chat_id, media.key, table)
        if len(media.shoe[0]) + 1 >= SHOE:
            ended = (media.shoe[0] + media.key, media.shoe[1])
    if name == "드래곤타이거":
        media.road = dt_step(msg.chat_id, media.key)
    _glog.info("game %s %s bet=%d mult=%.3f net=%+d bal=%d", user.id, name, bet, mult, win - bet, new)
    import news9
    news9.note(msg.chat_id, user.id, "game", name, win - bet, bet=bet, even=name != "8바카라" and pick != "타이")  # 타이·페어·8바카라는 한쪽으로 쏠린 확률이라 연승·연패에서 뺌
    import wins
    if mult > 1:
        head = f"🎉 <b>승리!</b> +{fmt(win - bet)}"
    elif mult == 1:
        head = "🤝 <b>무승부</b> · 원금 돌려받음"
    else:
        head = f"💀 <b>패배</b> -{fmt(bet - win)}" + (f" (일부 당첨 {fmt(win)})" if win else "")
    pick_txt = f" · {pick}" if pick else ""
    text = f"[{name}{pick_txt} · {fmt(bet)}] {mention(user)}\n{detail}\n\n{head}\n💰 지갑 <b>{fmt(new)}</b>" + wins.line(msg.chat_id, user.id, name)
    ext, at = "gif", None
    if media:
        from fast import Fast
        # 영상과 결과를 맞추려고 처음엔 건 곳·금액만 보여 주고, 결과 장면에 맞춰 설명글을 바꿈
        where = PICK_LABEL.get(pick, pick) if pick else ""
        bet_line = f"<b>{where}</b>에 <b>{fmt(bet)}</b>" if where else f"<b>{fmt(bet)}</b> 베팅"
        pending = (f"{'🃏' if '바카라' in name else '🎰'} [{name}] {mention(user)}\n{bet_line}\n"
                   f"{'🂠 딜링 중…' if '바카라' in name else '⏳ 결과 공개 중…'}")
        at = Fast(msg, pending)
        try:
            import cards
            label = PICK_LABEL.get(pick, pick) if pick else ""
            top = f"{user.full_name[:10]} · {name}{(' ' + label) if label else ''} · 베팅 {fmt(bet)}"
            if mult > 1:
                res_txt, res_col = f"{_result_word(detail, pick)}승리  +{fmt(win - bet)}", (255, 215, 90)
            elif mult == 1:
                res_txt, res_col = f"{_result_word(detail, pick)}무승부  ±0P", (200, 200, 200)
            else:
                res_txt, res_col = f"{_result_word(detail, pick)}패배  -{fmt(bet - win)}", (255, 110, 110)
            import asyncio
            if callable(media):  # 고화질 MP4
                line = _mine.setdefault(user.id, asyncio.Semaphore(2))   # 한 사람이 연달아 눌러도 두 개까지만 동시에 → 다른 사람이 안 밀림
                async with line:
                    media = await asyncio.to_thread(media, top, (res_txt, res_col, mult > 1), msg.chat_id, bet, win)
                ext = "mp4"
            else:  # 움짤은 텔레그램이 계속 반복 재생하니, 한 번만 재생되고 결과에서 멈추는 동영상으로 바꿈
                gif = await asyncio.to_thread(cards.add_bet_footer, media, top, res_txt, res_col)
                reveal_gif = _reveal_time(gif, "gif")
                import fx, fx_bac
                media = fx_bac.Video(await asyncio.to_thread(fx.gif_to_video, gif))
                media.reveal = reveal_gif
                ext = "mp4"
        except Exception as e:
            import logging
            logging.getLogger("jejubot").warning("footer failed: %r", e)
            media = None
    if media:
        import asyncio, io
        reveal = _reveal_time(media, ext)
        from telegram.error import RetryAfter
        try:
            for attempt in range(3):  # 텔레그램 전송 제한에 걸리면 기다렸다가 다시 보냄
                try:
                    if ext == "mp4":  # 소리가 있으니 동영상으로 (애니메이션으로 보내면 소리가 지워짐)
                        sent = await at.reply_video(io.BytesIO(media), filename=f"{name}.mp4", caption=prem_fn(pending),
                                                     parse_mode="HTML", supports_streaming=True)
                    else:
                        sent = await at.reply_animation(io.BytesIO(media), filename=f"{name}.{ext}",
                                                         caption=prem_fn(pending), parse_mode="HTML")
                    _reveal_save(sent.chat_id, sent.message_id, text, time.time() + reveal + REVEAL_LAG)
                    asyncio.ensure_future(_reveal_caption(sent, text, reveal))
                    if ended:
                        asyncio.ensure_future(_new_shoe(msg, *ended, reveal + REVEAL_LAG + 3, table))
                    return
                except RetryAfter as e:
                    wait = e.retry_after.total_seconds() if hasattr(e.retry_after, "total_seconds") else e.retry_after
                    await asyncio.sleep(float(wait) + 1)
            raise RuntimeError("flood retries exhausted")
        except Exception as e:
            import logging
            logging.getLogger("jejubot").warning("gif send failed: %r", e)
    await (at.fail(text) if at else say(msg, text))
    if ended:
        import asyncio
        asyncio.ensure_future(_new_shoe(msg, *ended, 1, table))


REVEAL_LAG = 1.2  # 받아서 재생이 시작되기까지 걸리는 시간 여유(초)


def _reveal_time(media, ext) -> float:
    """영상/움짤에서 결과가 보이는 시각."""
    if ext == "mp4":
        return float(getattr(media, "reveal", 0) or 8)
    try:
        from PIL import Image
        im = Image.open(io.BytesIO(media))
        durs = []
        for i in range(getattr(im, "n_frames", 1)):
            im.seek(i)
            durs.append(im.info.get("duration", 100))
        return max(0.0, (sum(durs) - durs[-1]) / 1000)
    except Exception:
        return 3.0


def _reveal_save(chat_id, mid, text, due) -> None:
    """봇이 재시작돼도 결과 설명글로 바꿀 수 있게 저장."""
    import json
    db.execute("INSERT OR REPLACE INTO kv(k, v) VALUES(?, ?)",
               (f"reveal:{chat_id}:{mid}", json.dumps({"text": text, "due": due}, ensure_ascii=False)))
    db.commit()


def _reveal_done(chat_id, mid) -> None:
    db.execute("DELETE FROM kv WHERE k=?", (f"reveal:{chat_id}:{mid}",))
    db.commit()


async def resume_reveals(bot) -> None:
    """재시작 전에 못 바꾼 결과 설명글을 이어서 바꿈."""
    import asyncio, json
    for k, v in db.execute("SELECT k, v FROM kv WHERE k LIKE 'reveal:%'").fetchall():
        _, chat_id, mid = k.split(":")
        d = json.loads(v)

        async def run(chat_id=int(chat_id), mid=int(mid), d=d):
            await asyncio.sleep(max(0.0, d["due"] - time.time()))
            try:
                await bot.edit_message_caption(chat_id=chat_id, message_id=mid, caption=prem_fn(d["text"]),
                                               parse_mode="HTML")
            except Exception as e:
                try:  # 영상이 붙기 전에 꺼졌으면 아직 글이라 글로 바꿈
                    await bot.edit_message_text(prem_fn(d["text"]), chat_id=chat_id, message_id=mid, parse_mode="HTML")
                except Exception:
                    _glog.warning("resume reveal %s failed: %r", mid, e)
            _reveal_done(chat_id, mid)
        asyncio.ensure_future(run())


async def _reveal_caption(sent, text, delay) -> None:
    import asyncio
    await asyncio.sleep(delay + REVEAL_LAG)
    for _ in range(3):
        try:
            await sent.edit_caption(prem_fn(text), parse_mode="HTML")
            _reveal_done(sent.chat_id, sent.message_id)
            return
        except Exception as e:
            from telegram.error import RetryAfter
            if isinstance(e, RetryAfter):
                wait = e.retry_after.total_seconds() if hasattr(e.retry_after, "total_seconds") else e.retry_after
                await asyncio.sleep(float(wait) + 1)
                continue
            import logging
            logging.getLogger("jejubot").warning("reveal caption failed: %r", e)
            _reveal_done(sent.chat_id, sent.message_id)
            return


async def do_wallet(msg, user) -> None:
    r = msg.reply_to_message
    if r and r.from_user and not r.from_user.is_bot and r.from_user.id != user.id:  # 답장하면 그 사람 지갑
        user = r.from_user
    bal = balance(msg.chat_id, user)
    import comp
    await say(msg, f"💰 {mention(user)} 님 지갑: <b>{fmt(bal)}</b>{comp.line(msg.chat_id, user.id)}\n<i>'.게임' 치면 게임 목록이 나와요</i>")


async def do_claim(msg, user) -> None:
    balance(msg.chat_id, user)
    last = db.execute("SELECT last_claim FROM wallet WHERE chat_id=? AND user_id=?",
                      (msg.chat_id, user.id)).fetchone()[0] or 0
    left = CLAIM_COOLDOWN - (time.time() - last)
    if left > 0:
        await say(msg, f"⏳ 다음 돈받기까지 <b>{int(left // 60) + 1}분</b> 남았어요.")
        return
    db.execute("UPDATE wallet SET last_claim=? WHERE chat_id=? AND user_id=?", (time.time(), msg.chat_id, user.id))
    new = change(msg.chat_id, user.id, CLAIM_AMOUNT)
    import fx_misc
    who = fx_misc.clean(user.full_name)
    await clip(msg, ("claim", who), fx_misc.money, (f"{who}님 돈받기", CLAIM_AMOUNT, "1시간 뒤에 또 받아요"),
               f"💵 {mention(user)} 님 <b>+{fmt(CLAIM_AMOUNT)}</b> 지급!\n💰 지갑 <b>{fmt(new)}</b>")


async def do_rich(msg, user) -> None:
    rows = db.execute("SELECT name, points FROM wallet WHERE chat_id=? ORDER BY points DESC LIMIT 10",
                      (msg.chat_id,)).fetchall()
    if not rows:
        await say(msg, "아직 게임한 사람이 없어요! '.게임'을 쳐 보세요 🎰")
        return
    medal = ["🥇", "🥈", "🥉"] + ["🏅"] * 7
    import html
    lines = [f"{medal[i]} {html.escape(n or '?')} · <b>{fmt(p)}</b>" for i, (n, p) in enumerate(rows)]
    import fx_misc, shop
    top = tuple((fx_misc.clean(n), fmt(p)) for n, p in rows[:3])
    await clip(msg, ("rich3d", top), fx_misc.podium, ("부자 랭킹", top), "💰 <b>부자 랭킹 TOP 10</b>\n" + "\n".join(lines))


LOTTO = {6: 10 * 10**8, 5: 3000 * 10**4, 4: 50 * 10**4, 3: 5 * 10**4}


async def do_lotto(msg, user) -> None:
    import datetime as dt
    balance(msg.chat_id, user)
    today = dt.date.today().isoformat()
    last = db.execute("SELECT last_lotto FROM wallet WHERE chat_id=? AND user_id=?",
                      (msg.chat_id, user.id)).fetchone()[0]
    if last == today:
        await say(msg, "🎟 로또는 하루 한 번! 내일 다시 도전하세요 🌙")
        return
    db.execute("UPDATE wallet SET last_lotto=? WHERE chat_id=? AND user_id=?", (today, msg.chat_id, user.id))
    mine = sorted(random.sample(range(1, 46), 6))
    draw = set(random.sample(range(1, 46), 6))
    hit = len(draw & set(mine))
    prize = LOTTO.get(hit, 0)
    new = change(msg.chat_id, user.id, prize)
    nums = " ".join(f"<b>{n}</b>" if n in draw else str(n) for n in mine)
    res = f"🎉 <b>{hit}개 적중! +{fmt(prize)}</b>" if prize else f"😢 {hit}개 적중 · 꽝"
    import fx_misc
    await clip(msg, ("lotto", msg.chat_id, user.id, today), fx_misc.lotto, (f"{fx_misc.clean(user.full_name)}님의 로또", mine, sorted(draw), prize),
               f"🎟 <b>오늘의 로또</b> {mention(user)}\n내 번호: {nums}\n당첨 번호: {' '.join(map(str, sorted(draw)))}\n\n"
               f"{res}\n💰 지갑 <b>{fmt(new)}</b>",
               pending=f"🎟 <b>오늘의 로또</b> {mention(user)}\n내 번호: {' '.join(map(str, mine))}\n⏳ 추첨 중…", reveal=fx_misc.LOTTO_REVEAL)


async def do_gift(msg, user, amt_tok) -> None:
    target = msg.reply_to_message.from_user if msg.reply_to_message else None
    if target is None or target.is_bot or target.id == user.id:
        await say(msg, "🎁 받을 사람의 글에 <b>답장</b>으로 <b>.송금 금액</b> 을 보내 주세요.\n예) <b>.송금 100000</b> · <b>.100000 송금</b> · <b>.송금 500000</b>")
        return
    bal = balance(msg.chat_id, user)
    amt = parse_amount(amt_tok, bal)
    if not amt or amt <= 0 or amt > bal:
        await say(msg, f"💸 잔액이 부족해요. (지갑 {fmt(bal)})" if amt and amt > bal else
                  f"💸 보낼 금액을 확인해 주세요. 예) <b>.송금 100000</b> · <b>.송금 500000</b> (지갑 {fmt(bal)})")
        return
    balance(msg.chat_id, target)
    import jo
    jo.gift(msg.chat_id, user.id, target.id, amt)
    change(msg.chat_id, user.id, -amt)
    change(msg.chat_id, target.id, amt)
    import fx_misc
    a, b = fx_misc.clean(user.full_name), fx_misc.clean(target.full_name)
    await clip(msg, ("send", a, b, amt), fx_misc.send, (a, b, amt), f"🎁 {mention(user)} 님이 {mention(target)} 님에게 <b>{fmt(amt)}</b> 선물! 💝")


# ---------------------------------------------------------------- 낚시 (제주 일터, work.py)
async def do_fish(msg, user) -> None:
    import work
    await work.do(msg, user, "낚시")


# ---------------------------------------------------------------- 주식
STOCK_START = {"한라봉전자": 3200, "감귤바이오": 1200, "흑돼지푸드": 2100, "해녀수산": 700, "돌하르방건설": 350}
STOCK_STEP = 5 * 60  # 5분마다 시세가 움직임


def _tick_stocks() -> None:
    now = time.time()
    for name, price, prev, upd in db.execute("SELECT name, price, prev, updated FROM stocks").fetchall():
        steps = int((now - upd) // STOCK_STEP)
        if steps <= 0:
            continue
        p = price
        for _ in range(min(steps, 288)):
            move = random.gauss(0, 0.025)
            if random.random() < 0.03:  # 가끔 호재·악재
                move += random.choice([-1, 1]) * random.uniform(0.08, 0.2)
            move += (STOCK_START[name] - p) / STOCK_START[name] * 0.02  # 너무 멀리 가면 천천히 제자리로
            p = max(100, int(p * (1 + move)))
        db.execute("UPDATE stocks SET prev=?, price=?, updated=? WHERE name=?",
                   (price, p, upd + steps * STOCK_STEP, name))
    db.commit()


def _find_stock(word: str):
    names = [n for n in STOCK_START if n.startswith(word) or word in n]
    if not names and len(word) >= 4:  # '돌하르반건설' 처럼 한 글자쯤 틀린 이름
        import difflib
        names = difflib.get_close_matches(word, STOCK_START, 1, .75)
    return names[0] if len(names) == 1 else None


_ALL = ("올인", "전부", "다", "풀매수", "전량", "전재산")
_QTY = r"(?:[\d,]+주|(?:[\d,]|(?<=[\d,천백만])해(?!녀)|경|조|억|만|천|백)+[Pp원주]?|올인|전부|전량|전재산|절반|반|다)"
_TRADE_HELP = ("📈 이렇게 사고팔아요\n<b>.매수 감귤 100000</b>  (100000어치 사기)\n<b>.매수 감귤 5</b>  (5주 사기)\n<b>.매수 감귤 올인</b>\n"
               "<b>.매도 감귤 100000</b> · <b>.매도 감귤 절반</b> · <b>.매도 감귤 전부</b>\n<i>종목과 시세는 .주식</i>")


def parse_trade(text: str):
    """'매수 감귤 200경' '감귤 매수 올인' '감귤 200경 매수' '흑돼지 푸드 2경 매수' → (매수|매도, 종목 글자, 수량 글자|None)"""
    one = "".join(text.split())
    m = re.fullmatch(r"(?:주식)?(.*?)(풀매수|매수|매도)(.*)", one)
    if not m:
        return None
    side, rest = m[2][-2:], m[1] + m[3]
    k = re.fullmatch(f"([가-힣]+?)({_QTY})?", rest)
    if k:
        return side, k[1], k[2] or ("올인" if m[2] == "풀매수" else None)
    k = re.fullmatch(f"({_QTY})([가-힣]+)", rest)
    return (side, k[2], k[1]) if k else (side, "", None) if not rest else None


def _pct(now: int, before: int) -> str:
    if not before:
        return ""
    r = (now - before) / before * 100
    return f"🔺{r:.1f}%" if r > 0 else f"🔻{-r:.1f}%" if r < 0 else "➖0.0%"


async def do_market(msg, user) -> None:
    _tick_stocks()
    rows = db.execute("SELECT name, price, prev FROM stocks").fetchall()
    lines = [f"{'📈' if p >= pv else '📉'} {n} <b>{fmt(p)}</b> {_pct(p, pv)}" for n, p, pv in rows]
    left = STOCK_STEP - (time.time() % STOCK_STEP)
    import fx_misc
    await clip(msg, ("market", tuple(rows)), fx_misc.market, (rows,), "📊 <b>제주 증권 시세</b>\n" + "\n".join(lines) +
              f"\n\n<i>5분마다 변동 · .매수 감귤 100000 · .매수 감귤 5(주) · .매도 감귤 전부 · .내주식</i>")


async def do_trade(msg, user, side: str, word: str, qty_tok) -> None:
    _tick_stocks()
    name = _find_stock(word)
    if not name:
        await say(msg, "🤔 종목을 못 찾았어요. '.주식'을 쳐서 이름을 확인하세요.")
        return
    price, prev = db.execute("SELECT price, prev FROM stocks WHERE name=?", (name,)).fetchone()
    import fx_misc
    who = fx_misc.clean(user.full_name)
    bal = balance(msg.chat_id, user)
    row = db.execute("SELECT qty, cost FROM holdings WHERE chat_id=? AND user_id=? AND name=?",
                     (msg.chat_id, user.id, name)).fetchone()
    have, cost = (row or (0, 0))
    if side == "매도" and have <= 0:
        await say(msg, f"📭 {name} 주식이 없어요.")
        return
    tok = (qty_tok or "올인").replace(",", "")
    if tok in _ALL:
        qty = (bal // price) if side == "매수" else have
    elif tok in ("절반", "반"):
        qty = (bal // 2 // price) if side == "매수" else (have + 1) // 2
    elif tok.isdigit():  # 단위 없는 숫자는 몇 주
        qty = int(tok)
    elif tok.endswith("주"):
        qty = parse_amount(tok[:-1], 0) or 0
    else:  # '200경' 처럼 금액이면 그만큼어치
        amt = parse_amount(tok, 0) or 0
        if side == "매수" and amt > bal:
            await say(msg, f"💸 잔액이 부족해요. {fmt(amt)}어치를 사려면 {fmt(amt - bal)}가 더 필요해요. (지갑 {fmt(bal)})")
            return
        if side == "매도" and have and amt > have * price:
            await say(msg, f"📭 {name} 보유 {have:,}주, 지금 <b>{fmt(have * price)}</b>어치 있어요. 다 팔려면 <b>.매도 {word} 전부</b>")
            return
        qty = amt // price
        if qty <= 0 and (side == "매수" or have):
            await say(msg, f"🤏 금액이 1주 값보다 작아요. {name} 1주 = <b>{fmt(price)}</b>")
            return
    if qty <= 0:
        await say(msg, "💸 살 돈이 부족해요." if side == "매수" else f"📭 {name} 주식이 없어요.")
        return
    total = qty * price
    if side == "매수":
        if total > bal:
            await say(msg, f"💸 잔액 부족! {name} {qty:,}주 = {fmt(total)} (지갑 {fmt(bal)})")
            return
        if cost + total > WALLET_MAX or have + qty > WALLET_MAX:
            await say(msg, f"📦 한 종목은 산 값으로 {fmt(WALLET_MAX)}까지만 가질 수 있어요. ({name} 지금 {fmt(cost)}어치)")
            return
        change(msg.chat_id, user.id, -total)
        db.execute("INSERT OR REPLACE INTO holdings VALUES(?,?,?,?,?)", (msg.chat_id, user.id, name, have + qty, cost + total))
        db.commit()
        await clip(msg, ("trade", who, name, side, qty, price, prev), fx_misc.trade, (f"{who}님", name, side, qty, price, prev, total),
                       f"🟥 <b>매수 체결</b> {mention(user)}\n{name} {qty:,}주 × {fmt(price)} = <b>{fmt(total)}</b>\n"
                       f"💰 지갑 <b>{fmt(balance(msg.chat_id, user))}</b>")
    else:
        if qty > have:
            await say(msg, f"📭 {name} 보유 {have:,}주라서 {qty:,}주는 못 팔아요.")
            return
        if bal + total > WALLET_MAX:  # 넘는 만큼 사라지지 않게 막음
            await say(msg, f"👛 지갑은 {fmt(WALLET_MAX)}까지만 들어가요. 지금 팔면 넘쳐서 {fmt(WALLET_MAX - bal)}어치까지만 팔 수 있어요.")
            return
        buy_cost = cost * qty // have
        profit = total - buy_cost
        change(msg.chat_id, user.id, total)
        if qty == have:
            db.execute("DELETE FROM holdings WHERE chat_id=? AND user_id=? AND name=?", (msg.chat_id, user.id, name))
        else:
            db.execute("UPDATE holdings SET qty=?, cost=? WHERE chat_id=? AND user_id=? AND name=?",
                       (have - qty, cost - buy_cost, msg.chat_id, user.id, name))
        db.commit()
        pl = f"🎉 수익 +{fmt(profit)}" if profit > 0 else f"😭 손실 -{fmt(-profit)}" if profit < 0 else "본전"
        await clip(msg, ("trade", who, name, side, qty, price, prev, profit), fx_misc.trade, (f"{who}님", name, side, qty, price, prev, total, profit),
                       f"🟦 <b>매도 체결</b> {mention(user)}\n{name} {qty:,}주 × {fmt(price)} = <b>{fmt(total)}</b>\n"
                       f"{pl}\n💰 지갑 <b>{fmt(balance(msg.chat_id, user))}</b>")


def portfolio_view(chat, user):
    """내 주식 글과 팔기 버튼. 반환: (글, 버튼|None)"""
    import shop
    _tick_stocks()
    rows = db.execute("SELECT h.name, h.qty, h.cost, s.price FROM holdings h JOIN stocks s ON s.name=h.name "
                      "WHERE h.chat_id=? AND h.user_id=? AND h.qty>0", (chat, user.id)).fetchall()
    if not rows:
        return "📭 보유 주식이 없어요. '.주식'으로 시세를 보고 '.매수 감귤 100000'처럼 사 보세요!", None
    lines, tv, tc = [], 0, 0
    for n, q, c, p in rows:
        v = q * p
        tv, tc = tv + v, tc + c
        lines.append(f"• {n} {q:,}주 · 평가 <b>{fmt(v)}</b> {_pct(v, c)}")
    return (f"💼 <b>{mention(user)} 님 주식</b>\n" + "\n".join(lines) +
            f"\n\n총 평가 <b>{fmt(tv)}</b> ({_pct(tv, tc)})"), shop.stock_kb(chat, user)


async def do_portfolio(msg, user) -> None:
    text, kb = portfolio_view(msg.chat_id, user)
    await say(msg, text, **({"reply_markup": kb} if kb else {}))


async def do_help(msg, user) -> None:
    await say(msg, GAME_HELP)


async def do_road8(msg, user):
    """8바카라 그림장."""
    await do_road(msg, user, "8")


async def do_road(msg, user, table=""):
    """바카라 그림장 (본매·빅로드·통계)."""
    import asyncio
    import fx_bac
    hist, no = shoe_now(msg.chat_id, table)
    hist = list(hist)
    png = await asyncio.to_thread(fx_bac.road_board, hist, no, table)
    cap = (f"🃏 <b>{table}바카라 그림장</b> · {no}번째 슈 {len(hist)}/{SHOE}판\n"
           f"🔵 플 {hist.count('P')} · 🔴 뱅 {hist.count('B')} · 🟢 타이 {hist.count('T')}") if hist else \
        f"🃏 <b>{no}번째 슈</b>가 막 시작됐어요. <b>.{table + ' ' if table else ''}플 10000</b> 으로 첫 판을 열어 보세요!"
    from fast import patient
    await patient(lambda: msg.reply_photo(png, caption=prem_fn(cap) if prem_fn else cap, parse_mode="HTML"))


SIMPLE = {"8그림장": do_road8, "그림장8": do_road8, "8 그림장": do_road8, "그림장 8": do_road8, "8바카라 그림장": do_road8, "8바카라그림장": do_road8, "그림장": do_road, "출목표": do_road, "본매": do_road, "빅로드": do_road, "바카라그림": do_road,
          "지갑": do_wallet, "포인트": do_wallet, "잔고": do_wallet, "돈받기": do_claim,
          "부자랭킹": do_rich, "포인트랭킹": do_rich, "로또": do_lotto, "게임": do_help, "명령어": do_help, "명령": do_help, "도움말": do_help,
          "낚시": do_fish, "주식": do_market, "시세": do_market, "주식시세": do_market,
          "내주식": do_portfolio, "포트폴리오": do_portfolio}


async def handle(msg, user, text=None) -> bool:
    """게임 명령이면 처리하고 True. text 는 앞의 . / 를 뗀 명령."""
    text = (text if text is not None else (msg.text or "")).strip()
    if not text or len(text) > 30:
        return False
    if text in SIMPLE:
        await SIMPLE[text](msg, user)
        return True
    t = text.split()
    tr = parse_trade(text)
    if tr:
        if not tr[1]:
            await say(msg, _TRADE_HELP)
            return True
        if _find_stock(tr[1]) or t[0] in ("매수", "매도"):
            await do_trade(msg, user, *tr)
            return True
    amt = r"((?:[\d,]|(?<=[\d,천백만])해(?!녀)|경|조|억|만|천|백)+[Pp원]?|올인|전부)"
    word = "(?:선물|송금|이체|보내기)"
    one = "".join(t)  # '송금 1경' · '1경 송금' · '송금 1경 5000조' · '1경송금' 모두 됨 (답장한 사람에게 포인트 보내기)
    m = re.fullmatch(f"{word}{amt}?", one) or re.fullmatch(f"{amt}{word}", one)
    if m:
        await do_gift(msg, user, m[1])
        return True
    if t[0] in ("선물", "송금", "이체", "보내기") and len(t) <= 2:
        await say(msg, "🎁 금액을 이해하지 못했어요. 받을 사람 글에 <b>답장</b>으로 이렇게 써 주세요.\n"
                       "<b>.송금 100000</b> · <b>.송금 500000</b> · <b>.송금 150000</b> · <b>.송금 전부</b>")
        return True
    import duel
    m = duel.parse(text)  # 멤버끼리 1:1 대결
    if m:
        await duel.start(msg, user, *m)
        return True
    unit = r"(?:[\d,]|천|백)*(?:(?<=[\d,천백만])해(?!녀)|경|조|억|만)(?:[\d,]|(?<=[\d,천백만])해(?!녀)|경|조|억|만|천|백)*"  # 단위가 붙은 금액
    if len(t) > 1 and re.fullmatch(unit, t[0]) and not re.fullmatch(unit, t[1]):  # '1경 플' → '플 1경'
        t = t[1:] + t[:1]
    while len(t) > 2 and re.fullmatch(unit, t[-2]) and re.fullmatch(r"(?:[\d,]|(?<=[\d,천백만])해(?!녀)|경|조|억|만|천|백)+", t[-1]):  # '플 1경 5000조' → '플 1경5000조'
        t = t[:-2] + [t[-2] + t[-1]]
    text = " ".join(t)
    m = re.match(r"^(블랙잭|블잭|bj)\s*(\S*)$", text, re.I)
    if m:
        import bj
        await bj.start(msg, user, m.group(2) or None)
        return True
    import hilo
    if await hilo.handle(msg, user, text):
        return True
    import holdem
    if await holdem.handle(msg, user, text):
        return True
    if "".join(t) in ("잭팟", "공동잭팟", "해녀잭팟"):
        import pearl
        await say(msg, f"💎 <b>공동 잭팟</b>  <b>{fmt(pearl.pot(db, msg.chat_id))}</b>\n\n"
                       f"🌊 <b>.해녀 100000</b> 을 돌릴 때마다 건 돈의 2%가 쌓여요.\n진주 {pearl.NEED}개가 나오면 <b>진주 모으기</b> 시작, "
                       f"{pearl.CELLS}칸을 다 채운 한 명이 가져가요!\n<i>한 번에 건 돈의 {pearl.POT_MAX}배까지, <b>.해녀 프리스핀</b>은 {pearl.FREE_POT}배까지 받을 수 있어요</i>")
        return True
    if "".join(t) in ("8", "8바카라", "팔바카라", "올웨이즈", "올웨이즈8", "올웨이즈바카라", "올웨이즈8바카라", "웨이즈", "8웨이즈", "웨이즈바카라", "8웨이즈바카라"):
        await say(msg, "🃏 <b>8바카라</b> · 뱅커 첫 장이 <b>항상 8</b>! 나머지 규칙은 바카라와 같고 수수료가 없어요\n"
                       "<b>.8 플 100000</b>  (x2.48)\n<b>.8 뱅 100000</b>  (x1.62)\n<b>.8 타이 100000</b>  (x10)\n"
                       "<b>.8 플페어 100000</b>  (첫 두 장이 같은 숫자, x12)\n<b>.8 뱅페어 100000</b>  (두 번째도 8, x11)\n<b>.8 그림장</b>\n"
                       "<i>타이가 나오면 플·뱅에 건 돈은 돌려받아요 · 슈와 그림장은 바카라와 따로예요</i>")
        return True
    if t[0] in DT_WORDS and (len(t) == 1 or t[1] not in DT_ALIAS):
        await say(msg, "🐉🐯 <b>드래곤타이거</b> · 카드 한 장씩, 높은 쪽이 이겨요 (A가 가장 낮고 K가 가장 높음)\n"
                       "<b>.드래곤 100000</b> · <b>.타이거 100000</b>  (x2)\n<b>.드타 타이 100000</b>  (x12)\n<i>타이가 나오면 드래곤·타이거에 건 돈은 절반 돌려받아요</i>")
        return True
    import shop
    if await shop.handle(msg, user, t):  # 부동산 · 자동차 · 명품관
        return True
    if t[0] in ("올인", "올") and len(t) <= 3:  # .올인 = 마지막 게임 같은 선택으로 전 재산 / .올인 플 = 플에 전 재산
        if len(t) > 1:
            parsed = parse(" ".join(t[1:]) + " 올인")
        else:
            last = _last_game.get((msg.chat_id, user.id))
            parsed = (last[0], last[1], "올인", last[2]) if last else None
        if not parsed:
            await say(msg, "💥 <b>.올인</b> 은 마지막에 한 게임을 같은 선택으로 전 재산 걸어요.\n"
                           "먼저 게임을 한 번 하거나, <b>.올인 플</b> · <b>.올인 번개</b> · <b>.올인 홀</b> 처럼 써 주세요.")
            return True
        await play(msg, user, parsed)
        return True
    parsed = parse(text)
    if not parsed and t[0] == "사다리":
        await say(msg, "🪜 사다리는 이렇게 걸어요\n<b>.사다리 좌 10000</b> · 우 · 3줄 · 4줄 · 홀 · 짝 (x1.95)\n"
                       "<b>.사다리 좌3 10000</b> · 좌4 · 우3 · 우4 (x3.8)\n<i>좌3=짝, 좌4=홀, 우3=홀, 우4=짝 이라 우4홀 같은 조합은 없어요</i>")
        return True
    if parsed:
        if parse_amount(parsed[2], 0) is None:
            await say(msg, "🤔 금액을 이해하지 못했어요. 예) <b>.슬롯 10000</b> · <b>.플 50000</b> · <b>.뱅 100000</b> · <b>.홀 올인</b>")
            return True
        _last_game[(msg.chat_id, user.id)] = (parsed[0], parsed[1], parsed[3])
        await play(msg, user, parsed)
        return True
    return False
