"""오타 알아듣기: 모르는 명령이면 자판에서 친 글쇠 순서로 가장 가까운 명령을 찾음 (바카랴·qkzkfk·ㅂㅏ카라 → 바카라).
헷갈리거나 포인트가 남에게 가는 명령은 바로 하지 않고 '혹시 …?' 하고 되물음."""
import re

CHO = "r R s e E f a q Q t T d w W c z x v g".split()
JUNG = "k o i O j p u P h hk ho hl y n nj np nl b m ml l".split()
JONG = ["", *"r R rt s sw sg e f fr fa fq ft fx fv fg a q qt t T d w c z x v g".split()]
JAMO = dict(zip("ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ", CHO)) | dict(zip("ㅏㅐㅑㅒㅓㅔㅕㅖㅗㅘㅙㅚㅛㅜㅝㅞㅟㅠㅡㅢㅣ", JUNG))
ROWS = ("qwertyuiop", "asdfghjkl", "zxcvbnm")
POS = {c: (x + y * .4, y) for y, r in enumerate(ROWS) for x, c in enumerate(r)}
AMT = r"[\d,]*\d[\d,해경조억만천백]*[Pp원]?"
SOUND = {frozenset(p) for p in ("op", "OP", "oO", "pP")}  # ㅐ·ㅔ 는 소리가 비슷해 자주 틀림

# 남에게 가거나 전 재산이 걸린 말 → 고쳐서 바로 하지 않고 되물음
CAREFUL = {"은행털기", "은행강도", "금고털기", "한탕", "가게키우기", "가게차리기", "가게열기", "가게확장", "창업", "대출", "은행대출", "빌려줘", "빌려줄게", "갚기", "상환", "송금", "선물", "이체", "보내기", "매수", "매도", "올인", "전부", "구매", "판매", "대결", "결투", "맞짱", "주사위대결", "카드대결", "경마대결", "양궁대결", "폭탄대결", "격투대결"}
COMMON = {"건물", "진짜", "사진", "노래"}  # 명령과 비슷하지만 그냥 하는 말
FIRST = second = run = None
KEYWORDS = {}


def setup(_run, _keywords) -> None:  # bot.py 는 __main__ 으로 도니 여기서 import 하지 않음
    global run, KEYWORDS
    run, KEYWORDS = _run, _keywords


def keys(w: str) -> str:
    out = ""
    for c in w:
        n = ord(c) - 0xAC00
        out += CHO[n // 588] + JUNG[n % 588 // 28] + JONG[n % 28] if 0 <= n < 11172 else JAMO.get(c, c)
    return out


def _sub(a, b):
    if a == b:
        return 0
    if a.lower() == b.lower():
        return .3
    if frozenset((a, b)) in SOUND:
        return .4
    p, q = POS.get(a.lower()), POS.get(b.lower())
    return .6 if p and q and abs(p[0] - q[0]) <= 1.1 and abs(p[1] - q[1]) <= 1 else 1


def dist(a: str, b: str) -> float:
    d = [[i + j if not i * j else 0 for j in range(len(b) + 1)] for i in range(len(a) + 1)]
    for i in range(1, len(a) + 1):
        for j in range(1, len(b) + 1):
            twice = .5 if i > 1 and a[i - 1] == a[i - 2] else 1  # 같은 글쇠를 두 번 누름
            d[i][j] = min(d[i - 1][j] + twice, d[i][j - 1] + 1, d[i - 1][j - 1] + _sub(a[i - 1], b[j - 1]))
            if i > 1 and j > 1 and a[i - 1] == b[j - 2] and a[i - 2] == b[j - 1]:
                d[i][j] = min(d[i][j], d[i - 2][j - 2] + .6)  # 순서가 바뀜
    return d[-1][-1]


def _limit(n):
    return .65 if n <= 4 else 1 if n <= 6 else 1.6 if n <= 9 else 2.2


def _vocab():
    global FIRST, second
    if FIRST is None:
        import attend, box, games as G, newbok, salary, shop, talk, wins, work
        names = {x for x in shop.ALIAS if len(x) > 2 and re.fullmatch("[가-힣]+", x)}
        FIRST = {w for w in (set(KEYWORDS) | set(G.SIMPLE) | set(G.GAME_WORDS) | set(G.BAC_ALIAS) | set(G.RPS_BEATS) | set(shop.STORE_WORDS)
                 | set(shop.CAT_ALIAS) | set(shop.SHELF_ALIAS) | set(shop.PARK_WORDS) | set(shop.DOCK_WORDS) | set(shop.RANK_WORDS) | set(talk.WORDS) | set(salary.WORDS) | set(attend.WORDS) | (box.WORDS - {'박스', '상자'}) | {w for w in newbok.WORDS if len(w) > 2} | wins.BOARD | wins.KING | wins.RULE | wins.POT | {'출석'} | {w for w in work.WORDS if len(w) > 1} | names | CAREFUL
                 | {"블랙잭", "블잭", "잭팟", "공동잭팟", "바카라", "룰렛", "슬롯", "주사위", "경마", "사다리", "월세", "재산", "내재산", "자랑", "발사", "로켓발사", "명품랭킹",
                    "부동산랭킹", "재산랭킹", "격투", "격투기", "한라산", "초성퀴즈", "초성", "퀴즈", "이벤트", "명단", "홍", "청", "판정", "서브미션", "착륙", "정박", "탑승", "포효"} | set(shop.POWER_WORDS))
                 if re.fullmatch("[가-힣]+", w)} - {"타", "오", "왼", "보", "귤"} - {w for w, a in work.WORDS.items() if a == "up"}
        second = names | set(G.STOCK_START) | {"플", "뱅", "타이", "플레이어", "뱅커", "빨강", "검정", "홀", "짝", "구매", "판매", "올인", "전부",
                                               "프리스핀", "매수", "매도", "하루", "일주일", "랭킹", "주사위", "카드", "가위바위보", "경마", "돌림판", "양궁", "폭탄", "격투", "랜덤"}
    return FIRST, second


def near(word, words, amount=False):
    """→ [가까운 말들] 확실하면 하나, 헷갈리면 둘, 없으면 빈 목록."""
    k = keys(word)
    lim = 1 if amount and len(k) == 4 else _limit(len(k))
    if word in COMMON or len(k) < 3 or (len(k) <= 3 and not amount) or len(k) > 24:
        return []
    got = sorted((dist(k, keys(w)), w) for w in words if abs(len(keys(w)) - len(k)) <= 2)
    got = [(d, w) for d, w in got if d <= lim]
    if not got:
        return []
    if len(got) > 1 and got[0][0] > 0 and got[1][0] - got[0][0] < .25:
        return [got[0][1], got[1][1]]
    return [got[0][1]]


def fix(cmd: str):
    """→ (고친 명령들, 바로 해도 되는지) · 고칠 게 없으면 ([], False)"""
    first, sec = _vocab()
    t = cmd.split()
    if not t or len(t) > 4 or len(cmd) > 30:
        return [], False
    if len(t) == 2 and t[0] in ("내", "초성", "명품", "부자", "로켓") and "".join(t) in first:  # '내 주식'
        return ["".join(t)], True
    m = re.fullmatch(rf"([^\d\s]+)({AMT})", t[0])  # '슬록500만'
    if m:
        t = [m[1], m[2], *t[1:]]
    outs, sure = [[]], True
    for i, w in enumerate(t):
        words = first if i == 0 else sec
        if w in words or re.fullmatch(AMT, w):
            outs = [o + [w] for o in outs]
            continue
        if not re.fullmatch("[가-힣ㄱ-ㅎㅏ-ㅣA-Za-z]+", w):
            return [], False
        hit = near(w, words, amount=len(t) > 1)
        if not hit:
            if i == 0:
                return [], False
            outs = [o + [w] for o in outs]
            continue
        sure = sure and len(hit) == 1 and not CAREFUL & set(hit)
        outs = [o + [h] for o in outs for h in hit]
    outs = [" ".join(o) for o in outs][:3]
    if outs == [" ".join(t)]:
        return [], False
    return outs, sure and not CAREFUL & {t[0]}


# ---------------------------------------------------------------- 되묻기 버튼
ASK = 120  # 이 시간(초)이 지나면 버튼이 안 먹음
_wait = {}  # (방, 글) → (친 사람, 원래 글, [명령], 시각)


async def ask(msg, user, cmds) -> None:
    import html
    import time
    from telegram import InlineKeyboardButton as B, InlineKeyboardMarkup
    import games as G
    kb = InlineKeyboardMarkup([[B(f"✅ .{c}", callback_data=f"ty:{i}")] for i, c in enumerate(cmds)])
    m = await msg.reply_text(G.prem_fn(f"🤔 혹시 <b>.{html.escape(cmds[0])}</b> 이었나요?" if len(cmds) == 1 else "🤔 혹시 이 중에 있나요?"),
                             parse_mode="HTML", reply_markup=kb)
    now = time.time()
    for k in [k for k, v in _wait.items() if now - v[3] > ASK]:
        del _wait[k]
    _wait[(m.chat_id, m.message_id)] = (user.id, msg, cmds, now)


async def on_button(update, context) -> None:
    import time
    q = update.callback_query
    key = (q.message.chat_id, q.message.message_id)
    w = _wait.get(key)
    if w and q.from_user.id != w[0]:
        await q.answer("명령을 친 분만 누를 수 있어요 🙅")
        return
    if not w or time.time() - w[3] > ASK:
        await q.answer("시간이 지났어요. 명령을 다시 쳐 주세요!", show_alert=True)
        return
    del _wait[key]  # 두 번 눌러도 한 번만
    await q.answer()
    try:
        await q.message.delete()
    except Exception:
        pass
    await run(w[1], q.from_user, w[2][int(q.data[3:])], context)
