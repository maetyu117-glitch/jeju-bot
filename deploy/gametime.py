"""게임마다 영상 만드는 시간 (텔레그램에 아무것도 안 보냄)."""
import os, sys, time, sqlite3, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import games as G, bj
db = sqlite3.connect(":memory:", check_same_thread=False); G.setup(db, None, None, lambda t: t)
db.execute("CREATE TABLE IF NOT EXISTS kv(k TEXT PRIMARY KEY, v TEXT)")
def go(n, f, k=3):
    a, v = [], b""
    for _ in range(k):
        t = time.time(); v = f(); v = v[0] if isinstance(v, tuple) else v; a.append(time.time() - t)
    print("게임", n, " ".join(f"{x:.1f}" for x in a), "초", len(v) // 1024, "KB", "결과", round(getattr(v, "reveal", 0) or 0, 1), flush=True)
def m(fn, pick):
    def run():
        o = fn(pick)[2]; return o("테스트 · 게임", ("승리 +1", (255, 215, 90), True), 1, 10**12, 2 * 10**12) if callable(o) else o
    return run
if __name__ == "__main__":
    for n, f, p in (("바카라", G.g_baccarat, "플"), ("번개", G.g_thunder, None), ("프리스핀", G.g_freespin, None), ("슬롯", G.g_slot, None), ("룰렛", G.g_roulette, "빨강")): go(n, m(f, p))
    st = {"uid": 1, "name": "테스트", "base": 10, "cur": 0, "hands": [{"c": [("K", "♠"), ("5", "♥")], "bet": 10, "dbl": False, "done": False}], "d": [("9", "♦"), ("8", "♣")], "t": 0}
    go("블랙잭 시작", lambda: bj.deal_video(st)); go("블랙잭 히트", lambda: bj.deal_video(st, [(0, 1)]))
