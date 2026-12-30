"""만화풍 격투 영상: fx3d/fight (맥 SceneKit) 이 그린 장면 위에 집중선·효과음 글자·컷인·체력바를 입힘. 선수는 모두 가상."""
import functools
import io
import json
import math
import os
import platform
import random
import subprocess
import tempfile
import threading

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFont

import fx

W, H, FPS = 960, 640, 30
HERE = os.path.dirname(os.path.abspath(__file__))
RED, BLUE, YEL = (232, 38, 40), (40, 92, 236), (255, 214, 40)
LIGHT, TAN, DEEP = [.93, .70, .56], [.80, .56, .42], [.56, .36, .26]
# 이름: (힘, 한마디, 모습)
MEN = {
    "한라산 불주먹": (88, "한 방이면 끝난다", dict(skin=TAN, hair="mohawk", hairc=[.92, .20, .06], bulk=1.08)),
    "서귀포 킥마스터": (86, "다리가 안 보인다", dict(skin=LIGHT, hair="short", hairc=[.10, .08, .10], bulk=.97)),
    "성산포 회오리": (84, "두 바퀴는 기본", dict(skin=TAN, hair="curly", hairc=[.20, .12, .10], bulk=.96)),
    "돌하르방": (82, "맞아도 안 쓰러진다", dict(skin=[.66, .52, .44], hair="bald", hairc=[.24, .22, .22], bulk=1.16)),
    "감귤 폭격기": (78, "새콤하게 터뜨린다", dict(skin=LIGHT, hair="mohawk", hairc=[1.0, .56, .06], bulk=1.02)),
    "우도 땅콩": (72, "작아도 맵다", dict(skin=[.90, .66, .48], hair="bun", hairc=[.42, .24, .12], bulk=.94)),
    "흑돼지 태클": (76, "깔리면 끝이다", dict(skin=DEEP, hair="short", hairc=[.12, .09, .09], bulk=1.18)),
    "애월 번개": (80, "번쩍하면 끝나 있다", dict(skin=DEEP, hair="mohawk", hairc=[.98, .90, .30], bulk=.99)),
}
MOVES = {"spin720": "720도 돌려차기!!", "spin": "회오리 뒤차기!!", "super": "슈퍼 점프 펀치!!", "knee": "번개 플라잉 니킥!!", "rise": "승천 어퍼컷!!", "high": "초승달 하이킥!!"}
SOUND = {"jab": "팍!", "cross": "퍽!", "hook": "빡!", "upper": "뻐억!", "high": "빠악!", "body": "퍼억!", "low": "탁!", "rush": "두두두두두!!"}
WAY = {"KO": "KO", "SUB": "서브미션", "DEC": "판정"}
SLOW = platform.machine() == "x86_64"   # 인텔 맥은 느려서 조금 가볍게 그림
T = 6.3        # 승부가 나는 순간 (장면 속 시간)


@functools.lru_cache(400)
def word(text, size, col=(255, 255, 255), edge=(12, 8, 16), out=None, rot=0, slant=0.0):
    f = fx.ko(size)
    x0, y0, x1, y1 = f.getbbox(text, stroke_width=size // 9)
    p = size // 3 + 8
    w, h = x1 - x0 + p * 2, y1 - y0 + p * 2
    im = Image.new("RGBA", (w, h))
    d, at = ImageDraw.Draw(im), (p - x0, p - y0)
    if out:
        d.text(at, text, font=f, fill=out, stroke_width=size // 9 + max(3, size // 16), stroke_fill=out)
    d.text(at, text, font=f, fill=edge, stroke_width=size // 9, stroke_fill=edge)
    m = Image.new("L", (w, h))
    ImageDraw.Draw(m).text(at, text, font=f, fill=255)
    g = np.linspace(0, 1, h)[:, None, None]
    top, bot = np.minimum(255, np.array(col) * 1.0 + 60), np.array(col, float)
    im.paste(Image.fromarray(np.broadcast_to(np.where(g < .5, top, bot), (h, w, 3)).astype(np.uint8)), (0, 0), m)
    if slant:
        im = im.transform((w + int(h * abs(slant)), h), Image.AFFINE, (1, slant, -h * slant if slant > 0 else 0, 0, 1, 0), Image.BICUBIC)
    return im.rotate(rot, Image.BICUBIC, expand=True) if rot else im


def stamp(fr, im, x, y, s=1.0, a=1.0):
    if s <= 0 or a <= 0:
        return
    if abs(s - 1) > .01:
        im = im.resize((max(1, int(im.width * s)), max(1, int(im.height * s))), Image.BILINEAR)
    if a < 1:
        im = im.copy()
        im.putalpha(im.getchannel("A").point(lambda v: int(v * a)))
    fr.paste(im, (int(x - im.width / 2), int(y - im.height / 2)), im)


def lines(fr, x, y, seed, col=(255, 255, 255), inner=230, n=70, a=235, wide=1.0):
    """한 점으로 모이는 만화 집중선"""
    r, m = random.Random(seed), Image.new("L", (W, H))
    d = ImageDraw.Draw(m)
    for _ in range(n):
        q, w = r.uniform(0, 6.283), r.uniform(.004, .022) * wide
        i = inner * r.uniform(.85, 1.6)
        c, s = math.cos(q), math.sin(q)
        d.polygon([(x + c * i * 1.25, y + s * i), (x + math.cos(q - w) * 1300, y + math.sin(q - w) * 1300), (x + math.cos(q + w) * 1300, y + math.sin(q + w) * 1300)], fill=a)
    fr.paste(col, (0, 0), m)


def burst(fr, x, y, size, seed, col=YEL):
    r, d = random.Random(seed), ImageDraw.Draw(fr)
    for k, c in ((1.0, (14, 8, 16)), (.88, col), (.55, (255, 255, 255))):
        pts, r = [], random.Random(seed)
        for i in range(26):
            q, l = i / 26 * 6.283, size * k * (r.uniform(.8, 1.25) if i % 2 == 0 else .48)
            pts.append((x + math.cos(q) * l * 1.15, y + math.sin(q) * l))
        d.polygon(pts, fill=c)


@functools.lru_cache(4)
def dots(step=9):
    """모서리의 만화 망점"""
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    e = np.clip((np.hypot((xx - W / 2) / W, (yy - H / 2) / H) - .46) * 2.6, 0, 1)
    u, v = (xx + yy) / step, (xx - yy) / step
    c = np.hypot(u - np.round(u), v - np.round(v))
    return Image.fromarray((np.clip((e * .62 - c) * 9, 0, 1) * 150).astype(np.uint8))


def impact(fr, red):
    """맞는 순간의 흑백 반전 컷"""
    g = np.asarray(fr.convert("L"), np.float32)
    v = np.where(g > 118, 0, np.where(g > 58, 150, 255)).astype(np.uint8)
    a = np.repeat(v[..., None], 3, 2)
    a[(g <= 58)] = (255, 244, 214) if not red else (255, 60, 44)
    return Image.fromarray(a)


def plan(win, end, seed):
    """경기 흐름. win 0=홍(왼쪽) 1=청 → (치고받기, 필살기 이름)"""
    r = random.Random(seed)
    out, t = [], 1.75
    first = r.randrange(2)
    seq = [r.choice(("jab", "cross", "low", "hook")), r.choice(("body", "upper", "high", "cross")), r.choice(("rush", "spin", "super", "knee")), r.choice(("hook", "body", "cross"))]
    for k, kind in enumerate(seq):
        who = (first + k) % 2
        t += {"rush": .1, "spin": .35, "super": .3, "knee": .3}.get(kind, 0)
        out.append(dict(t=round(t, 3), who=who, kind=kind, land=kind in ("rush", "spin", "super", "knee") or r.random() < .72))
        t += 1.25 if kind == "rush" else .78 if kind in ("spin", "super", "knee") else .62
    out = [h for h in out if h["t"] + (1.15 if h["kind"] == "rush" else .3) < T - 1.1]
    fin = r.choices(("spin720", "rise", "super", "knee", "spin"), (45, 18, 13, 12, 12))[0]
    if end == "KO":
        out.append(dict(t=T, who=win, kind=fin, land=True))
    return out, fin


def health(hits, win, end):
    """맞을 때마다 줄어드는 체력 [(때, 홍, 청)]"""
    hp, out = [1.0, 1.0], [(-9, 1.0, 1.0)]
    final = {"KO": 0.0, "SUB": .12, "DEC": .30}[end]
    n = [sum(h["land"] and h["who"] != i and h["t"] < T - .01 for h in hits) for i in (0, 1)]
    goal = [0, 0]
    goal[win], goal[1 - win] = (.52 if n[win] else 1.0), (.34 if end == "KO" else final)
    for h in hits:
        if h["land"]:
            d = 1 - h["who"]
            hp[d] = 0.0 if h["t"] >= T - .01 else hp[d] - (1 - goal[d]) / n[d]
            out.append((h["t"], *hp))
    if end != "KO":
        hp[1 - win] = min(hp[1 - win], final)
        out.append((T, *hp))
    return out


def timeline(end):
    """[(장면 시간, 종류)] · 컷인, 느린 동작, 멈춤 포함"""
    dt, out = 1 / FPS, []
    t = 0.0
    while t < T - 1.10:
        out.append((t, "")); t += dt
    out += [(1000 + t + k * .01, "face") for k in range(26)]
    if end == "KO":
        while t < T - .02:
            out.append((t, "go")); t += dt * (.62 if t > T - .45 else .9)
        out += [(T, "hit")] * 7
        t = T
        while t < T + .55:
            out.append((t, "slow")); t += dt * .42
        stop = T + 3.4
    else:
        t = T - .3
        while t < T:
            out.append((t, "go")); t += dt
        t, stop = T + .001, T + 4.0
    while t < stop:
        out.append((t, "end")); t += dt
    return out


def reveal(end) -> float:
    return next(i for i, (t, _) in enumerate(timeline(end)) if t < 1000 and t >= T - .001) / FPS + .3


def _bars(fr, names, hp, show, i):
    d = ImageDraw.Draw(fr)
    for k, (n, c) in enumerate(zip(names, (RED, BLUE))):
        x0, x1 = (24, 424) if k == 0 else (536, 936)
        d.polygon([(x0 - 5, 24), (x1 + 5, 24), (x1 - 9, 58), (x0 - 19, 58)], fill=(10, 8, 14))
        for v, col in ((show[k], (255, 236, 150)), (hp[k], c if hp[k] > .3 or i % 8 < 4 else (255, 120, 30))):
            if v > .005:
                w = (x1 - x0) * v
                a, b = (x1 - w, x1) if k == 0 else (x0, x0 + w)
                d.polygon([(a, 29), (b, 29), (b - 12, 53), (a - 12, 53)], fill=col)
                d.polygon([(a - 1, 31), (b - 1, 31), (b - 4, 37), (a - 4, 37)], fill=tuple(min(255, q + 90) for q in col))
        im = word(n, 27, (255, 255, 255))
        fr.paste(im, (x0 - 22, 54) if k == 0 else (x1 - im.width + 14, 54), im)
    stamp(fr, word("VS", 40, YEL, rot=6), W / 2, 42)


def _frames(raw, pos, tl, hits, hp, a, b, win, end, fin):
    names, tag = (a, b), word("제주 파이트 나이트", 19, (255, 236, 180))
    show, prev = [1.0, 1.0], None
    w_name, w_col = names[win], (RED, BLUE)[win]
    for i, (t, kind) in enumerate(tl):
        fr = raw(i)
        p = pos(i)
        rt = i / FPS
        cur = [x for x in hp if x[0] <= (t % 1000)][-1][1:]
        show = [max(c, s - .022) for c, s in zip(cur, show)]
        if kind == "face":   # 필살기 컷인
            k = sum(1 for j in range(max(0, i - 40), i + 1) if tl[j][1] == "face")
            lines(fr, W * .5, H * .46, i // 2, (255, 255, 255), 300, 90, 255, 1.5)
            d = ImageDraw.Draw(fr)
            e = max(0, 1 - k / 5)
            for y0, y1, s in ((0, 104, -1), (H - 150, H, 1)):
                off = s * 220 * e
                d.polygon([(0, y0 + off - (30 if s > 0 else 0)), (W, y0 + off + (0 if s > 0 else 0)), (W, y1 + off - (28 if s < 0 else 0)), (0, y1 + off)], fill=(12, 8, 16))
            stamp(fr, word(w_name, 44, YEL), W * .5, 48 - 120 * e)
            sk = math.sin(k * 2.4) * 3
            title = MOVES[fin] if end == "KO" else "이대로 끝낸다!!"
            stamp(fr, word(title, 78, w_col, (255, 255, 255), (12, 8, 16), slant=.18), W * .5 + 700 * max(0, 1 - k / 6) + sk, H - 78, 1 + .02 * math.sin(k))
            if k <= 2:
                fr = Image.blend(fr, Image.new("RGB", (W, H), (255, 255, 255)), .85 - .3 * k)
            prev = None
            yield fr
            continue
        trick = next((h for h in hits if h["kind"] in ("spin720", "spin", "super", "knee", "rise") and -.75 < t - h["t"] < .02), None)
        if trick:   # 잔상 + 집중선
            if prev is not None:
                fr = ImageChops.lighter(fr, Image.blend(Image.new("RGB", (W, H)), prev, .50))
            q = p[trick["who"] * 2 + 4:][:2]
            lines(fr, q[0], q[1], i // 2, (255, 255, 255), 250, 46, 190)
            if trick["kind"] in ("spin720", "spin"):
                d = ImageDraw.Draw(fr)
                for z in range(3):
                    s = 105 + 34 * z
                    d.arc((q[0] - s * 1.35, q[1] - s * .36 + z * 26 - 20, q[0] + s * 1.35, q[1] + s * .36 + z * 26 - 20), (i * 47 + z * 120) % 360, (i * 47 + z * 120) % 360 + 150, fill=(255, 255, 255), width=9 - 2 * z)
            if t - trick["t"] < -.12:
                stamp(fr, word({"spin720": "휘리릭~", "spin": "휘릭!", "rise": "우오오!"}.get(trick["kind"], "슈웅!"), 62, (150, 226, 255), rot=10), W * (.24 if trick["who"] else .76), 190, 1 + .06 * math.sin(i))
        prev = fr.copy() if trick else None
        for n, h in enumerate(hits):
            u = t - h["t"]
            foe = 1 - h["who"]
            last = h["t"] >= T - .01
            long = .95 if h["kind"] == "rush" else .34
            if last or not -.001 <= u < long:
                continue
            hx, hy = (p[foe * 2], p[foe * 2 + 1]) if h["kind"] not in ("body", "low") else (p[foe * 2 + 4], p[foe * 2 + 5] - (40 if h["kind"] == "body" else -90))
            side = 1 if foe else -1
            hx -= side * 38
            if h["land"]:
                if h["kind"] == "rush":
                    r = random.Random(i // 2 * 31)
                    lines(fr, hx, hy + 40, i // 2, (255, 255, 255), 210, 60, 220)
                    burst(fr, hx + r.uniform(-46, 46), hy + r.uniform(-20, 110), 62, i // 2)
                    stamp(fr, word(SOUND["rush"], 74, YEL, rot=side * -7), W / 2 + r.uniform(-7, 7), 158 + r.uniform(-6, 6), min(1.05, .4 + u * 4))
                else:
                    if u < .13:
                        lines(fr, hx, hy, n * 9 + i // 2, (255, 255, 255), 170, 60, 240)
                        burst(fr, hx, hy, 86 - 200 * u, n)
                    s = 1.7 - .7 * min(1, u / .07)
                    stamp(fr, word(SOUND.get(h["kind"], "콰앙!"), 88 if h["kind"] not in SOUND else 74, YEL if n % 2 else (255, 255, 255), out=(232, 38, 40), rot=side * 12), hx - side * 120, max(150, hy - 86), s, min(1, (long - u) / .1))
            else:
                stamp(fr, word("막았다!" if h["kind"] not in ("jab", "cross") else "휙!", 52, (170, 224, 255), rot=side * -8), hx + side * 40, max(140, hy - 80), 1, min(1, (long - u) / .1))
        u = t - T
        if kind == "hit":
            n = next(j for j in range(i, -1, -1) if tl[j][1] != "hit")
            k, foe = i - n, 1 - win
            hx, hy = p[foe * 2] - (30 if foe else -30), p[foe * 2 + 1]
            if k in (1, 2, 4):
                fr = impact(fr, k == 4)
                lines(fr, hx, hy, k, (12, 8, 16) if k != 4 else (255, 255, 255), 130, 110, 255, 1.6)
            else:
                lines(fr, hx, hy, k, (255, 255, 255), 150, 100, 255, 1.4)
                burst(fr, hx, hy, 170, k)
            stamp(fr, word("콰아앙!!", 128, YEL, out=(232, 38, 40), rot=8), W * .5, 168, 1.5 - .07 * k)
        elif kind == "slow":
            foe = 1 - win
            lines(fr, p[foe * 2 + 4], p[foe * 2 + 5], i // 2, (255, 255, 255), 230, 60, 200)
            stamp(fr, word("콰아앙!!", 128, YEL, out=(232, 38, 40), rot=8), W * .5, 168, 1, max(0, 1 - u / .5))
        elif kind == "end" and end == "SUB" and u > .7 and u < 2.0:
            stamp(fr, word("탭!", 60, (150, 226, 255), rot=-12), W * (.76 if win == 0 else .24), 300 + 14 * (i % 4 < 2), 1 + .15 * (i % 6 < 3))
        if end != "KO" and 0 <= u < .16:
            fr = Image.blend(fr, Image.new("RGB", (W, H), (255, 255, 255)), 1 - u / .16)
        at = {"KO": 1.05, "SUB": .75, "DEC": .75}[end]
        if u >= at:   # 승부 결과
            v = u - at
            if v < .12:
                lines(fr, W / 2, 200, i, (255, 255, 255), 200, 90, 255, 1.4)
            big = {"KO": "K.O.!!", "SUB": "서브미션!!", "DEC": "판정승!!"}[end]
            z = 2.8 - 1.8 * fx.ease_out(min(1, v / .16))
            stamp(fr, word(big, 150 if end == "KO" else 92, (255, 60, 44), (255, 255, 255), (12, 8, 16), rot=5 if end == "KO" else 2), W * .5, 176 if end == "KO" else 76, z)
            e = fx.ease_out(fx.prog(v, .35, .3))
            if e > 0:
                d = ImageDraw.Draw(fr)
                x = W * (1 - e) * (1 if win else -1)
                d.polygon([(x - 20, H - 128), (x + W, H - 150), (x + W, H - 34), (x - 20, H - 14)], fill=(12, 8, 16))
                d.polygon([(x - 20, H - 120), (x + W, H - 142), (x + W, H - 42), (x - 20, H - 22)], fill=w_col)
                stamp(fr, word(f"{w_name} 승리!", 66, (255, 255, 255), slant=.12), W / 2 + x, H - 86)
        fr.paste((12, 8, 16), (0, 0), dots())
        if t < 1.35:   # 등장
            e = fx.ease_out(min(1, rt / .28)) if t < 1.0 else 1 - fx.ease_out((t - 1.0) / .3)
            d = ImageDraw.Draw(fr)
            for k, (n, c) in enumerate(((a, RED), (b, BLUE))):
                s = 1 if k else -1
                x = s * W * .62 * (1 - e)
                y = 420 if k == 0 else 500
                d.polygon([(x + (0 if k == 0 else 380), y), (x + (590 if k == 0 else W), y - 14), (x + (560 if k == 0 else W), y + 66), (x + (0 if k == 0 else 350), y + 80)], fill=(12, 8, 16))
                d.polygon([(x + (0 if k == 0 else 392), y + 7), (x + (578 if k == 0 else W), y - 6), (x + (550 if k == 0 else W), y + 60), (x + (0 if k == 0 else 362), y + 72)], fill=c)
                stamp(fr, word(n, 46, (255, 255, 255), slant=.12), x + (275 if k == 0 else W - 285), y + 34)
            if rt > .25:
                stamp(fr, word("VS", 132, YEL, out=(232, 38, 40), rot=7), W / 2, 250, (2.4 - 1.4 * fx.ease_out(fx.prog(rt, .25, .15))) * max(.01, e))
        elif t < 1.85:
            stamp(fr, word("파이트!!", 128, YEL, out=(232, 38, 40), rot=5), W / 2, 230, 1.8 - .8 * fx.ease_out((t - 1.35) / .12), min(1, (1.85 - t) / .12))
        if u < at:
            _bars(fr, names, cur, show, i)
        fr.paste(tag, (W // 2 - tag.width // 2, H - 34), tag)
        yield fr


def poster(a, b) -> bytes:
    """베팅 글에 붙는 VS 그림"""
    ask = dict(men=[{**MEN[a][2], "color": [.90, .06, .07]}, {**MEN[b][2], "color": [.05, .20, .88]}], hits=[], end="DEC", win=0, at=T, times=[.47], w=W, h=H, ss=1 if SLOW else 2)
    with tempfile.TemporaryFile() as f:
        f.write(json.dumps(ask).encode())
        f.seek(0)
        p = subprocess.run([os.path.join(HERE, "fx3d", "fight")], stdin=f, capture_output=True, timeout=60)
    if len(p.stdout) < W * H * 4:
        raise RuntimeError("fight3d")
    im = Image.frombytes("RGB", (W, H), p.stdout[:W * H * 4], "raw", "BGRX")
    *_, fr = _frames(lambda i: im.copy(), lambda i: [W / 2, H / 2] * 4, [(.47, "")] * 15, [], [(-9, 1.0, 1.0)], a, b, 0, "DEC", "")
    out = io.BytesIO()
    fr.save(out, "JPEG", quality=92)
    return out.getvalue()


def video(a, b, win, end, seed, look=None) -> bytes:
    """a=홍(왼쪽) b=청(오른쪽) 선수 이름, win 0/1, end KO|SUB|DEC"""
    hits, fin = plan(win, end, seed)
    hp, tl = health(hits, win, end), timeline(end)
    cover = 14   # 첫 장면 = 표지 (VS). 결과는 안 보이게
    order = [cover] + list(range(1, len(tl)))
    ma, mb = look or (a, b)  # 1:1 대결은 멤버 이름 + 고른 선수 모습
    ask = json.dumps(dict(men=[{**MEN[ma][2], "color": [.90, .06, .07]}, {**MEN[mb][2], "color": [.05, .20, .88]}], hits=hits, end=end, win=win, at=T,
                          times=[tl[j][0] for j in order], w=W, h=H, ss=1 if SLOW else 1.5))
    with tempfile.TemporaryDirectory() as td:
        out, src = os.path.join(td, "p.mp4"), os.path.join(td, "in.json")
        with open(src, "w") as f:
            f.write(ask)
        with open(src) as f:
            p = subprocess.Popen([os.path.join(HERE, "fx3d", "fight")], stdin=f, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        q = subprocess.Popen([fx.FFMPEG, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-an",
                              "-vf", "tpad=stop_mode=clone:stop_duration=20", "-c:v", "libx264", "-preset", "veryfast" if SLOW else "fast", "-crf", "27", "-pix_fmt", "yuv420p", "-movflags", "+faststart", out],
                             stdin=subprocess.PIPE, stdout=subprocess.DEVNULL)
        where, got = [], threading.Condition()

        def listen():
            for ln in p.stderr:
                try:
                    v = [float(x) for x in ln.split()]
                except ValueError:
                    continue
                if len(v) == 8:
                    with got:
                        where.append(v)
                        got.notify_all()
            with got:
                where.extend([[W / 2, H / 2] * 4] * (len(tl) + 9))
                got.notify_all()
        threading.Thread(target=listen, daemon=True).start()
        size = W * H * 4

        def raw(_):
            buf = p.stdout.read(size)
            if len(buf) < size:
                raise RuntimeError("fight3d")
            return Image.frombytes("RGB", (W, H), buf, "raw", "BGRX")

        def pos(i):
            with got:
                got.wait_for(lambda: len(where) > i, 20)
            return where[i]
        kill = threading.Timer(240, lambda: [x.kill() for x in (p, q) if x.poll() is None])
        kill.start()
        try:
            for fr in _frames(raw, pos, [tl[j] for j in order], hits, hp, a, b, win, end, fin):
                q.stdin.write(fr.tobytes())
            q.stdin.close()
            if q.wait(60) or p.wait(10):
                raise RuntimeError("fight video")
        finally:
            kill.cancel()
            for x in (p, q):
                if x.poll() is None:
                    x.kill()
        with open(out, "rb") as f:
            return f.read()
