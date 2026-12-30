import asyncio, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import json, fx_dice as D, games as G
ok = lambda c, n: print("OK " if c else "!!!", n)
T = json.load(open(os.path.join(D.DIR, "throws.json")))
ok(all(os.path.getsize(os.path.join(D.DIR, f"{s}_{a}{b}.mp4")) > 90000 for s in T for a in range(1, 7) for b in range(1, 7)), f"장면 {len(T) * 36}개 다 있음")
for me, bot, r in ((6, 1, ("승리  +1P", (255, 215, 90), True)), (2, 5, ("패배  -1P", (255, 110, 110), False)), (3, 3, ("무승부  ±0P", (200, 200, 200), False))):
    v = D.dice_video(me, bot, "아주긴이름을가진사람입니다", "아주긴이름 · 주사위 · 베팅 9,000,000,000,000,000,000P", r)
    ok(len(v) > 90000 and 2 < v.reveal < 3.2, f"{me}:{bot} {len(v) // 1024}KB 결과 {v.reveal:.1f}초")
m = [G.g_dice(None)[0] for _ in range(60000)]
ok(abs(sum(m) / len(m) - (15 / 36 * 1.95 + 6 / 36)) < .02, f"환수율 그대로 {sum(m) / len(m):.3f}")
