"""텍사스 홀덤 (게임머니): .홀덤 100000 → 참가 버튼 → 2~7명이 한 판. 봇(수빈이)은 딜러만 하고 떼는 돈 없음.
내 카드는 '내 카드 보기'를 누른 본인에게만 창으로 보임. 카드는 글·로그에 절대 적지 않음 (끝까지 간 사람 것만 마지막에, 올인 승부면 그때 바로 공개).
참가비(바이인)는 앉을 때 지갑에서 빠지고, 판이 끝나면 남은 칩이 그대로 지갑으로 돌아감.
상태는 kv 'holdem:판번호' 에 있어서 봇이 다시 켜져도 이어짐. 상태를 바꾸는 곳에는 await 가 없어서 두 번 눌러도 겹치지 않음.
사람끼리 주고받는 돈이라 1조 이벤트에서는 선물처럼 빼고 셈 (일부러 져서 몰아주기 막기). 콤프·연승 상금도 없음."""
import asyncio
import io
import itertools
import json
import logging
import random
import re
import time
from collections import Counter

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, InputMediaPhoto
from telegram.error import RetryAfter

import games as G

log = logging.getLogger("jejubot")
RANKS = {11: "J", 12: "Q", 13: "K", 14: "A"}
SUITS = "♠♥♦♣"
NAMES = ["하이카드", "원페어", "투페어", "트리플", "스트레이트", "플러시", "풀하우스", "포카드", "스트레이트 플러시", "로열 플러시"]
STREET = ["프리플랍", "플랍", "턴", "리버"]
SEATS, MIN_IN, BASE = 7, 10000, 100000
PICK = (10**8, 10 * 10**8, 50 * 10**8)     # 고를 수 있는 참가비 버튼
LOBBY, TURN, RUN = 120, 45, 4      # 모집 · 한 사람 차례 · 올인 뒤 카드 까는 간격 (초)
WORDS = r"(?:텍사스\s*)?홀덤|포커"
rng = random.SystemRandom()
_want, _busy = set(), set()
_last = {}                        # 방 → 방금 끝난 판의 사람들 (다 다시 앉으면 바로 시작)
_seen, _moved = {}, {}            # 방 → 마지막 글 번호 · 마지막으로 아래로 내린 때
PUSH, GAP = 4, 12                 # 글이 이만큼 쌓이면 테이블을 맨 아래로 (너무 자주는 안 함, 초)

HELP = ("🃏 <b>텍사스 홀덤</b> <i>(게임머니)</i>\n\n"
        "┣ <b>.홀덤 100000</b> 참가비를 정하고 자리 열기 (2~7명)\n"
        "┣ <b>참가하기</b> 버튼 → 모두 앉으면 <b>바로 시작</b>\n"
        "┣ 🂠 <b>내 카드 보기</b> 누르면 <b>나한테만</b> 보여요\n"
        "┣ 내 차례에 <b>폴드 · 체크 · 콜 · 레이즈 · 올인</b>\n"
        "┣ 같이 친 사람이 모두 <b>한 판 더</b>를 누르면 바로 다음 판\n"
        "┗ 테이블이 채팅에 밀리면 알아서 맨 아래로 내려와요\n\n"
        "🏆 <b>족보 (높은 순서)</b>\n로열 플러시 &gt; 스트레이트 플러시 &gt; 포카드 &gt; 풀하우스 &gt; 플러시 &gt; 스트레이트 &gt; 트리플 &gt; 투페어 &gt; 원페어 &gt; 하이카드\n\n"
        f"<i>내 카드 2장 + 바닥 5장 중 가장 좋은 5장으로 겨뤄요. 차례마다 {TURN}초, 안 누르면 체크나 폴드로 넘어가요.\n"
        "올인 승부가 되면 남은 사람 패를 모두 공개해요. 판이 끝나면 남은 칩은 바로 지갑으로 돌아가요. 떼는 돈은 없어요. 홀덤으로 딴 돈은 1조 이벤트에서 빼고 세요.</i>")


# ---------------------------------------------------------------- 족보
def five(cs):
    """5장 → (등급, 비교할 숫자들)"""
    n = sorted((c[0] for c in cs), reverse=True)
    by = sorted(Counter(n).items(), key=lambda x: (-x[1], -x[0]))
    shape, order = [c for _, c in by], tuple(r for r, _ in by)
    flush = len({c[1] for c in cs}) == 1
    top = 0
    if len(order) == 5:
        top = n[0] if n[0] - n[4] == 4 else 5 if n == [14, 5, 4, 3, 2] else 0
    if flush and top:
        return (9 if top == 14 else 8, (top,))
    if shape[0] == 4:
        return 7, order
    if shape[:2] == [3, 2]:
        return 6, order
    if flush:
        return 5, order
    if top:
        return 4, (top,)
    return (3 if shape[0] == 3 else 2 if shape[:2] == [2, 2] else 1 if shape[0] == 2 else 0), order


def best(cs):
    """5~7장 중 가장 좋은 5장"""
    return max((five(c) for c in itertools.combinations(cs, 5)))


def used(cs):
    """족보를 만든 5장 (결과 화면에서 금테를 두름)"""
    return max(itertools.combinations(cs, 5), key=five)


def odds(st) -> dict:
    """올인 승부에서 이길 확률(%) {사람: 숫자}. 모두에게 공개된 카드만 보고 셈 (폴드한 사람 패·남은 덱은 안 씀)"""
    live = [p for p in st["ps"] if not p["fold"] and p["cards"]]
    left = 5 - len(st["board"])
    if len(live) < 2 or not left:
        return {}
    known = {tuple(c) for p in live for c in p["cards"]} | {tuple(c) for c in st["board"]}
    deck = [(r, s) for r in range(2, 15) for s in SUITS if (r, s) not in known]
    r = random.Random(st["id"] + str(st["street"]))
    runs = [(c,) for c in deck] if left == 1 else [r.sample(deck, left) for _ in range(360)]
    got = Counter()
    for more in runs:
        sc = {p["id"]: best(p["cards"] + st["board"] + list(more)) for p in live}
        top = max(sc.values())
        win = [u for u, v in sc.items() if v == top]
        for u in win:
            got[u] += 1 / len(win)
    return {p["id"]: round(got[p["id"]] * 100 / len(runs)) for p in live}


def label(cs) -> str:
    if len(cs) >= 5:
        return NAMES[best(cs)[0]]
    return "원페어" if len(cs) == 2 and cs[0][0] == cs[1][0] else "하이카드"


def face(c) -> str:
    return c[1] + RANKS.get(c[0], str(c[0]))


# ---------------------------------------------------------------- 상태
def _save(st) -> None:
    G.db.execute("INSERT OR REPLACE INTO kv(k, v) VALUES(?,?)", (f"holdem:{st['id']}", json.dumps(st)))
    G.db.commit()


def _load(gid):
    r = G.db.execute("SELECT v FROM kv WHERE k=?", (f"holdem:{gid}",)).fetchone()
    return json.loads(r[0]) if r else None


def _drop(gid) -> None:
    G.db.execute("DELETE FROM kv WHERE k=?", (f"holdem:{gid}",))
    G.db.commit()


def _all() -> list:
    return [json.loads(v) for v, in G.db.execute("SELECT v FROM kv WHERE k LIKE 'holdem:%'").fetchall()]


def _table(chat):
    return next((s for s in _all() if s["chat"] == chat and s["phase"] in ("lobby", "play")), None)


def seat(st, uid):
    return next((p for p in st["ps"] if p["id"] == uid), None)


def pot(st) -> int:
    return sum(p["put"] for p in st["ps"])


def new_table(chat, buyin) -> dict:
    bb = max(2, buyin // 20)
    return {"id": f"{rng.getrandbits(40):x}", "chat": chat, "buyin": buyin, "bb": bb, "sb": bb // 2, "phase": "lobby", "ps": [], "mid": 0, "old": 0,
            "end": time.time() + LOBBY, "n": 0, "log": [], "board": [], "street": 0}


def sit(st, user) -> None:
    """참가비를 빼고 앉힘 (잔액 확인은 부르는 쪽)"""
    import fx_misc
    G.add_points(st["chat"], user.id, -st["buyin"])
    st["ps"].append({"id": user.id, "name": fx_misc.clean(user.full_name)[:14] or "손님", "stack": st["buyin"], "bet": 0, "put": 0,
                     "fold": False, "acted": False, "away": False, "cards": [], "last": ""})
    _save(st)


def _refund(st, why) -> None:
    for p in st["ps"]:
        G.add_points(st["chat"], p["id"], st["buyin"])
    st["phase"], st["why"], st["end"] = "cancel", why, time.time()
    _save(st)


def ready(st) -> bool:
    """자리가 꽉 찼거나, 방금 같이 친 사람이 모두 다시 앉았으면 기다리지 않고 시작"""
    ids, ts = _last.get(st["chat"], (set(), 0))
    return len(st["ps"]) >= SEATS or (len(ids) > 1 and time.time() - ts < 180 and {p["id"] for p in st["ps"]} == ids)


# ---------------------------------------------------------------- 진행
def _pay(st, p, amt) -> int:
    amt = min(amt, p["stack"])
    p["stack"] -= amt
    p["bet"] += amt
    p["put"] += amt
    return amt


def begin(st) -> None:
    ps = st["ps"]
    rng.shuffle(ps)
    deck = [[r, s] for r in range(2, 15) for s in SUITS]
    rng.shuffle(deck)
    for p in ps:
        p["cards"] = [deck.pop(), deck.pop()]
    n = len(ps)
    sb, bb = (0, 1) if n == 2 else (1, 2)   # 0번이 딜러 버튼. 둘이면 딜러가 스몰
    st.update(phase="play", deck=deck, btn=0, street=0, cur=st["bb"], minr=st["bb"], run=False, old=st["mid"], mid=0, log=[], n=st["n"] + 1)
    _pay(st, ps[sb], st["sb"])
    _pay(st, ps[bb], st["bb"])
    ps[sb]["last"], ps[bb]["last"] = "스몰", "빅"
    _next(st, bb)
    log.info("holdem start %s players=%d buyin=%s", st["id"], n, st["buyin"])


def _next(st, i) -> None:
    """i 다음 사람 차례로. 더 할 사람이 없으면 카드를 더 깔거나 끝냄"""
    ps = st["ps"]
    live = [p for p in ps if not p["fold"]]
    st["n"] += 1
    if len(live) == 1:
        _finish(st)
        return
    able = [p for p in live if p["stack"] > 0]
    for k in range(1, len(ps) + 1):
        j = (i + k) % len(ps)
        p = ps[j]
        if p["fold"] or not p["stack"]:
            continue
        if p["bet"] < st["cur"] or (not p["acted"] and len(able) > 1):
            st["turn"], st["end"] = j, time.time() + (2 if p["away"] else TURN)
            _save(st)
            return
    st["turn"] = -1
    if len(able) <= 1:            # 더 걸 사람이 없음 → 카드를 한 번씩 천천히 깜
        st["run"], st["end"] = True, time.time() + RUN
        _save(st)
        return
    _street(st)


def _street(st) -> None:
    """다음 바닥 카드. 리버까지 끝났으면 승부"""
    if st["street"] == 3:
        _finish(st)
        return
    st["street"] += 1
    for _ in range(3 if st["street"] == 1 else 1):
        st["board"].append(st["deck"].pop())
    for p in st["ps"]:
        p["bet"], p["acted"] = 0, False
        if not p["fold"] and p["stack"]:
            p["last"] = ""
    st["cur"], st["minr"], st["said"] = 0, st["bb"], len(st["board"])   # said: 이번 말은 새 카드 얘기
    _next(st, st["btn"])


def need(st, p) -> int:
    return min(p["stack"], st["cur"] - p["bet"])


def raises(st, p) -> list:
    """고를 수 있는 레이즈 [(기호, 총 베팅액)]. 모자란 올인 뒤에 이미 행동한 사람은 다시 못 올림"""
    top, cur = p["bet"] + p["stack"], st["cur"]
    others = [q for q in st["ps"] if q is not p and not q["fold"] and q["stack"] > 0]
    if top <= cur or p["acted"] or not others:
        return []
    low = cur + st["minr"]
    full = cur + pot(st) + need(st, p)
    return [(k, v) for k, v in (("r", low), ("p", full)) if low <= v < top and (k == "r" or v > low)] + [("a", top)]


def act(st, k) -> bool:
    """지금 차례인 사람의 행동: f 폴드 · c 체크/콜 · r 최소 레이즈 · p 팟 레이즈 · a 올인"""
    i = st["turn"]
    p = st["ps"][i]
    if k == "f":
        p["fold"], p["last"] = True, "폴드"
        say = "폴드"
    elif k == "c":
        got = _pay(st, p, need(st, p))
        p["last"] = "올인" if got and not p["stack"] else "콜" if got else "체크"
        say = f"{p['last']} {G.fmt(got)}" if got else "체크"
    else:
        to = dict(raises(st, p)).get(k)
        if not to:
            return False
        up, first = to - st["cur"], st["cur"] == 0
        _pay(st, p, to - p["bet"])
        if up >= st["minr"]:      # 제대로 된 레이즈면 모두 다시 행동
            st["minr"] = up
            for q in st["ps"]:
                q["acted"] = False
        st["cur"] = to
        p["last"] = "올인" if not p["stack"] else "베팅" if first else "레이즈"
        say = f"{p['last']} {G.fmt(to)}"
    p["acted"], st["said"] = True, -1
    st["log"] = (st["log"] + [[p["name"], say]])[-4:]
    _next(st, i)
    return True


def pots(st) -> list:
    """[(금액, 가져갈 수 있는 사람들)] 올인 금액이 다르면 팟이 나뉨. 아무도 안 받은 초과분은 그 사람에게 돌아감"""
    out, low = [], 0
    for lv in sorted({p["put"] for p in st["ps"] if p["put"]}):
        amt = sum(min(p["put"], lv) - min(p["put"], low) for p in st["ps"])
        who = [p["id"] for p in st["ps"] if not p["fold"] and p["put"] >= lv]
        if out and (not who or out[-1][1] == who):
            out[-1][0] += amt
        else:
            out.append([amt, who])
        low = lv
    return out


def _finish(st) -> None:
    """승부 · 정산 (한 번에 저장 → 두 번 안 나감)"""
    ps, n = st["ps"], len(st["ps"])
    live = [p for p in ps if not p["fold"]]
    st["show"] = len(live) > 1
    score = {p["id"]: best(p["cards"] + st["board"]) for p in live} if st["show"] else {}
    got = Counter()
    for amt, who in pots(st):
        top = max((score[u] for u in who), default=None) if st["show"] else None
        win = [p["id"] for k in range(1, n + 1) for p in [ps[(st["btn"] + k) % n]] if p["id"] in who and (not st["show"] or score[p["id"]] == top)]
        for i, u in enumerate(win):   # 나눠떨어지지 않는 1원은 딜러 왼쪽부터
            got[u] += amt // len(win) + (i < amt % len(win))
    import jo
    import mission
    import news9
    for p in ps:
        p["got"] = got[p["id"]]
        p["net"] = p["stack"] + p["got"] - st["buyin"]
        p["win"] = p["net"] > 0
        p["hand"] = NAMES[score[p["id"]][0]] if p["id"] in score else ""
        if not (st["show"] and not p["fold"]):
            p["cards"] = []           # 공개 안 한 카드는 지움
        if p["net"]:
            jo.gift(st["chat"], *((0, p["id"]) if p["net"] > 0 else (p["id"], 0)), abs(p["net"]))
        G.add_points(st["chat"], p["id"], p["stack"] + p["got"])
        try:
            news9._count(st["chat"], p["id"], "game", "홀덤", p["net"], 0)
            mission.played(st["chat"], p["id"], "홀덤")
        except Exception as e:
            log.warning("holdem record failed: %r", e)
    st.update(phase="done", turn=-1, deck=[], end=time.time())
    _last[st["chat"]] = ({p["id"] for p in ps}, time.time())
    _save(st)
    log.info("holdem end %s pot=%s", st["id"], pot(st))


# ---------------------------------------------------------------- 글과 버튼
def _who(p) -> str:
    import html
    return f'<a href="tg://user?id={p["id"]}">{html.escape(p["name"])}</a>'


LINES = {
    "lobby": ["어서 와요~ 자리 비워 뒀어요 😉", "얼른 앉으세요~ 카드 예쁘게 섞어 둘게요 💕", "오늘 운 좋은 사람 누구예요? 🍀", "{n}님도 앉았어요! 또 누구 없어요? 🙋‍♀️"],
    "0": ["살짝만 보세요, 옆에서 다 봐요 🤫", "패 좋아도 표정 관리하기예요 😏", "자, 시작할게요~ 🃏", "좋은 패 드렸어요. 진짜예요 😘"],
    "1": ["플랍 세 장 깔았어요 👀", "바닥 세 장! 맞았어요? 😆", "어머, 바닥이 심상치 않은데요? 😳"],
    "2": ["턴 카드 나왔어요. 이제부터 진짜예요 🔥", "한 장 더! 슬슬 쫄리죠? 😏", "한 장 남았어요. 버틸 거예요? 👀"],
    "3": ["마지막 리버예요. 후회 없이 가요 💋", "리버까지 왔네요. 누가 뻥카예요? 🤨", "이제 더 깔 카드 없어요~ 결정하세요 😉"],
    "폴드": ["{n}님 도망갔어요~ 😝", "{n}님, 벌써 가요? 아쉽다 🥺", "{n}님 폴드! 참는 것도 실력이에요 👍"],
    "체크": ["{n}님 체크~ 뭘 숨기고 있죠? 🤨", "{n}님은 조용히 지나가네요 😌", "{n}님 체크! 다음 분~ 💁‍♀️"],
    "콜": ["{n}님 따라왔어요! 자신 있나 봐요 😏", "{n}님 콜! 안 물러서네요 🔥", "{n}님, 그 콜 후회 안 하죠? 😉"],
    "베팅": ["{n}님이 먼저 질렀어요! 💸", "{n}님 베팅! 뭐 들었길래요? 👀"],
    "레이즈": ["{n}님 레이즈! 세게 나오네요 😳", "{n}님이 판 키웠어요 💸", "{n}님, 뻥카면 혼나요? 😝"],
    "올인": ["{n}님 올인!!! 받을 사람 있어요? 😱", "{n}님 다 걸었어요! 심장 떨려요 💓", "{n}님 올인! 저 지금 소름 돋았어요 🫣"],
    "run0": ["어머, 올인 승부! 패 다 깔게요 😱", "패 공개~ 이제 하늘에 맡겨요 🙏"],
    "run1": ["세 장 깔았어요! 아직 몰라요 👀", "두 장 남았어요. 숨 참아요 😮‍💨"],
    "run2": ["마지막 한 장 남았어요!!! 💓", "한 장에 다 달렸어요 🙏"],
    "run3": ["다 깔았어요! 누가 이겼을까요? 🥁"],
    "win": ["{n}님 축하해요~ 오늘의 주인공 💕", "{n}님 {h}! 너무 잘 치는데요? 😘", "{n}님이 다 쓸어 갔어요 💰", "{n}님 승! 저 밥 사 주실 거죠? 😉"],
    "big": ["{n}님 {h}!!! 저 이거 처음 봐요 😱", "{h}라니요! {n}님 오늘 로또 사세요 🍀"],
    "fold": ["다들 무서웠나 봐요. {n}님이 그냥 가져가요 😝", "{n}님, 뻥카였어요? 저만 알려 줘요 🤫"],
    "draw": ["비겼어요! 사이좋게 나눠 가져요 🤝"],
    "cancel": ["아쉽다~ 다음에 또 불러요 🥺"]}


def dealer(st) -> str:
    """딜러 수빈이 한마디 (다시 그려도 같은 말이 나오게 판 번호·차례로 고름). 안 보이는 패는 절대 알려 주지 않음"""
    k, n, h = st["phase"], "", ""
    if k == "lobby":
        n = st["ps"][-1]["name"] if st["ps"] else "손"
    elif k == "play":
        k = f"run{st['street']}" if st["turn"] < 0 else str(st["street"])
        if st["turn"] >= 0 and st["log"] and st.get("said") != len(st["board"]):   # 새 카드를 막 깔았으면 카드 얘기, 아니면 방금 행동한 사람 얘기
            n, k = st["log"][-1][0], st["log"][-1][1].split()[0]
    elif k == "done":
        w = max(st["ps"], key=lambda p: p["net"])
        n, h = w["name"], w["hand"]
        k = "draw" if w["net"] <= 0 else "fold" if not st["show"] else "big" if h in NAMES[6:] else "win"
    say = LINES.get(k) or LINES["0"]
    return say[(int(st["id"], 16) + st["n"] + len(st["ps"])) % len(say)].format(n=n, h=h)


def text(st) -> str:
    import html
    head = f"🃏 <b>텍사스 홀덤</b> · 참가비 <b>{G.fmt(st['buyin'])}</b>\n💁‍♀️ <b>수빈</b> <i>{html.escape(dealer(st))}</i>\n"
    if st["phase"] == "lobby":
        return (head + f"블라인드 {G.fmt(st['sb'])} / {G.fmt(st['bb'])}\n\n🙋 <b>{len(st['ps'])}/{SEATS}명</b> " + ", ".join(_who(p) for p in st["ps"])
                + f"\n\n<b>참가하기</b>를 눌러 앉으세요! 2명부터 시작할 수 있고, {LOBBY // 60}분 뒤엔 자동으로 시작해요.\n<i>방법과 족보는 .홀덤방법</i>")
    if st["phase"] == "cancel":
        return head + f"\n↩️ {st['why']} 참가비는 모두 돌려드렸어요."
    if st["phase"] == "done":
        out = [head, f"💰 팟 <b>{G.fmt(pot(st))}</b>" + ("" if st["show"] else " · 모두 폴드해서 카드는 안 보여 드려요"), ""]
        for p in sorted(st["ps"], key=lambda p: -p["net"]):
            hand = f" · {' '.join(map(face, p['cards']))} <b>{p['hand']}</b>" if p["cards"] else " · 폴드" if p["fold"] else ""
            out.append(f"{'🏆' if p['win'] else '┣'} {_who(p)}{hand}\n      <b>{'+' if p['net'] > 0 else '-' if p['net'] < 0 else ''}{G.fmt(abs(p['net']))}</b>")
        return "\n".join(out) + "\n\n<i>남은 칩은 모두 지갑으로 돌아갔어요.</i>"
    out = [head, f"🎴 <b>{STREET[st['street']]}</b> · 팟 <b>{G.fmt(pot(st))}</b>"] + [f"┣ {html.escape(a)} {b}" for a, b in st["log"]]
    if st["turn"] >= 0:
        p = st["ps"][st["turn"]]
        out += ["", f"👉 {_who(p)} 님 차례! <i>({TURN}초)</i>" + (f" · 콜 <b>{G.fmt(need(st, p))}</b>" if need(st, p) else "")]
    else:
        out += ["", "🔥 <b>올인 승부! 패 공개</b>"]      # 더 걸 수 없으니 남은 사람 패를 모두 보여 줌
        out += [f"┣ {_who(p)} · {' '.join(map(face, p['cards']))} <b>{label(p['cards'] + st['board'])}</b>" for p in st["ps"] if not p["fold"]]
    return "\n".join(out)


def picks() -> list:
    return [InlineKeyboardButton(f"💰 {m // 10**8}억 판", callback_data=f"hd:again:{m}:0", api_kwargs={"style": s}) for m, s in zip(PICK, ("success", "primary", "danger"))]


def kb(st):
    b = lambda t, k, s=None: InlineKeyboardButton(t, callback_data=f"hd:{k}:{st['id']}:{st['n']}", api_kwargs={"style": s} if s else None)
    if st["phase"] == "lobby":
        return InlineKeyboardMarkup([[b(f"🙋 참가하기 ({len(st['ps'])}/{SEATS})", "join", "success")], [b("🚀 바로 시작", "go", "primary"), b("🚪 나가기", "out", "danger")]])
    if st["phase"] in ("done", "cancel"):
        return InlineKeyboardMarkup([[InlineKeyboardButton("🔄 한 판 더", callback_data=f"hd:again:{st['buyin']}:0", api_kwargs={"style": "success"})], picks()])
    rows = [[b("🂠 내 카드 보기", "see", "primary")]]
    if st["turn"] >= 0:
        p = st["ps"][st["turn"]]
        c, name = need(st, p), {"r": "레이즈" if st["cur"] else "베팅", "p": "팟", "a": "올인"}
        rows.append([b("❌ 폴드", "f", "danger"), b(f"✅ 콜 {c:,}" if c else "✅ 체크", "c", "success")])
        up = [b(f"{name[k]} {v:,}", k) for k, v in raises(st, p)]
        rows += [up[:2], up[2:]] if len(up) > 2 else [up] if up else []
    return InlineKeyboardMarkup(rows)


def mine(st, p) -> str:
    """본인에게만 뜨는 창"""
    if p["fold"]:
        return "이번 판은 폴드했어요. 다음 판에 만나요!"
    return (f"내 카드  {'  '.join(map(face, p['cards']))}\n" + (f"바닥  {' '.join(map(face, st['board']))}\n" if st["board"] else "")
            + f"지금 족보: {label(p['cards'] + st['board'])}\n남은 칩: {G.fmt(p['stack'])}\n(나한테만 보여요)")


# ---------------------------------------------------------------- 화면 올리기
def touch(bot, gid) -> None:
    """화면을 새로 그림. 그리는 동안 또 바뀌면 마지막 것만 한 번 더"""
    _want.add(gid)
    if gid not in _busy:
        _busy.add(gid)
        asyncio.ensure_future(_paint(bot, gid))


def seen(chat, mid) -> None:
    """방에 올라온 글 번호 (bot.log_update 가 부름)"""
    if mid > _seen.get(chat, 0):
        _seen[chat] = mid


def pushed(st) -> bool:
    """채팅에 밀려 올라갔나. 결과는 한 줄만 밀려도 아래에 새로"""
    up = _seen.get(st["chat"], 0) - st["mid"] if st["mid"] else 0
    return up >= 1 if st["phase"] == "done" else up >= PUSH and time.time() - _moved.get(st["chat"], 0) > GAP


def _down(st) -> None:
    st["old"], st["mid"], _moved[st["chat"]] = st["mid"], 0, time.time()
    _save(st)


async def _paint(bot, gid) -> None:
    import fx_holdem
    try:
        while gid in _want:
            _want.discard(gid)
            st = _load(gid)
            if not st:
                return
            if pushed(st):
                _down(st)
            cap, buttons = G.prem_fn(text(st)), kb(st)
            try:
                t0 = time.time()
                img = await asyncio.to_thread(fx_holdem.table, st)
                t1, held = time.time(), 0.0
                for k in range(4):
                    try:
                        if st["mid"]:
                            await bot.edit_message_media(InputMediaPhoto(io.BytesIO(img), caption=cap, parse_mode="HTML"), chat_id=st["chat"], message_id=st["mid"], reply_markup=buttons)
                        else:
                            m = await bot.send_photo(st["chat"], io.BytesIO(img), caption=cap, parse_mode="HTML", reply_markup=buttons)
                            now = _load(gid)   # 보내는 사이에 눌렀을 수도 있음
                            if now:
                                old, now["mid"], now["old"] = now["old"], m.message_id, 0
                                _save(now)
                                if old:
                                    try:
                                        await bot.delete_message(st["chat"], old)
                                    except Exception:
                                        pass
                        break
                    except RetryAfter as e:
                        w = e.retry_after
                        w = float(w.total_seconds() if hasattr(w, "total_seconds") else w) + .3
                        held += w
                        await asyncio.sleep(w)
                        if gid in _want:      # 기다리는 사이 판이 바뀌었으면 옛 화면은 건너뛰고 지금 화면을 보냄
                            break
                    except Exception as e:
                        if "not modified" in str(e):
                            break
                        log.warning("holdem paint failed: %r", e)
                        if "not found" in str(e) or "can't be edited" in str(e):   # 글이 지워졌으면 새로 올림
                            st["mid"] = 0
                        elif k == 2:
                            raise
                        await asyncio.sleep(1)
                if time.time() - t0 > 2:
                    log.info("holdem slow paint %.1f초 (그림 %.1f · 텔레그램 대기 %.1f)", time.time() - t0, t1 - t0, held)
            except Exception as e:
                log.warning("holdem screen gave up: %r", e)
            if st["phase"] in ("done", "cancel") and gid not in _want:
                _drop(gid)
                return
            await asyncio.sleep(.3)
    finally:
        _busy.discard(gid)


async def tick(context) -> None:
    """2초마다: 시간이 지난 차례 · 올인 뒤 카드 깔기 · 모집 마감"""
    now = time.time()
    for st in _all():
        if st["phase"] in ("done", "cancel"):      # 화면을 못 바꾸고 봇이 꺼졌던 판
            if now - st["end"] > 180:
                _drop(st["id"])
                continue
        elif now < st["end"]:
            if pushed(st):          # 기다리는 동안 밀려 올라갔으면 내림
                touch(context.bot, st["id"])
            continue
        elif st["phase"] == "lobby":
            if len(st["ps"]) >= 2:
                begin(st)
            else:
                _refund(st, "같이 칠 사람이 없어서 닫았어요.")
        elif st["turn"] < 0:
            _street(st)
            if st["phase"] == "play":
                st["end"] = now + RUN
                _save(st)
        else:
            p = st["ps"][st["turn"]]
            p["away"] = True        # 한 번 놓치면 다음부터는 바로 넘김 (버튼을 누르면 풀림)
            act(st, "f" if need(st, p) else "c")
        touch(context.bot, st["id"])


def setup() -> None:
    """봇이 다시 켜졌을 때: 꺼져 있던 동안 시간이 지난 사람에게 다시 시간을 줌"""
    for st in _all():
        if st["phase"] in ("lobby", "play"):
            st["end"] = max(st["end"], time.time() + 30)
            _save(st)


# ---------------------------------------------------------------- 명령과 버튼
def _short(chat, user, buyin):
    """참가비가 모자라면 안내 글"""
    bal = G.balance(chat, user)
    return f"💸 참가비가 모자라요. (참가비 {G.fmt(buyin)} · 지갑 {G.fmt(bal)})" if bal < buyin else None


async def handle(msg, user, cmd) -> bool:
    if re.fullmatch(rf"(?:{WORDS})\s*(?:방법|족보|룰|규칙|도움말)|족보", cmd):
        await G.say(msg, HELP)
        return True
    m = re.fullmatch(rf"(?:{WORDS})\s*(\S*)", cmd)
    if not m:
        return False
    chat, st = msg.chat_id, _table(msg.chat_id)
    if st:                       # 이미 열린 자리 → 맨 아래로 다시 올림
        if time.time() - _moved.get(chat, 0) > 5 and st["mid"]:
            _down(st)
            touch(msg.get_bot(), st["id"])
        return True
    if not m[1]:                 # 금액 없이 치면 참가비부터 고름
        await G.say(msg, "🃏 <b>텍사스 홀덤</b>\n💁‍♀️ <b>수빈</b> <i>얼마짜리 판으로 할까요? 😉</i>\n\n아래에서 <b>참가비</b>를 고르면 바로 자리가 열려요.\n<i>다른 금액은 .홀덤 100000 처럼 · 방법은 .홀덤방법</i>",
                    reply_markup=InlineKeyboardMarkup([picks(), [InlineKeyboardButton("🪙 10만원 판", callback_data=f"hd:again:{BASE}:0")]]))
        return True
    buyin = G.parse_amount(m[1], G.balance(chat, user))
    if buyin is None or buyin < MIN_IN:
        await G.say(msg, f"🤔 참가비는 {G.fmt(MIN_IN)}부터예요. 예) <b>.홀덤 100000</b>\n<i>방법과 족보는 .홀덤방법</i>")
        return True
    no = _short(chat, user, buyin)
    if no:
        await G.say(msg, no)
        return True
    st = new_table(chat, buyin)
    sit(st, user)
    log.info("holdem open %s buyin=%s", st["id"], buyin)
    touch(msg.get_bot(), st["id"])
    return True


def press(chat, user, k, gid, n):
    """버튼 하나 처리 (await 없음) → (본인에게 보일 말, 큰 창인지, 다시 그릴 판)"""
    if k == "again":
        st = _table(chat)
        if st and st["phase"] == "play":
            return "지금 다른 판이 진행 중이에요", False, None
        buyin = st["buyin"] if st else int(gid)
        if st and seat(st, user.id):
            return "이미 앉아 있어요 👍", False, None
        no = _short(chat, user, buyin)
        if no:
            return no, True, None
        if st and int(gid) != buyin and buyin > int(gid):   # 고른 것보다 비싼 판이 이미 열려 있으면 모르고 앉지 않게
            return f"지금 {G.fmt(buyin)} 판이 열려 있어요. 그 판의 참가하기를 눌러 주세요", True, None
        if not MIN_IN <= buyin:
            return None, False, None
        st = st or new_table(chat, buyin)
        sit(st, user)
        if ready(st):
            begin(st)
        return "앉았어요! 🃏", False, st["id"]
    st = _load(gid)
    if not st or st["phase"] in ("done", "cancel"):
        return "끝난 판이에요", False, None
    p = seat(st, user.id)
    if k in ("join", "out", "go"):
        if st["phase"] != "lobby":
            return "이미 시작했어요. 다음 판에 앉아 주세요!", False, None
        if k == "join":
            if p:
                return "이미 앉아 있어요 👍", False, None
            no = _short(chat, user, st["buyin"])
            if no:
                return no, True, None
            sit(st, user)
            if ready(st):
                begin(st)
            return "앉았어요! 🃏", False, gid
        if not p:
            return "먼저 참가하기를 눌러 주세요", False, None
        if k == "out":
            st["ps"].remove(p)
            G.add_points(chat, user.id, st["buyin"])
            if st["ps"]:
                _save(st)
            else:
                _refund(st, "모두 나가서 닫았어요.")
            return "나왔어요. 참가비를 돌려드렸어요", False, gid
        if len(st["ps"]) < 2:
            return "한 명 더 있어야 시작할 수 있어요", False, None
        begin(st)
        return "시작! 내 카드 보기를 눌러 보세요 🂠", False, gid
    if not p:
        return "이 판에 앉은 사람만 누를 수 있어요 🙅", False, None
    if st["phase"] != "play":
        return None, False, None
    if p["away"]:
        p["away"] = False
        _save(st)
    if k == "see":
        return mine(st, p), True, None
    if st["turn"] < 0 or st["ps"][st["turn"]] is not p:
        return "아직 내 차례가 아니에요 ⏳", False, None
    if n != st["n"] and not (k == "f" or k == "c" and not need(st, p)):   # 폴드·체크는 화면이 늦어도 뜻이 같으니 받음
        return "화면이 바뀌었어요. 다시 눌러 주세요", False, None
    if not act(st, k):
        return "지금은 할 수 없어요", False, None
    return p["last"], False, gid


async def on_button(update, context) -> None:
    q = update.callback_query
    try:
        _, k, gid, n = q.data.split(":")
        say, big, paint = press(q.message.chat.id, q.from_user, k, gid, int(n))
    except (ValueError, AttributeError) as e:
        log.warning("holdem button: %r", e)
        say, big, paint = None, False, None
    if paint:
        touch(context.bot, paint)
    try:
        await q.answer(say, show_alert=big, cache_time=0)
    except Exception:
        pass
