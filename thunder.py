"""번개신전 (THUNDER TEMPLE): 6×5 판, 같은 그림 8개 이상이면 위치 상관없이 당첨,
당첨 그림이 터지고 위에서 새로 떨어지는 연쇄, 번개 배수 구슬은 마지막에 당첨금에 곱함. (오리지널 디자인)"""
import random

COLS, ROWS = 6, 5
SYMS = ["👑", "🏺", "💍", "⏳", "💎", "🔷", "🔶", "🟩", "🟥"]
WEIGHTS = [5, 6, 8, 9, 11, 13, 15, 16, 17]
# 개수 8~9 / 10~11 / 12개 이상일 때 베팅의 몇 배
PAY = {"👑": (10, 25, 50), "🏺": (2.5, 10, 25), "💍": (2, 5, 15), "⏳": (1.5, 2, 12), "💎": (1, 1.5, 10),
       "🔷": (0.8, 1.2, 8), "🔶": (0.5, 1, 5), "🟩": (0.4, 0.9, 4), "🟥": (0.25, 0.75, 2)}
ORB = "⚡"
ORB_CHANCE = 0.006
ORB_VALUES = [2, 3, 4, 8, 10, 15, 25, 50, 100, 250, 500, 1000, 2000, 2500]
ORB_W = [30, 24, 18, 12, 8, 5, 3, 1.2, 0.4, 0.06, 0.02, 0.006, 0.002, 0.0015]
MAX_MULT = 25000
PAY_SCALE = 0.2686  # 환수율 약 96% (simulate 로 확인, 0.1399 이면 50%, 0.4176 이면 약 149%)

_id = [0]


def _cell(rng):
    _id[0] += 1
    if rng.random() < ORB_CHANCE:
        return {"s": ORB, "v": rng.choices(ORB_VALUES, ORB_W)[0], "id": _id[0]}
    return {"s": rng.choices(SYMS, WEIGHTS)[0], "v": 0, "id": _id[0]}


# 그림마다 당첨에 필요한 개수 (높은 그림일수록 적게 모여도 당첨)
MIN_COUNT = {"👑": 5, "🏺": 5, "💍": 6, "⏳": 6, "💎": 7, "🔷": 8, "🔶": 8, "🟩": 8, "🟥": 8}


def pay_of(sym, n):
    m = MIN_COUNT[sym]
    if n < m:
        return 0.0
    a, b, c = PAY[sym]
    return (a if n <= m + 1 else b if n <= m + 3 else c) * PAY_SCALE


def spin(rng=None):
    """연쇄 과정을 모두 계산. 반환: dict(steps, total_mult, orb_sum, base_win)
    steps[i] = {"grid": 판(열×행, 위가 0), "wins": [(그림, 개수, 배수)], "hit": 터질 칸 집합, "after": 떨어진 뒤 판,
                "from": 떨어지기 전 위치 {id: 예전 행 (새 칸은 음수)}}"""
    rng = rng or random.Random()
    grid = [[_cell(rng) for _ in range(ROWS)] for _ in range(COLS)]
    first = [[dict(c) for c in col] for col in grid]
    steps, base = [], 0.0
    for _ in range(40):
        count = {}
        for col in grid:
            for c in col:
                if c["s"] != ORB:
                    count[c["s"]] = count.get(c["s"], 0) + 1
        wins = [(s, n, pay_of(s, n)) for s, n in count.items() if n >= MIN_COUNT[s]]
        if not wins:
            break
        win_syms = {w[0] for w in wins}
        hit = {(x, y) for x in range(COLS) for y in range(ROWS) if grid[x][y]["s"] in win_syms}
        base += sum(w[2] for w in wins)
        new_grid, frm = [], {}
        for x in range(COLS):
            keep = [(y, grid[x][y]) for y in range(ROWS) if (x, y) not in hit]
            n_new = ROWS - len(keep)
            col = []
            for k in range(n_new):
                c = _cell(rng)
                frm[c["id"]] = k - n_new  # 화면 위에서 떨어짐
                col.append(c)
            for y, c in keep:
                frm[c["id"]] = y
                col.append(c)
            new_grid.append(col)
        steps.append({"grid": grid, "wins": wins, "hit": hit, "after": new_grid, "from": frm})
        grid = new_grid
    orbs = [c["v"] for col in grid for c in col if c["s"] == ORB]
    orb_sum = sum(orbs)
    total = base * orb_sum if (base > 0 and orb_sum) else base
    total = min(total, MAX_MULT)
    return {"first": first, "steps": steps, "final": grid, "base": base, "orb_sum": orb_sum, "total": total}


BUY_COST = 100      # 프리스핀 구매 가격 (베팅액의 몇 배)
FREE_SPINS = 15
FREE_ORB_CHANCE = 0.018  # 프리스핀 중 번개 구슬이 더 자주 나옴


FREE_SCALE = 1.586         # 프리스핀 당첨금 비율: PAY_SCALE 에 곱해서 환수율 약 150% (1.0157 이면 96%)


def _cell_free(rng):
    _id[0] += 1
    if rng.random() < FREE_ORB_CHANCE:
        return {"s": ORB, "v": rng.choices(ORB_VALUES, ORB_W)[0], "id": _id[0]}
    return {"s": rng.choices(SYMS, WEIGHTS)[0], "v": 0, "id": _id[0]}


def free_spins(rng=None, n=FREE_SPINS):
    """프리스핀: 당첨된 판의 번개 배수가 계속 쌓이고, 그 뒤 당첨마다 쌓인 배수를 곱함.
    반환: dict(spins=[{res, mult_before, mult_after, win}], total, total_mult)"""
    global _cell, PAY_SCALE
    rng = rng or random.Random()
    normal, scale = _cell, PAY_SCALE
    _cell, PAY_SCALE = _cell_free, PAY_SCALE * FREE_SCALE
    try:
        acc_mult, total, spins = 0, 0.0, []
        for _ in range(n):
            r = spin(rng)
            before = acc_mult
            if r["base"] > 0 and r["orb_sum"]:
                acc_mult += r["orb_sum"]
            win = r["base"] * (acc_mult if (r["base"] > 0 and acc_mult) else 1)
            total += win
            spins.append({"res": r, "mult_before": before, "mult_after": acc_mult, "win": win})
    finally:
        _cell, PAY_SCALE = normal, scale
    total = min(total, MAX_MULT)
    return {"spins": spins, "total": total, "total_mult": acc_mult}


def simulate_free(n=20000, seed=1):
    rng = random.Random(seed)
    tot = 0.0
    for _ in range(n):
        tot += free_spins(rng)["total"]
    return tot / n / BUY_COST


def simulate(n=200000, seed=1):
    rng = random.Random(seed)
    tot, hits, big = 0.0, 0, 0
    for _ in range(n):
        r = spin(rng)
        tot += r["total"]
        hits += r["total"] > 0
        big += r["total"] >= 50
    return tot / n, hits / n, big / n


if __name__ == "__main__":
    print(simulate(60000))
