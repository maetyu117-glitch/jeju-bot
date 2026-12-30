"""1:1 대결 영상 (가위바위보 · 경마 · 돌림판 · 양궁 · 폭탄). 결과는 부르는 쪽에서 정해져 들어오고 여기서는 그리기만 함."""
import functools
import math
import random

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter, ImageFont

import fx
import fx_bac
from fx_duel import CY, LX, RX, _arena, _plate, _shadow
from fx_misc import BLUE, GOLD, RED, WHITE, _coins, _rays, _tag, _w, _xx
from fx_park import FPS, H, W, _add, _glow, spread
from fx_power import _stamp

EMOJI = "/System/Library/Fonts/Apple Color Emoji.ttc"
CB, CR = (52, 122, 240), (226, 48, 60)


@functools.lru_cache(64)
def _emo(ch, size, flip=False, rot=0):
    im = Image.new("RGBA", (200, 200))
    ImageDraw.Draw(im).text((100, 100), ch, font=ImageFont.truetype(EMOJI, 160), embedded_color=True, anchor="mm")
    im = im.crop(im.getbbox())
    im = im.resize((int(im.width * size / im.height), size), Image.LANCZOS)
    im = im.transpose(Image.FLIP_LEFT_RIGHT) if flip else im
    return im.rotate(rot, Image.BICUBIC, expand=True) if rot else im


def _scene(game, a, b, won, label, at, draw, snd, split=True, plates=True, bg=None, spots=None) -> bytes:
    """공통: 등장 · VS · 승부 뒤 금화. draw(화면, 시각, 번호) 가 가운데 승부를 그림. at = 승부가 나는 때."""
    bg, cs = bg or _arena(), _coins()
    pa, pb = _plate(a, False), _plate(b, True)
    vs, pot = _w("VS", 150, GOLD), _w(f"각자 {label}", 42, GOLD, 480)
    win, plus = _w(f"{a if won else b} 승리!", 68, BLUE if won else RED, 620), _w(f"+{label}", 50, GOLD, 560)
    r = random.Random(3)
    coins = [(r.uniform(0, 1.3), r.uniform(20, W - 20), r.uniform(520, 820), r.randrange(8), r.uniform(.5, 1)) for _ in range(70)]
    wx, end = (LX if won else RX), at + 2.6
    ax, bx, py = spots or (LX, RX, 118)
    if spots:
        pa, pb = (p.resize((190, 43), Image.LANCZOS) for p in (pa, pb))
    band = Image.new("L", (W, 190), 0)
    band.putdata([int(200 * min(1, y / 70)) for y in range(190) for _ in range(W)])

    def frames(idx):
        for i in idx:
            t = i / FPS if i else .75  # 첫 장면 = 표지 (결과는 안 보이게)
            hit = math.exp(-(t - at) * 5) if t >= at else 0
            done = fx.ease_out(fx.prog(t, at, .4))
            fr = ImageEnhance.Brightness(bg).enhance(min(1, .5 + t / .3) * (1 + .5 * hit))
            if done and split:
                fr = ImageChops.screen(fr, _rays(wx, CY, t, (255, 190, 70), .6 * done))
                _add(fr, _glow(560, (255, 190, 70), .5 * done + .4 * hit), wx, CY)
            draw(fr, t, i)
            if plates:
                e = fx.back_out(min(1, t / .45)) if t < .45 else 1
                _stamp(fr, pa, ax - 420 * (1 - e), py, 1 + .10 * (done if won else 0))
                _stamp(fr, pb, bx + 420 * (1 - e), py, 1 + .10 * (0 if won else done))
            z = fx.prog(t, .25, .2) * (1 - fx.prog(t, .85, .2))
            if z:
                _stamp(fr, vs, W / 2, H * .49, 2.4 - 1.4 * fx.ease_out(fx.prog(t, .25, .2)), z)
            if t > .5 and not done:
                _stamp(fr, pot, W / 2, H - 38, 1, fx.prog(t, .5, .25))
            if done:
                if split:
                    m = np.clip((_xx - W / 2) / 90 * (1 if won else -1) + .5, 0, 1)[..., None]  # 진 쪽은 어둡게
                    fr = Image.fromarray((np.asarray(fr).astype(np.float32) * (1 - .62 * done * m)).astype(np.uint8))
                fr.paste((8, 6, 14), (0, H - 190), band.point(lambda v: int(v * done)))
                for st, x, v, f, s in coins:
                    p = t - at - st
                    y = -50 + v * p
                    if p > 0 and y < H + 40:
                        c = cs[(i // 2 + f) % 8]
                        c = c.resize((int(64 * s), int(64 * s)))
                        fr.paste(c, (int(x), int(y)), c)
                _stamp(fr, win, W / 2, H * .855, 1.9 - .9 * done, done)
                p = fx.ease_out(fx.prog(t, at + .35, .3))
                if p:
                    _stamp(fr, plus, W / 2, H * .945 + 20 * (1 - p), 1, p)
            _tag(fr, f"1:1 {game} 대결")
            yield fr
    vid = fx_bac._encode(spread(frames, int(end * FPS)), [(.4, "boom", .5), *snd, (at, "boom", .9), (at + .2, "win", .7), (at + .5, "coins", .5)], end, H, 720)
    vid.reveal = at + .3
    return vid


# ---------------------------------------------------------------- 가위바위보
HAND = {"가위": "✌", "바위": "✊", "보": "✋"}


def rps(a, b, ra, rb, won, label):
    """ra·rb = 판마다 낸 것. 두 번 먼저 이긴 쪽이 승."""
    beat = {"가위": "보", "바위": "가위", "보": "바위"}
    wins = [beat[x] == y for x, y in zip(ra, rb)]
    R0, RT = 1.0, 1.7
    show = [R0 + RT * k + .95 for k in range(len(ra))]
    at = show[-1] + .45
    names = {k: _w(k, 46, WHITE) for k in beat}

    def draw(fr, t, i):
        d = ImageDraw.Draw(fr)
        for side, x in ((True, LX), (False, RX)):
            got = sum(t >= s + .3 and w == side for s, w in zip(show, wins))
            for k in range(2):
                d.ellipse((x - 44 + k * 52, 168, x - 8 + k * 52, 204), fill=(255, 208, 70) if k < got else (30, 26, 44), outline=(255, 232, 170), width=3)
        if t < R0:
            return
        k = min(len(ra) - 1, int((t - R0) / RT))
        q = t - R0 - RT * k
        open_ = q >= .95
        for side, x, h in ((True, LX, ra[k]), (False, RX, rb[k])):
            up = -30 * abs(math.sin(q / .95 * 3 * math.pi)) if not open_ else 0
            pop = 1 + .35 * math.exp(-(q - .95) * 9) if open_ else 1
            im = _emo(HAND[h] if open_ else "✊", 210, side, 0)
            lose = open_ and q > 1.2 and wins[k] != side
            if lose:
                im = ImageEnhance.Brightness(im).enhance(.45)
            _shadow(fr, x, CY + 146, 190 + up, .9)
            _stamp(fr, im, x, CY + 36 + up, pop)
            if open_:
                _stamp(fr, names[h], x, CY + 186)
        if q > 1.2 and open_:
            x = LX if wins[k] else RX
            p = fx.prog(q, 1.2, .2)
            d.ellipse((x - 138 * p, CY + 38 - 138 * p, x + 138 * p, CY + 38 + 138 * p), outline=(255, 214, 80), width=8)
    snd = [(s - .95 + .32 * j, "deal", .5) for s in show for j in range(3)] + [(s, "flip", 1) for s in show]
    return _scene("가위바위보", a, b, won, label, at, draw, snd)


# ---------------------------------------------------------------- 경마
@functools.lru_cache(1)
def _field():
    """옆으로 흐르는 경마장 (가로로 이어짐)."""
    q = 1920
    im = Image.new("RGB", (q, H))
    d = ImageDraw.Draw(im)
    for y in range(230):
        k = y / 230
        d.line((0, y, q, y), fill=(int(70 + 120 * k), int(140 + 70 * k), int(226 + 14 * k)))
    r = random.Random(5)
    for layer, (col, base, amp) in enumerate((((84, 128, 150), 212, 70), ((56, 112, 84), 226, 34))):  # 한라산과 오름
        pts = [(x, base - amp * (.5 + .5 * math.sin(x / q * 2 * math.pi * (1 + layer * 3) + layer)) ** (2 - layer)) for x in range(0, q + 8, 8)]
        d.polygon(pts + [(q, 250), (0, 250)], fill=col)
    for x in range(0, q, 12):  # 관중석
        for y in range(206, 244, 11):
            d.ellipse((x + r.randint(0, 3), y, x + 9, y + 9), fill=r.choice(((226, 90, 90), (250, 214, 110), (110, 170, 240), (240, 240, 240), (120, 200, 140))))
    d.rectangle((0, 246, q, 262), fill=(244, 244, 240))
    for y in range(262, H):
        k = (y - 262) / (H - 262)
        d.line((0, y, q, y), fill=(int(176 + 24 * k), int(130 + 18 * k), int(82 + 8 * k)))
    for _ in range(1500):
        x, y = r.randrange(q), r.randrange(270, H)
        d.ellipse((x, y, x + 5, y + 2), fill=r.choice(((160, 116, 70), (212, 164, 108))))
    d.rectangle((0, 386, q, 390), fill=(250, 240, 214))
    for x in range(0, q, 160):  # 울타리 기둥
        d.rectangle((x, 238, x + 8, 270), fill=(250, 250, 246))
    return np.concatenate([np.asarray(im)] * 2, axis=1)


def race(a, b, ra, rb, won, label):
    """ra = 엎치락뒤치락 모양 번호"""
    r = random.Random(ra)
    at, go = 6.2, 1.05
    waves = [(r.uniform(.5, 1), r.uniform(0, 6.28)) for _ in range(3)]
    gap = lambda k: (sum(w * math.sin(k * (4 + 3 * j) + p) for j, (w, p) in enumerate(waves)) - sum(w * math.sin(p) for w, p in waves)) * 62 * (1 - fx.ease_in_out(fx.prog(k, .72, .28)))
    final = (58 if won else -58)
    na, nb = _plate(a, False).resize((200, 45), Image.LANCZOS), _plate(b, True).resize((200, 45), Image.LANCZOS)
    fin = Image.new("RGBA", (44, 340))
    d0 = ImageDraw.Draw(fin)
    for y in range(17):
        for x in range(2):
            d0.rectangle((x * 22, y * 20, x * 22 + 21, y * 20 + 19), fill=(255, 255, 255) if (x + y) % 2 else (20, 20, 24))
    fld = _field()
    far = 5200.0

    def draw(fr, t, i):
        k = min(1.0, max(0, (t - go) / (at - go)))
        run = far * (k ** 1.25 if k < 1 else 1) + (max(0, t - at) * 420 * math.exp(-max(0, t - at)) if t > at else 0)
        off = int(run) % 1920
        fr.paste(Image.fromarray(fld[:, off:off + W]))
        d = ImageDraw.Draw(fr)
        fx_ = 654 + far - run  # 결승선: 이긴 말의 코가 닿는 자리
        if -60 < fx_ < W + 60:
            fr.paste(fin, (int(fx_), 262), fin)
        g = gap(k) + final * fx.ease_in_out(fx.prog(k, .72, .28))
        lead = max(g, -g)
        for me, y, n in ((True, 330, na), (False, 452, nb)):
            x = 520 + (g if me else -g)
            if k >= 1:
                x = 520 + (final if me else -final)
            x -= 40 * math.exp(-k * 9)
            ph = t * 17 + (0 if me else 1.9)
            hop = abs(math.sin(ph)) * 15 * min(1, k * 14)
            for j in range(7 if k else 0):  # 흙먼지
                q = (t * 2.6 + j / 7 + (.3 if me else 0)) % 1
                s = 10 + 26 * q
                dust = Image.new("L", (int(s * 2), int(s * 2)), 0)
                ImageDraw.Draw(dust).ellipse((0, 0, s * 2 - 1, s * 2 - 1), fill=int(110 * (1 - q)))
                fr.paste((226, 192, 142), (int(x - 70 - q * 170), int(y + 40 - s - q * 20)), dust)
            _shadow(fr, x, y + 40, 160 - hop, .8)
            _stamp(fr, _emo("🏇", 138, True, round(math.sin(ph) * 2) * 2), x, y - 24 - hop)
            _stamp(fr, n, x - 178, y - 6)
        for x, y, c in ((180, 92, CB), (180, 124, CR)):  # 위쪽 진행 막대
            d.rounded_rectangle((x, y - 7, x + 600, y + 7), 7, fill=(16, 18, 34))
            me = c == CB
            p = min(1, k * .97 + (g if me else -g) / 58 * .03 * (1 if k > .02 else 0))
            d.rounded_rectangle((x, y - 7, x + 14 + 586 * max(0, p), y + 7), 7, fill=c)
            d.ellipse((x + 586 * max(0, p) - 4, y - 13, x + 22 + 586 * max(0, p), y + 13), fill=(255, 255, 255), outline=c, width=5)
    snd = [(go + j * .19, "deal", .28 + .02 * (j % 2)) for j in range(int((at - go) / .19))]
    return _scene("경마", a, b, won, label, at, draw, snd, split=False, plates=False)


# ---------------------------------------------------------------- 돌림판
def wheel(a, b, ra, rb, won, label):
    """ra = 멈출 칸(0~5) · rb = 칸 안에서의 자리(0~1)"""
    q, n = 1000, 12
    im = Image.new("RGBA", (q, q))
    d = ImageDraw.Draw(im)
    d.ellipse((0, 0, q - 1, q - 1), fill=(120, 74, 16)); d.ellipse((12, 12, q - 13, q - 13), fill=(255, 212, 96)); d.ellipse((34, 34, q - 35, q - 35), fill=(90, 52, 10))
    for k in range(n):  # 0번 칸 = 맨 위에서 시계 방향, 짝수 = 왼쪽 사람
        c = CB if k % 2 == 0 else CR
        d.pieslice((42, 42, q - 43, q - 43), -90 + k * 30, -60 + k * 30, fill=c if k % 4 < 2 else tuple(int(v * .82) for v in c), outline=(255, 226, 150), width=5)
    for k in range(n):
        t = Image.new("RGBA", (q, q))
        nm = a if k % 2 == 0 else b
        ImageDraw.Draw(t).text((q / 2, 130), nm[:5], font=fx.ko(54 if len(nm) < 4 else 40), fill=(255, 255, 255), anchor="mm", stroke_width=4, stroke_fill=(16, 12, 30))
        im.alpha_composite(t.rotate(-(k * 30 + 15), Image.BICUBIC))
    for k in range(24):
        x, y = q / 2 + 480 * math.sin(k * math.pi / 12), q / 2 - 480 * math.cos(k * math.pi / 12)
        d.ellipse((x - 9, y - 9, x + 9, y + 9), fill=(255, 250, 220))
    im = im.resize((560, 560), Image.LANCZOS)
    hub = Image.new("RGBA", (120, 120))
    d = ImageDraw.Draw(hub)
    d.ellipse((0, 0, 119, 119), fill=(110, 66, 12)); d.ellipse((7, 7, 112, 112), fill=(255, 214, 100)); d.text((60, 60), "VS", font=fx.ko(44), fill=(120, 60, 8), anchor="mm")
    go, at = 1.0, 6.4
    slot = ra * 2 + (0 if won else 1)
    stop = 360 * 6 + slot * 30 + 4 + 22 * rb
    ang = lambda t: stop * (1 - (1 - min(1, max(0, (t - go) / (at - .25 - go)))) ** 3.2)
    cx, cy = W / 2, 352

    def draw(fr, t, i):
        A = ang(t)
        speed = A - ang(t - .05)
        w = im.rotate(A, Image.BICUBIC)
        if speed > 9:  # 빠를 때는 번짐
            w = Image.blend(w, im.rotate(A - speed * .4, Image.BICUBIC), .5)
        sh = Image.new("L", (W, H), 0)
        ImageDraw.Draw(sh).ellipse((cx - 280, cy - 262, cx + 292, cy + 304), fill=170)
        fr.paste((0, 0, 0), (0, 0), sh.filter(ImageFilter.GaussianBlur(16)))
        fr.paste(w, (int(cx - 280), int(cy - 280)), w)
        _stamp(fr, hub, cx, cy)
        d = ImageDraw.Draw(fr)
        tick = (A % 30) / 30
        lean = 16 * (1 - tick) if 0 < speed < 40 and tick < .25 else 0
        d.polygon([(cx - 26 + lean * .2, cy - 316), (cx + 26 + lean * .2, cy - 316), (cx - lean, cy - 246)], fill=(255, 255, 255), outline=(150, 20, 30))
        d.ellipse((cx - 17, cy - 330, cx + 17, cy - 296), fill=(226, 40, 50), outline=(255, 226, 150), width=4)
    ts, last = [], 0
    for f in range(int(go * 100), int(at * 100)):
        k = int(ang(f / 100) // 30)
        if k != last and (not ts or f / 100 - ts[-1] > .055):
            ts.append(f / 100)
        last = k
    return _scene("돌림판", a, b, won, label, at, draw, [(t, "reel_stop", .35) for t in ts], split=False, spots=(103, W - 103, 330))


# ---------------------------------------------------------------- 양궁
@functools.lru_cache(1)
def _target():
    im = Image.new("RGBA", (900, 900))
    d = ImageDraw.Draw(im)
    for k, c in enumerate(((244, 244, 240), (244, 244, 240), (34, 34, 40), (34, 34, 40), (64, 150, 232), (64, 150, 232), (226, 52, 58), (226, 52, 58), (255, 214, 60), (255, 214, 60))):
        r = 445 - k * 44.5
        d.ellipse((450 - r, 450 - r, 450 + r, 450 + r), fill=c, outline=(120, 120, 126) if k != 2 and k != 3 else (210, 210, 210), width=3)
    return im.resize((270, 270), Image.LANCZOS)


def archery(a, b, ra, rb, won, label):
    """ra·rb = 화살 세 발 점수"""
    r = random.Random(sum(ra) * 31 + rb[0] * 7 + rb[1])
    shots = []
    for k in range(3):
        for side, v in ((True, ra[k]), (False, rb[k])):
            rad, ang = (10 - v + r.uniform(.25, .75)) * 13.35, r.uniform(0, 6.28)
            shots.append((1.15 + .95 * len(shots), side, v, rad * math.cos(ang), rad * math.sin(ang)))
    at = shots[-1][0] + .75
    nums = {v: _w(str(v), 66, GOLD if v >= 9 else WHITE) for v in {*ra, *rb}}
    tot = lambda n: _w(str(n), 74, WHITE)

    def arrow(d, x, y, dx, dy, s):
        ex, ey = x + dx * 92 * s, y + dy * 92 * s
        d.line((x, y, ex, ey), fill=(60, 34, 14), width=max(3, int(8 * s))); d.line((x, y, ex, ey), fill=(214, 160, 84), width=max(2, int(4 * s)))
        for o in (0, 12, 24):
            fx1, fy1 = ex - dx * o * s, ey - dy * o * s
            d.line((fx1, fy1, fx1 + dx * 15 * s - dy * 13 * s, fy1 + dy * 15 * s + dx * 13 * s), fill=(255, 96, 90), width=max(2, int(4 * s)))
            d.line((fx1, fy1, fx1 + dx * 15 * s + dy * 13 * s, fy1 + dy * 15 * s - dx * 13 * s), fill=(255, 240, 230), width=max(2, int(4 * s)))

    def draw(fr, t, i):
        ty = CY - 8
        d = ImageDraw.Draw(fr)
        for x in (LX, RX):
            shake = 0
            for st, side, *_ in shots:
                if (x == LX) == side and st <= t < st + .3:
                    shake = math.sin((t - st) * 70) * 5 * (1 - (t - st) / .3)
            d.line((x - 60, ty + 60, x - 96, ty + 190), fill=(92, 56, 26), width=13); d.line((x + 60, ty + 60, x + 96, ty + 190), fill=(92, 56, 26), width=13)
            _stamp(fr, _target(), x + shake, ty)
        sums = {True: 0, False: 0}
        for st, side, v, ox, oy in shots:
            x, y = (LX if side else RX) + ox, ty + oy
            dx, dy = (.62 if side else -.62), .78
            if t >= st:
                sums[side] += v
                arrow(d, x, y, dx, dy, 1)
                p = fx.prog(t, st, .7)
                if p < 1:
                    _stamp(fr, nums[v], x, y - 40 - 46 * p, 1 + .8 * math.exp(-(t - st) * 10), min(1, (1 - p) * 2.2))
            elif t > st - .32:
                q = (st - t) / .32
                arrow(d, x + dx * 700 * q, y + dy * 700 * q, dx, dy, 1 + 1.6 * q)
        for side, x in ((True, LX), (False, RX)):
            if sums[side]:
                _stamp(fr, tot(sums[side]), x, H * .775)
    snd = [(s[0] - .32, "squeeze", .6) for s in shots] + [(s[0], "reel_stop", 1) for s in shots]
    return _scene("양궁", a, b, won, label, at, draw, snd)


# ---------------------------------------------------------------- 폭탄 돌리기
def bomb(a, b, ra, rb, won, label):
    """ra = 넘기는 횟수 · rb = 처음 든 쪽(0 왼쪽 1 오른쪽). 마지막에 든 쪽이 짐."""
    ts, t0 = [], 1.7
    for k in range(ra):
        ts.append(t0)
        t0 += max(.42, .85 - k * .07)
    at = t0 + .35
    boom = _emo("💥", 420)

    def draw(fr, t, i):
        pos = [LX, RX]
        side, x, y, hot = rb, None, CY + 20, fx.prog(t, .9, at - .9)
        for k, s in enumerate(ts):
            if t >= s:
                p = min(1, (t - s) / .34)
                x0, x1 = pos[(rb + k) % 2], pos[(rb + k + 1) % 2]
                x, y = x0 + (x1 - x0) * p, CY + 20 - 190 * math.sin(math.pi * p)
                side = (rb + k + 1) % 2 if p > .5 else (rb + k) % 2
        x = pos[rb] if x is None else x
        d = ImageDraw.Draw(fr)
        for k, px in enumerate(pos):
            blow = t >= at and k == side
            face = "😵" if blow else "😱" if k == side and t > .9 else "😎" if t >= at else "😅"
            im = _emo(face, 150)
            _shadow(fr, px, CY + 232, 170, .8)
            _stamp(fr, im, px + (math.sin(t * 50) * 5 * hot if k == side and t < at else 0), CY + 166)
        if t < .9:
            return
        if t < at:
            pulse = 1 + (.05 + .13 * hot) * math.sin(t * (9 + 26 * hot))
            red = Image.new("RGB", (W, H), (120, 0, 0))
            fr.paste(red, (0, 0), Image.new("L", (W, H), int(70 * hot * (.5 + .5 * math.sin(t * (8 + 20 * hot))))))
            im = _emo("💣", 170, False, int((x - W / 2) / 12) * 6 if y < CY else 0)
            _stamp(fr, im, x, y - 20, pulse)
            sx, sy = x + 58, y - 100
            rr = random.Random(i)
            _add(fr, _glow(150, (255, 190, 70), .9), sx, sy)
            for _ in range(9):
                g, l = rr.uniform(0, 6.28), rr.uniform(12, 44)
                d.line((sx, sy, sx + math.cos(g) * l, sy + math.sin(g) * l), fill=rr.choice(((255, 240, 170), (255, 170, 50), (255, 255, 255))), width=3)
        else:
            p = t - at
            _add(fr, _glow(900, (255, 150, 40), max(0, 1.3 - p * 1.6)), pos[side], CY + 20)
            if p < 1.1:
                _stamp(fr, boom, pos[side], CY + 20, .5 + 1.0 * fx.ease_out(min(1, p / .25)), min(1, (1.1 - p) * 2))
            for j in range(9):
                g = j * .7
                q = min(1, p / 1.4)
                s = int(60 + 130 * q)
                sm = Image.new("L", (s, s), 0)
                ImageDraw.Draw(sm).ellipse((0, 0, s - 1, s - 1), fill=int(120 * (1 - q)))
                fr.paste((60, 54, 60), (int(pos[side] + math.cos(g) * 210 * q - s / 2), int(CY + 20 + math.sin(g) * 150 * q - 70 * q - s / 2)), sm.filter(ImageFilter.GaussianBlur(6)))
    snd = [(s, "deal", .8) for s in ts]
    u = .95
    while u < at:
        snd.append((u, "reel_stop", .3)); u += max(.09, .34 - .26 * u / at)
    return _scene("폭탄 돌리기", a, b, won, label, at, draw, snd + [(at + .05, "boom", 1)])


DRAW = {"가위바위보": rps, "경마": race, "돌림판": wheel, "양궁": archery, "폭탄": bomb}
