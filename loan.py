"""대출 (가상 포인트). 은행 대출 + 회원끼리 대출. 이자 0·5·15·20·30·40%
.은행대출 1억         은행: 기간을 고르면 이자가 정해짐 (답장 없이 .대출 1억 도 같음)
.대출 1조 20% 1일     (답장) 그 사람에게 빌려 달라고 신청 → 그 사람이 수락하면 바로 이체
.빌려줄게 1조 20% 1일 (답장) 그 사람에게 빌려주겠다고 제안 → 그 사람이 수락하면 바로 이체
이자를 안 쓰면 신청한 사람이 이자·기간을 버튼으로 고른 뒤에 상대에게 수락 버튼이 나옴 (수락 단계에서는 조건이 안 바뀜)
.갚기 [금액] · .빚
기한이 되면 지갑에서 자동으로 갚음. 모자라면 연체: 다 갚을 때까지 10분마다 지갑의 절반을 갚는 데 씀, 새 대출 금지."""
import datetime as dt
import json
import logging
import re
import time
import uuid

from telegram import InlineKeyboardButton, InlineKeyboardMarkup

import games as G
import rooms
import salary
from duel import _User, short

log = logging.getLogger("jejubot")
KST = dt.timezone(dt.timedelta(hours=9))
H = 3600
RATES = (0, 5, 15, 20, 30, 40)
BANK = ((H, "1시간", 0), (6 * H, "6시간", 5), (24 * H, "1일", 15), (48 * H, "2일", 20), (72 * H, "3일", 30), (168 * H, "7일", 40))
TERMS = (6 * H, 24 * H, 72 * H, 168 * H)  # 버튼으로 고르는 기간
ASK_WAIT, SEIZE_GAP, MAX_OPEN = 300, 600, 5
MAX_AMT = G.WALLET_MAX * 2 // 3  # 이자까지 더해도 지갑 한도를 넘지 않게. 은행 한도는 레벨에 따라 (salary.py)
WORDS = {"대출": "bank", "은행": "bank", "은행대출": "bank", "빌려줘": "ask", "빌려주세요": "ask", "꿔줘": "ask",
         "빌려줄게": "offer", "빌려줄께": "offer", "빌려주기": "offer", "꿔줄게": "offer",
         "갚기": "pay", "상환": "pay", "갚아": "pay", "갚을게": "pay", "대출상환": "pay",
         "빚": "list", "내빚": "list", "내대출": "list", "대출목록": "list", "대출현황": "list", "대출내역": "list"}
RATE_LINE = " · ".join(f"{r}%" for r in RATES)
HOW = ("🏦 <b>은행 대출</b>  <b>.은행대출 100000</b>  → 기간을 고르면 이자가 정해져요\n"
       "┗ " + " · ".join(f"{n} {r}%" for _, n, r in BANK) + "\n"
       "🤝 <b>회원끼리</b> (상대 글에 답장)\n"
       "┗ <b>.빌려줘 100000</b>  빌려 달라고 하기\n┗ <b>.빌려줄게 100000</b>  빌려주겠다고 하기\n"
       "┗ 이자와 기간은 버튼으로 골라요\n"
       "┗ 글로 바로 정하려면 <b>.빌려줄게 100000 20% 2일</b>\n"
       "💸 <b>.갚기</b> · <b>.갚기 100000</b>   📋 <b>.빚</b>\n"
       "<i>기한이 되면 지갑에서 자동으로 갚아요. 모자라면 연체라서 새 대출이 막히고, 10분마다 지갑의 절반이 갚는 데 쓰여요.</i>")


def setup() -> None:
    G.db.execute("CREATE TABLE IF NOT EXISTS loans(id INTEGER PRIMARY KEY, chat_id INTEGER, lender INTEGER, lname TEXT, user_id INTEGER, name TEXT, "
                 "amt INTEGER, rate INTEGER, owe INTEGER, t REAL, due REAL, late REAL DEFAULT 0, done INTEGER DEFAULT 0)")
    G.db.commit()


COLS = "id, chat_id, lender, lname, user_id, name, amt, rate, owe, t, due, late"


def _rows(where, *a) -> list:
    return [dict(zip(COLS.split(", "), r)) for r in G.db.execute(f"SELECT {COLS} FROM loans WHERE done=0 AND {where} ORDER BY due, id", a).fetchall()]


def _points(chat, uid) -> int:
    r = G.db.execute("SELECT points FROM wallet WHERE chat_id=? AND user_id=?", (chat, uid)).fetchone()
    return r[0] if r else 0


def _when(ts) -> str:
    t = dt.datetime.fromtimestamp(ts, KST)
    return f"{t.month}월 {t.day}일 {t.hour:02d}:{t.minute:02d}"


def _who(uid, name) -> str:
    return G.mention(_User(uid, name)) if uid else "🏦 은행"


def _term(sec) -> str:
    return f"{sec // 86400}일" if sec % 86400 == 0 else f"{sec // H}시간"


def parse(raw):
    """'1조 20% 2일' → (금액 글, 이자 or None, 초 or None). 이자·기간이 이상하면 ValueError(안내)"""
    t, rate, sec = raw.replace(",", ""), None, None
    m = re.search(r"(?:이자\s*)?(\d+)\s*(?:%|프로|퍼센트|퍼)|이자\s*(\d+)(?![해경조억만천백\d])", t)
    if "무이자" in t:
        rate, t = 0, t.replace("무이자", " ")
    elif m:
        rate = int(m[1] or m[2])
        t = t[:m.start()] + " " + t[m.end():]
        if rate not in RATES:
            raise ValueError(f"이자는 <b>{RATE_LINE}</b> 중에서만 정할 수 있어요.")
    m = re.search(r"(\d+)\s*(시간|일)", t)
    if m:
        sec = int(m[1]) * (H if m[2] == "시간" else 86400)
        t = t[:m.start()] + " " + t[m.end():]
        if not H <= sec <= 7 * 86400:
            raise ValueError("기간은 <b>1시간</b>부터 <b>7일</b>까지예요.")
    return "".join(t.split()), rate, sec


def lend(chat, lender, lname, uid, name, amt, rate, sec, now=None) -> dict:
    """실제로 돈이 오감 (여기는 await 없음 → 두 번 눌러도 한 번만)."""
    now = now or time.time()
    if lender:
        G.add_points(chat, lender, -amt)
    owe = amt * (100 + rate) // 100
    c = G.db.execute("INSERT INTO loans(chat_id, lender, lname, user_id, name, amt, rate, owe, t, due) VALUES(?,?,?,?,?,?,?,?,?,?)",
                     (chat, lender, lname, uid, name, amt, rate, owe, now, now + sec))
    G.add_points(chat, uid, amt)  # 빚을 적은 뒤에 (1조 이벤트에서 빌린 돈을 빼려고)
    G.db.commit()
    log.info("loan %d: %s->%s %d %d%% %ds", c.lastrowid, lender, uid, amt, rate, sec)
    return _rows("id=?", c.lastrowid)[0]


def pay(ln, n, now=None) -> int:
    """n 만큼 갚음 → 남은 빚"""
    n = max(0, min(n, ln["owe"], _points(ln["chat_id"], ln["user_id"])))
    if not n:
        return ln["owe"]
    G.add_points(ln["chat_id"], ln["user_id"], -n)
    if ln["lender"]:
        G.add_points(ln["chat_id"], ln["lender"], n)
    ln["owe"] -= n
    G.db.execute("UPDATE loans SET owe=?, done=? WHERE id=?", (ln["owe"], int(not ln["owe"]), ln["id"]))
    G.db.commit()
    log.info("loan %d paid %d left %d", ln["id"], n, ln["owe"])
    return ln["owe"]


def blocked(chat, uid) -> str:
    mine = _rows("chat_id=? AND user_id=?", chat, uid)
    if any(x["late"] for x in mine):
        return "🚫 연체된 빚이 있어서 새로 빌릴 수 없어요. 먼저 <b>.갚기</b>로 갚아 주세요."
    return f"🚫 빚은 한 번에 {MAX_OPEN}개까지예요. <b>.빚</b>으로 확인해 주세요." if len(mine) >= MAX_OPEN else ""


def _btn(text, data, style=None):
    return InlineKeyboardButton(text, callback_data=data, api_kwargs={"style": style} if style else None)


async def handle(msg, user, cmd) -> bool:
    m = re.match(r"([가-힣]+)\s*(.*)", cmd.strip(), re.S)
    act = WORDS.get(m[1]) if m else None
    if not act:
        return False
    chat, raw = msg.chat_id, m[2].strip()
    bal = G.balance(chat, user)
    if act == "bank" and raw in ("목록", "현황", "내역"):
        act = "list"
    if act == "bank" and raw.startswith("상환"):
        act, raw = "pay", raw[2:].strip()
    if act == "list":
        await G.say(msg, board(chat, user))
        return True
    if act == "pay":
        await _pay(msg, user, raw, bal)
        return True
    r = msg.reply_to_message
    if m[1] == "대출" and raw and r and r.sender_chat is None and r.from_user and not r.from_user.is_bot and r.from_user.id != user.id:
        act = "ask"  # 다른 사람 글에 답장으로 .대출 → 그 사람에게
    if act == "bank" and not raw:
        await G.say(msg, f"{HOW}\n\n🏦 {_limit(chat, user.id)}")
        return True
    try:
        tok, rate, sec = parse(raw)
    except ValueError as e:
        await G.say(msg, f"🤔 {e}")
        return True
    if act == "bank" and m[1] == "대출" and rate is not None:  # 이자까지 썼으면 회원끼리인데 답장을 빠뜨린 것
        act = "ask"
    if act == "bank":
        await _bank(msg, user, tok)
        return True
    foe = r.from_user if r and r.sender_chat is None else None
    if foe is None or foe.is_bot or foe.id == user.id or not tok:
        await G.say(msg, "🤝 상대가 쓴 글에 <b>답장</b>으로 보내 주세요.\n<b>.빌려줘 100000</b>  빌려 달라고 하기\n<b>.빌려줄게 100000</b>  빌려주겠다고 하기\n"
                         "이자와 기간은 버튼으로 골라요. 글로 정하려면 <b>.빌려줄게 100000 20% 3일</b>")
        return True
    his = G.balance(chat, foe)
    lender, borrower = (foe, user) if act == "ask" else (user, foe)
    have = his if act == "ask" else bal
    amt = G.parse_amount(tok, have)
    if not amt or amt <= 0 or amt > MAX_AMT:
        await G.say(msg, "🤔 금액을 이해하지 못했어요. 예) <b>.대출 100000 20%</b>")
        return True
    if amt > have:
        await G.say(msg, f"💸 {G.mention(lender)} 님 지갑이 모자라요. (지갑 {short(have)})")
        return True
    no = blocked(chat, borrower.id)
    if no:
        await G.say(msg, no if act == "ask" else f"🚫 {G.mention(borrower)} 님은 연체 중이거나 빚이 너무 많아서 빌려줄 수 없어요.")
        return True
    sec, now = sec or 86400, time.time()
    for k, v in G.db.execute("SELECT k, v FROM kv WHERE k LIKE ?", (f"loanq:{chat}:%",)).fetchall():
        d = json.loads(v)
        if now - d["t"] > ASK_WAIT or d["by"] == user.id:  # 지난 것, 내가 새로 신청하면 앞의 것은 취소
            G.db.execute("DELETE FROM kv WHERE k=?", (k,))
    qid = uuid.uuid4().hex[:10]
    d = {"l": lender.id, "ln": lender.full_name, "u": borrower.id, "un": borrower.full_name, "amt": amt, "rate": rate, "sec": sec, "by": user.id, "to": foe.id, "t": now}
    G.db.execute("INSERT INTO kv(k, v) VALUES(?,?)", (f"loanq:{chat}:{qid}", json.dumps(d, ensure_ascii=False)))
    G.db.commit()
    text, kb = _card(d, qid)
    await G.say(msg, text, reply_markup=kb)
    return True


def _card(d, qid):
    """신청 글과 버튼. 이자를 아직 안 골랐으면 고르는 화면, 골랐으면 상대가 수락하는 화면"""
    by, to = _who(d["by"], d["ln"] if d["by"] == d["l"] else d["un"]), _who(d["to"], d["ln"] if d["to"] == d["l"] else d["un"])
    head = f"💵 {by} 님이 {to} 님께 <b>빌려준대요</b>" if d["by"] == d["l"] else f"🙏 {by} 님이 {to} 님께 <b>빌려 달래요</b>"
    money = lambda r: short(d["amt"] * (100 + r) // 100)
    if d["rate"] is None:
        text = (f"{head}\n\n💰 빌리는 돈 <b>{short(d['amt'])}</b>\n⏰ 기간 <b>{_term(d['sec'])}</b>\n\n📈 <b>이자를 골라 주세요</b>\n"
                + "\n".join(f"┗ {r}%: 갚을 돈 <b>{money(r)}</b>" for r in RATES) + f"\n\n{by} 님만 고를 수 있어요. <i>({ASK_WAIT // 60}분 안에)</i>")
        rates = [_btn(f"이자 {r}%", f"ln:r:{qid}:{r}", "primary") for r in RATES]
        terms = [_btn(("✅ " if t == d["sec"] else "⏰ ") + _term(t), f"ln:t:{qid}:{t}") for t in TERMS]
        return text, InlineKeyboardMarkup([rates[:3], rates[3:], terms, [_btn("✖️ 취소", f"ln:n:{qid}", "danger")]])
    return (f"{head}\n\n💰 빌리는 돈 <b>{short(d['amt'])}</b>\n📈 이자 <b>{d['rate']}%</b> → 갚을 돈 <b>{money(d['rate'])}</b>\n⏰ 기간 <b>{_term(d['sec'])}</b>\n\n"
            f"{to} 님만 수락할 수 있어요. <i>({ASK_WAIT // 60}분 안에)</i>",
            InlineKeyboardMarkup([[_btn("✅ 수락", f"ln:y:{qid}", "success"), _btn("🙅 취소·거절", f"ln:n:{qid}", "danger")]]))


def _bank_no(chat, uid, amt) -> str:
    if _rows("chat_id=? AND user_id=? AND lender=0", chat, uid):
        return "🏦 은행 대출은 한 번에 하나만 돼요. <b>.갚기</b>로 갚고 다시 빌려 주세요."
    lim = salary.bank_limit(chat, uid)
    return blocked(chat, uid) or (f"🏦 {_limit(chat, uid)}" if amt > lim else "")


def _limit(chat, uid) -> str:
    lv = salary.level(chat, uid)
    up = f" · Lv.{lv + 1}이 되면 {short(salary.job(lv + 1)[2])}" if lv < len(salary.JOBS) else ""
    return f"은행 한도 <b>{short(salary.job(lv)[2])}</b> (지금 Lv.{lv}{up})"


async def _bank(msg, user, tok) -> None:
    chat = msg.chat_id
    lim = salary.bank_limit(chat, user.id)
    amt = lim if tok in ("최대", "한도") else G.parse_amount(tok, lim) if tok else None
    if not amt or amt <= 0:
        await G.say(msg, "🤔 금액을 이해하지 못했어요. 예) <b>.은행대출 100000</b> · <b>.은행대출 최대</b>")
        return
    no = _bank_no(chat, user.id, amt)
    if no:
        await G.say(msg, no)
        return
    kb = [_btn(f"{n} · 이자 {r}%", f"ln:b:{user.id}:{amt}:{i}") for i, (_, n, r) in enumerate(BANK)]
    await G.say(msg, f"🏦 <b>은행 대출</b>\n{G.mention(user)} 님 · <b>{short(amt)}</b>\n\n언제까지 갚을지 골라 주세요. 오래 빌릴수록 이자가 높아요.\n" +
                "\n".join(f"┗ {n}: 갚을 돈 <b>{short(amt * (100 + r) // 100)}</b>" for _, n, r in BANK),
                reply_markup=InlineKeyboardMarkup([kb[i:i + 2] for i in (0, 2, 4)] + [[_btn("✖️ 취소", f"ln:c:{user.id}", "danger")]]))


async def _pay(msg, user, raw, bal) -> None:
    chat, r = msg.chat_id, msg.reply_to_message
    mine = _rows("chat_id=? AND user_id=?", chat, user.id)
    if r and r.from_user and any(x["lender"] == r.from_user.id for x in mine):  # 그 사람한테 빌린 것부터
        mine = [x for x in mine if x["lender"] == r.from_user.id]
    if not mine:
        await G.say(msg, "🎉 갚을 빚이 없어요!")
        return
    n = sum(x["owe"] for x in mine) if raw in ("", "전부", "다", "올인") else G.parse_amount("".join(raw.split()), bal)
    if not n or n <= 0:
        await G.say(msg, "🤔 금액을 이해하지 못했어요. 예) <b>.갚기</b> · <b>.갚기 100000</b>")
        return
    if bal <= 0:
        await G.say(msg, "💸 지갑이 비어 있어서 갚을 수 없어요.")
        return
    n, out = min(n, bal), []
    for x in mine:
        if n <= 0:
            break
        before = x["owe"]
        left = pay(x, n)
        n -= before - left
        out.append(f"┗ {_who(x['lender'], x['lname'])} <b>{short(before - left)}</b>" + (" ✅ 다 갚음" if not left else f" (남은 빚 {short(left)})"))
    await G.say(msg, f"💸 {G.mention(user)} 님이 빚을 갚았어요\n" + "\n".join(out) + f"\n💰 지갑 {short(_points(chat, user.id))}")


def board(chat, user) -> str:
    owe, own = _rows("chat_id=? AND user_id=?", chat, user.id), _rows("chat_id=? AND lender=?", chat, user.id)
    row = lambda x, w: f"┗ {w} <b>{short(x['owe'])}</b> · 이자 {x['rate']}% · " + ("🚨 연체 중" if x["late"] else f"{_when(x['due'])}까지")
    out = [f"📋 <b>{G.mention(user)} 님의 대출</b>"]
    out.append("\n💳 <b>갚을 돈</b>\n" + ("\n".join(row(x, _who(x["lender"], x["lname"])) for x in owe) if owe else "┗ 없어요"))
    out.append("\n💵 <b>받을 돈</b>\n" + ("\n".join(row(x, _who(x["user_id"], x["name"])) for x in own[:10]) if own else "┗ 없어요"))
    return "\n".join(out)


async def _edit(message, text, kb=None) -> None:
    try:
        await message.edit_text(G.prem_fn(text), parse_mode="HTML", reply_markup=kb)
    except Exception as e:
        log.warning("loan edit failed: %r", e)


async def on_button(update, context) -> None:
    q = update.callback_query
    _, act, *a = q.data.split(":")
    chat, uid = q.message.chat_id, q.from_user.id
    if act in "bc":
        if uid != int(a[0]):
            await q.answer("신청한 사람만 누를 수 있어요 🙅")
            return
        if act == "c":
            await q.answer()
            await _edit(q.message, "🏦 대출을 취소했어요.")
            return
        amt, (sec, _, rate) = int(a[1]), BANK[int(a[2])]
        G.balance(chat, q.from_user)
        no = _bank_no(chat, uid, amt)
        if no:
            await q.answer(re.sub(r"<[^>]+>", "", no), show_alert=True)
            return
        x = lend(chat, 0, "은행", uid, q.from_user.full_name, amt, rate, sec)
        await q.answer()
        await _edit(q.message, _done(x))
        return
    k = f"loanq:{chat}:{a[0]}"
    r = G.db.execute("SELECT v FROM kv WHERE k=?", (k,)).fetchone()
    d = json.loads(r[0]) if r else None
    if not d or time.time() - d["t"] > ASK_WAIT:
        await q.answer("이미 끝났거나 시간이 지난 신청이에요")
        await _edit(q.message, "⌛ 시간이 지나거나 새 신청이 있어서 사라진 대출 신청이에요. (포인트는 그대로)") if q.message.reply_markup else None
        return
    if act in "rt":  # 이자·기간 고르기: 신청한 사람만, 이자를 고르면 끝 (그 뒤엔 안 바뀜)
        if uid != d["by"]:
            await q.answer("신청한 사람만 고를 수 있어요 🙅")
            return
        v = int(a[1])
        if d["rate"] is not None or v not in (RATES if act == "r" else TERMS) or (act == "t" and v == d["sec"]):
            await q.answer()
            return
        d["rate" if act == "r" else "sec"] = v
        d["t"] = time.time()
        G.db.execute("UPDATE kv SET v=? WHERE k=?", (json.dumps(d, ensure_ascii=False), k))
        G.db.commit()
        await q.answer(f"이자 {v}%" if act == "r" else f"기간 {_term(v)}")
        await _edit(q.message, *_card(d, a[0]))
        return
    if act == "y" and d["rate"] is None:
        await q.answer("아직 이자를 고르는 중이에요 ⏳")
        return
    if uid != d["to"] and not (act == "n" and uid == d["by"]):
        await q.answer("상대가 수락해야 돼요 ⏳" if uid == d["by"] else "신청받은 사람만 누를 수 있어요 🙅")
        return
    drop = lambda: (G.db.execute("DELETE FROM kv WHERE k=?", (k,)), G.db.commit())
    if act == "n":
        drop()
        await q.answer()
        await _edit(q.message, f"↩️ {_who(uid, q.from_user.full_name)} 님이 대출을 " + ("거절했어요." if uid == d["to"] else "취소했어요."))
        return
    if _points(chat, d["l"]) < d["amt"]:
        await q.answer(f"빌려주는 분 지갑이 모자라요 (지금 {short(_points(chat, d['l']))})", show_alert=True)
        return
    if blocked(chat, d["u"]):
        await q.answer("빌리는 분이 연체 중이거나 빚이 너무 많아요", show_alert=True)
        return
    drop()
    x = lend(chat, d["l"], d["ln"], d["u"], d["un"], d["amt"], d["rate"], d["sec"])
    await q.answer()
    await _edit(q.message, _done(x))


def _done(x) -> str:
    return (f"✅ <b>대출 완료!</b>\n{_who(x['lender'], x['lname'])} → {_who(x['user_id'], x['name'])}\n\n💰 빌린 돈 <b>{short(x['amt'])}</b>\n"
            f"📈 이자 {x['rate']}% → 갚을 돈 <b>{short(x['owe'])}</b>\n⏰ <b>{_when(x['due'])}</b>까지\n\n<b>.갚기</b>로 먼저 갚아도 돼요. 기한이 되면 지갑에서 자동으로 갚아요.")


def collect(now=None) -> list:
    """기한이 된 대출을 지갑에서 갚음 → [(방, 알릴 글)]"""
    now, out = now or time.time(), []
    for x in _rows("due<=? AND late<=?", now, now - SEIZE_GAP):
        have, late = _points(x["chat_id"], x["user_id"]), x["late"]
        before = x["owe"]
        left = pay(x, have if not late else have // 2 if have > 1 else have)
        who, to = _who(x["user_id"], x["name"]), _who(x["lender"], x["lname"])
        if not left:
            out.append((x["chat_id"], f"⏰ <b>대출 만기</b>\n{who} 님이 {to}에 <b>{short(before)}</b>를 갚았어요. ✅" if not late else f"✅ {who} 님이 {to}에 연체한 빚을 모두 갚았어요!"))
            continue
        G.db.execute("UPDATE loans SET late=? WHERE id=?", (now, x["id"]))
        if not late:
            log.info("loan %d late, left %d", x["id"], left)
            out.append((x["chat_id"], f"🚨 <b>대출 연체</b>\n{who} 님이 {to}에 갚을 돈이 모자라요.\n갚은 돈 {short(before - left)} · 남은 빚 <b>{short(left)}</b>\n"
                                      "<i>다 갚을 때까지 새 대출이 막히고, 10분마다 지갑의 절반이 갚는 데 쓰여요.</i>"))
        G.db.commit()
    return out


async def tick(context) -> None:
    for chat, text in collect():
        try:
            await context.bot.send_message(rooms.play(chat), G.prem_fn(text), parse_mode="HTML")
        except Exception as e:
            log.warning("loan notice failed: %r", e)
