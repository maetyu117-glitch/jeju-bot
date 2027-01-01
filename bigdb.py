"""SQLite 정수 한도(약 922경)를 넘는 금액도 담는 연결.
한도를 넘는 정수는 표시를 붙인 고정 길이 글자로 저장하고, 읽을 때 다시 정수로 돌려줌 → 부르는 쪽은 그냥 정수만 다룸.
SQLite 는 글자를 정수보다 크게 치고 길이가 같으니 ORDER BY 도 그대로 맞음. 대신 SQL 안에서 더하기·곱하기는 하지 말 것 (파이썬에서 계산)."""
import sqlite3

LIMIT, MARK, WIDTH = 2**63 - 1, "\x01", 40
alias = (0, None)  # (게임방 번호, 바꾸는 함수) · rooms.py 가 정함


def pack(v):
    if type(v) is int and not -LIMIT <= v <= LIMIT:
        if v < 0:
            return float(v)  # 큰 손실 기록처럼 음수일 때만: 순서가 맞도록 실수로
        return MARK + str(v).zfill(WIDTH)
    return v


def unpack(b):
    s = b.decode("utf-8", "replace")
    return int(s[1:]) if s[:1] == MARK and len(s) == WIDTH + 1 and s[1:].isdigit() else s


class Connection(sqlite3.Connection):
    def execute(self, sql, params=()):
        if alias[0] and params and not isinstance(params, dict):
            params = alias[1](sql, params)
        return super().execute(sql, params if isinstance(params, dict) else tuple(pack(v) for v in params))

    def executemany(self, sql, rows):
        if alias[0]:
            rows = [alias[1](sql, r) for r in rows]
        return super().executemany(sql, [tuple(pack(v) for v in r) for r in rows])


def connect(path, **kw):
    c = sqlite3.connect(path, factory=Connection, **kw)
    c.text_factory = unpack
    return c
