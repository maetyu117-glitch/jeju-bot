"""금액·굵은 글씨 뒤의 조사를 받침에 맞게: '2경 을' → '2경을', '1조을' → '1조를', '1해이에요' → '1해예요'."""
import re

PAIRS = (("을", "를"), ("은", "는"), ("이", "가"), ("과", "와"), ("이에요", "예요"), ("으로", "로"))
_WHICH = {w: p for p in PAIRS for w in p}
_ALT = "이에요|예요|으로|로|을|를|은|는|이|가|과|와"
_END = r"(?![가-힣A-Za-z0-9])"
_MONEY = re.compile(r"(\d[\d,]*(?:\.\d+)?(?:해|경|조|억|만|원)|만 \d[\d,]*)((?:</[a-z]+>)*)( ?)(" + _ALT + ")" + _END)
_BOLD = re.compile(r"([가-힣])(</b>)()(" + _ALT + ")" + _END)


def pick(last, word):
    """last 글자 뒤에 올 알맞은 조사. word 는 지금 쓰인 것."""
    a, b = _WHICH[word]
    if last.isdigit():
        end = last in "013678"
        rieul = last in "178"
    else:
        k = (ord(last) - 0xAC00) % 28
        end, rieul = k > 0, k == 8
    return b if not end or word in ("으로", "로") and rieul else a


def _sub(m):
    if m[3] and m[4] in ("이", "가", "과", "와", "은", "로"):  # 띄어 쓴 짧은 말은 다른 뜻일 수 있어 그대로
        return m[0]
    return m[1] + m[2] + pick(m[1][-1], m[4])


def fix(text: str) -> str:
    return _BOLD.sub(_sub, _MONEY.sub(_sub, text))


def add(word: str, a: str) -> str:
    """단어 + 알맞은 조사. add('2경', '을')"""
    return word + pick(word[-1], a) if word and (word[-1].isdigit() or "가" <= word[-1] <= "힣") else word + _WHICH[a][1]
