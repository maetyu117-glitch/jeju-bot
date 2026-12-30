import asyncio, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import json, fx_dice as D, games as G
ok = lambda c, n: print("OK " if c else "!!!", n)
T = json.load(open(os.path.join(D.DIR, "throws.json")))
ok(all(os.path.getsize(os.path.join(D.DIR, f"{s}_{a}{b}.mp4")) > 90000 for s in ("2", "3") for a in range(1, 7) for b in range(1, 7)), "주사위 장면 72개 다 있음")
ok({"s4", "s5"} <= set(T) and all(os.path.getsize(os.path.join(D.DIR, f"{s}_{a}{b}{w}.mp4")) > 90000 for s in ("s4", "s5") for a in range(1, 7) for b in range(a, 7) for w in (0, 1)), "홀짝 장면 84개 다 있음")
for me, bot, r in ((6, 1, ("승리  +1P", (255, 215, 90), True)), (2, 5, ("패배  -1P", (255, 110, 110), False)), (3, 3, ("무승부  ±0P", (200, 200, 200), False))):
    v = D.dice_video(me, bot, "아주긴이름을가진사람입니다", "아주긴이름 · 주사위 · 베팅 9,000,000,000,000,000,000P", r)
    ok(len(v) > 90000 and 2 < v.reveal < 3.2, f"{me}:{bot} {len(v) // 1024}KB 결과 {v.reveal:.1f}초")
m = [G.g_dice(None)[0] for _ in range(60000)]
ok(abs(sum(m) / len(m) - (15 / 36 * 1.95 + 6 / 36)) < .02, f"환수율 그대로 {sum(m) / len(m):.3f}")
v = D.oddeven_video(6, 1, True, True, "가 · 홀짝 홀 · 베팅 1P", ("승리  +1P", (255, 215, 90), True)); ok(2 < v.reveal < 3.5, f"홀짝 당첨 {v.reveal:.1f}초")
v = D.oddeven_video(2, 2, False, False, "가 · 홀짝 홀 · 베팅 1P", ("패배  -1P", (255, 110, 110), False)); ok(2 < v.reveal < 3.5, f"홀짝 꽝 {v.reveal:.1f}초")
v = D.duel_video("가", "나", (6, 1), (3, 5), False, "1경"); ok(6 < v.reveal < 9, f"대결 {v.reveal:.1f}초 {len(v) // 1024}KB")
m = [G.g_oddeven("홀") for _ in range(60000)]
ok(abs(sum(x[0] for x in m) / len(m) - .975) < .02, f"홀짝 환수율 그대로 {sum(x[0] for x in m) / len(m):.3f}")
