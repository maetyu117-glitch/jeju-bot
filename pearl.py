"""해녀 대박 슬롯: 5×3 판. 같은 해산물 6개 이상이면 자리 상관없이 당첨.
진주가 5개 이상 나오면 '진주 모으기': 진주는 붙어 있고 나머지만 다시 돌림(기회 3번, 새 진주가 나오면 다시 3번).
15칸을 다 채우면 방 전체가 쌓은 공동 잭팟."""
import random

COLS, ROWS = 5, 3
CELLS = COLS * ROWS
PEARL, NEED, CHANCES = "진주", 5, 3
SYMS = ("미역", "소라", "성게", "해삼", "전복", "왕전복")
WEIGHTS = (27, 24, 20, 15, 9, 5)
#          6개, 7개, 8개, 9개 이상
PAY = {"미역": (.5, 1, 2, 5), "소라": (.7, 1.5, 3, 8), "성게": (1, 2, 5, 12), "해삼": (2, 5, 12, 30), "전복": (6, 20, 50, 150), "왕전복": (30, 100, 300, 1000)}
P_PEARL, P_STICK = .135, .080     # 처음 돌릴 때 / 다시 돌릴 때 한 칸에 진주가 나올 확률
VALUES, VW = (.3, .6, 1.2, 1.8, 3, 6, 15, 60), (40, 28, 14, 8, 5, 3, 1.6, .4)
SCALE = 1.15                      # 환수율 약 90% + 공동 잭팟 최대 8% (simulate 로 확인)
FULL = 50                         # 다 채우면 공동 잭팟과 따로 이만큼 더 (배)
POT_CUT, POT_MAX, POT_BASE = .02, 100, 100 * 10**12  # 베팅의 2%가 쌓임 · 베팅의 100배까지 가져감 · 비면 100조부터


def _v(rng):
    return rng.choices(VALUES, VW)[0]


def spin(rng=None):
    """→ dict(grid=[그림×15 (왼쪽 위부터 세로로)], vals={칸: 배수}, win=(그림, 개수, 배수)|None, base, rounds=[{칸: 배수}], full, total)"""
    rng = rng or random.Random()
    grid = [PEARL if rng.random() < P_PEARL else rng.choices(SYMS, WEIGHTS)[0] for _ in range(CELLS)]
    vals = {i: _v(rng) for i, s in enumerate(grid) if s == PEARL}
    win = None
    for s in SYMS:  # 6개 이상은 두 가지가 같이 나올 수 있어 큰 쪽
        n = grid.count(s)
        if n >= 6:
            m = round(PAY[s][min(n, 9) - 6] * SCALE, 2)
            if not win or m > win[2]:
                win = (s, n, m)
    base, rounds, full, total = win[2] if win else 0, [], False, 0.0
    if len(vals) >= NEED:
        have, left = dict(vals), CHANCES
        while left and len(have) < CELLS:
            new = {i: _v(rng) for i in range(CELLS) if i not in have and rng.random() < P_STICK}
            have.update(new)
            rounds.append(new)
            left = CHANCES if new else left - 1
        full = len(have) == CELLS
        total = sum(have.values()) + (FULL if full else 0)
    return {"grid": grid, "vals": vals, "win": win, "base": base, "rounds": rounds, "full": full, "bonus": bool(rounds), "total": round(base + total, 2)}


def pot(db, chat) -> int:
    r = db.execute("SELECT v FROM kv WHERE k=?", (f"pearlpot:{chat}",)).fetchone()
    return int(r[0]) if r else POT_BASE


def pot_step(db, chat, bet, full):
    """이 판 몫을 쌓고, 다 채웠으면 꺼내 줌. → (받은 잭팟, 남은 잭팟)"""
    now = pot(db, chat) + int(bet * POT_CUT)
    got = min(now, bet * POT_MAX) if full else 0
    now = max(now - got, POT_BASE) if got else now
    db.execute("INSERT OR REPLACE INTO kv(k, v) VALUES(?, ?)", (f"pearlpot:{chat}", str(now)))
    db.commit()
    return got, now


def simulate(n=200000, seed=1):
    rng = random.Random(seed)
    b = f = 0.0
    c = {"당첨": 0, "본전+": 0, "진주모으기": 0, "꽉참": 0, "x20+": 0}
    top = 0
    for _ in range(n):
        r = spin(rng)
        b += r["base"]
        f += r["total"] - r["base"]
        for k, v in (("당첨", r["total"] > 0), ("본전+", r["total"] >= 1), ("진주모으기", r["bonus"]), ("꽉참", r["full"]), ("x20+", r["total"] >= 20)):
            c[k] += v
        top = max(top, r["total"])
    return round((b + f) / n, 4), round(b / n, 4), {k: f"1/{n / v:.1f}" if v else 0 for k, v in c.items()}, round(top)


if __name__ == "__main__":
    print(simulate())
