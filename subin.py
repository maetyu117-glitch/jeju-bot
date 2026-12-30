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

# 대사 규칙: 이모티콘 없이 ㅋㅋ 정도만, 되묻지 않고 답으로 끝냄. {n} = 이름, {t} = 지금 시각
CARE = (r"죽고\s*싶|자살|살기\s*싫|자해", [
    "{n}, 많이 힘들었구나. 혼자 버티지 마. 지금 마음이 너무 무거우면 109(24시간 상담)에 꼭 전화해 봐. 여기도 얘기 들어줄 사람 있어."])
FIRST = [  # 불렀을 때 무엇보다 먼저
    (r"섹스|야동|떡\s*치|조건\s*만남|몸매|가슴\s*(?:커|크|사이즈|보)|벗어|꼴리|원나잇|마약|필로폰|대마|떨\s*구", [
        "아 그건 좀;; 바다에 던지고 옴", "난 물질만 함 그런 거 모름", "ㅋㅋㅋ 전복으로 맞는다", "패스 ㅋㅋ", "어허 용왕님 보신다"]),
    (r"비트코인|코인|도지|이더|나스닥|삼전|부동산\s*(?:오|떨)|주식", ["진짜 돈 걸린 건 내가 말 못함 ㅋㅋ 방 주식은 <b>.주식</b>"]),
    (r"사기|먹튀|범인|도둑|바람\s*(?:피|핀)|신고|스파이|꽃뱀", ["사람 얘긴 내가 함부로 못함 방장한테 말해", "그건 방장이 판단할 일임"]),
    (r"봇이|봇\s*(?:맞|아니)|로봇|사람이\s*(?:야|냐|지)|사람이에요|사람\s*(?:맞|아니)|진짜\s*사람|ai\s*(?:야|냐|지|맞)", [
        "ㅇㅇ 나 봇임 ㅋㅋ 근데 정은 많음", "봇 맞음 ㅋㅋ 근데 물질은 잘함", "사람 아니고 봇임 배터리로 전복 캠"]),
    (r"시발|씨발|ㅅㅂ|병신|ㅂㅅ|꺼져|닥쳐|멍청|바보|개새|빡대가리|좆|못생", [
        "말 곱게 하면 전복 하나 줌 ㅋㅋ", "와 말 넘심;; 나 바다로 도망감", "긁혔네 ㅋㅋㅋ 귤 까먹고 풀어", "상처받음 ㅠㅠ 미역으로 눈물 닦는 중", "ㅋㅋㅋ 타격감 0임", "{n} 오늘 왤케 매움 ㅋㅋ"]),
]
MENU = ["고기국수 ㄱㄱ 국물 미쳤음", "오늘은 흑돼지지 ㅇㅇ", "해물라면에 문어 투하 ㄱㄱ", "갈치조림에 밥 두 공기 국룰", "치킨은 진리임 ㅋㅋ", "보말칼국수 추천 속 풀림", "떡볶이에 튀김 푹 찍먹", "딱새우회 ㄱㄱ", "국밥 ㅇㅇ 고민할 시간에 한 그릇 끝남", "짬뽕 ㄱㄱ 오늘은 국물임", "제육에 쌈 싸 먹어 실패 없음"]
YES = ["ㅇㅇ 됨 ㅋㅋ", "ㄱㄱ 느낌 좋음", "무조건 ㅇㅇ", "내 촉은 ㅇㅇ임"]
NO = ["ㄴㄴ 오늘은 아님", "아 그건 좀 힘들 듯 ㅋㅋ", "ㄴㄴ 참아라 ㅋㅋ", "내 촉은 ㄴㄴ임"]
UNKNOWN = ["그건 나도 모름 ㅋㅋ", "아는 게 물질뿐이라 그건 모름 ㅋㅋ", "ㅋㅋㅋ 그건 용왕님도 모름", "그건 내 능력 밖임 ㅋㅋ"]
ASK = [  # 질문·부탁 → 맞는 답
    # 수빈이한테 묻는 것
    (r"밥\s*(?:은\s*)?먹었|뭐\s*먹었|머\s*먹었|식사", ["미역국에 전복 넣어서 먹음 ㅋㅋ", "ㅇㅇ 아까 성게비빔밥 먹음", "아직 ㅋㅋ 물질 끝나고 먹을 거임"]),
    (r"뭐\s*(?:해|함|하[고는니냐])|뭐해|머해|모해|뭐하", ["전복 세는 중임 ㅋㅋ", "물안경 닦는 중", "눈팅 중임 ㅋㅋ", "미역 말리는 중", "너 톡 읽고 있었음 ㅋㅋ"]),
    (r"몇\s*살|나이", ["해녀 나이는 비밀임 ㅋㅋ", "봇 나이로 응애임 ㅋㅋ"]),
    (r"(?:어디|어데)\s*(?:살|사[는니냐]|야$|임$|냐|있)|집이?\s*어디", ["제주 바닷속 ㅋㅋ", "이 방에 살지 ㅋㅋ", "협재 앞바다임"]),
    (r"남친|남자\s*친구|애인|솔로|여친", ["솔로임 ㅋㅋ 바다랑 연애 중", "없음 ㅋㅋ 전복 캐느라 바쁨"]),
    (r"이름", ["해녀 수빈이임 ㅋㅋ"]),
    (r"취미|특기|잘하는", ["물질이랑 눈팅 ㅋㅋ", "전복 캐기 ㅇㅇ 그거 하난 자신 있음"]),
    (r"이상형", ["전복 잘 먹는 사람 ㅋㅋ", "말 이쁘게 하는 사람 ㅇㅇ"]),
    (r"자냐|자니|자\?|안\s*자|잠\s*안", ["안 잠 ㅋㅋ 24시간 근무임", "봇이라 잠 없음 ㅋㅋ"]),
    (r"잘\s*지내|기분|컨디션|안부", ["완전 좋음 ㅋㅋ 오늘 물때 좋음", "ㅇㅇ 잘 지냄 ㅋㅋ"]),
    (r"할\s*(?:줄|수)\s*(?:아|있)|뭐\s*할\s*수", ["수다랑 게임 진행, 뉴스 이런 거 함 <b>.명령어</b> 보면 다 나옴"]),
    (r"사랑해|사귀자|결혼|뽀뽀|나\s*(?:어때|좋아)|좋아해\s*\?*$", ["ㅇㅇ 전복만큼 좋아함 ㅋㅋ", "난 이미 바다랑 결혼함 ㅋㅋ", "캡처함 ㅋㅋ 나중에 딴말 ㄴㄴ", "물안경에 김 서림 책임져라 ㅋㅋ"]),
    (r"이쁘|예쁘|귀엽|귀여", ["보는 눈 있네 ㅋㅋ", "알고 있음 ㅋㅋ", "ㅋㅋㅋ 칭찬 접수"]),
    # 부탁
    (r"노래|불러\s*(?:줘|봐)", ["이어도사나~ 이어도사나~ 여기까지 ㅋㅋ 앵콜은 유료임", "나 음치라 물속에서만 부름 ㅋㅋ"]),
    (r"웃겨|농담|개그|재밌는\s*(?:얘기|거|말)|아재", ["바다가 화나면 뭐게 → 열받아 ㅋㅋ", "세상에서 제일 뜨거운 바다는 열바다임 ㅋㅋ", "세상에서 제일 추운 바다는 썰렁해임 ㅋㅋ", "전복이 넘어지면 전복됨 ㅋㅋㅋ", "소금의 유통기한은 천일염 ㅋㅋ", "왕이 넘어지면 킹콩임 ㅋㅋ"]),
    (r"응원|힘\s*(?:줘|좀)|파이팅|화이팅", ["{n} 할 수 있다 ㄱㄱ", "가보자고 ㅋㅋ 오늘 니 날임"]),
    (r"(?:포인트|돈|억|조|경)\s*(?:좀)?\s*.{0,6}(?:줘|주라|주세요|내놔|빌려)", ["나도 거지임 ㅋㅋ <b>.돈받기</b> ㄱㄱ", "내 지갑에 미역밖에 없음 <b>.돈받기</b> 써라", "<b>.돈받기</b> 치면 나옴 ㅇㅇ"]),
    # 방에 관한 것
    (r"(?:플|뱅|플레이어|뱅커).*(?:뱅|플|타이)|픽\s*(?:좀|줘|추천)|(?:플|뱅)\s*(?:갈까|각)", ["플 ㄱㄱ 틀려도 나 찾지 마라 ㅋㅋ", "뱅 ㄱㄱ 근데 내 촉 반반임 ㅋㅋ"]),
    (r"명령어|사용법|하는\s*(?:법|방법)|게임\s*뭐", ["<b>.명령어</b> 치면 다 나옴"]),
    (r"이벤트|쿠폰|상품|가격|전화|연락처|번호|주소|위치|예약|영업|오픈", ["그건 채널 공지에 나옴 거기 봐", "그건 방장이 정확함 방장한테 ㄱㄱ"]),
    (r"메뉴|뭐\s*먹|머\s*먹|야식\s*추천|밥\s*추천|안주\s*(?:추천|뭐)|배고", MENU),
    (r"날씨|비\s*(?:와|오|올)|눈\s*(?:와|오|올)", ["날씨는 폰 날씨 앱이 정확함 ㅋㅋ 난 물속이라 모름", "창문 열어 보는 게 제일 빠름 ㅋㅋ"]),
    (r"어디\s*(?:갈|가|놀)|여행|놀러|가볼|명소|관광|맛집", ["협재 ㄱㄱ 물색 미쳤음", "성산일출봉 해 뜰 때 가라 ㅇㅇ", "새별오름 추천 속 뻥 뚫림", "우도 가서 땅콩아이스크림 먹어", "애월 드라이브 ㄱㄱ"]),
    (r"퇴근\s*(?:언제|몇)", ["6시만 보고 달려 ㅋㅋ", "버티면 옴 ㅋㅋ"]),
    # 묻는 모양
    (r"맞지|맞아\s*\?|그치|그지|ㅇㅈ\s*\?|인정\s*\?|그렇지", ["ㅇㅇ ㅇㅈ", "ㄹㅇㅋㅋ", "ㅇㅇ 맞음"]),
    (r"확률|퍼센트|몇\s*프로|몇\s*%", ["반반임 ㅋㅋ", "70프로 봄 ㅋㅋ", "한 30프로 ㅋㅋ"]),
    (r"어때|어떰|어떤|어떻게\s*생각|별로", ["ㄱㅊ은데 ㅋㅋ", "나쁘지 않음 ㅇㅇ", "난 찬성임 ㅋㅋ", "쏘쏘임 ㅋㅋ"]),
    (r"왜|이유", ["이유 없음 ㅋㅋ 원래 그럼", "용왕님 뜻임 ㅋㅋ", "인생이 원래 그런 거임 ㅋㅋ", "그날 물때가 그랬음 ㅋㅋ"]),
    (r"누가\s*제일|누가\s*(?:더|가장)|제일\s*(?:잘|멋|이쁜|예쁜|착한).*누구", ["너임 ㅋㅋ", "당연히 {n} ㅋㅋ", "나 ㅋㅋ"]),
    (r"언제", ["때 되면 됨 ㅋㅋ", "정확한 건 나도 모름 ㅋㅋ", "곧 ㅋㅋ"]),
    (r"어떻게|어케|어떡|우짜", ["일단 부딪혀 ㅋㅋ", "게임 쪽이면 <b>.명령어</b> 보면 됨", "차근차근 하면 됨 ㅇㅇ"]),
    (r"알아|아냐|아니\?|아나|들어\s*봤", ["이름은 들어 봄 ㅋㅋ", "ㅇㅇ 대충은 앎", "잘은 모름 ㅋㅋ"]),
    (r"좋아(?:해|함|하[니냐])", ["좋아하지 ㅋㅋ", "ㅇㅇ 전복 다음으로 좋아함"]),
    (r"싫어(?:해|함|하[니냐])", ["ㄴㄴ 안 싫어함 ㅋㅋ", "그건 좀 별로임 ㅋㅋ"]),
]
TALK = [  # 그냥 하는 말 · 가운데 값 = 안 불러도 끼어들어도 되나
    (r"메뉴|뭐\s*먹|머\s*먹|야식|배고|안주", True, MENU),
    (r"술|소주|맥주|한\s*잔|취했|취한다|숙취|해장", True, ["한잔 ㄱㄱ 대신 물도 마셔라", "운전대 잡으면 손절임 대리 불러", "해장은 성게미역국임 ㄹㅇ", "난 취하면 바다로 퇴근함 ㅋㅋ"]),
    (r"먹었|먹는\s*중|맛있", True, ["아 부럽다 한 입만 ㅋㅋ", "난 오늘도 미역임 ㅋㅋ", "잘 먹어야 물질도 잘함 ㅇㅇ"]),
    (r"졸려|졸리|피곤|잠\s*(?:와|온|안)|피로", True, ["10분만 자 내가 망봄 ㅋㅋ", "찬물 세수 ㄱㄱ", "오늘 고생했다 일찍 자라"]),
    (r"잘\s*자|굿\s*나잇|자러|잘게|잔다", True, ["잘자 {n} 꿈에서 전복 캐라 ㅋㅋ", "ㅂㅂ 내일 또 와", "이불 덮고 자라 감기 걸림"]),
    (r"굿\s*모닝|좋은\s*아침|일어났|기상", True, ["ㅎㅇ 일찍 일어났네 ㅋㅋ", "굿모닝 ㅋㅋ 오늘도 달려", "일찍 일어난 해녀가 전복 먹음 ㅋㅋ"]),
    (r"출근|회사|일하|야근|부장", True, ["출근 실화냐 ㅋㅋ 힘내라", "월급날만 보고 버티는 거지 뭐", "난 바다로 출근함 지옥철 없음 개꿀 ㅋㅋ"]),
    (r"퇴근|칼퇴", True, ["퇴근 ㅊㅊ 고생했다", "퇴근이 세상에서 제일 맛있음 ㅇㅈ", "칼퇴 부럽다 ㅋㅋ 가서 쉬어"]),
    (r"올인|털렸|망했|잃었|다\s*날|거지\s*됐|파산", True, ["ㄱㅊ 어차피 가상 포인트임 ㅋㅋ <b>.돈받기</b> ㄱㄱ", "바다도 비는 날 있음 다음 물때 노려", "포인트야 잘 가라 ㅠㅠ ㅋㅋ", "못 본 척해 줌 ㅋㅋ"]),
    (r"땄|대박|이겼|터졌|잭팟|벌었", True, ["ㄷㄷ 미쳤다 한턱 쏴라 ㅋㅋ", "오 폼 미쳤네 ㅋㅋㅋ", "나 줄 섰다 ㅋㅋ", "오늘 {n} 날이네 ㅋㅋ"]),
    (r"한강|힘들|우울|슬프|외로|속상|눈물|헤어졌|차였|스트레스|아프다|아파", True, ["오늘 많이 힘들었구나 고생했다", "{n} 고생 많았다 여기서 좀 쉬다 가", "맛있는 거 먹고 푹 자 내일은 좀 나을 거야"]),
    (r"심심|노잼|할\s*거\s*없|조용하|아무도\s*없", True, ["<b>.대결</b> 걸어 봐 갑자기 꿀잼됨 ㅋㅋ", "<b>.주사위</b> 한 판 ㄱㄱ", "수빈이 등판 ㅋㅋ 이제 안 심심함"]),
    (r"춥|추워|덥|더워|바람|태풍", True, ["따뜻하게 입어라 감기 걸림", "이런 날은 뜨끈한 국물이지 ㅇㅇ", "바다는 더함 ㅋㅋ"]),
    (r"제주|한라산|성산|서귀포|애월|협재|우도|바다", True, ["제주 얘기는 못 참지 ㅋㅋ", "협재 바다 색 ㄹㅇ 미쳤음", "오름 하나 올라가 봐 속 뻥 뚫림"]),
    (r"새해|해피\s*뉴|2027|복\s*많이", True, ["새해 복 많이 받아라 {n} ㅋㅋ", "내년엔 다들 떡상 가자 ㅋㅋ"]),
    (r"고마|감사|땡큐|최고|잘했|착하|똑똑", False, ["별말을 ㅋㅋ", "{n} 니가 더 최고임 ㅋㅋ", "이 맛에 봇 함 ㅋㅋ"]),
    (r"미안|쏘리|죄송", False, ["ㄱㅊㄱㅊ 나 뒤끝 없음 ㅋㅋ", "귤 하나면 봐줌 ㅋㅋ"]),
    (r"안녕|하이|ㅎㅇ|헬로|반가|왔어|왔다", False, ["ㅎㅇㅎㅇ {n}", "왔냐 ㅋㅋ 기다렸음", "오 {n} 등판 ㅋㅋ"]),
    (r"ㅋㅋㅋㅋㅋ|ㅎㅎㅎㅎㅎ", True, ["ㅋㅋㅋㅋㅋ 물 먹음", "아 개웃기네 ㅋㅋㅋ", "웃음소리 우도까지 들림 ㅋㅋ"]),
    (r"해\s*줘|해\s*봐|해라|해주", False, ["그건 내 능력 밖임 ㅋㅋ", "난 수다랑 게임만 됨 ㅋㅋ"]),
]
ONLY_NAME = ["ㅇㅇ 나 여기 있음", "물질하다 뛰어옴 ㅋㅋ", "ㅎㅇ {n} ㅋㅋ", "ㅇㅇ 말해", "출석 ㅋㅋ"]
ANY = ["ㄹㅇㅋㅋ", "ㅇㅈ", "헐 ㄷㄷ", "오 ㅋㅋㅋ", "{n} 은근 웃김 ㅋㅋ", "ㅇㅇ 듣고 있음", "ㅋㅋㅋ 그건 첨 듣네", "오 신박하네 ㅋㅋ", "ㅇㅋ 접수 ㅋㅋ", "그럴 수 있음 ㅇㅇ"]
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
        return _pick(chat, ["지금 {t}임"], name)
    if re.search(r"며칠|몇\s*일|날짜|무슨\s*요일|요일", t):
        return f"오늘 {now.month}월 {now.day}일 {'월화수목금토일'[now.weekday()]}요일임"
    m = re.search(r"(\d{1,12})\s*([+\-*/x×÷]|더하기|빼기|곱하기|나누기)\s*(\d{1,12})", t)
    if m:
        a, b, o = int(m[1]), int(m[3]), m[2]
        if o in "/÷나누기" and not b:
            return "0으로는 못 나눔 ㅋㅋ"
        v = a + b if o in ("+", "더하기") else a - b if o in ("-", "빼기") else a / b if o in ("/", "÷", "나누기") else a * b
        return f"{v:,.2f}임".replace(".00임", "임") if isinstance(v, float) else f"{v:,}임 ㅋㅋ"
    if re.search(r"로또\s*(?:번호|숫자|추천)|번호\s*(?:찍|뽑)", t):
        return " · ".join(map(str, sorted(random.sample(range(1, 46), 6)))) + " ㄱㄱ 재미로만 봐 ㅋㅋ"
    m = re.search(r"(\d{1,6})\s*(?:~|-|부터|에서)\s*(\d{1,6})\s*(?:까지|중|사이)?", t)
    if m and int(m[1]) < int(m[2]) and re.search(r"골라|뽑|찍|숫자|하나|중", t):
        return f"{random.randint(int(m[1]), int(m[2]))} ㄱㄱ"
    import shop
    if re.search(r"(?:내|나)\s*(?:돈|포인트|지갑|잔액|얼마)|얼마\s*(?:있|남)", t):
        r = G.db.execute("SELECT points FROM wallet WHERE chat_id=? AND user_id=?", (chat, uid)).fetchone()
        return f"{html.escape(name)} 지갑에 {shop.short(r[0])} 있음 ㅋㅋ" if r else "아직 지갑 없음 <b>.지갑</b> 쳐 봐"
    if re.search(r"(?:부자|돈\s*(?:제일|젤|가장)|제일\s*돈|포인트).*(?:누구|누가|1등|일등|많)|누가.*(?:부자|돈\s*많)", t):
        r = G.db.execute("SELECT name, points FROM wallet WHERE chat_id=? ORDER BY points DESC LIMIT 1", (chat,)).fetchone()
        return f"지금 1등 부자는 {html.escape(r[0] or '이름 없음')} ({shop.short(r[1])}) ㅋㅋ" if r else ""
    if re.search(r"(?:채팅|톡|말).*(?:누구|누가|1등|일등|왕)|누가.*(?:채팅|톡|말).*많", t):
        r = G.db.execute("SELECT name, n FROM talk WHERE chat_id=? AND day=? ORDER BY n DESC LIMIT 1", (chat, now.date().isoformat())).fetchone()
        return f"오늘 채팅 1등은 {html.escape(r[0] or '이름 없음')} ({r[1]:,}개) ㅋㅋ" if r else ""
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
        return f"{html.escape(random.choice(m.groups()[:2]))} ㄱㄱ {random.choice(['고민 끝 ㅋㅋ', '이유는 없음 ㅋㅋ', '해녀 촉임 ㅋㅋ'])}"
    if re.search(r"[가-힣]까\s*말까|(?:할|갈|살|탈|볼|될|딸|이길|오를|붙을|먹을|마실|잘|해도\s*될|가도\s*될|있을)까|가능|되나|될라나", t) and not re.search(r"뭐|어디|언제|누구|누가|몇|어떻", t):
        return _pick(chat, YES if random.random() < 0.55 else NO, name)
    ask = bool(QUESTION.search(t))
    m = re.search(r"([가-힣A-Za-z0-9]{1,10})[\s,]+([가-힣A-Za-z0-9]{1,10})\s*(?:둘\s*)?중(?:에|에서)?\s", t + " ")
    if m and m[1] not in ("이", "그", "저", "우리"):
        return f"{html.escape(random.choice(m.groups()))} ㄱㄱ 고민 끝 ㅋㅋ"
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
