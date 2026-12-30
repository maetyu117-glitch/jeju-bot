"""해녀 대박 슬롯: 다섯 줄, 줄마다 2~6칸으로 매번 달라짐 → 당첨 길이 최대 7,776개.
왼쪽 줄부터 3줄 넘게 같은 해산물이 이어지면 당첨. 당첨된 칸은 터지고 위에서 새로 쏟아져 연쇄.
해녀는 아무 그림이나 대신하고 배수가 붙어 있음 (한 당첨에 여러 명이면 더함).
진주는 안 터지고 남음. 연쇄가 끝났을 때 5개 이상이면 '진주 모으기': 15칸 판에서 진주는 붙어 있고 나머지만 다시 돌림
(기회 3번, 새 진주가 나오면 다시 3번). 15칸을 다 채우면 방 전체가 쌓은 공동 잭팟."""
import random

COLS, ROWS = 5, 3                 # 진주 모으기 판
CELLS = COLS * ROWS
LINES = 5                         # 기본 판 줄 수
PEARL, WILD, NEED, CHANCES = "진주", "해녀", 5, 3
SYMS = ("미역", "소라", "성게", "한치", "해삼", "돌문어", "전복", "왕전복")
WEIGHTS = (22, 20, 18, 14, 11, 8, 5, 3)
#          3줄, 4줄, 5줄 (길 하나당 배수, SCALE 을 곱함)
PAY = {"미역": (1, 2, 4), "소라": (1, 2.5, 5), "성게": (1.5, 3, 7), "한치": (2, 5, 12), "해삼": (3, 8, 20),
       "돌문어": (5, 14, 40), "전복": (10, 30, 90), "왕전복": (25, 80, 300)}
TALL, TALL_W = (2, 3, 4, 5, 6), (12, 24, 28, 22, 14)
P_WILD, MULTS, MULT_W = .022, (1, 2, 3, 5, 10, 25, 50), (34, 28, 18, 11, 6, 2, .6)  # 해녀는 2~4번째 줄에만
P_PEARL, P_STICK = .062, .080     # 기본 판 한 칸 / 진주 모으기 한 칸에 진주가 나올 확률
VALUES, VW = (.3, .6, 1.2, 1.8, 3, 6, 15, 60), (40, 28, 14, 8, 5, 3, 1.6, .4)
SCALE = .0125                     # 환수율 약 91% + 공동 잭팟 최대 8% (simulate 로 확인)
MAX_BASE, MAX_CHAIN = 5000, 15
FULL = 50                         # 다 채우면 공동 잭팟과 따로 이만큼 더 (배)
POT_CUT, POT_MAX, POT_BASE = .02, 150, 100 * 10**12  # 베팅의 2%가 쌓임 · 베팅의 150배까지 가져감 · 비면 100조부터


def _v(rng):
    return rng.choices(VALUES, VW)[0]


def _cell(rng, c, box):
    box[0] += 1
    u = rng.random()
    if u < P_PEARL:
        return {"id": box[0], "s": PEARL, "v": _v(rng)}
    if 0 < c < 4 and u < P_PEARL + P_WILD:
        return {"id": box[0], "s": WILD, "v": rng.choices(MULTS, MULT_W)[0]}
    return {"id": box[0], "s": rng.choices(SYMS, WEIGHTS)[0], "v": 0}


def wins(grid):
    """→ ([(그림, 줄 수, 길 수, 배수, 받는 배)], 터질 칸 id)"""
    out, hit = [], set()
    for s in dict.fromkeys(c["s"] for c in grid[0]):
        if s in (PEARL, WILD):
            continue
        ways, used, mult, n = 1, [], 0, 0
        for col in grid:
            m = [c for c in col if c["s"] in (s, WILD)]
            if not m:
                break
            n += 1
            ways *= len(m)
            used += [c["id"] for c in m]
            mult += sum(c["v"] for c in m if c["s"] == WILD)
        if n >= 3:
            out.append((s, n, ways, max(1, mult), PAY[s][n - 3] * SCALE * ways * max(1, mult)))
            hit.update(used)
    return out, hit


def spin(rng=None):
    """→ dict(first=줄마다 [칸 (위→아래)], ways, steps=[{grid, wins, hit, after}], base, vals={진주 모으기 칸: 배수}, pearls, rounds=[{칸: 배수}], full, bonus, total)"""
    rng, box = rng or random.Random(), [0]
    grid = [[_cell(rng, c, box) for _ in range(rng.choices(TALL, TALL_W)[0])] for c in range(LINES)]
    ways = 1
    for col in grid:
        ways *= len(col)
    first, steps, base = grid, [], 0.0
    while len(steps) < MAX_CHAIN:
        w, hit = wins(grid)
        if not w:
            break
        after = []
        for c, col in enumerate(grid):
            keep = [x for x in col if x["id"] not in hit]
            after.append([_cell(rng, c, box) for _ in range(len(col) - len(keep))] + keep)
        steps.append({"grid": grid, "wins": w, "hit": hit, "after": after})
        base += sum(x[4] for x in w)
        grid = after
    base = round(min(base, MAX_BASE), 2)
    got = [x["v"] for col in grid for x in col if x["s"] == PEARL][:CELLS]
    vals, rounds, full, total = {}, [], False, 0.0
    if len(got) >= NEED:
        vals = dict(zip(sorted(rng.sample(range(CELLS), len(got))), got))
        have, left = dict(vals), CHANCES
        while left and len(have) < CELLS:
            new = {i: _v(rng) for i in range(CELLS) if i not in have and rng.random() < P_STICK}
            have.update(new)
            rounds.append(new)
            left = CHANCES if new else left - 1
        full = len(have) == CELLS
        total = sum(have.values()) + (FULL if full else 0)
    return {"first": first, "ways": ways, "steps": steps, "base": base, "vals": vals, "pearls": len(got), "rounds": rounds, "full": full,
            "bonus": len(got) >= NEED, "total": round(base + total, 2)}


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
    c = {"당첨": 0, "본전+": 0, "진주모으기": 0, "꽉참": 0, "연쇄2+": 0, "x20+": 0}
    top = 0
    for _ in range(n):
        r = spin(rng)
        b += r["base"]
        f += r["total"] - r["base"]
        for k, v in (("당첨", r["total"] > 0), ("본전+", r["total"] >= 1), ("진주모으기", r["bonus"]), ("연쇄2+", len(r["steps"]) > 1), ("꽉참", r["full"]), ("x20+", r["total"] >= 20)):
            c[k] += v
        top = max(top, r["total"])
    return round((b + f) / n, 4), round(b / n, 4), {k: f"1/{n / v:.1f}" if v else 0 for k, v in c.items()}, round(top)


if __name__ == "__main__":
    print(simulate())
