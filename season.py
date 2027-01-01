"""돈 새로 시작 (한 번만): 모두 백만원, 가진 물건·주식·빚도 전부 비움, 상점 값·상금은 한국 돈 크기로. 바꾸기 전 지갑·주식·빚은 s1_ 표에 그대로 남겨 둠."""
import json
import logging
import re
import time

import games as G

log = logging.getLogger("jejubot")
MARK = "season:2"
COPY = ("wallet", "holdings", "loans", "party", "fight_bet", "work", "work_gear", "assets", "daylog")
OLD_KV = ("clip:", "duel:", "loanq:", "bj:", "hilo:", "holdem:", "pearlpot:", "event_pot:", "stock:")  # 옛 금액이 들어 있는 것


def start() -> bool:
    q = G.db.execute
    if q("SELECT 1 FROM kv WHERE k=?", (MARK,)).fetchone():
        return False
    import volcano
    have = {r[0] for r in q("SELECT name FROM sqlite_master WHERE type='table'")}
    try:
        for t in COPY:
            if t in have:
                q(f"CREATE TABLE IF NOT EXISTS s1_{t} AS SELECT * FROM {t}")
        q("CREATE TABLE IF NOT EXISTS s1_kv AS SELECT * FROM kv WHERE k LIKE 'pearlpot:%' OR k LIKE 'event_pot:%' OR k LIKE 'volcano:%' OR k LIKE 'stock:%'")
        n = q("UPDATE wallet SET points=?", (G.START_POINTS,)).rowcount
        q("DELETE FROM holdings")
        q("UPDATE loans SET done=1 WHERE done=0")
        q("UPDATE party SET open=0")
        q("DELETE FROM fight_bet WHERE fid IN (SELECT id FROM fight WHERE state IN ('bet','drawn'))")
        q("UPDATE work SET earned=0")
        q("DELETE FROM daylog WHERE kind<>'join'")
        q("DELETE FROM assets")
        q("DELETE FROM work_gear")
        for k, v in q("SELECT k, v FROM kv").fetchall():
            if k.startswith(OLD_KV) or k.startswith(("ox:", "number:", "quiz:")) and re.search(r"\d{13,}", v or ""):
                q("DELETE FROM kv WHERE k=?", (k,))
            elif k.startswith("volcano:"):
                q("UPDATE kv SET v=? WHERE k=?", (json.dumps({**json.loads(v), "prize": volcano.PRIZE}), k))
        q("INSERT INTO kv(k, v) VALUES(?, ?)", (MARK, str(int(time.time()))))
        G.db.commit()
    except Exception:
        G.db.rollback()
        raise
    log.info("season 2: %d wallets -> %d", n, G.START_POINTS)
    return True
