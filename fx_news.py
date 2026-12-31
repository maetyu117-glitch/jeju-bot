"""오늘의 뉴스 영상: 시작 화면 → 앵커와 소식들 → 마무리. 목소리는 voice.py."""
import functools
import math
import os
import subprocess
import tempfile
import wave

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps

import fx
import josa
from fx_misc import BLUE, GOLD, RED, WHITE, _coins, _rays, _w, _xx, _yy
from fx_park import H, W, _add, _glow, spread
from fx_power import _stamp

FPS, SR = 20, 44100
INTRO = 2.6
GREEN = ((226, 255, 232), (70, 220, 130), (10, 120, 60))
HERE = os.path.dirname(os.path.abspath(__file__))
PX, PY, PW, PH = 48, 92, 330, 372  # 앵커 화면
SX, SW = 408, 504                  # 소식 화면


class Clip(bytes):
    typecast = False  # 타입캐스트 목소리를 썼는지 (출처 표시용)


def _tone(freqs, dur, vol=.2, decay=3.0):
    t = np.arange(int(SR * dur)) / SR
    s = sum(np.sin(2 * np.pi * f * t) + .4 * np.sin(4 * np.pi * f * t) + .18 * np.sin(6 * np.pi * f * t) for f in freqs)
    return (s / len(freqs) * vol * np.exp(-t * decay) * np.minimum(1, t * 90)).astype(np.float32)


def _jingle():
    """직접 만든 짧은 시작 음악."""
    out = np.zeros(int(SR * (INTRO + 1)), np.float32)
    for at, f, d in ((0, (196, 392), .5), (.22, (196, 392), .5), (.44, (262, 523), .5), (.66, (294, 587), .5), (.9, (196, 392, 494, 784), 2.4), (1.5, (784, 988), 1.2)):
        s = _tone(f, d, .34, 2.2 if d > 1 else 6)
        i = int(at * SR)
        out[i:i + len(s)] += s[:len(out) - i]
    return out


@functools.lru_cache(1)
def _studio():
    r = np.clip(np.hypot((_xx - W * .6) / W, (_yy - H * .4) / H) * 1.3, 0, 1)[..., None]
    im = np.array([28, 78, 168]) * (1 - r) + np.array([6, 12, 38]) * r
    grid = ((_xx.astype(int) % 48 == 0) | (_yy.astype(int) % 48 == 0))[..., None]
    im = im + grid * 9 + np.clip(np.sin((_xx + _yy * .6) / 90) * 3 - 2.2, 0, 1)[..., None] * 20
    im = Image.fromarray(np.clip(im, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(im)
    # 앵커 화면
    src = Image.open(os.path.join(HERE, "assets", "bot_avatar.jpg")).convert("RGB")
    k = src.width / 640
    face = ImageOps.fit(src.crop((int(120 * k), int(10 * k), int(500 * k), int(438 * k))), (PW, PH), Image.LANCZOS)
    for x, y, w, h in ((PX, PY, PW, PH), (SX, PY, SW, PH)):
        sh = Image.new("L", (W, H), 0)
        ImageDraw.Draw(sh).rounded_rectangle((x + 4, y + 10, x + w + 4, y + h + 12), 16, fill=190)
        im.paste((0, 0, 8), (0, 0), sh.filter(ImageFilter.GaussianBlur(12)))
        d.rounded_rectangle((x - 5, y - 5, x + w + 4, y + h + 4), 16, fill=(214, 226, 250))
    m = Image.new("L", (PW, PH), 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, PW - 1, PH - 1), 12, fill=255)
    im.paste(face, (PX, PY), m)
    d.rounded_rectangle((SX, PY, SX + SW - 1, PY + PH - 1), 12, fill=(12, 24, 62))
    d.rounded_rectangle((48, 24, 372, 72), 8, fill=(190, 18, 34))
    d.text((210, 48), "제주유흥도감 오늘의 뉴스", font=fx.ko(27), fill=(255, 255, 255), anchor="mm")
    return im


@functools.lru_cache(16)
def _art(kind):
    """소식 화면 안 그림 (SW × 250)."""
    w, h = SW, 250
    im = Image.new("RGBA", (w, h))
    d = ImageDraw.Draw(im)
    if kind.startswith("photo:"):
        try:
            import shop
            p = shop._photo_of(kind[6:], w - 28, h - 14)
            if p is not None:
                p = ImageOps.fit(p.convert("RGB"), (w - 28, h - 14), Image.LANCZOS)
                m = Image.new("L", p.size, 0)
                ImageDraw.Draw(m).rounded_rectangle((0, 0, p.width - 1, p.height - 1), 12, fill=255)
                im.paste(p, (14, 14), m)
                return im
        except Exception:
            pass
        kind = "crown"
    if kind == "volcano":
        import fx_volcano as V
        sky, fg, mask = V._scene()
        s = sky.copy()
        _add(s, _glow(700, (255, 84, 24), 1), V.CX, V.TOP - 40)
        s.paste(fg, (0, 0), mask)
        g = Image.new("RGB", s.size)
        for pts, _ in V._streams():
            ImageDraw.Draw(g).line([(x, y) for x, y, _ in pts], fill=(255, 120, 30), width=8)
        s = ImageChops.screen(s, g.filter(ImageFilter.GaussianBlur(3)))
        s = ImageOps.fit(s.crop((90, 110, W - 90, 560)), (w - 28, h - 14), Image.LANCZOS)
        im.paste(s, (14, 14))
    elif kind == "duel":
        import fx_duel as D
        for v, red, x in ((6, False, 80), (5, False, 185), (2, True, 320), (1, True, 425)):
            die = D._die(v, red, 0, 92)
            im.alpha_composite(die, (int(x - die.width / 2), int(h / 2 + 6 - die.height / 2)))
        d.text((w / 2 + 1, h / 2), "VS", font=fx.ko(40), fill=(255, 220, 120), anchor="mm", stroke_width=3, stroke_fill=(20, 10, 10))
    elif kind == "chat":
        for x, y, ww, c, n in ((40, 40, 250, (90, 160, 255), 3), (210, 110, 250, (255, 206, 84), 2), (70, 176, 180, (120, 220, 160), 1)):
            d.rounded_rectangle((x, y, x + ww, y + 56), 26, fill=c)
            d.polygon(((x + 30, y + 50), (x + 24, y + 72), (x + 56, y + 52)), fill=c)
            for j in range(3):
                d.ellipse((x + ww / 2 - 40 + j * 30, y + 20, x + ww / 2 - 24 + j * 30, y + 36), fill=(255, 255, 255))
    elif kind == "crown":
        c = w / 2
        d.polygon(((c - 110, 80), (c - 62, 140), (c, 46), (c + 62, 140), (c + 110, 80), (c + 90, 208), (c - 90, 208)), fill=(255, 204, 70), outline=(150, 90, 10))
        d.rectangle((c - 92, 196, c + 92, 222), fill=(232, 160, 34))
        for x, y in ((c - 110, 80), (c, 46), (c + 110, 80)):
            d.ellipse((x - 13, y - 13, x + 13, y + 13), fill=(255, 90, 90))
    return im


def _chart(up, k):
    """오르내리는 그래프가 그려지는 모습 (k 0~1)."""
    w, h = SW, 250
    im = Image.new("RGBA", (w, h))
    d = ImageDraw.Draw(im)
    for y in range(40, 240, 40):
        d.line((24, y, w - 24, y), fill=(60, 84, 140, 255), width=1)
    v = (.55, .48, .6, .5, .66, .58, .72, .95) if up else (.5, .6, .52, .66, .5, .56, .4, .06)
    pts = [(34 + i * (w - 90) / 7, 226 - y * 180) for i, y in enumerate(v)]
    n = k * 7
    seen = pts[:int(n) + 1]
    if n < 7:
        a, b = pts[int(n)], pts[int(n) + 1]
        seen = seen + [(a[0] + (b[0] - a[0]) * (n % 1), a[1] + (b[1] - a[1]) * (n % 1))]
    c = (70, 230, 140, 255) if up else (255, 84, 84, 255)
    if len(seen) > 1:
        d.polygon(seen + [(seen[-1][0], 236), (seen[0][0], 236)], fill=c[:3] + (60,))
        d.line(seen, fill=c, width=8, joint="curve")
    x, y = seen[-1]
    s = -1 if up else 1
    d.polygon(((x - 18, y), (x + 18, y), (x, y + s * 28)), fill=c)
    return im


def _fit_text(text, size, maxw):
    f = fx.ko(size)
    n = f.getlength(text)
    return fx.ko(int(size * maxw / n)) if n > maxw else f


def video(date, items, last=None) -> bytes:
    """items: news9.stories 의 결과. last: (1위 이름, 금액)"""
    lines = [f"안녕하십니까. {date}, 제주유흥도감 오늘의 뉴스 수빈입니다."] + [s["say"] for s in items]
    end = (f"현재 방 최고 부자는 {josa.add(last[1], '을')} 가진 {last[0]} 씨입니다. " if last else "") + "이상으로 오늘의 뉴스를 마칩니다. 시청해 주셔서 감사합니다."
    lines.append(end)
    import voice as V
    voice, pro = V.read(lines)
    t, spans, audio = INTRO, [], [(0, _jingle())]
    for s, v in zip(lines, voice):
        d = len(v) / SR if v is not None else max(3.0, len(s) * .13)
        if v is not None:
            audio.append((t + .35, v))
        audio.append((t, _tone((660, 990), .35, .10, 9)))
        spans.append((t, t + d + .9))
        t += d + .9
    total = t + 1.2
    track = np.zeros(int(SR * (total + 1)), np.float32)
    level = np.zeros(int(total * FPS) + 2)
    for at, s in audio:
        i = int(at * SR)
        n = min(len(s), len(track) - i)
        track[i:i + n] += s[:n]
    for f in range(len(level)):
        a = track[int(f / FPS * SR):int((f + 1) / FPS * SR)]
        level[f] = min(1, float(np.sqrt(np.mean(a ** 2))) * 5) if len(a) else 0
    track *= .92 / max(.92, float(np.abs(track).max()))

    studio = _studio()
    cs = _coins()
    tones = {"up": GREEN, "down": RED, "gold": GOLD}
    hello = {"tag": "뉴스", "head": "오늘 방에서 있었던 일", "big": "오늘의 뉴스", "tone": "gold", "art": "crown"}
    bye = {"tag": "마무리", "head": f"현재 1위 {last[0]} 씨" if last else "내일 밤에 만나요", "big": last[1] if last else "감사합니다", "tone": "gold", "art": "crown"}
    cards = [hello] + list(items) + [bye]
    ticker = "   ◆   ".join(s["head"] for s in items) + "   ◆   오늘의 주인공은 바로 여러분입니다   ◆   "
    tf = fx.ko(23)
    tl = int(tf.getlength(ticker))
    strip = Image.new("RGB", (tl * (W // max(1, tl) + 3), 38), (14, 24, 62))
    for x in range(0, strip.width, tl):
        ImageDraw.Draw(strip).text((x, 19), ticker, font=tf, fill=(226, 234, 252), anchor="lm")
    logo, logo2 = _w("오늘의 뉴스", 170, GOLD, W - 110), _w("제주유흥도감", 84, WHITE)
    dtext = _w(date, 40, WHITE)

    def frames(idx):
        for i in idx:
            now = i / FPS if i else INTRO - .6  # 첫 장면 = 표지
            if now < INTRO:
                k = fx.ease_out(fx.prog(now, 0, .9))
                fr = Image.fromarray((np.asarray(studio.crop((0, 0, 1, 1)).resize((W, H))) * 0 + np.array([8, 18, 58])).astype(np.uint8))
                fr = ImageChops.screen(fr, _rays(W / 2, H * .46, now * .7, (60, 130, 255), .75))
                _add(fr, _glow(1000, (70, 130, 255), .8 * k), W / 2, H * .45)
                a = fx.prog(now, .85, .2)
                _stamp(fr, logo2, W / 2 - 700 * (1 - k), H * .27, 1)
                if a:
                    _stamp(fr, logo, W / 2, H * .52, 2.2 - 1.2 * fx.ease_out(a), a)
                b = fx.prog(now, 1.3, .3)
                if b:
                    _stamp(fr, dtext, W / 2, H * .76, 1, b)
                if .85 <= now < 1.25:
                    fr = Image.blend(fr, Image.new("RGB", (W, H), (255, 255, 255)), .7 * (1 - (now - .85) / .4))
                yield fr
                continue
            j = next((n for n, (s, e) in enumerate(spans) if now < e), len(spans) - 1)
            c, lt = cards[j], now - spans[j][0]
            fr = studio.copy()
            d = ImageDraw.Draw(fr)
            for n in range(9):  # 말소리에 맞춰 움직이는 막대
                lv = level[min(len(level) - 1, i)] * (.45 + .55 * abs(math.sin(i * .9 + n * 1.7)))
                x = PX + PW - 98 + n * 9
                d.rectangle((x, PY + PH - 26 - lv * 40, x + 5, PY + PH - 22), fill=(120, 220, 255))
            d.rounded_rectangle((PX + 12, PY + PH - 48, PX + 172, PY + PH - 12), 8, fill=(10, 22, 62))
            d.text((PX + 92, PY + PH - 30), "수빈 앵커", font=fx.ko(24), fill=(255, 255, 255), anchor="mm")
            if int(now * 1.6) % 2 == 0:
                d.ellipse((W - 130, 40, W - 114, 56), fill=(255, 60, 60))
            d.text((W - 48, 48), "LIVE", font=fx.ko(24), fill=(255, 255, 255), anchor="rm")
            # 소식 화면
            k = fx.ease_out(fx.prog(lt, .05, .45))
            card = Image.new("RGB", (SW, PH), (12, 24, 62))
            col = {"up": (40, 190, 110), "down": (220, 50, 60)}.get(c["tone"], (240, 180, 60))
            _add_small = _glow(560, col, .38)
            card.paste(ImageChops.screen(card.crop((0, 0, SW, PH)), ImageOps.fit(_add_small, (SW, PH))), (0, 0))
            art = _chart(c["art"] == "up", min(1, fx.prog(lt, .3, 1.5))) if c["art"] in ("up", "down") else _art(c["art"])
            card.paste(art.convert("RGB"), (int((1 - k) * 60), 6), art.getchannel("A"))
            if c["art"] == "up":
                for n in range(16):
                    p = (lt * .55 + n * .137) % 1
                    co = cs[(i // 2 + n) % 8].resize((34, 34))
                    card.paste(co, (int((n * 97) % (SW - 40)), int(-40 + p * 300)), co)
            b = fx.prog(lt, .5, .22)
            if b:
                _stamp(card, _w(c["big"], 62, tones[c["tone"]], SW - 36), SW / 2, 312, 1.7 - .7 * fx.ease_out(b), b)
            m = Image.new("L", (SW, PH), 0)
            ImageDraw.Draw(m).rounded_rectangle((0, 0, SW - 1, PH - 1), 12, fill=255)
            fr.paste(card, (SX, PY), m)
            # 아래 제목 띠
            x = int(-W * (1 - k))
            d.rectangle((x, 494, x + W, 580), fill=(246, 248, 255))
            d.rectangle((x, 494, x + 150, 580), fill=(200, 20, 36))
            d.text((x + 75, 537), c["tag"], font=fx.ko(38), fill=(255, 255, 255), anchor="mm")
            d.text((x + 176, 537), c["head"], font=_fit_text(c["head"], 42, W - 210), fill=(14, 24, 62), anchor="lm")
            off = int(now * 90) % tl
            fr.paste(strip.crop((off, 0, off + W, 38)), (0, 592))
            fade = fx.prog(now, total - .8, .8)
            yield fr if fade <= 0 else Image.blend(fr, Image.new("RGB", (W, H)), fade * .75)

    with tempfile.TemporaryDirectory() as td:
        wav, out = os.path.join(td, "a.wav"), os.path.join(td, "n.mp4")
        with wave.open(wav, "wb") as f:
            f.setnchannels(1), f.setsampwidth(2), f.setframerate(SR)
            f.writeframes((track[:int(SR * total)] * 32767).astype(np.int16).tobytes())
        cmd = [fx.FFMPEG, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-i", wav,
               "-c:v", "libx264", "-preset", "fast", "-crf", "26", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "96k", "-shortest", "-movflags", "+faststart", out]
        p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        for fr in spread(frames, int(total * FPS)):
            p.stdin.write(fr.tobytes())
        p.stdin.close()
        if p.wait():
            raise RuntimeError("ffmpeg")
        with open(out, "rb") as f:
            v = Clip(f.read())
        v.typecast = pro
        return v
