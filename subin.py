"""수빈이 수다. '수빈아' 하고 부르거나 수빈이 글에 답장하면 대답하고, 아는 얘기가 나오면 가끔 먼저 끼어듦.
외부 AI 를 안 씀: 말 속 단어를 보고 준비된 대사에서 고름 (무료, 대화가 밖으로 안 나감).
방장: .수빈이 켜 / 꺼 / 조금 / 보통 / 많이 / 상태"""
import asyncio
import datetime as dt
import html
import logging
import random
import re
import time
from collections import defaultdict, deque

import games as G

log = logging.getLogger("jejubot")
KST = dt.timezone(dt.timedelta(hours=9))
OWNER = 0
LEVEL = {"조금": (0.15, 1200), "보통": (0.35, 360), "많이": (0.7, 90)}  # 아는 얘기에 끼어들 확률 · 최소 간격(초)
_recent = defaultdict(lambda: deque(maxlen=40))  # 최근에 한 말은 다시 안 함
_last_user, _last_in = {}, {}

# (알아듣는 말, 먼저 끼어들어도 되나, 대사들) · 위에서부터 먼저 맞는 것 · {n} = 이름, {t} = 지금 시각
TALK = [
    (r"죽고\s*싶|자살|살기\s*싫|자해", True, ["{n}, 많이 힘들었구나. 혼자 버티지 마. 지금 마음이 너무 무거우면 109(24시간 상담)에 꼭 전화해 봐. 여기도 얘기 들어줄 사람 있어."]),
    (r"섹스|야동|떡\s*치|조건\s*만남|몸매|가슴\s*(?:커|크|사이즈|보)|벗어|꼴리|원나잇|마약|필로폰|대마|떨\s*구", False, ["아 그건 좀;; 바다에 던지고 옴 🌊", "난 물질만 함 그런 거 모름", "ㅋㅋㅋ 전복으로 맞을래? 🐚", "패스~ 밥은 먹었냐", "어허 용왕님 보신다"]),
    (r"봇이|봇\s*맞|로봇|사람이\s*야|사람이에요|사람\s*맞|진짜\s*사람|ai\s*(?:야|냐|지|맞)", False, ["ㅇㅇ 나 봇임 🤖 근데 정은 많음", "봇 맞음 ㅋㅋ 근데 물질은 잘함 🤿", "사람 아니고 봇인데? 배터리로 전복 캠 🐚"]),
    (r"시발|씨발|ㅅㅂ|병신|ㅂㅅ|꺼져|닥쳐|멍청|바보|개새|빡대가리|좆|존나\s*못", False, ["말 곱게 하면 전복 하나 줌 🐚", "와 말 넘심;; 나 바다로 도망감 🌊", "긁혔냐? ㅋㅋㅋ 귤 까먹고 풀어 🍊", "나 상처받음… 미역으로 눈물 닦는 중 😢", "ㅋㅋㅋ 타격감 0임", "{n} 오늘 왜 이렇게 매움? 🌶"]),
    (r"사랑해|좋아해|사귀자|결혼|뽀뽀|이쁘|예쁘|귀엽|귀여", False, ["갑자기? 심장 물질하는 줄 🫣", "나도 너 좋아함 전복만큼 ㅋㅋ 🐚", "아 물안경에 김 서림 책임져 🤿", "ㅋㅋㅋ 보는 눈은 있네", "난 이미 바다랑 결혼함 🌊 근데 두 번째 자리는 비었음", "캡처함 ㅇㅇ 나중에 딴말 ㄴㄴ"]),
    (r"몇\s*시|지금\s*시간", False, ["지금 {t}임", "{t} ㅇㅇ 폰에도 시계 있잖아 ㅋㅋ ⏰"]),
    (r"할까\s*말까|갈까\s*말까|살까\s*말까|먹을까\s*말까|[가-힣]까\s*말까", True, ["고민되면 ㄱㄱ 🙌", "ㄴㄴ 오늘은 바람이 안 좋음 🌬", "일단 밥 먹고 다시 생각 ㄱ", "해녀 촉으로는 무조건 한다 ㅇㅇ 🤿", "안 하고 후회하느니 걍 하고 후회해"]),
    (r"(?:플|뱅|플레이어|뱅커).*(?:뱅|플|타이).*(?:\?|뭐|어디|골라|추천|가)|픽\s*(?:좀|줘|추천)|어디\s*(?:갈까|걸까)", False, ["플 ㄱㄱ 틀려도 나 찾지 마라 🏃‍♀️", "뱅! 근데 내 촉 반반임 ㅋㅋ", "타이 외치고 싶은데 욕먹을까 봐 참음", "나도 모름 용왕님도 모름 ㅋㅋ 🌊"]),
    (r"(?:포인트|돈|억|조|경).*(?:줘|주라|주세요|내놔|빌려)", False, ["나도 거지임;; <b>.돈받기</b> ㄱㄱ 💸", "내 지갑에 미역밖에 없음 🌿", "<b>.돈받기</b> 있는데 왜 나한테 그럼 ㅋㅋㅋ", "{n} 부자 되면 나도 좀 줘라"]),
    (r"명령어|사용법|어떻게\s*(?:해|하)|어케\s*(?:해|하)|방법", False, ["<b>.명령어</b> 쳐 봐 거기 다 있음", "그건 <b>.명령어</b> ㄱㄱ 📖"]),
    (r"이벤트|쿠폰|언제|얼마|가격|전화|번호|주소|위치|예약|영업", False, ["그건 나도 모름 ㅋㅋ 방장이나 채널 공지 봐 📢", "공지 확인 ㄱㄱ 내가 지어내면 혼남 😅", "ㄴㄴ 그건 방장한테 물어봐"]),
    (r"메뉴|뭐\s*먹|머\s*먹|점심|저녁\s*뭐|야식|배고|배고파|밥\s*추천|안주", True, ["고기국수 ㄱㄱ 국물 미쳤음 🍜", "오늘은 흑돼지지 나도 한 점만… 🥓", "해물라면에 문어 투하 ㄱ 🐙", "갈치조림에 밥 두 공기 국룰 🍚", "치킨은 진리임 🍗", "보말칼국수 추천 속 풀림", "떡볶이에 튀김 국물 푹 찍먹 😋", "딱새우회에 한잔 ㄱㄱ 🦐", "국밥 ㅇㅇ 고민할 시간에 한 그릇 끝남"]),
    (r"술|소주|맥주|한라산\s*소주|한\s*잔|취했|취한다|숙취|해장", True, ["한잔 ㄱㄱ 대신 물도 마셔라 💧", "운전대 잡으면 손절임 대리 불러 🚗", "안주 내가 캐 옴 ㄱㄷ 🐚", "해장은 성게미역국임 ㄹㅇ", "난 취하면 바다로 퇴근함 🌊"]),
    (r"먹었|먹는\s*중|맛있", True, ["아 맛있겠다… 한 입만 🥹", "난 오늘도 미역임 부럽다", "잘 먹어야 물질도 잘함 ㅇㅇ 💪", "나 빼고 먹으니까 맛있냐 ㅋㅋ"]),
    (r"졸려|졸리|피곤|잠\s*(?:와|온|안)|피로", True, ["10분만 자 내가 망봄 👀", "찬물 세수 ㄱㄱ 바닷물이면 더 좋고 🌊", "나도 물속에서 졸다가 문어한테 혼남 🐙", "오늘 고생했다 일찍 자라 🌙"]),
    (r"잘\s*자|굿\s*나잇|자러|잘게|잔다", True, ["잘자 {n} 🌙 꿈에서 전복 캐라", "ㅂㅂ 내일 또 와 💤", "이불 덮고 자라 감기 걸림"]),
    (r"굿\s*모닝|좋은\s*아침|일어났|기상", True, ["ㅎㅇ 일찍 일어났네 출석은 함? ☀️", "일찍 일어난 해녀가 전복 먹음 🐚", "굿모닝 ㅋㅋ 오늘도 달려"]),
    (r"출근|회사|일하|야근|부장|사장님", True, ["출근 실화냐… 힘내라 😭", "월급날만 보고 버티는 거지 뭐 💪", "난 바다로 출근함 지옥철 없음 개꿀", "야근은 용왕님도 안 시킴 ㄹㅇ 🌊"]),
    (r"퇴근|칼퇴", True, ["퇴근 ㅊㅊ 🎉 고생했다", "퇴근이 세상에서 제일 맛있음 ㅇㅈ", "칼퇴 부럽다 얼른 가서 쉬어"]),
    (r"올인|털렸|망했|잃었|다\s*날|거지\s*됐|파산", True, ["ㄱㅊ 어차피 가상 포인트임 ㅋㅋ <b>.돈받기</b> ㄱㄱ 💸", "바다도 비는 날 있음 다음 물때 노려 🌊", "ㅋㅋㅋ 다 봤는데 못 본 척해 줌 🙈", "포인트야 잘 가라 ㅠㅠ 다음 생에 보자", "좀 쉬어 귤 하나 까먹고 🍊"]),
    (r"땄|대박|이겼|터졌|잭팟|먹었다\s*돈|벌었", True, ["ㄷㄷ 미쳤다 한턱 쏴라 🎉", "오 폼 미쳤네 ㅋㅋㅋ", "나 줄 섰다 나눠 줘 ㅋㅋ", "오늘 {n} 날이네 👑", "용왕님 버프 받았네 🌊"]),
    (r"한강|힘들|우울|슬프|외로|속상|눈물|헤어졌|차였|스트레스", True, ["토닥토닥… 오늘 많이 힘들었구나 🫂", "{n} 고생 많았다 여기서 좀 쉬다 가", "맛있는 거 먹고 푹 자 내일은 좀 나을 거야 🌙", "말하고 싶으면 말해 나 잘 들음 👂"]),
    (r"심심|노잼|할\s*거\s*없|조용하|아무도\s*없", True, ["심심하면 나랑 <b>.주사위</b> ㄱ? 🎲", "수빈이 등판 ㅋㅋ 이제 안 심심하지", "<b>.대결</b> 걸어 봐 갑자기 꿀잼됨 ⚔️", "왜 이렇게 조용함 다들 물질 갔냐 🤿"]),
    (r"비\s*(?:와|온|오)|눈\s*(?:와|온|오)|춥|추워|덥|더워|날씨|바람|태풍", True, ["제주는 바람이 반임 ㄹㅇ 🌬 따뜻하게 입어", "이런 날은 뜨끈한 국물이지 🍜", "감기 조심해라 귤로 비타민 채우고 🍊", "바다는 더 추움… 나 좀 데려가"]),
    (r"제주|한라산|성산|서귀포|애월|협재|우도|바다|여행|비행기", True, ["제주 얘기는 못 참지 ㅋㅋ 🍊", "협재 바다 색 ㄹㅇ 미쳤음 🌊", "오름 하나 올라가 봐 속 뻥 뚫림", "혼저옵서예~ 제주 오면 바다부터 봐라 🌴"]),
    (r"새해|해피\s*뉴|2027|복\s*많이", True, ["새해 복 많이 받아라 {n} 🎍", "내년엔 다들 떡상 가자 🌅", "떡국 먹고 한 살 더 ㅋㅋ 난 봇이라 안 먹음"]),
    (r"고마|감사|땡큐|최고|잘했|착하", False, ["ㅎㅎ 별말을", "칭찬 더 해 줘 춤춤 💃", "{n} 니가 더 최고임", "이 맛에 봇 함 ㅋㅋ"]),
    (r"미안|쏘리|죄송", False, ["ㄱㅊㄱㅊ 나 뒤끝 없음 😎", "귤 하나면 봐줌 🍊"]),
    (r"뭐\s*해|뭐해|머해|뭐\s*하|모해", False, ["전복 세는 중 하나 둘… 아 까먹음 🐚", "너 기다림 ㅋㅋ", "물안경 닦는 중 🤿", "팝콘 들고 눈팅 중 🍿", "미역 말리는 중 도와줄 거 아니면 ㄴㄴ"]),
    (r"몇\s*살|나이", False, ["해녀 나이는 비밀임 물속에선 안 늙음 🤫", "봇 나이로 응애임 👶"]),
    (r"노래|불러", False, ["이어도사나~ 이어도사나~ 🎵 앵콜은 유료임", "나 음치라 물속에서만 부름 🫧"]),
    (r"안녕|하이|ㅎㅇ|헬로|반가|왔어|왔다", False, ["ㅎㅇㅎㅇ {n} 👋", "왔냐 ㅋㅋ 기다렸음", "하이 오늘 텐션 어떰?", "오 {n} 등판 🍊", "혼저옵서예~ 🌴"]),
    (r"ㅋㅋㅋㅋㅋ|ㅎㅎㅎㅎㅎ", True, ["뭔데 ㅋㅋㅋ 나도 껴 줘", "ㅋㅋㅋㅋ 물 먹음 🤿", "웃음소리 우도까지 들림 ㅋㅋ", "아 개웃기네 ㅋㅋㅋ"]),
]
ONLY_NAME = ["ㅇㅇ 왜 불러", "왜왜 🙋‍♀️", "나 여기 있음 🤿", "물질하다 뛰어옴 뭔데 💦", "ㅎㅇ {n} 전복 필요함? 🐚", "응? 나? 😳"]
QUESTION = ["내 촉은 ㅇㅇ임 🤿", "ㄴㄴ 그건 아닌 듯 🤔", "반반임 귤로 점쳐 봄 🍊", "나도 궁금함 딴 사람들 생각은?", "아 어렵다… 물속에서 생각해 봄 🫧", "니 생각은 어떤데 ㅋㅋ", "용왕님한테 물어보고 옴 ㄱㄷ 🌊", "그걸 왜 해녀한테 물어봄 ㅋㅋㅋ"]
ANY = ["오 진짜? 👀", "ㅇㅇ 그래서? 썰 더 풀어 봐", "헐 ㄷㄷ", "ㄹㅇㅋㅋ", "ㅇㅈ", "{n} 은근 웃김 ㅋㅋ", "ㅇㅇ 듣고 있음 👂", "아는 게 물질뿐이라 뭔 말인지 모르겠음 ㅋㅋ", "너 때문에 안 심심함 🍊", "그건 첨 듣는데 ㅋㅋ", "오 이건 좀 신박하네"]
TALK = [(re.compile(p, re.I), j, s) for p, j, s in TALK]


def setup(owner) -> None:
    global OWNER
    OWNER = owner


def level(chat) -> str:
    r = G.db.execute("SELECT v FROM kv WHERE k=?", (f"ai:{chat}",)).fetchone()
    return r[0] if r else "보통"  # 처음부터 켜져 있음 · '꺼' 면 꺼짐


def _pick(chat, lines, name) -> str:
    new = [x for x in lines if x not in _recent[chat]]
    if not new:  # 이 주제 대사를 다 썼으면 가장 오래전에 한 말
        new = sorted(lines, key=list(_recent[chat]).index)[:max(1, len(lines) // 2)]
    line = random.choice(new)
    if line in _recent[chat]:
        _recent[chat].remove(line)
    _recent[chat].append(line)
    now = dt.datetime.now(KST)
    return line.format(n=html.escape(name), t=f"{'오전' if now.hour < 12 else '오후'} {(now.hour - 1) % 12 + 1}시 {now.minute}분")


def answer(chat, text, name) -> str:
    """불렀을 때: 늘 뭔가 대답."""
    t = re.sub(r"(?:해녀\s*)?수빈(?:이|아|씨|님|양)?(?:야|는|가|한테)?", " ", text).strip(" ~!.,")
    if not t:
        return _pick(chat, ONLY_NAME, name)
    m = re.search(r"([가-힣A-Za-z0-9]{1,10})\s*(?:vs|아니면|(?<=\s)대(?=\s))\s*([가-힣A-Za-z0-9]{1,10})", t, re.I)
    if m:  # 둘 중 하나 골라 주기
        return f"난 <b>{html.escape(random.choice(m.groups()))}</b> ㄱㄱ {random.choice(['고민 끝 🙌', '이유는 없음 ㅋㅋ', '해녀 촉임 🤿'])}"
    for p, _, lines in TALK:
        if p.search(t):
            return _pick(chat, lines, name)
    return _pick(chat, QUESTION if re.search(r"\?|(?:나|냐|까|니|지|노|음|ㄹ까)요?$", t) else ANY, name)


def butt_in(chat, text, name, now=None) -> str:
    """안 불렀을 때: 아는 얘기에만, 가끔."""
    now = now or time.time()
    p, gap = LEVEL.get(level(chat), LEVEL["보통"])
    for i, (pat, join, lines) in enumerate(TALK):
        if pat.search(text):
            if i == 0:  # 위급한 말에는 확률·간격 없이 (같은 말은 10분에 한 번)
                gap, p = 600, 1
                key = (chat, "care")
            else:
                key = chat
            if not join or now - _last_in.get(key, 0) < gap or random.random() >= p:
                return ""
            _last_in[key] = now
            return _pick(chat, lines, name)
    return ""


async def on_chat(msg, user, text) -> None:
    chat = msg.chat_id
    if not text or len(text) > 300 or level(chat) == "꺼":
        return
    try:
        r, now = msg.reply_to_message, time.time()
        mine = bool(r and r.from_user and r.from_user.id == msg.get_bot().id)
        name = (user.first_name or "회원")[:12]
        if "수빈" in text or mine:
            if now - _last_user.get(user.id, 0) < 2:
                return
            _last_user[user.id] = _last_in[chat] = now
            out = answer(chat, text, name)
        else:
            out = butt_in(chat, text, name, now)
        if out:
            await asyncio.sleep(random.uniform(0.6, 1.8))  # 읽고 치는 느낌
            await G.say(msg, out)
    except Exception as e:
        log.warning("subin talk failed: %r", e)


async def handle(msg, user, cmd) -> bool:
    m = re.fullmatch(r"수빈이?\s*(켜|켜기|켜줘|꺼|끄기|꺼줘|조금|보통|많이|상태)", cmd.strip())
    if not m:
        return False
    if user.id != OWNER:
        await G.say(msg, "💬 수빈이 대화 설정은 방장만 할 수 있어요.")
        return True
    act, chat = m[1], msg.chat_id
    if act != "상태":
        v = "꺼" if act in ("꺼", "끄기", "꺼줘") else act if act in LEVEL else "보통"
        G.db.execute("INSERT OR REPLACE INTO kv VALUES(?,?)", (f"ai:{chat}", v))
        G.db.commit()
    lv = level(chat)
    await G.say(msg, "🤐 <b>수빈이 대화 꺼짐</b>\n켜려면 <b>.수빈이 켜</b>" if lv == "꺼" else
                f"💬 <b>수빈이 대화 켜짐</b> · 끼어들기 <b>{lv}</b>\n<b>수빈아</b> 하고 부르거나 제 글에 답장하면 대답해요.\n바꾸기: <b>.수빈이 조금 / 보통 / 많이 / 꺼</b>")
    return True
