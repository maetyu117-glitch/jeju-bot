"""방장 전용 명령어집: 방에서 .방장 을 치면 그 글은 지우고 1:1 로만 보냄."""
import logging

log = logging.getLogger("jejubot")
prem = None
OWNER = 0
WORDS = ("방장", "방장명령어", "명령어집", "내명령어", "방장메뉴")
BOOK = ("👑 <b>방장 전용 명령어집</b>\n<i>소통방에서 치시면 돼요. 이 목록은 주인님께만 보여요.</i>\n\n"
        "💰 <b>충전</b>\n"
        "<blockquote><code>.충전 1000000</code>  내 지갑에 넣기 (결과는 1:1로만)\n"
        "<code>.충전 100000</code>  남의 글에 답장으로 치면 그분께 선물</blockquote>\n"
        "🎁 <b>이벤트</b>\n"
        "<blockquote><code>.이벤트 배민쿠폰 20만원</code>  참여 받기 시작\n"
        "<code>.이벤트</code>  이벤트 글을 맨 아래로 다시 올리기\n"
        "<code>.이벤트공지</code>  1월 1일 이벤트 공지 지금 올리기 (2시간마다 자동)\n"
        "<code>.이벤트공지 시간 밤 10시</code>  시작 시간 넣기\n"
        "<code>.이벤트공지 끔</code>  자동 올리기 끄기\n"
        "<code>.명단</code>  참여자 전체 보기\n"
        "<code>.마감</code>  참여 닫기 · <code>.마감취소</code>  명단 그대로 다시 열기</blockquote>\n"
        "🥊 <b>격투</b> · <code>.격투</code> 열기(누구나) · <code>.격투취소</code> 베팅 중인 경기 취소, 전액 환불\n\n"
        "🧩 <b>초성 퀴즈</b>\n"
        "<blockquote><code>.초성퀴즈</code>  정답을 직접 정하기 (봇이 1:1로 물어봄)\n"
        "<code>.초성퀴즈 랜덤</code>  봇이 한 문제 내기 (상금 100,000원)\n"
        "<code>.초성퀴즈 100000 5문제</code>  봇 문제로 상금·문제 수 정하기\n"
        "<code>.초성퀴즈 배민쿠폰 5천원 5문제</code>  맞힌 문제마다 쿠폰 한 장\n"
        "<code>.정답</code>  지금 문제의 정답을 1:1로 몰래 보기\n"
        "<code>.퀴즈그만</code>  멈추기</blockquote>\n"
        "🔢 <b>숫자 맞추기</b>  (1~999, 채팅으로 먼저 맞힌 사람)\n"
        "<blockquote><code>.숫자맞추기 배민쿠폰 1만원</code>  바로 시작, 딱 3명 (뒤에 5명 을 붙이면 5명)\n"
        "<code>.숫자맞추기 배민쿠폰 1만원 정답 237</code>  정답 직접 정하기 (여기 1:1에서만)\n"
        "<code>.숫자그만</code>  멈추기</blockquote>\n"
        "🏆 <b>정답자 명단</b>  (쿠폰 받을 사람)\n"
        "<blockquote><code>.정답</code>  맞힌 사람 글에 답장 (상품 바꾸기 <code>.정답 배민쿠폰 1만원</code>)\n"
        "<code>.1조취소</code>  1조 달성자 글에 답장 (부계정일 때 자리 다시 열기)\n"
        "<code>.정답자취소</code>  답장한 사람 빼기 · <code>.정답자명단</code>  명단 보기 · <code>.정답자초기화</code>  명단 비우기</blockquote>\n"
        "⭕ <b>서바이벌 OX 퀴즈</b>\n"
        "<blockquote><code>.OX</code>  참가 신청 받기 → 첫 문제를 1:1로 보내면 마감·시작 (다시 치면 명단을 아래로)\n"
        "<code>.OX상품 배민쿠폰 2만원</code>  상품 바꾸기 (100000처럼 포인트도 됨)\n"
        "<code>.OX마감</code>  지금 남은 사람끼리 나누고 끝내기\n"
        "<code>.OX그만</code>  상품 없이 멈추기</blockquote>\n"
        "🚪 <b>입장 관리</b>\n"
        "<blockquote><code>.게임끄기</code> / <code>.게임켜기</code>  이벤트 동안 게임 닫기\n"
        "<code>.게임방으로</code>  게임은 게임방에서만 · <code>.방</code>  방 안내\n"
        "<code>.채널필수 끄기</code> / <code>켜기</code>  채널 구독해야 채팅 가능\n"
        "<code>.입장허용</code>  나가서 차단된 사람 목록·풀기\n"
        "<code>.입장허용 이름</code>  그 사람만 풀기\n"
        "<code>.입장허용 전부</code>  모두 풀기</blockquote>\n"
        "🌋 <b>한라산</b>\n"
        "<blockquote><code>.한라산 상금 200000</code>  상금 바꾸기 (1,000,000,000원까지)\n"
        "<code>.한라산 목표 2000</code>  터지는 데 필요한 채팅 수\n"
        "<code>.한라산 텀 12</code>  저절로 터지는 최소 간격(시간)\n"
        "<code>.한라산 분화</code>  지금 바로 터뜨리기\n"
        "<code>.한라산 분화 배민쿠폰 1만원 3명</code>  쿠폰으로 터뜨리기 (먼저 줍는 3명)</blockquote>\n"
        "💸 <b>돈벼락·배달</b>\n"
        "<blockquote><code>.돈벼락 3000000 15명</code>  지금 바로 돈 뿌리기 (그냥 .돈벼락은 100만원 10명)\n"
        "<code>.배달 지금</code>  배달 주문 바로 띄우기</blockquote>\n"
        "👑 <b>채팅왕</b>\n"
        "<blockquote><code>.채팅왕 상품 하루 배민쿠폰 2만원</code>  하루 1등 상품\n"
        "<code>.채팅왕 상품 일주일 배민쿠폰 5만원 / 배민쿠폰 3만원</code>  1등 / 2등 / 3등\n"
        "발표되면 상품 보낼 분을 1:1로 알려 드려요</blockquote>\n"
        "📺 <b>뉴스</b>\n"
        "<blockquote><code>.오늘의뉴스</code>  지금 바로 방송 (매일 밤 9시에는 저절로)\n"
        "<code>.뉴스특집 닉네임1 닉네임2</code>  고른 사람들 소식만 (5명까지, 이름 일부만 써도 됨)</blockquote>\n"
        "🎬 <b>단어 영상</b>\n"
        "<blockquote><code>.영상등록 카리나</code>  영상에 답장으로. 그 단어를 치면 영상이 나와요\n"
        "<code>.영상삭제 카리나</code> · <code>.영상목록</code></blockquote>\n"
        "📦 <b>상점</b>\n"
        "<blockquote><code>.재입고</code>  품절된 것 모두 채우기\n"
        "<code>.재입고 요트 3</code>  하나만 원하는 만큼</blockquote>\n"
        "📢 <b>공지·광고</b>  <i>(다른 관리자도 쓸 수 있음)</i>\n"
        "<blockquote><code>/notice</code>  공지 새로 올리고 고정\n"
        "<code>/welcome</code>  환영 인사 미리보기\n"
        "<code>/chbanner</code>  채널에 소통방 배너 올리고 고정\n"
        "<code>/addad</code>  답장한 글을 자동 광고로 등록\n"
        "<code>/ads</code> 광고 목록 · <code>/delad 번호</code> 광고 지우기</blockquote>\n"
        "🎮 게임 명령어는 방에서 <code>.게임</code>")


def setup(_prem, owner) -> None:
    global prem, OWNER
    prem, OWNER = _prem, owner


def asked(text, uid) -> bool:
    return uid == OWNER and "".join((text or "").split()).lstrip("./") in WORDS


async def handle(msg, user, cmd, bot) -> bool:
    if not asked(cmd, user.id):  # 다른 사람이 치면 아무 반응 없음
        return False
    try:
        await bot.send_message(OWNER, prem(BOOK), parse_mode="HTML")
    except Exception as e:
        log.warning("boss book failed: %r", e)
        await msg.reply_text("📩 봇과의 1:1 대화를 먼저 열어 주세요. 봇 프로필에서 '시작'을 누른 뒤 다시 쳐 주시면 돼요.")
        return True
    if msg.chat_id != OWNER:
        try:
            await msg.delete()  # 방에 흔적을 남기지 않음
        except Exception:
            pass
    return True
