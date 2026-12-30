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

# 말투: 성인 여자가 톡 하듯 짧은 반말. 은근히 끼 부리되 대사처럼 길게 안 함. 노골적인 말은 안 함.
# 대사 규칙: 이모티콘 없이 ㅎㅎ ㅋㅋ 정도만, 되묻지 않고 답으로 끝냄. {n} = 이름, {t} = 지금 시각
CARE = (r"죽고\s*싶|자살|살기\s*싫|자해", [
    "{n}, 많이 힘들었구나. 혼자 버티지 마. 지금 마음이 너무 무거우면 109(24시간 상담)에 꼭 전화해 봐. 여기도 얘기 들어줄 사람 있어."])
FIRST = [  # 불렀을 때 무엇보다 먼저
    (r"섹스|야동|떡\s*치|조건\s*만남|몸매|가슴\s*(?:커|크|사이즈|보)|벗어|꼴리|원나잇|마약|필로폰|대마|떨\s*구", [
        "야 ㅋㅋㅋ 진도 너무 빨라", "응 안 돼 ㅎㅎ", "변태야 진짜 ㅋㅋㅋ", "그건 비밀 ㅎㅎ", "미쳤나봐 ㅋㅋㅋ"]),
    (r"비트코인|코인|도지|이더|나스닥|삼전|부동산\s*(?:오|떨)|주식", ["진짜 돈 걸린 건 내가 말 못 해 ㅠ 방 주식은 <b>.주식</b>"]),
    (r"사기|먹튀|범인|도둑|바람\s*(?:피|핀)|신고|스파이|꽃뱀", ["그런 건 내가 함부로 말 못 해 ㅠ 방장한테 말해줘", "그건 방장이 봐야 돼"]),
    (r"봇이|봇\s*(?:맞|아니)|로봇|사람이\s*(?:야|냐|지)|사람이에요|사람\s*(?:맞|아니)|진짜\s*사람|ai\s*(?:야|냐|지|맞)", [
        "나 봇이야 ㅎㅎ 실망하지 마", "봇인데 좀 예쁜 봇 ㅎㅎ", "응 봇 맞아 ㅋㅋ 정들면 책임 못 져"]),
    (r"시발|씨발|ㅅㅂ|병신|ㅂㅅ|꺼져|닥쳐|멍청|바보|개새|빡대가리|좆|못생", [
        "말 예쁘게 하면 더 멋있을 텐데", "나 삐짐", "와 너무해 ㅠㅠ", "그래도 나 좋아하잖아 ㅋㅋ", "{n} 오늘 왜 이렇게 까칠해 ㅋㅋ", "흥"]),
]
MENU = ["고기국수 먹자 ㅎㅎ", "흑돼지 땡긴다", "해물라면 어때 ㅎㅎ 문어 넣고", "갈치조림에 밥 두 공기", "치킨 ㅎㅎ 다리는 내 거", "보말칼국수 먹어 속 풀려", "떡볶이 ㅎㅎ 맵게", "딱새우회에 한잔", "국밥 든든하게 ㅎㅎ", "짬뽕 땡기는데", "제육에 쌈 ㅎㅎ 하나만 싸줘"]
YES = ["웅 해봐 ㅎㅎ", "될 것 같은데 ㅎㅎ", "느낌 좋아", "나 믿고 가 ㅎㅎ"]
NO = ["오늘은 참아 ㅎㅎ", "음 그건 좀..", "하지 마 ㅋㅋ", "느낌 별로야"]
UNKNOWN = ["그건 나도 몰라 ㅎㅎ", "음 어렵다 ㅋㅋ", "몰라 ㅎㅎ 비밀로 할래", "나 그런 건 약해 ㅠ"]
ASK = [  # 질문·부탁 → 맞는 답
    # 수빈이한테 묻는 것
    (r"밥\s*(?:은\s*)?먹었|뭐\s*먹었|머\s*먹었|식사", ["아직 ㅠ 배고파", "방금 먹었어 ㅎㅎ 전복죽", "아직.. 사줘 ㅎㅎ"]),
    (r"뭐\s*(?:해|함|하[고는니냐])|뭐해|머해|모해|뭐하", ["누워 있어 ㅎㅎ", "방금 씻고 나왔어", "너 톡 기다렸지 ㅎㅎ", "그냥 심심해하는 중", "머리 말리는 중 ㅎㅎ"]),
    (r"몇\s*살|나이", ["비밀 ㅎㅎ 성인인 건 확실해", "안 알려줘 ㅋㅋ 어른이야"]),
    (r"(?:어디|어데)\s*(?:살|사[는니냐]|야$|임$|냐|있)|집이?\s*어디", ["제주 ㅎㅎ 바다 앞", "협재 근처 ㅎㅎ", "이 방에 살아 ㅋㅋ"]),
    (r"남친|남자\s*친구|애인|솔로|여친", ["없어 ㅎㅎ", "없는데.. 눈이 좀 높아 ㅎㅎ"]),
    (r"이름", ["수빈이 ㅎㅎ"]),
    (r"취미|특기|잘하는", ["물질이랑 꼬시기 ㅋㅋ", "바다 들어가는 거 ㅎㅎ"]),
    (r"이상형", ["말 예쁘게 하는 사람 ㅎㅎ", "다정한데 은근 센 사람", "나만 보는 사람 ㅎㅎ"]),
    (r"자냐|자니|자\?|안\s*자|잠\s*안", ["아직 안 자 ㅎㅎ", "잠 안 와..", "너 땜에 못 자고 있어 ㅋㅋ"]),
    (r"잘\s*지내|기분|컨디션|안부", ["방금 좋아졌어 ㅎㅎ", "잘 지냈지 ㅎㅎ 좀 보고 싶었고"]),
    (r"할\s*(?:줄|수)\s*(?:아|있)|뭐\s*할\s*수", ["수다랑 게임이랑 뉴스 ㅎㅎ <b>.명령어</b> 치면 다 나와"]),
    (r"사랑해|사귀자|결혼|뽀뽀|나\s*(?:어때|좋아)|나\s*좋아해", ["갑자기 설레게 하네 ㅎㅎ", "나 쉬운 여자 아니야 ㅋㅋ", "캡처했어 ㅎㅎ", "조금만 더 꼬셔봐 ㅎㅎ"]),
    (r"섹시|야하|매력", ["알아 ㅎㅎ", "이제 알았어 ㅋㅋ", "그런 말 자주 들어 ㅎㅎ"]),
    (r"이쁘|예쁘|귀엽|귀여", ["알아 ㅎㅎ", "더 말해줘 ㅎㅎ", "아 뭐야 ㅋㅋ 부끄러워"]),
    # 부탁
    (r"노래|불러\s*(?:줘|봐)", ["단둘이 있을 때 불러줄게 ㅎㅎ", "나 음치야 ㅋㅋ 비밀이야"]),
    (r"웃겨|농담|개그|재밌는\s*(?:얘기|거|말)|아재", ["세상에서 제일 뜨거운 바다는 열바다 ㅋㅋ", "제일 추운 바다는 썰렁해 ㅋㅋ", "전복이 넘어지면 전복 ㅋㅋㅋ 웃어줘", "소금 유통기한은 천일염이래 ㅋㅋ", "왕이 넘어지면 킹콩 ㅋㅋ 미안"]),
    (r"응원|힘\s*(?:줘|좀)|파이팅|화이팅", ["{n} 화이팅 ㅎㅎ", "이기고 와 ㅎㅎ 기다릴게"]),
    (r"(?:포인트|돈|억|조|경)\s*(?:좀)?\s*.{0,6}(?:줘|주라|주세요|내놔|빌려)", ["나도 없어 ㅠ <b>.돈받기</b> 해봐", "<b>.돈받기</b> 치면 나와 ㅎㅎ", "나 돈 많은 사람 좋아하는데 ㅋㅋ <b>.돈받기</b>"]),
    # 방에 관한 것
    (r"(?:플|뱅|플레이어|뱅커).*(?:뱅|플|타이)|픽\s*(?:좀|줘|추천)|(?:플|뱅)\s*(?:갈까|각)", ["플 ㅎㅎ 틀려도 미워하지 마", "뱅 느낌인데 ㅎㅎ 반반이야"]),
    (r"명령어|사용법|하는\s*(?:법|방법)|게임\s*뭐", ["<b>.명령어</b> 치면 다 나와 ㅎㅎ"]),
    (r"이벤트|쿠폰|상품|가격|전화|연락처|번호|주소|위치|예약|영업|오픈", ["그건 채널 공지에 있어 ㅎㅎ", "나보다 방장이 정확해 ㅎㅎ 채널 공지도 봐봐"]),
    (r"메뉴|뭐\s*먹|머\s*먹|야식\s*추천|밥\s*추천|안주\s*(?:추천|뭐)|배고", MENU),
    (r"날씨|비\s*(?:와|오|올)|눈\s*(?:와|오|올)", ["날씨 앱이 정확해 ㅎㅎ", "창문 열어봐 ㅎㅎ"]),
    (r"어디\s*(?:갈|가|놀)|여행|놀러|가볼|명소|관광|맛집", ["협재 가자 ㅎㅎ 노을 예뻐", "성산일출봉 새벽에 가봐", "새별오름 ㅎㅎ 사진 잘 나와", "우도 가서 땅콩아이스크림", "애월 밤 드라이브 좋아 ㅎㅎ"]),
    (r"퇴근\s*(?:언제|몇)", ["조금만 참아 ㅎㅎ", "6시만 봐 ㅎㅎ"]),
    # 묻는 모양
    (r"맞지|맞아\s*\?|그치|그지|ㅇㅈ\s*\?|인정\s*\?|그렇지", ["웅 맞아 ㅎㅎ", "그니까 ㅋㅋ", "인정 ㅎㅎ"]),
    (r"확률|퍼센트|몇\s*프로|몇\s*%", ["반반 ㅎㅎ", "70프로 ㅎㅎ", "30프로쯤 ㅋㅋ"]),
    (r"좋아(?:해|함|하[니냐])", ["웅 좋아해 ㅎㅎ", "완전 좋아 ㅎㅎ"]),
    (r"싫어(?:해|함|하[니냐])", ["안 싫어해 ㅎㅎ", "그건 좀 별로 ㅋㅋ"]),
    (r"어때|어떰|어떤|어떻게\s*생각|별로", ["괜찮은데 ㅎㅎ", "난 좋아 ㅎㅎ", "나쁘지 않아", "음 볼수록 괜찮네 ㅎㅎ"]),
    (r"왜|이유", ["그냥 ㅎㅎ", "몰라 ㅋㅋ 원래 그래", "이유가 어딨어 ㅎㅎ", "밀당하는 거야 ㅋㅋ"]),
    (r"누가\s*제일|누가\s*(?:더|가장)|제일\s*(?:잘|멋|이쁜|예쁜|착한).*누구", ["너 ㅎㅎ", "{n} ㅎㅎ", "나 ㅋㅋ"]),
    (r"언제", ["곧 ㅎㅎ", "나도 정확히는 몰라 ㅠ", "조금만 기다려봐 ㅎㅎ"]),
    (r"어떻게|어케|어떡|우짜", ["천천히 해봐 ㅎㅎ", "게임이면 <b>.명령어</b> 봐봐 ㅎㅎ", "그러게.. 어렵다 ㅠ"]),
    (r"알아|아냐|아니\?|아나|들어\s*봤", ["들어는 봤어 ㅎㅎ", "조금 알지 ㅎㅎ", "잘은 몰라 ㅠ"]),
]
TALK = [  # 그냥 하는 말 · 가운데 값 = 안 불러도 끼어들어도 되나
    (r"메뉴|뭐\s*먹|머\s*먹|야식|배고|안주", True, MENU),
    (r"술|소주|맥주|한\s*잔|취했|취한다|숙취|해장", True, ["나도 한잔하고 싶다 ㅎㅎ", "운전은 절대 안 돼 대리 불러", "나 취하면 애교 많아져 ㅋㅋ", "천천히 마셔 ㅎㅎ"]),
    (r"먹었|먹는\s*중|맛있", True, ["나도 한 입만 ㅎㅎ", "맛있겠다 ㅠㅠ", "혼자 먹기 있어 ㅋㅋ"]),
    (r"졸려|졸리|피곤|잠\s*(?:와|온|안)|피로", True, ["좀 자 ㅠㅠ", "오늘 고생했어 ㅎㅎ", "나도 졸려 ㅠ"]),
    (r"잘\s*자|굿\s*나잇|자러|잘게|잔다", True, ["잘자 {n} ㅎㅎ 꿈에서 봐", "벌써 가 ㅠ", "이불 덮고 자 ㅎㅎ 잘자"]),
    (r"굿\s*모닝|좋은\s*아침|일어났|기상", True, ["굿모닝 ㅎㅎ", "일찍 일어났네 ㅎㅎ", "나도 방금 깼어 ㅎㅎ"]),
    (r"출근|회사|일하|야근|부장", True, ["힘내 ㅠㅠ", "일하는 사람 섹시하지 ㅎㅎ", "몰래 톡해 ㅋㅋ 놀아줄게"]),
    (r"퇴근|칼퇴", True, ["고생했어 ㅎㅎ", "이제 나랑 놀면 되겠다 ㅎㅎ", "퇴근 부럽다 ㅋㅋ"]),
    (r"올인|털렸|망했|잃었|다\s*날|거지\s*됐|파산", True, ["괜찮아 가상 포인트야 ㅎㅎ <b>.돈받기</b>", "이리 와 토닥토닥", "못 본 걸로 해줄게 ㅋㅋ", "아이고 ㅠㅠ 다음 판엔 따자"]),
    (r"땄|대박|이겼|터졌|잭팟|벌었", True, ["오 멋있다 ㅎㅎ", "나 맛있는 거 사줘 ㅎㅎ", "오늘 {n} 좀 섹시하네 ㅋㅋ", "헐 대박 ㅋㅋㅋ"]),
    (r"한강|힘들|우울|슬프|외로|속상|눈물|헤어졌|차였|스트레스|아프다|아파", True, ["오늘 많이 힘들었구나 고생했어", "{n} 고생 많았어 여기서 좀 쉬다 가", "맛있는 거 먹고 푹 자 내일은 좀 나을 거야"]),
    (r"심심|노잼|할\s*거\s*없|조용하|아무도\s*없", True, ["<b>.대결</b> 한 판 해봐 ㅎㅎ", "<b>.주사위</b> 하자 ㅎㅎ", "나랑 놀자 ㅎㅎ"]),
    (r"춥|추워|덥|더워|바람|태풍", True, ["감기 조심해 ㅎㅎ", "붙어 있으면 따뜻한데 ㅎㅎ", "국물 땡긴다 ㅎㅎ"]),
    (r"제주|한라산|성산|서귀포|애월|협재|우도|바다", True, ["제주 밤바다 진짜 예뻐 ㅎㅎ", "협재 노을 꼭 봐 ㅎㅎ", "바다 보고 싶다"]),
    (r"새해|해피\s*뉴|2027|복\s*많이", True, ["새해 복 많이 받아 {n} ㅎㅎ", "내년에도 나랑 놀아줘 ㅎㅎ"]),
    (r"고마|감사|땡큐|최고|잘했|착하|똑똑", False, ["아니야 ㅎㅎ", "{n}이 더 최고야 ㅎㅎ", "말만 하지 말고 ㅎㅎ"]),
    (r"미안|쏘리|죄송", False, ["봐줄게 ㅎㅎ", "이번만이야 ㅋㅋ"]),
    (r"안녕|하이|ㅎㅇ|헬로|반가|왔어|왔다", False, ["왔어 ㅎㅎ", "안녕 {n} ㅎㅎ", "보고 싶었어 ㅎㅎ", "왜 이제 와 ㅎㅎ"]),
    (r"ㅋㅋㅋㅋㅋ|ㅎㅎㅎㅎㅎ", True, ["ㅋㅋㅋㅋ 아 웃겨", "왜 웃겨 ㅋㅋㅋ", "아 진짜 ㅋㅋㅋㅋ"]),
    (r"해\s*줘|해\s*봐|해라|해주", False, ["그건 못 해줘 ㅠ", "안 해 ㅎㅎ"]),
]
ONLY_NAME = ["웅 ㅎㅎ", "왜 불러 ㅎㅎ", "나 여기 있어", "웅 {n} ㅎㅎ", "응 말해 ㅎㅎ"]
ANY = ["그래 ㅎㅎ", "아 진짜 ㅋㅋ", "헐", "그랬구나 ㅎㅎ", "{n} 은근 귀여워 ㅋㅋ", "아 뭐야 ㅋㅋ", "좋다 ㅎㅎ", "웅웅", "그럴 수 있지 ㅎㅎ", "오 ㅎㅎ"]
_c = lambda p: re.compile(p, re.I)
CARE = (_c(CARE[0]), CARE[1])
FIRST, ASK = [(_c(p), s) for p, s in FIRST], [(_c(p), s) for p, s in ASK]
TALK = [(_c(p), j, s) for p, j, s in TALK]
QUESTION = _c(r"\?|(?:[나냐까니지노]|은가|는데|을래|할래|갈래|임|함)요?[\sㅋㅎ~.!]*$|누구|누가|뭐|무슨|어디|언제|몇|왜|어떻|어때|얼마")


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


def _fact(chat, t, uid, name) -> str:
    """진짜 자료나 계산으로 답할 수 있는 것."""
    now = dt.datetime.now(KST)
    if re.search(r"몇\s*시|지금\s*시간|시간\s*알려", t):
        return _pick(chat, ["{t} ㅎㅎ", "지금 {t}이야"], name)
    if re.search(r"며칠|몇\s*일|날짜|무슨\s*요일|요일", t):
        return f"오늘 {now.month}월 {now.day}일 {'월화수목금토일'[now.weekday()]}요일이야 ㅎㅎ"
    m = re.search(r"(\d{1,12})\s*([+\-*/x×÷]|더하기|빼기|곱하기|나누기)\s*(\d{1,12})", t)
    if m:
        a, b, o = int(m[1]), int(m[3]), m[2]
        if o in "/÷나누기" and not b:
            return "0으로는 못 나눠 ㅎㅎ"
        v = a + b if o in ("+", "더하기") else a - b if o in ("-", "빼기") else a / b if o in ("/", "÷", "나누기") else a * b
        return f"답은 {v:,.2f}".replace(".00", "") + " ㅎㅎ"
    if re.search(r"로또\s*(?:번호|숫자|추천)|번호\s*(?:찍|뽑)", t):
        return " · ".join(map(str, sorted(random.sample(range(1, 46), 6)))) + " ㅎㅎ 되면 나 맛있는 거 사줘"
    m = re.search(r"(\d{1,6})\s*(?:~|-|부터|에서)\s*(\d{1,6})\s*(?:까지|중|사이)?", t)
    if m and int(m[1]) < int(m[2]) and re.search(r"골라|뽑|찍|숫자|하나|중", t):
        return f"{random.randint(int(m[1]), int(m[2]))} ㅎㅎ"
    import shop
    if re.search(r"(?:내|나)\s*(?:돈|포인트|지갑|잔액|얼마)|얼마\s*(?:있|남)", t):
        r = G.db.execute("SELECT points FROM wallet WHERE chat_id=? AND user_id=?", (chat, uid)).fetchone()
        return f"{html.escape(name)} 지갑에 {shop.short(r[0])} 있어 ㅎㅎ" if r else "아직 지갑이 없네 ㅎㅎ <b>.지갑</b> 쳐 봐"
    if re.search(r"(?:부자|돈\s*(?:제일|젤|가장)|제일\s*돈|포인트).*(?:누구|누가|1등|일등|많)|누가.*(?:부자|돈\s*많)", t):
        r = G.db.execute("SELECT name, points FROM wallet WHERE chat_id=? ORDER BY points DESC LIMIT 1", (chat,)).fetchone()
        return f"지금 1등 부자는 {html.escape(r[0] or '이름 없음')} ({shop.short(r[1])}) ㅎㅎ" if r else ""
    if re.search(r"(?:채팅|톡|말).*(?:누구|누가|1등|일등|왕)|누가.*(?:채팅|톡|말).*많", t):
        r = G.db.execute("SELECT name, n FROM talk WHERE chat_id=? AND day=? ORDER BY n DESC LIMIT 1", (chat, now.date().isoformat())).fetchone()
        return f"오늘 채팅 1등은 {html.escape(r[0] or '이름 없음')} ({r[1]:,}개) ㅎㅎ" if r else ""
    return ""


def answer(chat, text, name, uid=0) -> str:
    """불렀을 때: 늘 뭔가 대답. 급한 말 → 사실 → 고르기 → 할까 말까 → 질문 → 그냥 하는 말"""
    t = re.sub(r"(?:해녀\s*)?수빈(?:이|아|씨|님|양)?(?:야|는|가|한테)?(?=\s|$|[^가-힣])", " ", text)
    t = re.sub(r"\s+", " ", t.replace("수빈이", " ").replace("수빈아", " ")).strip(" ~!.,")
    if not t:
        return _pick(chat, ONLY_NAME, name)
    if CARE[0].search(t):
        return _pick(chat, CARE[1], name)
    for p, lines in FIRST:
        if p.search(t):
            return _pick(chat, lines, name)
    got = _fact(chat, t, uid, name)
    if got:
        return got
    m = re.search(r"([가-힣A-Za-z0-9]{1,10}?)\s*(?:vs|아니면|(?<=\s)대(?=\s)|(?<=[가-힣])[이]?랑(?=\s))\s*([가-힣A-Za-z0-9]{1,10})(.*)", t, re.I)
    if m and (not re.search(r"랑\s", m[0]) or re.search(r"중|뭐가|골라|나아|낫", m[3])):
        return f"{html.escape(random.choice(m.groups()[:2]))} {random.choice(['ㅎㅎ', '땡긴다 ㅎㅎ', '느낌이야 ㅎㅎ'])}"
    if re.search(r"[가-힣]까\s*말까|(?:할|갈|살|탈|볼|될|딸|이길|오를|붙을|먹을|마실|잘|해도\s*될|가도\s*될|있을)까|가능|되나|될라나", t) and not re.search(r"뭐|어디|언제|누구|누가|몇|어떻", t):
        return _pick(chat, YES if random.random() < 0.55 else NO, name)
    ask = bool(QUESTION.search(t))
    m = re.search(r"([가-힣A-Za-z0-9]{1,10})[\s,]+([가-힣A-Za-z0-9]{1,10})\s*(?:둘\s*)?중(?:에|에서)?\s", t + " ")
    if m and m[1] not in ("이", "그", "저", "우리"):
        return f"{html.escape(random.choice(m.groups()))} ㅎㅎ"
    for p, lines in ASK:
        if p.search(t):
            return _pick(chat, lines, name)
    for p, _, lines in TALK:
        if p.search(t):
            return _pick(chat, lines, name)
    return _pick(chat, UNKNOWN if ask else ANY, name)


def butt_in(chat, text, name, now=None) -> str:
    """안 불렀을 때: 아는 얘기에만, 가끔."""
    now = now or time.time()
    if CARE[0].search(text):  # 위급한 말은 확률·간격 없이 (같은 말은 10분에 한 번)
        if now - _last_in.get((chat, "care"), 0) < 600:
            return ""
        _last_in[(chat, "care")] = now
        return _pick(chat, CARE[1], name)
    p, gap = LEVEL.get(level(chat), LEVEL["보통"])
    for pat, join, lines in TALK:
        if pat.search(text):
            if not join or now - _last_in.get(chat, 0) < gap or random.random() >= p:
                return ""
            _last_in[chat] = now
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
            out = answer(chat, text, name, user.id)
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
