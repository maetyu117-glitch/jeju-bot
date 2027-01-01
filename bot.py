"""제주유흥도감 그룹·채널 관리 봇.

기능: 환영 인사, 고정 공지, 링크·홍보 삭제, 도배 방지, 입장·퇴장 알림 숨기기,
출석·운세·뉴스·내정보·랭킹(제주 칭호), 1시간 자동 광고.
설정은 .env (BOT_TOKEN, GROUP_ID, CHANNEL_URL, GROUP_URL).
"""
import asyncio
import datetime as dt
from telegram.request import HTTPXRequest
import boss
import evad
import gate
import pause
import who
import jo
import attend
import box
import newbok
import season
import wins
import event
import fast
import games
import leave
import clips
from duel import short as duel_short
import subin
import loan
import party
import salary
import work
import comp
import delivery
import heist
import mission
import rain
import beg
import store
import rooms
import sports
import number
import winners
import josa
import news9
import give
import talk
import quiz
import ox
import typo
import volcano
import fight
import hashlib
import json
import socket
import html
import logging
import os
import re
import sqlite3

import bigdb
import time
import xml.etree.ElementTree as ET
from collections import defaultdict, deque
from pathlib import Path
from typing import Optional

import httpx
from dotenv import load_dotenv
from telegram import (BotCommand, BotCommandScopeAllGroupChats, CallbackQuery, ChatPermissions,
                      InlineKeyboardButton, InlineKeyboardMarkup, Message, Update)
from telegram.constants import ChatMemberStatus, ParseMode
from telegram.ext import (Application, CallbackQueryHandler, ChatJoinRequestHandler, ChatMemberHandler, CommandHandler, ContextTypes, MessageHandler, TypeHandler,
                          filters)

BASE = Path(__file__).resolve().parent
load_dotenv(BASE / ".env")

TOKEN = os.environ["BOT_TOKEN"]
GROUP_ID = int(os.environ.get("GROUP_ID", "0") or 0)
CHANNEL_URL = os.environ.get("CHANNEL_URL", "")
GROUP_URL = os.environ.get("GROUP_URL", "")
CHANNEL_ID = int(os.environ.get("CHANNEL_ID", "0") or 0)
KST = dt.timezone(dt.timedelta(hours=9))
HASHTAGS = "#제주 #제주도 #제주유흥도감 #제주밤문화 #제주핫플"
AD_INTERVAL = 60 * 60

logging.basicConfig(format="%(asctime)s %(levelname)s %(name)s: %(message)s", level=logging.INFO)
logging.getLogger("httpx").setLevel(logging.WARNING)
log = logging.getLogger("jejubot")
logging.getLogger("apscheduler").setLevel(logging.ERROR)  # 몇 초마다 도는 일은 기록하지 않음

# ---------------------------------------------------------------- DB
db = bigdb.connect(BASE / "jeju.db", check_same_thread=False)  # 해 단위까지
db.executescript("""
CREATE TABLE IF NOT EXISTS users(
  chat_id INTEGER, user_id INTEGER, name TEXT, xp INTEGER DEFAULT 0,
  last_attend TEXT, streak INTEGER DEFAULT 0, attend_total INTEGER DEFAULT 0,
  last_msg REAL DEFAULT 0, PRIMARY KEY(chat_id, user_id));
CREATE TABLE IF NOT EXISTS ads(id INTEGER PRIMARY KEY AUTOINCREMENT,
  chat_id INTEGER, from_msg INTEGER, last_post INTEGER);
CREATE TABLE IF NOT EXISTS kv(k TEXT PRIMARY KEY, v TEXT);
""")
db.commit()


def kv_get(k: str) -> Optional[str]:
    r = db.execute("SELECT v FROM kv WHERE k=?", (k,)).fetchone()
    return r[0] if r else None


def kv_set(k: str, v: str) -> None:
    db.execute("INSERT OR REPLACE INTO kv VALUES(?,?)", (k, v))
    db.commit()


def get_user(chat_id: int, user) -> sqlite3.Row:
    db.execute("INSERT OR IGNORE INTO users(chat_id,user_id,name) VALUES(?,?,?)",
               (chat_id, user.id, user.full_name))
    db.execute("UPDATE users SET name=? WHERE chat_id=? AND user_id=?",
               (user.full_name, chat_id, user.id))
    db.commit()  # 바로 커밋해야 다른 곳에서 DB가 잠기지 않음
    db.row_factory = sqlite3.Row
    row = db.execute("SELECT * FROM users WHERE chat_id=? AND user_id=?", (chat_id, user.id)).fetchone()
    db.row_factory = None
    return row


# ---------------------------------------------------------------- 레벨·칭호
TITLES = [(1, "🧳 관광객"), (3, "🍊 귤따는사람"), (6, "🐴 조랑말기수"),
          (10, "🌊 해녀"), (15, "🌋 한라산지기"), (20, "👑 제주도민")]


def level_of(xp: int) -> int:
    return xp // 100 + 1


def title_of(level: int) -> str:
    t = TITLES[0][1]
    for lv, name in TITLES:
        if level >= lv:
            t = name
    return t


async def add_xp(msg: Message, user, amount: int) -> None:
    row = get_user(msg.chat_id, user)
    before = level_of(row["xp"])
    db.execute("UPDATE users SET xp=xp+? WHERE chat_id=? AND user_id=?", (amount, msg.chat_id, user.id))
    db.commit()
    after = level_of(row["xp"] + amount)
    if after > before:
        old_t, new_t = title_of(before), title_of(after)
        text = f"🎉 {mention(user)} 님 레벨 업! <b>Lv.{after}</b>"
        if new_t != old_t:
            text += f"\n칭호가 <b>{new_t}</b>(으)로 바뀌었습니다!"
        text += salary.level_up(msg.chat_id, user, after)
        await msg.chat.send_message(prem(text), parse_mode=ParseMode.HTML)


def mention(user) -> str:
    return f'<a href="tg://user?id={user.id}">{html.escape(user.full_name)}</a>'


# ---------------------------------------------------------------- 프리미엄 이모지
# premium_map.json: {"🔥": "커스텀이모지ID", ...}
# 관리자가 봇 1:1 대화창에 프리미엄 이모지를 보내면 ID를 알아내 자동으로 추가한다.
PREMIUM_FILE = BASE / "premium_map.json"


def load_premium() -> dict:
    try:
        return json.loads(PREMIUM_FILE.read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        return {}


PREMIUM = load_premium()
_TAG_SPLIT = re.compile(r"(<[^>]+>)")


def prem(text: str) -> str:
    """HTML 글 속 일반 이모지를 프리미엄(커스텀) 이모지로 바꾼다. 태그 안은 건드리지 않음."""
    text = josa.fix(text)  # 금액 뒤 '을·를' 맞추기
    if not PREMIUM:
        return text
    keys = sorted(PREMIUM, key=len, reverse=True)
    pat = re.compile("|".join(re.escape(k) for k in keys))
    count = [0]

    def sub(m):
        if count[0] >= 90:  # 한 메시지에 커스텀 이모지 100개 제한
            return m.group(0)
        count[0] += 1
        return f'<tg-emoji emoji-id="{PREMIUM[m.group(0)]}">{m.group(0)}</tg-emoji>'

    parts = _TAG_SPLIT.split(text)
    return "".join(p if p.startswith("<") else pat.sub(sub, p) for p in parts)


async def say(msg: Message, text: str, **kw) -> Message:
    kw.setdefault("parse_mode", ParseMode.HTML)
    text = prem(text)
    return await fast.patient(lambda: msg.reply_text(text, **kw))


def btn(text: str, url: str, emoji: Optional[str] = None, style: str = "primary") -> InlineKeyboardButton:
    """색 버튼(primary 파랑/success 초록/danger 빨강) + 프리미엄 아이콘."""
    extra = {"style": style}
    if emoji and emoji in PREMIUM:
        extra["icon_custom_emoji_id"] = PREMIUM[emoji]
        text = text.replace(emoji, "").strip()
    return InlineKeyboardButton(text, url=url, api_kwargs=extra)


def channel_kb() -> Optional[InlineKeyboardMarkup]:
    if not CHANNEL_URL:
        return None
    return InlineKeyboardMarkup([[btn("📢 공식 채널 바로가기", CHANNEL_URL, "📢")]])


# ---------------------------------------------------------------- 관리자 판별
_admin_cache = {}  # chat_id -> (ts, set)


async def is_admin(context: ContextTypes.DEFAULT_TYPE, chat_id: int, user_id: int) -> bool:
    ts, ids = _admin_cache.get(chat_id, (0, set()))
    if time.time() - ts > 300:
        admins = await context.bot.get_chat_administrators(chat_id)
        ids = {a.user.id for a in admins}
        _admin_cache[chat_id] = (time.time(), ids)
    return user_id in ids


def in_group(update: Update) -> bool:
    c = update.effective_chat
    return c is not None and c.type in ("group", "supergroup") and (not GROUP_ID or c.id == GROUP_ID or rooms.ours(c.id))


async def banner_file_id(context: ContextTypes.DEFAULT_TYPE, chat_id: int) -> Optional[str]:
    """그룹 사진을 배너로 사용 (그룹 사진 원본을 받아 사진 메시지로 올림)."""
    cached = kv_get(f"banner:{chat_id}")
    if cached:
        return cached
    chat = await context.bot.get_chat(chat_id)
    if not chat.photo:
        return None
    f = await context.bot.get_file(chat.photo.big_file_id)
    data = await f.download_as_bytearray()
    return bytes(data)  # 첫 전송 후 file_id 로 캐시


async def send_banner(context, chat_id: int, caption: str, kb=None) -> Message:
    caption = prem(caption)
    photo = await banner_file_id(context, chat_id)
    if photo:
        m = await context.bot.send_photo(chat_id, photo, caption=caption, parse_mode=ParseMode.HTML, reply_markup=kb)
        kv_set(f"banner:{chat_id}", m.photo[-1].file_id)
        return m
    return await context.bot.send_message(chat_id, caption, parse_mode=ParseMode.HTML, reply_markup=kb)


# ---------------------------------------------------------------- 환영 인사
LINE = "━━━━━━━━━━━━━━━━"

RULES = ("📌 <b>방 규칙</b>\n"
         "┣ 🔇 욕설·비방 금지\n"
         "┣ 💎 서로 존중하기\n"
         "┗ 🚪 <b>한 번 나가면 재입장 불가</b> (자동 차단)")

COMMANDS = ("🎮 <b>놀거리</b> <i>(앞에 . 이나 / 붙이기!)</i>\n"
            "┣ 📅 .출석 · 🔮 .운세 · 📰 .뉴스\n"
            "┣ 👤 .내정보 · 🔎 .정보(답장) · 🏆 .랭킹 · 📢 .채널 · 🎮 .메뉴\n"
            "┣ 🎰 .게임 · 💰 .지갑 · 💵 .돈받기 · 🎟 .로또\n"
            "┗ 🏇 .경마 · 🪜 .사다리 · 🏝 .일터 · 📈 .주식")

ROADMAP = "🧳 → 🍊 → 🐴 → 🌊 → 🌋 → 👑"


def welcome_text(user, gift: int = 0) -> str:
    present = f"💰 <b>입장 선물 {games.fmt(gift)}</b>를 지갑에 넣어 드렸어요! <b>.지갑</b>\n" if gift else ""
    return (f"{LINE}\n🌴 <b>WELCOME TO 제주유흥도감</b> 🌴\n{LINE}\n\n"
            f"✨ {mention(user)} 님, 반가워요! ✨\n"
            f"<blockquote>제주 밤문화 · 핫플 · 맛집\n실시간 정보를 함께 나누는 방입니다 🍹</blockquote>\n"
            f"{RULES}\n\n"
            + ("🔒 <b>공식 채널을 구독하면 채팅할 수 있어요!</b> 아래 버튼 👇\n\n" if gate.on() else "") +
            f"{present}🎁 <b>지금 바로 '.출석'</b> 치고 상금도 받아 보세요!\n{ROADMAP}\n{LINE}")


def share_url() -> str:
    from urllib.parse import quote
    return ("https://t.me/share/url?url=" + quote(GROUP_URL, safe="")
            + "&text=" + quote("🌴 제주 밤문화·핫플·맛집 실시간 정보방 제주유흥도감! 같이 들어와요 🍹", safe=""))


def cbtn(text: str, data: str, emoji: Optional[str] = None, style: Optional[str] = None) -> InlineKeyboardButton:
    """누르면 봇이 반응하는 버튼."""
    extra = {}
    if style:
        extra["style"] = style
    if emoji and emoji in PREMIUM:
        extra["icon_custom_emoji_id"] = PREMIUM[emoji]
        text = text.replace(emoji, "").strip()
    return InlineKeyboardButton(text, callback_data=data, api_kwargs=extra or None)


def room_row(chat=0) -> list:
    """다른 방으로 가는 버튼 (연결된 방만, 지금 있는 방은 빼고)"""
    row = []
    g = rooms.url("game") if chat != rooms.game() else ""
    if g:
        row.append(rooms.button("게임방 입장", g, "🎮", "danger"))
    if rooms.url("sports"):
        row.append(rooms.button("스포츠방 입장", rooms.url("sports"), "⚽", "success"))
    if chat and chat == rooms.game() and GROUP_URL:
        row.append(rooms.button("소통방 가기", GROUP_URL, "💬", "primary"))
    return [row] if row else []


def game_rows(chat=0) -> list:
    if pause.moved(chat or GROUP_ID) and chat != rooms.game():   # 게임을 게임방으로 옮겼으면 소통방에서 되는 것만
        return room_row(chat) + [[cbtn("✅ 출석", "g:출석", "✅", "success"), cbtn("🔮 운세", "g:운세", "🔮", "primary"), cbtn("📰 뉴스", "g:뉴스", "📰", "primary")],
                                 [cbtn("👤 내정보", "g:내정보", "👤", "primary"), cbtn("🏆 랭킹", "g:랭킹", "🏆", "danger"), cbtn("💰 지갑", "g:지갑", "💰", "success")]]
    return [[cbtn("📅 출석", "g:출석", "📅", "success"), cbtn("🔮 운세", "g:운세", "🔮", "primary"),
             cbtn("📰 뉴스", "g:뉴스", "📰", "primary")],
            [cbtn("👤 내정보", "g:내정보", "👤"), cbtn("🏆 랭킹", "g:랭킹", "🏆", "danger")],
            [cbtn("🎰 게임", "g:게임", "🎰", "success"), cbtn("💰 지갑", "g:지갑", "💰"),
             cbtn("💵 돈받기", "g:돈받기", "💵", "primary")],
            [cbtn("🏝 일터", "g:일터", "🏝", "primary"), cbtn("📈 주식", "g:주식", "📈", "danger"),
             cbtn("💼 내주식", "g:내주식", "💼")]] + room_row(chat)


def game_kb(chat=0) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(game_rows(chat))


def notice_kb() -> InlineKeyboardMarkup:
    rows = game_rows()
    if CHANNEL_URL:
        rows.append([btn("📢 공식 채널 바로가기", CHANNEL_URL, "📢")])
    if GROUP_URL:
        rows.append([btn("친구 초대하기", share_url(), "💋", style="success")])
    return InlineKeyboardMarkup(rows)


def welcome_kb(chat_id: int) -> InlineKeyboardMarkup:
    row = []
    if CHANNEL_URL:
        row.append(btn("📢 공식 채널", CHANNEL_URL, "📢"))
    nid = kv_get(f"notice_msg:{chat_id}")
    if nid:
        row.append(btn("📌 공지 보기", f"https://t.me/c/{str(chat_id)[4:]}/{nid}", "📌", style="success"))
    rows = ([row] if row else []) + room_row(chat_id)
    return InlineKeyboardMarkup(rows) if rows else None


async def on_join(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not in_group(update):
        return
    msg = update.message
    try:
        await msg.delete()  # 입장 알림 숨기기
    except Exception:
        pass
    for user in msg.new_chat_members:
        if msg.chat_id == rooms.game() and not user.is_bot:  # 게임방은 짧게 (선물은 본방에서)
            await context.bot.send_message(msg.chat_id, prem(f"🎰 {mention(user)} 님, 전국 게임방에 오신 걸 환영해요!\n┣ <b>.게임</b> 게임 목록 · <b>.지갑</b> 내 지갑\n┗ 처음이면 <b>{games.fmt(games.START_POINTS)}</b>으로 시작해요"), parse_mode=ParseMode.HTML,
                                           reply_markup=InlineKeyboardMarkup(room_row(msg.chat_id)) if room_row(msg.chat_id) else None)
            continue
        await welcome(context, msg.chat_id, user)


async def welcome(context: ContextTypes.DEFAULT_TYPE, chat_id: int, user) -> None:
    """환영 인사. 입장 알림과 멤버 변경 소식 중 먼저 온 쪽에서 한 번만 (10분 안에 두 번 안 함)."""
    if user.is_bot or db.execute("SELECT 1 FROM daylog WHERE chat_id=? AND user_id=? AND kind='join' AND ts>?",
                                 (chat_id, user.id, time.time() - 600)).fetchone():
        return
    news9.note(chat_id, user.id, "join")  # 여기까지 기다림(await) 없이 → 겹치지 않음
    get_user(chat_id, user)
    gift = give.join(chat_id, user)
    # 소통방이라 환영 인사는 지우지 않고 사람마다 남김
    m = await send_banner(context, chat_id, welcome_text(user, gift), welcome_kb(chat_id))
    kv_set(f"welcome_msg:{chat_id}", str(m.message_id))
    log.info("welcome sent %s", user.id)


async def on_member(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """멤버가 들어오고 나간 소식 (방에 입장 알림이 안 떠도 봇에는 옴)."""
    c = update.chat_member
    inside = lambda m: m.status in ("member", "administrator", "creator") or (m.status == "restricted" and m.is_member)
    if c.chat.id == GROUP_ID and not inside(c.old_chat_member) and inside(c.new_chat_member):
        await welcome(context, c.chat.id, c.new_chat_member.user)
        return
    await leave.on_member(update, context)


async def on_leave(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if in_group(update):
        try:
            await update.message.delete()  # 퇴장 알림 숨기기
        except Exception:
            pass


async def cmd_welcome(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """관리자용 환영 메시지 미리보기."""
    if not in_group(update) or not await is_admin(context, update.effective_chat.id, update.effective_user.id):
        return
    chat_id = update.effective_chat.id
    prev = kv_get(f"welcome_msg:{chat_id}")
    for mid in ([int(prev)] if prev else []) + [update.message.message_id]:
        try:  # 예전 환영 메시지와 명령어 메시지는 지움
            await context.bot.delete_message(chat_id, mid)
        except Exception:
            pass
    m = await send_banner(context, chat_id, welcome_text(update.effective_user), welcome_kb(chat_id))
    kv_set(f"welcome_msg:{chat_id}", str(m.message_id))  # 다음 입장 때 미리보기는 자동 삭제


# ---------------------------------------------------------------- 고정 공지
def notice_text() -> str:
    return (f"{LINE}\n📢 <b>제주유흥도감 공지</b> 📢\n{LINE}\n\n"
            "<blockquote>🌴 제주 밤문화 · 핫플 · 맛집\n실시간 정보공유방 🌴</blockquote>\n"
            f"{RULES}\n\n"
            "🎁 <b>출석 이벤트</b>\n"
            "┣ 매일 '.출석' 한 마디면 상금 + 경험치\n"
            "┗ 🔥 선착순·연속 보너스는 '.출석이벤트'\n\n"
            f"{COMMANDS}\n\n"
            f"👑 <b>칭호 로드맵</b>\n{ROADMAP}\n\n"
            f"{LINE}\n{HASHTAGS}")


async def post_notice(context: ContextTypes.DEFAULT_TYPE, chat_id: int, extra: list) -> None:
    """공지를 새로 올려 고정하고, 예전 공지(와 명령어 메시지)는 지움."""
    prev = kv_get(f"notice_msg:{chat_id}")
    m = await send_banner(context, chat_id, notice_text(), notice_kb())
    await context.bot.pin_chat_message(chat_id, m.message_id, disable_notification=True)
    kv_set(f"notice_msg:{chat_id}", str(m.message_id))
    kv_set("notice_last", str(time.time()))
    for mid in ([int(prev)] if prev else []) + extra:
        try:  # 예전 공지와 명령어 메시지는 지움
            await context.bot.delete_message(chat_id, mid)
        except Exception:
            pass


async def cmd_notice(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    chat = update.effective_chat
    if not in_group(update) or not await is_admin(context, chat.id, update.effective_user.id):
        return
    await post_notice(context, chat.id, [update.message.message_id])


NOTICE_EVERY = 5 * 3600


async def notice_job(context: ContextTypes.DEFAULT_TYPE) -> None:
    """5시간마다 소통방에 공지를 다시 올림 (예전 공지는 지워서 하나만 남김). 봇이 중간에 다시 켜져도 시간을 이어서 셈."""
    if not GROUP_ID:
        return
    now, last = time.time(), float(kv_get("notice_last") or 0)
    if last and now - last < NOTICE_EVERY:
        return
    kv_set("notice_last", str(now))  # 먼저 적어 둠 → 실패해도 도배되지 않음
    if not last:  # 처음 켰을 때는 지금부터 셈
        return
    try:
        await post_notice(context, GROUP_ID, [])
    except Exception as e:
        log.warning("hourly notice failed: %s", e)


def chbanner_text() -> str:
    """채널 고정 배너 글 (일반 이모지는 prem() 이 프리미엄으로 바꿈)."""
    return (f"{LINE}\n📢 <b>제주유흥도감 공식채널</b> 📢\n{LINE}\n\n"
            "🌴 <b>제주의 밤이 더 뜨겁다!</b> 🔥🔥\n"
            "<blockquote>✨ 제주 밤문화 · 핫플 · 맛집\n소식과 이벤트를 가장 먼저 ✨</blockquote>\n"
            "💎 <b>이런 소식을 올려요</b>\n"
            "┣ 🍹 제주 핫플 · 술집 소식\n"
            "┣ 🎁 이벤트 · 제휴 혜택\n"
            "┣ 📰 제주 밤문화 뉴스\n"
            "┗ 📌 공지 & 업데이트\n\n"
            "🎉 <b>소통방 OPEN!</b> 🥳\n"
            "┗ 💬 실시간으로 이야기 나눠요 👇\n\n"
            "⭐ <b>알림 켜고 놓치지 마세요!</b> ⭐\n"
            f"{LINE}\n{HASHTAGS}")


def chbanner_kb() -> InlineKeyboardMarkup:
    rows = []
    if GROUP_URL:
        rows.append([btn("💬 소통방 입장하기", GROUP_URL, "💬", style="success")])
    if CHANNEL_URL:
        from urllib.parse import quote
        rows.append([btn("💋 친구에게 채널 공유", "https://t.me/share/url?url=" + quote(CHANNEL_URL, safe=""), "💋")])
    return InlineKeyboardMarkup(rows)


async def cmd_chbanner(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """관리자: 공식 채널에 소통방 입장 배너를 올리고 고정 (예전 배너는 지움)."""
    if not in_group(update) or not CHANNEL_ID or not await is_admin(context, update.effective_chat.id, update.effective_user.id):
        return
    text, kb = chbanner_text(), chbanner_kb()
    prev = kv_get(f"chbanner:{CHANNEL_ID}")
    m = await send_banner(context, CHANNEL_ID, text, kb)
    await context.bot.pin_chat_message(CHANNEL_ID, m.message_id, disable_notification=True)
    kv_set(f"chbanner:{CHANNEL_ID}", str(m.message_id))
    for cid, mid in ([(CHANNEL_ID, int(prev))] if prev else []) + [(update.effective_chat.id, update.message.message_id)]:
        try:
            await context.bot.delete_message(cid, mid)
        except Exception:
            pass


async def on_pin(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """봇이 고정할 때 생기는 '고정했습니다' 알림은 숨김."""
    if in_group(update) and update.message.from_user and update.message.from_user.id == context.bot.id:
        try:
            await update.message.delete()
        except Exception:
            pass


async def do_channel(msg: Message, user) -> None:
    await say(msg, "📢 <b>제주유흥도감 공식 채널</b>\n소식 & 이벤트 공지는 채널에서 확인하세요!",
              reply_markup=channel_kb())


async def on_private(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """1:1 대화: 그룹 관리자가 프리미엄 이모지를 보내면 ID를 저장해 봇 글에 쓴다."""
    msg, user = update.message, update.effective_user
    if msg is not None and user and await boss.handle(msg, user, msg.text or "", context.bot):
        return
    if msg is not None and user and (msg.text or "")[:1] == "." and await evad.handle(msg, user, msg.text[1:].strip(), context.bot):
        return
    if msg is not None and user and user.id == quiz.OWNER and (msg.text or "")[:1] == "." and await ox.handle(msg, user, msg.text[1:].strip(), context.bot):
        return
    if msg is not None and user and user.id == quiz.OWNER and (msg.text or "")[:1] == "." and (await number.handle(msg, user, msg.text[1:].strip(), context.bot) or await quiz.handle(msg, user, msg.text[1:].strip(), context.bot)):
        return
    if msg is not None and user and (await ox.on_private(msg, user, context.bot) or await quiz.on_private(msg, user, context.bot)):
        return
    if msg is None or not GROUP_ID or not await is_admin(context, GROUP_ID, user.id):
        return
    ents = [e for e in [*(msg.entities or []), *(msg.caption_entities or [])] if e.type == "custom_emoji"]
    if not ents:
        await msg.reply_text("프리미엄 이모지를 보내 주시면 봇 글에 쓰도록 등록해 드려요.\n"
                             "예) 🌴🍊🌊 처럼 원하는 프리미엄 이모지를 보내기\n"
                             "지금 등록된 이모지: " + (" ".join(PREMIUM) or "없음"))
        return
    raw = (msg.text or msg.caption or "").encode("utf-16-le")
    added = []
    for e in ents:
        ch = raw[e.offset * 2:(e.offset + e.length) * 2].decode("utf-16-le")
        PREMIUM[ch] = e.custom_emoji_id
        added.append(f'<tg-emoji emoji-id="{e.custom_emoji_id}">{ch}</tg-emoji>')
    PREMIUM_FILE.write_text(json.dumps(PREMIUM, ensure_ascii=False, indent=1), encoding="utf-8")
    await msg.reply_text("✅ 등록 완료: " + " ".join(added) + "\n이제 봇 글의 이 이모지는 프리미엄으로 나갑니다.",
                         parse_mode=ParseMode.HTML)


# ---------------------------------------------------------------- 링크·홍보 삭제, 도배 방지
LINK_RE = re.compile(r"(https?://|www\.|t\.me/|telegram\.me/|@\w{4,}bot\b|\.com\b|\.kr\b|\.net\b)", re.I)
_recent = defaultdict(deque)  # (chat,user) -> timestamps
FLOOD_N, FLOOD_SEC, MUTE_MIN = 6, 10, 10
FLOOD_MUTE = False  # 도배 자동 채팅금지 (주인님 요청으로 꺼 둠)
BLOCK_PROMO = False  # 링크·홍보 글 자동 삭제 (주인님 요청으로 꺼 둠)


def has_link(msg: Message) -> bool:
    if msg.forward_origin is not None:
        return True
    text = msg.text or msg.caption or ""
    ents = list(msg.entities or []) + list(msg.caption_entities or [])
    if any(e.type in ("url", "text_link") for e in ents):
        return True
    return bool(LINK_RE.search(text))


_mention_cache: dict = {}  # username -> True(홍보 대상: 채널·그룹·봇) / False(사람)


async def has_promo_mention(context, msg: Message) -> bool:
    """@태그 중 채널·그룹·봇을 가리키는 것만 홍보로 봄. 사람(방 멤버) 태그는 허용."""
    text = msg.text or msg.caption or ""
    ents = list(msg.entities or []) + list(msg.caption_entities or [])
    for e in ents:
        if e.type != "mention":
            continue
        name = msg.parse_entity(e) if msg.text else msg.parse_caption_entity(e)
        uname = name.lstrip("@").lower()
        if uname.endswith("bot"):
            return True
        if uname not in _mention_cache:
            try:  # 공개 채널·그룹이면 조회가 됨 → 홍보. 일반 사용자는 조회 안 됨 → 허용
                chat = await context.bot.get_chat("@" + uname)
                _mention_cache[uname] = chat.type != "private"
            except Exception:
                _mention_cache[uname] = False
        if _mention_cache[uname]:
            return True
    return False


async def warn(context, chat_id: int, text: str) -> None:
    m = await context.bot.send_message(chat_id, text, parse_mode=ParseMode.HTML)
    await asyncio.sleep(10)
    try:
        await m.delete()
    except Exception:
        pass


async def guard(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    """규칙 위반 메시지를 처리했으면 True."""
    msg, user = update.message, update.effective_user
    # 연결된 채널 글이 자동으로 넘어온 것 / 채널·익명관리자 명의 글은 건드리지 않음
    if msg.is_automatic_forward or msg.sender_chat is not None or (user and user.id == 777000):
        return False
    if user is None or await is_admin(context, msg.chat_id, user.id):
        return False
    if BLOCK_PROMO and (has_link(msg) or await has_promo_mention(context, msg)):
        try:
            await msg.delete()
        except Exception:
            return False
        context.application.create_task(warn(context, msg.chat_id,
                                             f"🚫 {mention(user)} 님, 링크·홍보 글은 올릴 수 없습니다."))
        return True
    if not FLOOD_MUTE or quiz.active(msg.chat_id) or number.active(msg.chat_id) or (msg.text or "").strip()[:1] in (".", "/"):  # 게임·명령어는 도배로 안 셈
        return False
    q = _recent[(msg.chat_id, user.id)]
    now = time.time()
    q.append(now)
    while q and now - q[0] > FLOOD_SEC:
        q.popleft()
    if len(q) >= FLOOD_N:
        q.clear()
        until = dt.datetime.now(dt.timezone.utc) + dt.timedelta(minutes=MUTE_MIN)
        try:
            await context.bot.restrict_chat_member(msg.chat_id, user.id,
                                                   ChatPermissions(can_send_messages=False), until_date=until)
            context.application.create_task(warn(context, msg.chat_id,
                                                 f"🔇 {mention(user)} 님 도배로 {MUTE_MIN}분간 채팅이 제한됩니다."))
            log.info("flood mute %s (%s) %s min", user.id, user.full_name, MUTE_MIN)
        except Exception as e:
            log.warning("mute failed: %s", e)
        return True
    return False


# ---------------------------------------------------------------- 놀거리
FORTUNES = [
    "오늘은 새로운 인연이 찾아오는 날! 🍀", "생각지 못한 행운이 굴러옵니다 🎁",
    "지갑을 조심하세요, 지출이 커질 수 있어요 💸", "친구와 함께하면 즐거움이 두 배 🍻",
    "조용히 쉬어 가는 게 좋은 날 🌙", "자신감이 최고의 무기인 날 💪",
    "맛있는 걸 먹으면 운이 올라가요 🍖", "늦은 밤 좋은 소식이 들려옵니다 ✨",
    "작은 친절이 큰 복으로 돌아와요 🤝", "바다 바람처럼 마음이 시원해지는 날 🌊",
]
LUCKY_SPOTS = ["애월", "협재", "함덕", "성산", "중문", "서귀포 올레시장", "제주시청", "노형동", "연동", "탑동"]


async def do_attend(msg: Message, user) -> None:
    row = get_user(msg.chat_id, user)
    today = dt.datetime.now(KST).date()
    if row["last_attend"] == today.isoformat():
        await say(msg, "✅ 오늘은 이미 출석했어요! 내일 또 만나요 🌙")
        return
    yesterday = (today - dt.timedelta(days=1)).isoformat()
    streak = row["streak"] + 1 if row["last_attend"] == yesterday else 1
    bonus = min(streak, 7) * 5
    gain = 20 + bonus
    db.execute("UPDATE users SET last_attend=?, streak=?, attend_total=attend_total+1 WHERE chat_id=? AND user_id=?",
               (today.isoformat(), streak, msg.chat_id, user.id))
    db.commit()
    rank = db.execute("SELECT COUNT(*) FROM users WHERE chat_id=? AND last_attend=?",
                      (msg.chat_id, today.isoformat())).fetchone()[0]
    got = attend.mark(msg.chat_id, user, today)
    if got:  # 출석 이벤트 (1월 1일부터): 상금 + 귤 도장판
        await attend.paid(msg, user, today, got, gain)
        await add_xp(msg, user, gain)
        return
    fire = "🔥" * min(streak, 7)
    await say(msg, f"📅 <b>출석 완료!</b> {mention(user)} 님\n"
                   f"┣ 🥇 오늘 <b>{rank}번째</b> 출석\n"
                   f"┣ {fire} 연속 <b>{streak}일</b>\n"
                   f"┗ ✨ <b>+{gain} XP</b> 획득\n\n🍊 내일(1월 1일) 0시부터 출석하면 <b>상금</b>이 나와요! <b>.출석이벤트</b>")
    await add_xp(msg, user, gain)


async def do_fortune(msg: Message, user) -> None:
    today = dt.datetime.now(KST).date().isoformat()
    h = int(hashlib.md5(f"{user.id}:{today}".encode()).hexdigest(), 16)
    stars = "⭐" * (h % 5 + 1)
    await say(msg, f"🔮 <b>오늘의 운세</b> · {mention(user)} 님\n"
                   f"<blockquote>{FORTUNES[h % len(FORTUNES)]}</blockquote>\n"
                   f"┣ 행운 지수 {stars}\n"
                   f"┣ 행운의 장소 📍<b>{LUCKY_SPOTS[(h >> 8) % len(LUCKY_SPOTS)]}</b>\n"
                   f"┗ 행운의 숫자 🎯<b>{(h >> 16) % 99 + 1}</b>")


async def do_myinfo(msg: Message, user) -> None:
    row = get_user(msg.chat_id, user)
    lv = level_of(row["xp"])
    nxt = lv * 100 - row["xp"]
    filled = (row["xp"] % 100) // 10
    bar = "▰" * filled + "▱" * (10 - filled)
    await say(msg, f"👤 <b>내 정보</b> · {mention(user)}\n"
                   f"┣ 칭호 <b>{title_of(lv)}</b>\n"
                   f"┣ 레벨 <b>Lv.{lv}</b>  {bar}\n"
                   f"┣ 경험치 <b>{row['xp']} XP</b> (다음 레벨까지 {nxt})\n"
                   f"┣ 💰 지갑 <b>{games.fmt(games.balance(msg.chat_id, user))}</b>\n"
                   f"┣ 🎮 게임 전체 {news9.record(msg.chat_id, user.id)}\n"
                   f"┣ 🃏 바카라 {news9.record(msg.chat_id, user.id, '바카라')}\n"
                   f"┣ 🏅 {wins.summary(msg.chat_id, user.id)}\n"
                   f"┣ 💼 직업 <b>{salary.job(lv)[0]}</b> · 월급 <b>{duel_short(salary.job(lv)[1])}</b>\n"
                   f"┗ 📅 출석 총 {row['attend_total']}일 · 🔥 연속 {row['streak']}일")


async def do_rank(msg: Message, user) -> None:
    rows = db.execute("SELECT name, xp FROM users WHERE chat_id=? ORDER BY xp DESC LIMIT 10",
                      (msg.chat_id,)).fetchall()
    if not rows:
        await say(msg, "아직 랭킹이 없어요. '.출석'부터 쳐 보세요!")
        return
    medals = ["🥇", "🥈", "🥉"]
    lines = [f"🏆 <b>제주유흥도감 랭킹 TOP 10</b> 🏆\n{LINE}"]
    for i, (name, xp) in enumerate(rows):
        lv = level_of(xp)
        lines.append(f"{medals[i] if i < 3 else f'{i + 1}.'} {html.escape(name)} · {title_of(lv)} Lv.{lv} ({xp} XP)")
    lines.append(LINE)
    await say(msg, "\n".join(lines))


_news_cache = (0.0, "", "")  # (시각, 글, 기사 목록 키)
# 뉴스 검색어: 제주 유흥·밤문화 키워드 (.env 의 NEWS_QUERY 로 바꿀 수 있음)
NEWS_QUERY = os.environ.get("NEWS_QUERY") or (
    "제주 (밤문화 OR 핫플 OR 술집 OR 유흥 OR 야경 OR 맛집 OR 축제 OR 야시장) "
    "-로타리 -라이온스 -봉사 -기탁 when:7d")
NEWS_BAD = ["사망", "숨진", "숨져", "살해", "사고", "기탁", "봉사", "시상", "장애인", "학교", "초등",
            "부고", "화재", "폭행", "흉기", "실종", "추락", "익사"]


def _news_url(base: str) -> str:
    from urllib.parse import quote
    return f"{base}?q={quote(NEWS_QUERY)}&hl=ko&gl=KR&ceid=KR:ko"


NEWS_MORE_URL = _news_url("https://news.google.com/search")


async def fetch_news(force: bool = False):
    """제주 뉴스 5개를 꾸민 글로 만들어 (글, 기사키) 반환. 실패하면 None."""
    global _news_cache
    if not force and time.time() - _news_cache[0] < 600:
        return _news_cache[1], _news_cache[2]
    url = _news_url("https://news.google.com/rss/search")
    try:
        async with httpx.AsyncClient(timeout=10, follow_redirects=True) as c:
            r = await c.get(url)
        items = ET.fromstring(r.text).findall("./channel/item")
    except Exception as e:
        log.warning("news failed: %s", e)
        return None
    now = dt.datetime.now(KST).strftime("%m/%d %H:%M")
    nums = ["1️⃣", "2️⃣", "3️⃣", "4️⃣", "5️⃣"]
    lines = [f"🍹 <b>제주 밤문화 · 핫플 뉴스</b> 🌴\n<i>{now} 기준</i>\n{LINE}"]
    keys, picked_words = [], []
    i = 0
    for it in items:
        if i >= 5:
            break
        title = it.findtext("title") or ""
        src = it.findtext("source") or ""
        if src and title.endswith(f" - {src}"):
            title = title[: -len(src) - 3]
        if any(b in title for b in NEWS_BAD):
            continue
        words = set(re.findall(r"[가-힣A-Za-z]{2,}", title))
        if any(len(words & w) >= 2 for w in picked_words):  # 같은 기사 여러 곳에서 나온 것 거르기
            continue
        picked_words.append(words)
        i += 1
        link = it.findtext("link") or ""
        keys.append(title)
        lines.append(f'{nums[i - 1]} <b><a href="{html.escape(link)}">{html.escape(title)}</a></b>\n'
                     f'      └ 🗞 <i>{html.escape(src)}</i>')
    lines.append(f"{LINE}\n📍 제목을 누르면 기사로 이동해요")
    text = lines[0] + "\n" + "\n".join(lines[1:])
    key = hashlib.md5("|".join(keys).encode()).hexdigest()
    _news_cache = (time.time(), text, key)
    return text, key


def news_kb() -> InlineKeyboardMarkup:
    row = [btn("📰 뉴스 더보기", NEWS_MORE_URL, "📰")]
    if CHANNEL_URL:
        row.append(btn("📢 공식 채널", CHANNEL_URL, "📢", style="success"))
    return InlineKeyboardMarkup([row])


async def do_news(msg: Message, user) -> None:
    got = await fetch_news()
    if not got:
        await say(msg, "뉴스를 불러오지 못했어요. 잠시 후 다시 시도해 주세요.")
        return
    await say(msg, got[0], disable_web_page_preview=True, reply_markup=news_kb())


async def news_job(context: ContextTypes.DEFAULT_TYPE) -> None:
    """매시 정각 그룹방에 제주 뉴스 자동 게시 (기사가 그대로면 건너뜀, 이전 뉴스 글은 지움)."""
    if not GROUP_ID:
        return
    got = await fetch_news(force=True)
    if not got or got[1] == kv_get("news_key"):
        return
    prev = kv_get("news_msg")
    m = await context.bot.send_message(GROUP_ID, prem("⏰ <b>정각 뉴스</b>\n" + got[0]), parse_mode=ParseMode.HTML,
                                       disable_web_page_preview=True, reply_markup=news_kb())
    kv_set("news_msg", str(m.message_id))
    kv_set("news_key", got[1])
    if prev:
        try:
            await context.bot.delete_message(GROUP_ID, int(prev))
        except Exception:
            pass


async def do_menu(msg: Message, user) -> None:
    await say(msg, "🎮 <b>제주유흥도감 놀거리</b>\n버튼을 눌러 보세요! 👇", reply_markup=game_kb(msg.chat_id))


async def on_button(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    name = (q.data or "")[2:]
    if not q.message or (GROUP_ID and not rooms.ours(q.message.chat.id)) or name not in KEYWORDS:
        await q.answer()
        return
    no = work.tap(q.message.chat.id, q.from_user.id, name)
    if no:   # 쉬는 시간이면 방에 글을 쌓지 않고 누른 사람에게만
        await q.answer(no[:200], show_alert=True)
        return
    await q.answer(f"{name} 확인 중…")
    rooms.seen(q.message.chat.id, q.from_user.id)
    await KEYWORDS[name](q.message, q.from_user)


KEYWORDS = {"출석": do_attend, "운세": do_fortune, "내정보": do_myinfo, "랭킹": do_rank, "뉴스": do_news,
            "채널": do_channel, "메뉴": do_menu,
            "게임": games.do_help, "지갑": games.do_wallet, "돈받기": games.do_claim,
            "낚시": games.do_fish, "주식": games.do_market, "내주식": games.do_portfolio, **work.KEYS, **mission.KEYS, **comp.KEYS, **store.KEYS, **delivery.KEYS, **heist.KEYS, **rain.KEYS, **jo.KEYS, **who.KEYS}


async def cmd_game(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    name = {"attend": "출석", "fortune": "운세", "me": "내정보", "rank": "랭킹", "news": "뉴스", "channel": "채널"}
    cmd = update.message.text.split()[0].lstrip("/").split("@")[0]
    if in_group(update) and cmd in name:
        await KEYWORDS[name[cmd]](update.message, update.effective_user)


async def cmd_help(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await say(update.message, f"{COMMANDS}\n\n{RULES}", reply_markup=game_kb(update.message.chat_id))


async def run_command(msg, user, cmd, context) -> bool:
    """명령 하나를 실행. 아는 명령이면 True."""
    rooms.seen(msg.chat_id, user.id)
    if await pause.handle(msg, user, cmd) or await rooms.handle(msg, user, cmd):
        return True
    if pause.closed(msg.chat_id) and not pause.free(cmd):  # 게임을 꺼 둔 동안: 방장 명령·이벤트·퀴즈·소식만
        b = context.bot
        for m, more in ((boss, (b,)), (give, (b,)), (leave, (b,)), (evad, (b,)), (event, (b,)), (ox, (b,)), (number, (b,)), (winners, (b,)), (quiz, (b,)), (news9, ()), (clips, ()), (subin, ()), (talk, ())):
            if await m.handle(msg, user, cmd, *more):
                return True
        await pause.tell(msg)
        return True
    if await boss.handle(msg, user, cmd, context.bot) or await give.handle(msg, user, cmd, context.bot) or await leave.handle(msg, user, cmd, context.bot) or await evad.handle(msg, user, cmd, context.bot) or await event.handle(msg, user, cmd, context.bot) or await volcano.handle(msg, user, cmd) or await fight.handle(msg, user, cmd, context.bot) or await news9.handle(msg, user, cmd) or await clips.handle(msg, user, cmd) or await subin.handle(msg, user, cmd) or await loan.handle(msg, user, cmd) or await party.handle(msg, user, cmd) or await salary.handle(msg, user, cmd) or await attend.handle(msg, user, cmd, do_attend) or await box.handle(msg, user, cmd) or await newbok.handle(msg, user, cmd) or await wins.handle(msg, user, cmd) or await work.handle(msg, user, cmd) or await talk.handle(msg, user, cmd) or await ox.handle(msg, user, cmd, context.bot) or await number.handle(msg, user, cmd, context.bot) or await winners.handle(msg, user, cmd, context.bot) or await quiz.handle(msg, user, cmd, context.bot):
        return True
    for m in (who, jo, mission, comp, store, delivery, heist, rain, beg, sports):  # 돈벌이
        if await m.handle(msg, user, cmd):
            return True
    if cmd in KEYWORDS:
        await KEYWORDS[cmd](msg, user)
        return True
    t0 = time.time()
    if await games.handle(msg, user, cmd):
        log.info("cmd ok %s: %s (%.1f초)", user.id, cmd[:40], time.time() - t0)
        return True
    return False


async def on_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if await rooms.outside(update) or await sports.outside(update, context):
        if "방연결" in "".join((update.message.text or "").split()):
            await rooms.links(context.bot)   # 방금 연결한 방의 들어가는 버튼 준비
        return
    if not in_group(update) or update.message is None:
        return
    if await guard(update, context):
        return
    msg, user = update.message, update.effective_user
    if msg.is_automatic_forward or msg.sender_chat is not None or user is None or user.id == 777000:
        return  # 채널 자동 전달 글은 경험치·키워드 처리 안 함
    text = (msg.text or "").strip()
    if len(text) > 1 and text[0] in "./":  # 명령은 앞에 . 이나 / 를 붙여야 작동 (일반 채팅과 구분)
        cmd = text[1:].strip()
        if await run_command(msg, user, cmd, context):
            return
        fixed, sure = typo.fix(cmd)
        if fixed:
            log.info("typo %s: %s -> %s sure=%s", user.id, cmd[:40], fixed, sure)
            if not sure:
                await typo.ask(msg, user, fixed)
                return
            if await run_command(msg, user, fixed[0], context):
                return
        if await clips.quick(msg, user, cmd):
            return
        log.info("cmd unknown %s: %s", user.id, cmd[:40])
    elif await number.on_chat(msg, user):
        pass  # 숫자 맞추기로 찍은 숫자
    else:
        news9.chat_one(msg.chat_id, user.id)
        talk.on_chat(msg, user)  # 채팅왕
        await quiz.on_chat(msg, user)  # 초성 퀴즈 정답
        if not await clips.play(msg, text, True):  # 등록한 단어면 영상
            context.application.create_task(subin.on_chat(msg, user, text))  # 수빈이 수다
        if msg.chat_id != rooms.game() and not pause.closed(msg.chat_id):
            context.application.create_task(volcano.on_chat(msg, user))  # 한라산 용암
    row = get_user(msg.chat_id, user)  # 채팅 경험치: 1분에 한 번 +2
    if time.time() - (row["last_msg"] or 0) > 60:
        db.execute("UPDATE users SET last_msg=? WHERE chat_id=? AND user_id=?", (time.time(), msg.chat_id, user.id))
        db.commit()
        await add_xp(msg, user, 2)


# ---------------------------------------------------------------- 자동 광고
async def cmd_addad(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    msg = update.message
    if not in_group(update) or not await is_admin(context, msg.chat_id, update.effective_user.id):
        return
    if not msg.reply_to_message:
        await say(msg, "광고로 돌릴 글에 답장으로 /addad 를 보내 주세요.")
        return
    db.execute("INSERT INTO ads(chat_id, from_msg, last_post) VALUES(?,?,NULL)",
               (msg.chat_id, msg.reply_to_message.message_id))
    db.commit()
    n = db.execute("SELECT MAX(id) FROM ads").fetchone()[0]
    await say(msg, f"📣 광고 #{n} 등록 완료! 1시간마다 자동으로 올라갑니다.\n지우려면 /delad {n}")


async def cmd_ads(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not in_group(update) or not await is_admin(context, update.effective_chat.id, update.effective_user.id):
        return
    rows = db.execute("SELECT id, from_msg FROM ads WHERE chat_id=?", (update.effective_chat.id,)).fetchall()
    await say(update.message, "📣 등록된 광고: " + (", ".join(f"#{i}" for i, _ in rows) if rows else "없음"))


async def cmd_delad(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not in_group(update) or not await is_admin(context, update.effective_chat.id, update.effective_user.id):
        return
    try:
        ad_id = int(context.args[0])
    except (IndexError, ValueError):
        await say(update.message, "사용법: /delad 번호  (번호는 /ads 로 확인)")
        return
    db.execute("DELETE FROM ads WHERE id=? AND chat_id=?", (ad_id, update.effective_chat.id))
    db.commit()
    await say(update.message, f"🗑 광고 #{ad_id} 삭제했습니다.")


async def ad_job(context: ContextTypes.DEFAULT_TYPE) -> None:
    for ad_id, chat_id, from_msg, last_post in db.execute("SELECT id, chat_id, from_msg, last_post FROM ads").fetchall():
        try:
            if last_post:
                try:
                    await context.bot.delete_message(chat_id, last_post)
                except Exception:
                    pass
            m = await context.bot.copy_message(chat_id, chat_id, from_msg)
            db.execute("UPDATE ads SET last_post=? WHERE id=?", (m.message_id, ad_id))
            db.commit()
        except Exception as e:
            log.warning("ad #%s failed: %s", ad_id, e)


# ---------------------------------------------------------------- 시작
_alive = set()


def _keep(loop, coro, **kw):
    """맡겨 둔 일(결과 글 바꾸기·안내 지우기 등)을 끝날 때까지 붙잡아 둠. 안 그러면 파이썬이 도중에 치워 버릴 수 있음."""
    t = asyncio.Task(coro, loop=loop, **kw)
    _alive.add(t)
    t.add_done_callback(_alive.discard)
    return t


async def post_init(app: Application) -> None:
    asyncio.get_running_loop().set_task_factory(_keep)
    import farm
    farm.start()   # 게임 영상 일꾼
    await rooms.links(app.bot)
    await gate.open_link(app.bot)
    games.setup(db, say, mention, prem)
    fight.resume(app.bot)  # 열려 있던 격투 경기 이어서
    await games.resume_reveals(app.bot)  # 재시작 전에 못 바꾼 게임 결과 설명글 마저 바꾸기
    await app.bot.set_my_commands([
        BotCommand("attend", "출석 체크"), BotCommand("fortune", "오늘의 운세"),
        BotCommand("news", "제주 뉴스"), BotCommand("me", "내 정보"),
        BotCommand("rank", "랭킹"), BotCommand("channel", "공식 채널"), BotCommand("help", "사용법"),
    ], scope=BotCommandScopeAllGroupChats())
    me = await app.bot.get_me()
    log.info("started as @%s (group filter: %s)", me.username, GROUP_ID or "any")


async def log_update(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    c = update.effective_chat
    log.debug("update chat=%s type=%s", c.id if c else None, c.type if c else None)
    if update.message and c:
        import holdem
        holdem.seen(c.id, update.message.message_id)


_answer, _answering = CallbackQuery.answer, set()


async def _answer_later(self, *a, **k) -> bool:
    """버튼 눌림 표시는 뒤에서 보냄. 텔레그램이 늦거나 실패해도 게임은 멈추지 않음."""
    async def run():
        t = time.time()
        try:
            await _answer(self, *a, **k)
        except Exception as e:
            log.warning("button answer failed (%.1f초): %r", time.time() - t, e)
    task = asyncio.ensure_future(run())
    _answering.add(task)
    task.add_done_callback(_answering.discard)
    return True


CallbackQuery.answer = _answer_later


async def skip_old(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    """꺼져 있는 동안 쌓인 1분 넘은 글은 건너뜀 (재시작 직후 옛 명령이 쏟아지지 않게)."""
    from telegram.ext import ApplicationHandlerStop
    m = getattr(update, "message", None) or getattr(update, "edited_message", None)
    if m and time.time() - (m.edit_date or m.date).timestamp() > 60:
        raise ApplicationHandlerStop


async def keep_warm(context: ContextTypes.DEFAULT_TYPE) -> None:
    """연결 몇 개를 늘 열어 둠 → 명령에 바로 답함."""
    await asyncio.gather(*(context.bot.get_me() for _ in range(3)), return_exceptions=True)


async def on_error(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    log.error("handler error: %s", context.error, exc_info=context.error)


def main() -> None:
    # 놀고 있는 연결은 4개만 둠: keep_warm 이 못 건드린 오래된 연결은 조용히 죽어 있다가 다음 명령을 십몇 초씩 붙잡았음
    # 텔레그램 연결을 끊지 않고 계속 씀 (기본값은 5초만 쉬어도 끊겨서, 답할 때마다 새로 연결하느라 2초씩 느려졌음)
    alive = [(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1), (socket.IPPROTO_TCP, 0x10, 20), (socket.IPPROTO_TCP, 0x101, 10), (socket.IPPROTO_TCP, 0x102, 3)]
    req = HTTPXRequest(connection_pool_size=64, connect_timeout=20, read_timeout=60, write_timeout=60, media_write_timeout=180, pool_timeout=30,
                       socket_options=alive, httpx_kwargs={"limits": httpx.Limits(max_connections=64, max_keepalive_connections=4, keepalive_expiry=90)})
    app = (Application.builder().token(TOKEN).post_init(post_init).concurrent_updates(32).request(req).build())  # 영상 만드는 동안 다른 명령도 바로 처리
    app.job_queue.run_repeating(keep_warm, interval=40, first=3)
    app.add_handler(TypeHandler(Update, log_update), group=-1)
    app.add_error_handler(on_error)
    app.add_handler(MessageHandler(filters.StatusUpdate.NEW_CHAT_MEMBERS, on_join))
    app.add_handler(MessageHandler(filters.StatusUpdate.LEFT_CHAT_MEMBER, on_leave))
    app.add_handler(CommandHandler("welcome", cmd_welcome))
    app.add_handler(CommandHandler("notice", cmd_notice))
    app.add_handler(CommandHandler("chbanner", cmd_chbanner))
    app.add_handler(CommandHandler("addad", cmd_addad))
    app.add_handler(CommandHandler("ads", cmd_ads))
    app.add_handler(CommandHandler("delad", cmd_delad))
    app.add_handler(CommandHandler("help", cmd_help))
    app.add_handler(CommandHandler(["attend", "fortune", "news", "me", "rank", "channel"], cmd_game))
    app.add_handler(MessageHandler(filters.StatusUpdate.PINNED_MESSAGE, on_pin))
    app.add_handler(MessageHandler(filters.ChatType.PRIVATE & ~filters.COMMAND, on_private))
    app.add_handler(MessageHandler(filters.UpdateType.MESSAGE & ~filters.COMMAND & ~filters.StatusUpdate.ALL, on_message))
    app.job_queue.run_repeating(ad_job, interval=AD_INTERVAL, first=AD_INTERVAL)
    app.job_queue.run_repeating(notice_job, interval=60, first=40)  # 공지 5시간마다
    if os.environ.get("HOURLY_NEWS") == "1":  # 정각 자동 뉴스 (보류 중: .env 에 HOURLY_NEWS=1 이면 켜짐)
        now = dt.datetime.now(KST)
        to_hour = 3600 - (now.minute * 60 + now.second) + 5
        app.job_queue.run_repeating(news_job, interval=3600, first=to_hour)
    app.add_handler(CallbackQueryHandler(on_button, pattern=r"^g:"))
    app.add_handler(TypeHandler(Update, skip_old), group=-100)
    app.add_handler(CallbackQueryHandler(gate.on_button, pattern=r"^gt:"))
    app.add_handler(ChatJoinRequestHandler(gate.on_request))  # 채널 입장 요청은 바로 승인
    app.add_handler(TypeHandler(Update, gate.on_update), group=-50)  # 채널 구독한 사람만 채팅
    app.add_handler(TypeHandler(Update, pause.on_update), group=-40)  # 게임을 꺼 둔 동안 버튼 막기
    import bj
    app.add_handler(CallbackQueryHandler(bj.on_button, pattern=r"^bj:"))
    app.add_handler(ChatMemberHandler(on_member, ChatMemberHandler.CHAT_MEMBER))
    app.add_handler(CallbackQueryHandler(leave.on_button, pattern=r"^lv:"))
    import duel
    app.add_handler(CallbackQueryHandler(duel.on_button, pattern=r"^du:"))
    import shop
    shop.init(db)
    leave.setup(db, say, prem, GROUP_ID, shop.OWNER_ID)
    event.setup(db, say, prem, shop.OWNER_ID)
    gate.use_link = lambda u: globals().__setitem__('CHANNEL_URL', u)
    gate.setup(GROUP_ID, CHANNEL_ID if CHANNEL_URL else 0, shop.OWNER_ID, kv_get, kv_set, prem, lambda: InlineKeyboardMarkup([[btn('📢 채널 들어가기', CHANNEL_URL, '📢', style='success')], [cbtn('✅ 구독 확인', 'gt:ok', '✅', style='primary')]]), is_admin)
    evad.setup(kv_get, kv_set, prem, lambda: InlineKeyboardMarkup([[btn('📢 공식 채널 바로가기', CHANNEL_URL, '📢')]]) if CHANNEL_URL else None, games.say, event.OWNER, GROUP_ID)
    boss.setup(prem, shop.OWNER_ID)
    pause.setup(shop.OWNER_ID)
    quiz.setup(shop.OWNER_ID, GROUP_ID)
    number.setup(shop.OWNER_ID, GROUP_ID)
    ox.setup(shop.OWNER_ID, GROUP_ID)
    typo.setup(run_command, KEYWORDS)
    app.add_handler(CallbackQueryHandler(typo.on_button, pattern=r"^ty:"))
    app.add_handler(CallbackQueryHandler(ox.on_button, pattern=r"^ox[aj]?:"))
    if GROUP_ID:
        app.job_queue.run_repeating(evad.tick, interval=60, first=20)  # 이벤트 공지 2시간마다
        app.job_queue.run_repeating(quiz.tick, interval=3, first=5, data=GROUP_ID)
        app.job_queue.run_repeating(number.tick, interval=3, first=7, data=GROUP_ID)
        app.job_queue.run_repeating(ox.tick, interval=3, first=6, data=GROUP_ID)
    games.setup(db, say, mention, prem)
    volcano.setup(shop.OWNER_ID)
    winners.setup(shop.OWNER_ID)
    fight.setup(shop.OWNER_ID)
    news9.setup(shop.OWNER_ID)
    clips.setup(shop.OWNER_ID, [*KEYWORDS, *games.SIMPLE])
    talk.setup(shop.OWNER_ID, GROUP_ID)
    subin.setup(shop.OWNER_ID)
    loan.setup()
    party.setup()
    app.add_handler(CallbackQueryHandler(party.on_button, pattern=r"^pt:"))
    app.add_handler(CallbackQueryHandler(box.on_button, pattern=r"^bx:"))
    newbok.setup(shop.OWNER_ID)
    app.add_handler(CallbackQueryHandler(newbok.on_button, pattern=r"^nb:"))  # 새해 세뱃돈
    app.job_queue.run_repeating(party.tick, interval=5, first=20)  # 파티 나누기
    salary.setup()
    app.job_queue.run_repeating(wins.tick, interval=1.5, first=12)  # 연승 업적 축하 (결과가 공개된 뒤)
    attend.setup(shop.OWNER_ID)
    if GROUP_ID:
        app.job_queue.run_repeating(attend.tick, interval=2, first=9, data=GROUP_ID)  # 출석 0시 안내
    work.setup()
    rooms.setup(GROUP_ID, shop.OWNER_ID)
    sports.setup(shop.OWNER_ID, GROUP_ID, [("📢 공식 채널", CHANNEL_URL), ("💬 소통방 가기", GROUP_URL)])
    app.job_queue.run_repeating(sports.tick, interval=20, first=22, job_kwargs={"misfire_grace_time": 30})  # 스포츠방 골 소식
    mission.setup()
    comp.setup()
    who.setup(lambda chat, u: (lambda r: (level_of(r['xp']), title_of(level_of(r['xp'])), r['attend_total'] or 0))(get_user(chat, u)))
    jo.setup(shop.OWNER_ID, GROUP_ID)
    app.job_queue.run_repeating(jo.tick, interval=3, first=15)  # 1조 달성 축하
    app.add_handler(CallbackQueryHandler(comp.on_button, pattern=r"^cp:"))
    store.setup()
    heist.setup()
    delivery.setup(shop.OWNER_ID)
    rain.setup(shop.OWNER_ID)
    beg.setup()
    app.add_handler(CallbackQueryHandler(delivery.on_button, pattern=r"^dl:"))
    app.add_handler(CallbackQueryHandler(heist.on_button, pattern=r"^hs:"))
    app.add_handler(CallbackQueryHandler(rain.on_button, pattern=r"^rn:"))
    app.add_handler(CallbackQueryHandler(beg.on_button, pattern=r"^bg:"))
    app.job_queue.run_repeating(heist.tick, interval=3, first=11)  # 모집이 끝난 은행 털기 출발
    if GROUP_ID:
        app.job_queue.run_repeating(mission.tick, interval=12, first=14, data=GROUP_ID)  # 미션 완료 알림 모아서
        app.job_queue.run_repeating(pause.quiet(delivery.tick), interval=20, first=18, data=GROUP_ID)  # 배달 주문
        app.job_queue.run_repeating(pause.quiet(rain.tick), interval=30, first=40, data=GROUP_ID)  # 돈벼락
    app.add_handler(CallbackQueryHandler(loan.on_button, pattern=r"^ln:"))
    import hilo
    app.add_handler(CallbackQueryHandler(hilo.on_button, pattern=r"^hl:"))
    import holdem
    holdem.setup()
    app.add_handler(CallbackQueryHandler(holdem.on_button, pattern=r"^hd:"))
    app.job_queue.run_repeating(holdem.tick, interval=2, first=6)  # 홀덤 차례 시간·카드 깔기
    app.job_queue.run_repeating(hilo.tick, interval=20, first=15)  # 안 누른 하이로우 정리
    app.job_queue.run_repeating(loan.tick, interval=60, first=25)  # 대출 만기
    give.setup(shop.OWNER_ID, GROUP_ID)
    if GROUP_ID:
        log.info("news9 imported %d", news9.import_log(GROUP_ID, os.path.expanduser("~/Library/Logs/jeju-bot.log")))
        app.job_queue.run_daily(news9.job, time=dt.time(21, 0, 1, tzinfo=KST), data=GROUP_ID)
        app.job_queue.run_repeating(talk.job, interval=30, first=12, data=GROUP_ID)  # 채팅왕 마감·발표
        app.job_queue.run_once(news9.job, 20, data=GROUP_ID)  # 9시에 꺼져 있었으면 켜진 뒤 바로 (9시 30분까지만)
    app.add_handler(CallbackQueryHandler(volcano.on_button, pattern=r"^vo:"))
    app.add_handler(CallbackQueryHandler(event.on_button, pattern=r"^ev:"))
    app.add_handler(CallbackQueryHandler(shop.on_button, pattern=r"^sh:"))
    season.start()  # 돈 새로 시작 (한 번만)
    app.run_polling(allowed_updates=Update.ALL_TYPES, drop_pending_updates=False)  # 재시작하는 몇 초 동안 누른 버튼을 버리지 않음 (오래된 글은 skip_old 가 거름)


if __name__ == "__main__":
    main()
