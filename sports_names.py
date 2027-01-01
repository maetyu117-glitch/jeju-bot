"""스포츠방에서 쓰는 팀·선수 한글 이름. 없으면 영어 그대로."""
TEAM = {
    # 프리미어리그·잉글랜드
    "AFC Bournemouth": "본머스", "Arsenal": "아스널", "Aston Villa": "애스턴 빌라", "Brentford": "브렌트퍼드", "Brighton & Hove Albion": "브라이턴", "Chelsea": "첼시", "Coventry City": "코번트리",
    "Crystal Palace": "크리스털 팰리스", "Everton": "에버턴", "Fulham": "풀럼", "Hull City": "헐 시티", "Ipswich Town": "입스위치", "Leeds United": "리즈", "Liverpool": "리버풀", "Manchester City": "맨시티",
    "Manchester United": "맨유", "Newcastle United": "뉴캐슬", "Nottingham Forest": "노팅엄", "Sunderland": "선덜랜드", "Tottenham Hotspur": "토트넘", "West Ham United": "웨스트햄", "Wolverhampton Wanderers": "울버햄튼",
    "Burnley": "번리", "Leicester City": "레스터", "Southampton": "사우샘프턴", "Birmingham City": "버밍엄", "Swansea City": "스완지", "Stoke City": "스토크", "Norwich City": "노리치", "Middlesbrough": "미들즈브러",
    "Sheffield United": "셰필드 유나이티드", "Watford": "왓퍼드", "Blackburn Rovers": "블랙번", "West Bromwich Albion": "웨스트브롬", "Queens Park Rangers": "QPR", "Derby County": "더비", "Portsmouth": "포츠머스", "Cardiff City": "카디프",
    # 라리가
    "Alavés": "알라베스", "Athletic Club": "아틀레틱 빌바오", "Atlético Madrid": "AT 마드리드", "Barcelona": "바르셀로나", "Celta Vigo": "셀타 비고", "Deportivo": "데포르티보", "Elche": "엘체", "Espanyol": "에스파뇰", "Getafe": "헤타페",
    "Levante": "레반테", "Málaga": "말라가", "Osasuna": "오사수나", "Racing Santander": "라싱", "Rayo Vallecano": "라요 바예카노", "Real Betis": "베티스", "Real Madrid": "레알 마드리드", "Real Sociedad": "레알 소시에다드",
    "Sevilla": "세비야", "Valencia": "발렌시아", "Villarreal": "비야레알", "Girona": "지로나", "Mallorca": "마요르카",
    # 분데스리가
    "1. FC Union Berlin": "우니온 베를린", "Bayer Leverkusen": "레버쿠젠", "Bayern Munich": "바이에른 뮌헨", "Borussia Dortmund": "도르트문트", "Borussia Mönchengladbach": "묀헨글라트바흐", "Eintracht Frankfurt": "프랑크푸르트",
    "FC Augsburg": "아우크스부르크", "FC Cologne": "쾰른", "Hamburg SV": "함부르크", "Mainz": "마인츠", "RB Leipzig": "라이프치히", "SC Freiburg": "프라이부르크", "SC Paderborn 07": "파더보른", "SV Elversberg": "엘버스베르크",
    "Schalke 04": "샬케", "TSG Hoffenheim": "호펜하임", "VfB Stuttgart": "슈투트가르트", "Werder Bremen": "브레멘", "VfL Wolfsburg": "볼프스부르크",
    # 세리에A
    "AC Milan": "AC 밀란", "AS Roma": "AS 로마", "Atalanta": "아탈란타", "Bologna": "볼로냐", "Cagliari": "칼리아리", "Como": "코모", "Fiorentina": "피오렌티나", "Frosinone": "프로시노네", "Genoa": "제노아", "Internazionale": "인터밀란",
    "Juventus": "유벤투스", "Lazio": "라치오", "Lecce": "레체", "Monza": "몬차", "Napoli": "나폴리", "Parma": "파르마", "Sassuolo": "사수올로", "Torino": "토리노", "Udinese": "우디네세", "Venezia": "베네치아",
    # 리그1
    "AJ Auxerre": "오세르", "AS Monaco": "모나코", "Angers": "앙제", "Brest": "브레스트", "Le Havre AC": "르아브르", "Le Mans": "르망", "Lens": "랑스", "Lille": "릴", "Lorient": "로리앙", "Lyon": "리옹", "Marseille": "마르세유", "Nice": "니스",
    "Paris FC": "파리 FC", "Paris Saint-Germain": "파리 생제르맹", "Stade Rennais": "렌", "Strasbourg": "스트라스부르", "Toulouse": "툴루즈", "Troyes": "트루아", "Nantes": "낭트",
    # 유럽 대항전
    "Ajax Amsterdam": "아약스", "PSV Eindhoven": "에인트호번", "Feyenoord Rotterdam": "페예노르트", "Benfica": "벤피카", "FC Porto": "포르투", "Sporting CP": "스포르팅", "Braga": "브라가", "Celtic": "셀틱", "Rangers": "레인저스",
    "Galatasaray": "갈라타사라이", "Fenerbahce": "페네르바체", "Besiktas": "베식타스", "Bodo/Glimt": "보되글림트", "AEK Athens": "AEK 아테네", "Olympiacos": "올림피아코스", "PAOK Salonika": "PAOK", "Club Brugge": "브뤼허",
    "Union St.-Gilloise": "위니옹 생질루아즈", "FC Midtjylland": "미트윌란", "F.C. København": "코펜하겐", "FC Salzburg": "잘츠부르크", "Slavia Prague": "슬라비아 프라하", "Sparta Prague": "스파르타 프라하", "Ferencvaros": "페렌츠바로시",
    "Red Star Belgrade": "즈베즈다", "Dinamo Zagreb": "디나모 자그레브", "Shakhtar Donetsk": "샤흐타르", "Sabah FK": "사바흐", "NK Celje": "첼레", "Ararat-Armenia": "아라라트", "FK Qarabag": "카라바흐", "Young Boys": "영보이스",
    # 나라
    "South Korea": "대한민국", "North Korea": "북한", "Japan": "일본", "Yemen": "예멘", "Iraq": "이라크", "Tajikistan": "타지키스탄", "Saudi Arabia": "사우디", "Palestine": "팔레스타인", "Indonesia": "인도네시아", "Vietnam": "베트남",
    "United Arab Emirates": "UAE", "Thailand": "태국", "Qatar": "카타르", "Kuwait": "쿠웨이트", "Uzbekistan": "우즈베키스탄", "Oman": "오만", "Iran": "이란", "Australia": "호주", "China": "중국", "China PR": "중국", "Jordan": "요르단", "Bahrain": "바레인",
    "Kyrgyzstan": "키르기스스탄", "Kyrgyz Republic": "키르기스스탄", "Syria": "시리아", "Lebanon": "레바논", "India": "인도", "Malaysia": "말레이시아", "Singapore": "싱가포르", "Hong Kong": "홍콩", "Brazil": "브라질", "Argentina": "아르헨티나", "France": "프랑스",
    "England": "잉글랜드", "Spain": "스페인", "Germany": "독일", "Portugal": "포르투갈", "Italy": "이탈리아", "Netherlands": "네덜란드", "United States": "미국", "Mexico": "멕시코", "Canada": "캐나다", "Czechia": "체코", "Chinese Taipei": "대만",
    # K리그·MLS
    "Pohang Steelers": "포항", "Ulsan HD FC": "울산", "FC Seoul": "FC서울", "Jeonbuk Hyundai Motors": "전북", "Jeonbuk Motors": "전북", "Gangwon FC": "강원", "Gwangju FC": "광주", "Daejeon Hana Citizen": "대전", "LAFC": "LAFC", "Inter Miami CF": "인터 마이애미", "LA Galaxy": "LA 갤럭시",
    # NBA
    "Atlanta Hawks": "애틀랜타", "Boston Celtics": "보스턴", "Brooklyn Nets": "브루클린", "Charlotte Hornets": "샬럿", "Chicago Bulls": "시카고", "Cleveland Cavaliers": "클리블랜드", "Dallas Mavericks": "댈러스", "Denver Nuggets": "덴버", "Detroit Pistons": "디트로이트",
    "Golden State Warriors": "골든스테이트", "Houston Rockets": "휴스턴", "Indiana Pacers": "인디애나", "LA Clippers": "LA 클리퍼스", "Los Angeles Lakers": "LA 레이커스", "Memphis Grizzlies": "멤피스", "Miami Heat": "마이애미", "Milwaukee Bucks": "밀워키",
    "Minnesota Timberwolves": "미네소타", "New Orleans Pelicans": "뉴올리언스", "New York Knicks": "뉴욕", "Oklahoma City Thunder": "오클라호마시티", "Orlando Magic": "올랜도", "Philadelphia 76ers": "필라델피아", "Phoenix Suns": "피닉스",
    "Portland Trail Blazers": "포틀랜드", "Sacramento Kings": "새크라멘토", "San Antonio Spurs": "샌안토니오", "Toronto Raptors": "토론토", "Utah Jazz": "유타", "Washington Wizards": "워싱턴",
    # MLB
    "Arizona Diamondbacks": "애리조나", "Athletics": "애슬레틱스", "Atlanta Braves": "애틀랜타", "Baltimore Orioles": "볼티모어", "Boston Red Sox": "보스턴", "Chicago Cubs": "시카고 컵스", "Chicago White Sox": "시카고 화이트삭스", "Cincinnati Reds": "신시내티",
    "Cleveland Guardians": "클리블랜드", "Colorado Rockies": "콜로라도", "Detroit Tigers": "디트로이트", "Houston Astros": "휴스턴", "Kansas City Royals": "캔자스시티", "Los Angeles Angels": "LA 에인절스", "Los Angeles Dodgers": "LA 다저스", "Miami Marlins": "마이애미",
    "Milwaukee Brewers": "밀워키", "Minnesota Twins": "미네소타", "New York Mets": "뉴욕 메츠", "New York Yankees": "뉴욕 양키스", "Philadelphia Phillies": "필라델피아", "Pittsburgh Pirates": "피츠버그", "San Diego Padres": "샌디에이고",
    "San Francisco Giants": "샌프란시스코", "Seattle Mariners": "시애틀", "St. Louis Cardinals": "세인트루이스", "Tampa Bay Rays": "탬파베이", "Texas Rangers": "텍사스", "Toronto Blue Jays": "토론토", "Washington Nationals": "워싱턴",
}
KOREAN = {"son heung min": "손흥민", "heung min son": "손흥민", "lee kang in": "이강인", "kang in lee": "이강인", "kim min jae": "김민재", "min jae kim": "김민재", "hwang hee chan": "황희찬", "hee chan hwang": "황희찬", "lee jae sung": "이재성", "jae sung lee": "이재성",
          "hwang in beom": "황인범", "in beom hwang": "황인범", "oh hyeon gyu": "오현규", "oh hyun gyu": "오현규", "hyeon gyu oh": "오현규", "hyun gyu oh": "오현규", "cho gue sung": "조규성", "gue sung cho": "조규성", "bae jun ho": "배준호", "jun ho bae": "배준호",
          "yang min hyeok": "양민혁", "min hyeok yang": "양민혁", "paik seung ho": "백승호", "seung ho paik": "백승호", "seol young woo": "설영우", "young woo seol": "설영우", "eom ji sung": "엄지성", "ji sung eom": "엄지성", "hong hyun seok": "홍현석", "hyun seok hong": "홍현석"}


def team(n: str) -> str:
    return TEAM.get(n, n)


def player(n: str) -> str:
    k = KOREAN.get(" ".join(n.lower().replace("-", " ").split()))
    return f"🇰🇷{k}" if k else n
