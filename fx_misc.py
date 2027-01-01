"""돈·송금·로또·낚시·주식·랭킹 영상. 결과는 부르는 쪽에서 정해져 들어오고 여기서는 그리기만 함."""
import tempfile
import subprocess
import logging
import json
import functools
import math
import os
import random
import re

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter, ImageOps

import fx
from fx_park import BASE, FPS, H, W, _add, _glow, encode, spread
from fx_power import _stamp, _word

Blur = ImageFilter.GaussianBlur
GOLD = ((255, 250, 214), (255, 200, 70), (214, 120, 20))
WHITE = ((255, 255, 255), (222, 232, 250), (150, 170, 210))
RED, BLUE = ((255, 226, 214), (255, 96, 80), (190, 24, 40)), ((222, 240, 255), (84, 160, 255), (24, 74, 200))
LOTTO_REVEAL, FISH_REVEAL = 6.0, 2.9


def _p(n):
    """금액 글자 (방 글과 같은 '1경 2,345조' 모양)."""
    import games
    return games.fmt(n)


def clean(s, n=10):
    """글꼴에 없는 글자(이모지 등)를 뺀 이름."""
    s = re.sub(r"[^가-힣ㄱ-ㅎㅏ-ㅣA-Za-z0-9 .,_+\-()]", "", s or "").strip()
    return s[:n] or "이름 없음"


@functools.lru_cache(256)
def _w(text, size, face, maxw=W - 60):
    im = _word(text, size, face)
    return im.resize((maxw, max(1, int(im.height * maxw / im.width))), Image.LANCZOS) if im.width > maxw else im


def _tag(fr, title):
    d = ImageDraw.Draw(fr)
    d.text((32, 38), title, font=fx.ko(27), fill=(250, 243, 228), anchor="lm", stroke_width=3, stroke_fill=(10, 8, 16))
    d.text((W - 32, 38), "제주유흥도감", font=fx.ko(20), fill=(255, 226, 150), anchor="rm", stroke_width=2, stroke_fill=(10, 8, 16))


_yy, _xx = np.mgrid[0:H, 0:W].astype(np.float32)


def _rays(cx, cy, t, col, k=.4, n=14):
    a, r = np.arctan2(_yy - cy, _xx - cx), np.hypot(_xx - cx, _yy - cy)
    v = np.clip(np.sin(a * n + t) * 3, 0, 1) * np.clip(1.1 - r / 720, 0, 1) * k
    return Image.fromarray(np.clip(v[..., None] * np.array(col, np.float32), 0, 255).astype(np.uint8))


def _bg(photo=None, inner=(74, 44, 20), outer=(12, 8, 16)):
    p = os.path.join(BASE, f"{photo}.jpg") if photo else ""
    if p and os.path.exists(p):
        im = ImageOps.fit(Image.open(p).convert("RGB"), (W, H), Image.LANCZOS)
        g = np.clip(.50 + .5 * np.hypot((_xx - W / 2) / W, (_yy - H / 2) / H), .50, .80)[..., None]
        return Image.fromarray((np.asarray(im) * g).astype(np.uint8))
    r = np.clip(np.hypot((_xx - W / 2) / W, (_yy - H * .45) / H) * 1.5, 0, 1)[..., None]
    return Image.fromarray((np.array(inner) * (1 - r) + np.array(outer) * r).astype(np.uint8))


@functools.lru_cache(4)
def _coins(size=70):
    """빙글 도는 금화 8단계."""
    out, q = [], size * 4
    for i in range(8):
        im = Image.new("RGBA", (q + 40, q + 40))
        d, c = ImageDraw.Draw(im), q / 2 + 20
        w = max(.12, abs(math.cos(i * math.pi / 8)))
        for r, col in ((1, (96, 48, 8)), (.95, (232, 160, 34)), (.80, (150, 88, 12)), (.76, (255, 208, 84))):
            d.ellipse((c - q / 2 * r * w, c - q / 2 * r, c + q / 2 * r * w, c + q / 2 * r), fill=col)
        t = Image.new("RGBA", im.size)
        ImageDraw.Draw(t).text((c, c), "P", font=fx.ko(int(q * .56)), fill=(150, 84, 10), anchor="mm")
        t = t.resize((max(2, int(t.width * w)), t.height))
        im.alpha_composite(t, (int(c - t.width / 2), 0))
        d.arc((c - q * .44 * w, c - q * .44, c + q * .44 * w, c + q * .44), 190, 280, fill=(255, 250, 214), width=10)
        out.append(im.resize((size, size), Image.LANCZOS))
    return out


def money(title, amount, foot, photo=None, stamp=None) -> bytes:
    """금화가 쏟아지고 금액이 올라감 (월세·돈받기·판매)."""
    bg, cs = _bg(photo), _coins()
    r = random.Random(4)
    drops = [(r.uniform(20, W - 20), r.uniform(0, 2.3), r.uniform(560, 860), r.uniform(.55, 1.15), r.randrange(8)) for _ in range(130)]
    pile = sorted(((r.gauss(W / 2, 250), r.uniform(0, 1), r.uniform(.7, 1.1), r.randrange(8)) for _ in range(230)), key=lambda p: -p[1])
    end, ft = _w(f"+{_p(amount)}", 104, GOLD), _w(foot, 44, WHITE)

    def frames(idx):
        for i in idx:
            t = i / FPS if i else 3.9  # 첫 장면 = 표지
            k = fx.ease_out(fx.prog(t, .25, 2.1))
            hit = math.exp(-max(0, t - 2.35) * 5) if t >= 2.35 else 0
            fr = ImageEnhance.Brightness(bg).enhance(min(1, .55 + t / .3) * (1 + .5 * hit))
            fr = ImageChops.screen(fr, _rays(W / 2, H * .42, t * .8, (255, 176, 60), (.08 + .10 * k if photo else .25 + .3 * k) + .3 * hit))
            for x, y, s, f in pile:  # 쌓이는 금화
                if y < k:
                    c = cs[f].resize((int(70 * s), int(70 * s * .62)))
                    top = 150 * max(0, 1 - ((x - W / 2) / 520) ** 2)
                    fr.paste(c, (int(x - c.width / 2), int(H - 10 - top * y - c.height / 2)), c)
            for x, st, v, s, f in drops:
                p = t - st
                y = -60 + v * p + 260 * p * p
                if p > 0 and y < H + 50:
                    c = cs[(i // 2 + f) % 8]
                    c = c if .95 < s < 1.05 else c.resize((int(70 * s), int(70 * s)))
                    fr.paste(c, (int(x), int(y)), c)
            _add(fr, _glow(760, (255, 180, 60), (.15 if photo else .35) + .4 * hit), W / 2, H * .44)
            v = amount if t >= 2.35 else int(amount * k)
            _stamp(fr, end if v == amount else _w.__wrapped__(f"+{_p(v)}", 104, GOLD), W / 2, H * .43, 1 + .16 * hit)
            if stamp and t > 2.5:
                e = min(1, (t - 2.5) / .14)
                s = _w(stamp, 74, RED).rotate(12, Image.BICUBIC, expand=True)
                _stamp(fr, s, W * .80, H * .22, 2.2 - 1.2 * e, e)
            p = fx.ease_out(fx.prog(t, 2.6, .35))
            if p:
                _stamp(fr, ft, W / 2, H * .62 + 24 * (1 - p), 1, p)
            _tag(fr, title)
            yield fr
    return encode(spread(frames, int(4.2 * FPS) + 1))


def send(a, b, amount) -> bytes:
    """왼쪽 사람에게서 오른쪽 사람에게 금화가 날아감."""
    bg, cs = _bg(None, (30, 44, 92), (8, 8, 20)), _coins()
    r = random.Random(8)
    fly = [(r.uniform(0, 1.7), r.uniform(-60, 60), r.uniform(130, 250), r.randrange(8), r.uniform(.6, 1.05)) for _ in range(90)]
    ax, bx, cy = W * .19, W * .81, H * .47

    def plate(name, col):
        im = Image.new("RGBA", (300, 300))
        d = ImageDraw.Draw(im)
        d.ellipse((50, 10, 250, 210), fill=(18, 16, 34), outline=col, width=8)
        d.ellipse((115, 45, 185, 115), fill=col)
        d.pieslice((85, 122, 215, 262), 180, 360, fill=col)
        d.text((150, 252), name, font=fx.ko(34 if len(name) < 8 else 27), fill=(255, 255, 255), anchor="mm", stroke_width=3, stroke_fill=(10, 8, 20))
        return im
    pa, pb = plate(a, (150, 180, 240)), plate(b, (255, 200, 90))
    end, done = _w(f"{_p(amount)}", 88, GOLD), _w(f"{b}님에게 송금 완료!", 50, WHITE)

    def frames(idx):
        for i in idx:
            t = i / FPS if i else 3.8  # 첫 장면 = 표지
            k = fx.ease_in_out(fx.prog(t, .7, 1.8))
            hit = math.exp(-(t - 2.5) * 5) if t >= 2.5 else 0
            fr = ImageEnhance.Brightness(bg).enhance(min(1, .55 + t / .3))
            fr = ImageChops.screen(fr, _rays(bx, cy - 40, t, (255, 180, 70), .5 * k + .3 * hit))
            ap = fx.back_out(min(1, t / .4)) if t < .4 else 1
            _add(fr, _glow(420, (90, 130, 255), .5 * (1 - k)), ax, cy - 40)
            _add(fr, _glow(int(420 + 140 * hit), (255, 180, 60), .3 + .5 * k), bx, cy - 40)
            _stamp(fr, pa, ax, cy, max(.05, ap) * (1 - .06 * k))
            _stamp(fr, pb, bx, cy, max(.05, ap) * (1 + .10 * k + .14 * hit))
            for st, dy, up, f, s in fly:
                p = (t - .5 - st) / .75
                if 0 < p < 1:
                    e = fx.ease_in_out(p)
                    c = cs[(i // 2 + f) % 8].resize((int(62 * s), int(62 * s)))
                    fr.paste(c, (int(ax + (bx - ax) * e - c.width / 2), int(cy - 50 + dy * (1 - abs(2 * p - 1)) - up * math.sin(p * math.pi) - c.height / 2)), c)
            if t > .6:
                v = amount if t >= 2.5 else int(amount * k)
                _stamp(fr, end if v == amount else _w.__wrapped__(f"{_p(v)}", 88, GOLD), W / 2, H * .79, 1 + .14 * hit)
            p = fx.ease_out(fx.prog(t, 2.7, .3))
            if p:
                _stamp(fr, done, W / 2, H * .92, 1, p)
            _tag(fr, f"{a} → {b}")
            yield fr
    return encode(spread(frames, int(4.0 * FPS) + 1))


def _ball(n, size=92, dim=False):
    c = ((250, 196, 40), (74, 160, 240), (236, 84, 76), (150, 150, 164), (110, 196, 80))[min(4, (n - 1) // 10)]
    q = size * 3
    im = Image.new("RGBA", (q, q))
    y, x = np.mgrid[0:q, 0:q].astype(np.float32) / q
    s = np.clip(1.25 - 1.15 * np.hypot(x - .36, y - .30), .35, 1.2)[..., None]
    im = Image.fromarray(np.clip(np.array(c) * s, 0, 255).astype(np.uint8)).convert("RGBA")
    m = Image.new("L", (q, q), 0)
    ImageDraw.Draw(m).ellipse((4, 4, q - 4, q - 4), fill=255)
    im.putalpha(m)
    d = ImageDraw.Draw(im)
    d.ellipse((q * .22, q * .22, q * .78, q * .78), fill=(255, 255, 255))
    d.text((q / 2, q / 2), str(n), font=fx.ko(int(q * .34)), fill=(24, 20, 30), anchor="mm")
    d.ellipse((q * .24, q * .08, q * .46, q * .20), fill=(255, 255, 255, 170))
    im = im.resize((size, size), Image.LANCZOS)
    return Image.blend(Image.new("RGBA", im.size, (20, 18, 34, 0)), im, .45) if dim else im


def lotto(title, mine, draw, prize) -> bytes:
    import games
    bg = _bg(None, (58, 34, 96), (10, 8, 22))
    order = list(draw)
    random.Random(sum(mine)).shuffle(order)
    small = {n: _ball(n, 54) for n in range(1, 46)}
    big = {n: _ball(n, 104) for n in order}
    my, off = {n: _ball(n, 76) for n in mine}, {n: _ball(n, 76, True) for n in mine}
    r = random.Random(7)
    mv = [(n, r.uniform(0, 6.3), r.uniform(5, 9), r.uniform(.3, 1), r.uniform(0, 6.3), r.uniform(6, 11)) for n in range(1, 46)]
    hits = len(set(mine) & set(draw))
    res = _w(f"{hits}개 적중!  +{games.fmt(prize)}" if prize else f"{hits}개 적중 · 꽝", 74, GOLD if prize else WHITE)
    cx, cy, R = W / 2, 196, 150
    parts = fx.confetti(90, W, H, 5)

    def frames(idx):
        for i in idx:
            t = i / FPS
            out = [n for j, n in enumerate(order) if t >= .9 + j * .8]
            fr = ImageEnhance.Brightness(bg).enhance(min(1, .55 + t / .3))
            fr = ImageChops.screen(fr, _rays(cx, cy, t * .7, (190, 120, 255), .35))
            d = ImageDraw.Draw(fr)
            d.polygon([(cx - 60, cy + R - 10), (cx + 60, cy + R - 10), (cx + 90, cy + R + 34), (cx - 90, cy + R + 34)], fill=(120, 80, 24), outline=(255, 214, 120))
            d.ellipse((cx - R - 9, cy - R - 9, cx + R + 9, cy + R + 9), fill=(34, 26, 64), outline=(240, 194, 96), width=8)
            for n, a, w1, q, b, w2 in mv:  # 통 안에서 튀는 공
                if n in out:
                    continue
                rr = (R - 32) * q * (.55 + .45 * abs(math.sin(t * w2 * .5 + b)))
                x, y = cx + rr * math.cos(a + t * w1), cy + rr * math.sin(b + t * w2) * .95 + 8
                fr.paste(small[n], (int(x - 27), int(y - 27)), small[n])
            _add(fr, _glow(300, (255, 255, 255), .22), cx - 60, cy - 80)
            for j, n in enumerate(order):
                x1, y1 = W / 2 + (j - 2.5) * 122, 428
                d.ellipse((x1 - 55, y1 - 55, x1 + 55, y1 + 55), fill=(20, 16, 38), outline=(110, 90, 160), width=3)
                p = (t - .9 - j * .8) / .5
                if p > 0:
                    e = fx.back_out(min(1, p), 1.2)
                    x, y = cx + (x1 - cx) * e, cy + R + (y1 - cy - R) * e - 70 * math.sin(min(1, p) * math.pi)
                    if n in mine and p > .8:
                        _add(fr, _glow(230, (255, 200, 60), .8), x, y)
                    c = big[n].rotate(-360 * (1 - min(1, p)), Image.BICUBIC) if p < 1 else big[n]
                    fr.paste(c, (int(x - 52), int(y - 52)), c)
            d.text((92, 540), "내 번호", font=fx.ko(27), fill=(255, 226, 150), anchor="mm")
            for j, n in enumerate(mine):
                x = 220 + j * 112
                on = n in draw and t >= .9 + order.index(n) * .8 + .4
                if on:
                    _add(fr, _glow(170, (255, 200, 60), .9), x, 540)
                c = my[n] if on or t < LOTTO_REVEAL else off[n]
                fr.paste(c, (x - 38, 502), c)
                if on:
                    d.ellipse((x - 43, 497, x + 43, 583), outline=(255, 226, 120), width=5)
            if t >= LOTTO_REVEAL:
                e = min(1, (t - LOTTO_REVEAL) / .15)
                fr = Image.blend(fr, Image.new("RGB", (W, H), (8, 4, 20)), .5 * e)
                if prize:
                    fr = ImageChops.screen(fr, _rays(W / 2, H * .45, t, (255, 190, 60), .8))
                    fx.draw_confetti(fr, parts, t - LOTTO_REVEAL, H)
                _stamp(fr, res, W / 2, H * .45, 2 - e, e)
            _tag(fr, title)
            yield fr
    return encode(spread(frames, int(7.6 * FPS) + 1))


FISH = {"멸치": ((150, 180, 214), (232, 242, 250), .22, ""), "자리돔": ((112, 78, 60), (206, 160, 104), .62, ""), "고등어": ((36, 96, 140), (226, 238, 244), .30, "물결"),
        "옥돔": ((238, 110, 104), (255, 214, 190), .46, "노랑"), "은갈치": ((206, 216, 232), (250, 252, 255), .11, ""), "참돔": ((232, 84, 92), (255, 196, 190), .52, "점"),
        "다금바리": ((150, 100, 40), (250, 214, 130), .48, "띠")}


def _creature(name):
    q = Image.new("RGBA", (1040, 720))
    d, ink = ImageDraw.Draw(q), (22, 16, 34)
    if name in FISH:
        c, b, asp, pat = FISH[name]
        L, hh = 760, 760 * asp / 2
        x0, cy = 130, 360
        up = [(x0 + L * u, cy - hh * math.sin(math.pi * u ** .72) ** .8) for u in np.linspace(0, 1, 60)]
        lo = [(x0 + L * u, cy + hh * .92 * math.sin(math.pi * u ** .72) ** .8) for u in np.linspace(1, 0, 60)]
        tail = [(x0 + L * .95, cy), (x0 + L + 130, cy - max(70, hh * .9)), (x0 + L + 80, cy), (x0 + L + 130, cy + max(70, hh * .9))]
        fin = [(x0 + L * .28, cy - hh * .85), (x0 + L * .42, cy - hh * 1.5 - 14), (x0 + L * .80, cy - hh * .95), (x0 + L * .82, cy - hh * .45)]
        fin2 = [(x0 + L * .5, cy + hh * .7), (x0 + L * .62, cy + hh * 1.42 + 10), (x0 + L * .76, cy + hh * .5)]
        dark = tuple(int(v * .68) for v in c)
        for p in (tail, fin, fin2):
            d.polygon(p, fill=dark)
            d.line(p + [p[0]], fill=ink, width=13, joint="curve")
        m = Image.new("L", q.size, 0)
        ImageDraw.Draw(m).polygon(up + lo, fill=255)
        body = Image.new("RGBA", q.size, c + (255,))
        e = ImageDraw.Draw(body)
        e.polygon([(x0, cy + hh * .12)] + [(x0 + L * u, cy + hh * (.25 + .08 * math.sin(u * 9))) for u in np.linspace(0, 1, 30)] + [(x0 + L, 720), (x0, 720)], fill=b)
        if pat == "띠":
            for k in range(6):
                x = x0 + 170 + k * 100
                e.line([(x, cy - hh), (x + 34, cy - hh * .3), (x - 6, cy + hh * .3), (x + 24, cy + hh)], fill=(96, 56, 20), width=34)
        elif pat == "물결":
            for k in range(11):
                x = x0 + 170 + k * 52
                e.line([(x, cy - hh), (x + 18, cy - hh * .5), (x - 4, cy - hh * .1)], fill=(14, 46, 76), width=13)
        elif pat == "점":
            rr = random.Random(3)
            for _ in range(28):
                x, y = x0 + rr.uniform(200, 640), cy - hh * rr.uniform(.1, .75)
                e.ellipse((x - 7, y - 7, x + 7, y + 7), fill=(120, 220, 250))
        elif pat == "노랑":
            for k in range(4):
                e.line([(x0 + 220 + k * 120, cy - hh), (x0 + 250 + k * 120, cy + hh)], fill=(255, 190, 90), width=16)
        e.line([(x0 + 40, cy - hh * .45), (x0 + L * .55, cy - hh * .72)], fill=(255, 255, 255), width=max(6, int(hh * .1)))
        q.paste(body, (0, 0), m)
        d.line(up + lo + [up[0]], fill=ink, width=14, joint="curve")
        g = x0 + L * .24
        d.arc((g - 50, cy - hh * .62, g + 30, cy + hh * .62), -80, 80, fill=ink, width=10)
        er, ex, ey = max(15, min(38, hh * .24)), x0 + L * .13, cy - hh * .16
        d.ellipse((ex - er, ey - er, ex + er, ey + er), fill=(255, 255, 255), outline=ink, width=8)
        d.ellipse((ex - er * .45, ey - er * .45, ex + er * .45, ey + er * .45), fill=ink)
        d.polygon([(x0 + L * .27, cy + hh * .1), (x0 + L * .43, cy + hh * .42), (x0 + L * .30, cy + hh * .5)], fill=dark, outline=ink)
    elif name in ("한치", "돌문어"):
        c = (250, 214, 214) if name == "한치" else (206, 74, 70)
        sh = tuple(int(v * .76) for v in c)
        n = 8
        for k in range(n):
            x = 520 + (k - 3.5) * 40
            pts = [(x + (k - 3.5) * 24 * u + 30 * math.sin(u * 7 + k), 430 + 240 * u) for u in np.linspace(0, 1, 24)]
            for w, col in ((50, ink), (30, sh if k % 2 else c)):
                for (x1, y1), u in zip(pts, np.linspace(1, .35, 24)):
                    d.ellipse((x1 - w * u / 2, y1 - w * u / 2, x1 + w * u / 2, y1 + w * u / 2), fill=col)
        if name == "한치":
            d.polygon([(520, 30), (350, 230), (690, 230)], fill=sh, outline=ink, width=13)
            d.polygon([(520, 40), (430, 200), (420, 440), (620, 440), (610, 200)], fill=c)
            d.line([(520, 40), (430, 200), (420, 440), (620, 440), (610, 200), (520, 40)], fill=ink, width=14, joint="curve")
        else:
            d.ellipse((330, 90, 710, 490), fill=c, outline=ink, width=14)
            d.ellipse((400, 130, 500, 200), fill=(250, 170, 160))
        for x in (465, 575):
            d.ellipse((x - 32, 372, x + 32, 436), fill=(255, 255, 255), outline=ink, width=8)
            d.ellipse((x - 13, 392, x + 13, 418), fill=ink)
    elif name == "낡은 장화":
        p = [(380, 80), (610, 80), (610, 400), (800, 470), (830, 590), (380, 590)]
        d.polygon(p, fill=(108, 74, 48))
        d.line(p + [p[0], p[1]], fill=ink, width=16, joint="curve")
        d.rectangle((372, 580, 842, 626), fill=(60, 42, 34), outline=ink, width=10)
        d.rectangle((366, 66, 624, 128), fill=(146, 104, 66), outline=ink, width=12)
        d.polygon([(440, 260), (540, 250), (550, 350), (450, 356)], fill=(150, 130, 90), outline=ink, width=8)
        d.ellipse((690, 480, 760, 530), fill=(70, 130, 70), outline=ink, width=7)
    return q.resize((520, 360), Image.LANCZOS)


def fishing(title, name, pts, g=0, word="") -> bytes:
    from duel import short
    sky = np.zeros((H, W, 3), np.float32)
    v = (_yy / H)[..., None]
    sky[:] = np.array((70, 160, 230)) * (1 - v) + np.array((255, 226, 176)) * v
    bg = Image.fromarray(sky.clip(0, 255).astype(np.uint8))
    d = ImageDraw.Draw(bg)
    d.ellipse((690, 70, 800, 180), fill=(255, 244, 190), outline=(255, 206, 90), width=7)
    for x, y, s in ((150, 110, 1), (470, 70, .7), (860, 210, .8)):
        for dx, dy, q in ((-50, 8, 30), (-15, -8, 40), (30, 0, 34), (62, 12, 22)):
            d.ellipse((x + dx * s - q * s, y + dy * s - q * s * .8, x + dx * s + q * s, y + dy * s + q * s * .8), fill=(255, 255, 255))
    d.polygon([(500, 384), (640, 280), (720, 250), (800, 262), (900, 320), (960, 340), (960, 380), (560, 380)], fill=(74, 134, 120), outline=(24, 50, 60))  # 섬
    import fx_gear
    import fx_work
    body = None if name == "꽝" else fx_work.photo(name) or _creature(name)
    legend = name == "다금바리"
    lab = _w("꽝… 물고기가 도망갔어요" if name == "꽝" else ("전설의 다금바리!!" if legend else name), 96 if len(name) < 6 else 80, GOLD if pts else WHITE)
    foot = _w((word or f"+{short(pts)}") if pts else ("아쉽네요" if name == "꽝" else "0P · 다음엔 꼭!"), 58, WHITE if pts else BLUE)
    parts = fx.confetti(90, W, H, 5)
    drops = [(random.Random(k).uniform(-1, 1), random.Random(k + 90).uniform(.5, 1), random.Random(k + 9).uniform(4, 13)) for k in range(46)]
    BX, BITE, UP = 560, 1.9, 2.5

    def sea(fr, t, y0, col, a, sp, l):
        x = np.arange(0, W + 12, 12)
        y = y0 + a * np.sin(x / l + t * sp) + a * .5 * np.sin(x / l * 1.9 - t * sp * .7)
        p = [(int(i), int(j)) for i, j in zip(x, y)]
        d = ImageDraw.Draw(fr)
        d.polygon(p + [(W, H), (0, H)], fill=col)
        d.line(p, fill=tuple(min(255, c + 70) for c in col), width=6)

    def frames(idx):
        for i in idx:
            t = i / FPS
            fr = bg.copy()
            sea(fr, t, 372, (40, 120, 176), 6, 1.4, 70)
            sea(fr, t, 430, (28, 98, 158), 9, 1.9, 60)
            bite = 0 < t - BITE < UP - BITE
            bob = 452 + 7 * math.sin(t * 4) + (34 + 9 * math.sin(t * 40) if bite else 0)
            pull = fx.prog(t, BITE, .3)
            back = fx.ease_out(fx.prog(t, UP, .3))
            tip = (330 + 26 * pull - 90 * back, 190 + 70 * pull - 110 * back + (4 * math.sin(t * 60) if bite else 0))
            d = ImageDraw.Draw(fr)
            if t < UP:
                d.line([(tip[0] + (BX - tip[0]) * u, tip[1] + (bob - tip[1]) * u + 34 * (1 - pull) * math.sin(u * math.pi)) for u in np.linspace(0, 1, 14)], fill=(250, 250, 250), width=2)
                d.ellipse((BX - 15, bob - 24, BX + 15, bob + 8), fill=(255, 255, 255), outline=(22, 16, 34), width=3)
                d.pieslice((BX - 15, bob - 24, BX + 15, bob + 8), 180, 360, fill=(232, 60, 56), outline=(22, 16, 34), width=3)
                for q in range(3):
                    p = (t * .7 + q / 3) % 1
                    d.ellipse((BX - 90 * p - 10, bob - 14 * p, BX + 90 * p + 10, bob + 14 * p + 8), outline=(200, 230, 246), width=2)
            sea(fr, t, 512, (18, 74, 134), 12, 2.4, 52)
            d = ImageDraw.Draw(fr)
            rod = [(20 + (tip[0] - 20) * u, 640 + (tip[1] - 640) * u ** (1 - .28 * pull)) for u in np.linspace(0, 1, 18)]
            for w, c in ((17, (22, 16, 34)), (9, fx_gear.MAT[g][0] if g > 2 else (196, 122, 52))):
                for (x1, y1), (x2, y2), u in zip(rod, rod[1:], np.linspace(1, .3, 17)):
                    d.line((x1, y1, x2, y2), fill=c, width=max(2, int(w * u)))
            if bite:
                _stamp(fr, _w("입질!", 92, RED), BX + 150, 330 + 8 * math.sin(t * 50), 1 + .06 * math.sin(t * 40))
            a = t - UP
            if a > 0:
                if a > .35:
                    k = fx.prog(t, UP + .35, .25)
                    fr = Image.blend(fr, Image.new("RGB", (W, H), (8, 20, 50)), .5 * k)
                    fr = ImageChops.screen(fr, _rays(W / 2, H * .42, t, (255, 196, 70) if pts else (110, 150, 210), (.95 if legend else .6) * k))
                d = ImageDraw.Draw(fr)
                for u, s, q in drops:
                    x, y = BX + u * 330 * a * 1.4, 470 - s * 760 * a + 900 * a * a
                    if y < H:
                        d.ellipse((x - q, y - q, x + q, y + q), fill=(214, 240, 252), outline=(60, 130, 180), width=2)
                if body:
                    p = min(1, a / .75)
                    e = fx.ease_out(p)
                    x, y = BX + (W / 2 - BX) * e, 500 + (H * .40 - 500) * e - 120 * math.sin(p * math.pi)
                    c = body.rotate(-50 * (1 - e) + 7 * math.sin(t * 13), Image.BICUBIC, expand=True)
                    _stamp(fr, c, x, y, .35 + .75 * e)
                if legend:
                    fx.draw_confetti(fr, parts, a, H)
                p = t - FISH_REVEAL
                if p > 0:
                    e = min(1, p / .15)
                    _stamp(fr, lab, W / 2, H * (.755 if body else .45), 1.8 - .8 * e, e)
                    if p > .25:
                        _stamp(fr, foot, W / 2, H * (.90 if body else .62), 1, min(1, (p - .25) / .2))
            fx_gear.badge(fr, g, "낚시", 1 - fx.prog(t, FISH_REVEAL - .3, .3))
            _tag(fr, title)
            yield fr
    return encode(spread(frames, int(5.2 * FPS) + 1))


def trade(title, stock, side, qty, price, prev, total, profit=None) -> bytes:
    """매수·매도 체결: 직전 시세 → 지금 시세 선과 체결 도장."""
    face = RED if side == "매수" else BLUE
    col = (255, 92, 84) if price >= prev else (88, 156, 255)
    bg = _bg(None, (24, 34, 62), (6, 8, 18))
    d = ImageDraw.Draw(bg)
    for y in range(150, 470, 64):
        d.line((60, y, W - 60, y), fill=(40, 50, 78), width=2)
    up = 1 if price >= prev else -1
    y0, y1 = 310 + 80 * up, 310 - 80 * up
    pts = [(80 + 640 * u, y0 + (y1 - y0) * fx.ease_in_out(u) + 26 * math.sin(u * 23) * math.sin(u * math.pi)) for u in np.linspace(0, 1, 90)]
    head = _w(stock, 58, WHITE)
    mark = _w(f"{side} 체결", 104, face)
    s2 = f"{qty:,}주 × {_p(price)} = {_p(total)}"
    line = _w(s2, 42, WHITE)
    pl = None if profit is None else _w(f"수익 +{_p(profit)}" if profit > 0 else f"손실 -{_p(-profit)}" if profit < 0 else "본전", 52, GOLD if profit > 0 else BLUE if profit < 0 else WHITE)

    def frames(idx):
        for i in idx:
            t = i / FPS if i else 3.6  # 첫 장면 = 표지
            k = fx.ease_in_out(fx.prog(t, .3, 1.4))
            fr = ImageEnhance.Brightness(bg).enhance(min(1, .55 + t / .25))
            n = max(2, int(len(pts) * k))
            lay = Image.new("RGB", (W, H))
            g = ImageDraw.Draw(lay)
            g.polygon(pts[:n] + [(pts[n - 1][0], 480), (80, 480)], fill=tuple(v // 5 for v in col))
            g.line(pts[:n], fill=col, width=8, joint="curve")
            fr = ImageChops.screen(ImageChops.screen(fr, lay.filter(Blur(10))), lay)
            x, y = pts[n - 1]
            _add(fr, _glow(150, col, .9), x, y)
            d = ImageDraw.Draw(fr)
            d.ellipse((x - 10, y - 10, x + 10, y + 10), fill=(255, 255, 255))
            d.text((84, y0 + 34), f"직전 {_p(prev)}", font=fx.ko(24), fill=(170, 184, 214), anchor="lm", stroke_width=2, stroke_fill=(8, 10, 20))
            d.text((x + 24, y), _p(prev + (price - prev) * k), font=fx.ko(38), fill=(255, 255, 255), anchor="lm", stroke_width=3, stroke_fill=(8, 10, 20))
            _stamp(fr, head, W / 2, 104)
            p = t - 1.9
            if p > 0:
                e = min(1, p / .14)
                fr = Image.blend(fr, Image.new("RGB", (W, H), (6, 6, 16)), .45 * e)
                _add(fr, _glow(800, col, .4), W / 2, 300)
                _stamp(fr, mark.rotate(5, Image.BICUBIC, expand=True), W / 2, 292, 2.4 - 1.4 * e, e)
            if t > 2.2:
                _stamp(fr, line, W / 2, 500 if pl else 530, 1, min(1, (t - 2.2) / .2))
            if pl and t > 2.45:
                _stamp(fr, pl, W / 2, 578, 1, min(1, (t - 2.45) / .2))
            _tag(fr, title)
            yield fr
    return encode(spread(frames, int(3.8 * FPS) + 1))


def market(rows) -> bytes:
    """rows = [(이름, 지금값, 직전값)]"""
    bg = _bg(None, (24, 36, 60), (6, 8, 18))
    top = max(abs(p - v) / max(1, v) for _, p, v in rows) or 1

    def frames(idx):
        for i in idx:
            t = i / FPS if i else 3.2  # 첫 장면 = 표지
            fr = ImageEnhance.Brightness(bg).enhance(min(1, .55 + t / .25))
            d = ImageDraw.Draw(fr)
            _stamp(fr, _w("제주 증권 시세", 56, GOLD), W / 2, 100)
            for j, (n, p, v) in enumerate(rows):
                a = fx.ease_out(fx.prog(t, .15 + j * .16, .4))
                if a <= 0:
                    continue
                k = fx.ease_in_out(fx.prog(t, .5 + j * .16, 1.2))
                y, dx = 152 + j * 92, int(90 * (1 - a))
                r = (p - v) / max(1, v)
                col = (255, 92, 84) if r > 0 else (88, 156, 255) if r < 0 else (180, 184, 196)
                d.rounded_rectangle((50 + dx, y, W - 50 + dx, y + 80), 16, fill=(20, 26, 46), outline=(56, 68, 102), width=2)
                w = 290 * abs(r) / top * k
                lay = Image.new("RGB", (W, H))
                ImageDraw.Draw(lay).rounded_rectangle((330 + dx, y + 27, 330 + dx + max(8, w), y + 53), 10, fill=col)
                fr.paste(ImageChops.screen(fr, ImageChops.screen(lay, lay.filter(Blur(8)))), (0, 0))
                d = ImageDraw.Draw(fr)
                d.text((78 + dx, y + 40), n, font=fx.ko(32), fill=(255, 255, 255), anchor="lm")
                d.text((W - 196 + dx, y + 40), _p(v + (p - v) * k), font=fx.ko(34), fill=(255, 255, 255), anchor="rm")
                d.text((W - 74 + dx, y + 40), f"{'+' if r > 0 else ''}{r * 100 * k:.1f}%", font=fx.ko(28), fill=col, anchor="rm")
            _tag(fr, "")
            yield fr
    return encode(spread(frames, int(3.4 * FPS) + 1))


def podium(title, rows) -> bytes:
    """3D 시상식. rows = [(이름, 글)] 높은 순. 3D 가 안 되면 평면 그림으로."""
    try:
        return _podium3d(title, rows)
    except Exception as e:
        logging.getLogger("jejubot").warning("podium 3d failed: %r", e)
        return _podium2d(title, rows)


def _podium3d(title, rows) -> bytes:
    """fx3d/podium (맥 SceneKit, 소스는 fx3d/podium.swift) 이 그린 장면을 바로 ffmpeg 으로."""
    w, h, fps = 1440, 960, 30
    ask = json.dumps({"title": title, "rows": [[str(a) or "이름 없음", str(b)] for a, b in rows[:3]], "w": w, "h": h, "fps": fps})
    with tempfile.TemporaryDirectory() as td:
        out, src = os.path.join(td, "p.mp4"), os.path.join(td, "in.json")
        with open(src, "w") as f:
            f.write(ask)
        with open(src) as f:
            a = subprocess.Popen([os.path.join(os.path.dirname(os.path.abspath(__file__)), "fx3d", "podium")], stdin=f, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        b = subprocess.Popen([fx.FFMPEG, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr0", "-s", f"{w}x{h}", "-r", str(fps), "-i", "-", "-an",
                              "-vf", f"scale={W}:{H}:flags=lanczos,tpad=stop_mode=clone:stop_duration=25", "-c:v", "libx264", "-preset", "fast", "-crf", "26",
                              "-pix_fmt", "yuv420p", "-movflags", "+faststart", out], stdin=a.stdout, stdout=subprocess.DEVNULL)
        a.stdout.close()
        try:
            if b.wait(60) or a.wait(10):
                raise RuntimeError("podium3d")
        finally:
            for p in (a, b):
                if p.poll() is None:
                    p.kill()
        with open(out, "rb") as f:
            return f.read()


def _podium2d(title, rows) -> bytes:
    """rows = [(이름, 금액 글)] 높은 순."""
    bg = _bg(None, (92, 58, 22), (12, 8, 18))
    spec = [(W / 2, 250, (250, 204, 84), 0, 1.7), (W * .215, 180, (206, 214, 230), 1, 1.1), (W * .785, 135, (214, 142, 88), 2, .5)]
    parts = fx.confetti(90, W, H, 5)

    def frames(idx):
        for i in idx:
            t = i / FPS if i else 4.2  # 첫 장면 = 표지
            win = max(0, t - 2.3)
            fr = ImageEnhance.Brightness(bg).enhance(min(1, .55 + t / .3))
            fr = ImageChops.screen(fr, _rays(W / 2, 250, t * .7, (255, 190, 70), .25 + .35 * min(1, win * 2)))
            for x, h, c, r, st in spec[::-1]:
                if r >= len(rows):
                    continue
                k = fx.ease_out(fx.prog(t, st, .6))
                y, w = H - h * k, 134
                d = ImageDraw.Draw(fr)
                if k > 0:
                    d.rectangle((x - w, y, x + w, H), fill=tuple(int(v * .55) for v in c))
                    d.rectangle((x - w, y, x + w, y + 14), fill=c)
                    d.text((x, y + 74), str(r + 1), font=fx.ko(92), fill=c, anchor="mm", stroke_width=4, stroke_fill=(20, 12, 16))
                p = fx.prog(t, st + .45, .3)
                if p:
                    _add(fr, _glow(300, c, .5 * p), x, y - 60)
                    _stamp(fr, _w(rows[r][0], 46 if r else 58, WHITE, 290), x, y - (84 if r else 96), 1.5 - .5 * p, p)
                    _stamp(fr, _w(rows[r][1], 34 if r else 42, GOLD, 280), x, y - 34, 1, p)
            if win:
                fx.draw_confetti(fr, parts, win, H)
            _stamp(fr, _w(title, 58, GOLD), W / 2, 96)
            _tag(fr, "")
            yield fr
    return encode(spread(frames, int(4.6 * FPS) + 1))
