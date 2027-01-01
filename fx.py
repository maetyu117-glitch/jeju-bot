"""고화질 게임 영상 (MP4, 30fps). Pillow 로 장면을 그리고 ffmpeg 로 묶는다."""
import io
import math
import os
import platform
import random
import subprocess
import tempfile
import threading

from PIL import Image, ImageDraw, ImageFilter, ImageFont

import cards as C

FFMPEG = next((p for p in (os.path.expanduser("~/.local/bin/ffmpeg"), "/opt/homebrew/bin/ffmpeg", "/usr/local/bin/ffmpeg")
               if os.path.exists(p)), "ffmpeg")
SLOW = platform.machine() == "x86_64" or os.environ.get("JEJU_SLOW") == "1"  # 인텔 맥은 몇 배 느려서 장면 수를 줄임
FPS = 15 if SLOW else 30
OUT_FPS = 12 if SLOW else 20  # 내보내는 장면 수
HOLD = 15  # 결과 화면을 영상 끝에 이만큼(초) 멈춰서 보여 줌 (자동 반복돼도 결과에 머묾)
GOLD = (236, 200, 110)
GOLD_D = (160, 120, 50)
KO = "/System/Library/Fonts/AppleSDGothicNeo.ttc"
SERIF = "/System/Library/Fonts/Supplemental/Georgia Bold.ttf"
SANS = "/System/Library/Fonts/Supplemental/Arial Bold.ttf"


_fonts = threading.local()   # 글꼴은 한 번만 엶 (장면마다 새로 열면 느림). 줄마다 따로 → 동시에 써도 안전


def font(path, size, index=0):
    got = _fonts.__dict__
    key = (path, size, index)
    if key not in got:
        try:
            got[key] = ImageFont.truetype(path, size, index=index)
        except OSError:
            got[key] = ImageFont.load_default()
    return got[key]


def ko(size, heavy=True):
    return font(KO, size, index=6 if heavy else 4)


# ---------------------------------------------------------------- 움직임
def ease_out(t):
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def ease_in_out(t):
    t = max(0.0, min(1.0, t))
    return 3 * t * t - 2 * t * t * t


def back_out(t, s=1.9):
    t = max(0.0, min(1.0, t)) - 1
    return t * t * ((s + 1) * t + s) + 1


def prog(now, start, dur):
    return max(0.0, min(1.0, (now - start) / dur))


# ---------------------------------------------------------------- 그림 도구
def radial_bg(w, h, inner, outer, cx=None, cy=None, noise=6, seed=1):
    """가운데가 밝은 원형 그라데이션 + 천 질감 + 가장자리 어둡게."""
    cx = w / 2 if cx is None else cx
    cy = h * 0.42 if cy is None else cy
    small = Image.new("RGB", (w // 4, h // 4))
    px = small.load()
    rmax = math.hypot(max(cx, w - cx), max(cy, h - cy)) / 4
    for y in range(small.height):
        for x in range(small.width):
            r = min(1.0, math.hypot(x - cx / 4, y - cy / 4) / rmax)
            r = r ** 1.4
            px[x, y] = tuple(int(inner[i] + (outer[i] - inner[i]) * r) for i in range(3))
    bg = small.resize((w, h), Image.BICUBIC)
    if noise:
        rng = random.Random(seed)
        n = Image.effect_noise((w, h), 40).convert("L")
        tex = Image.merge("RGB", (n, n, n))
        bg = Image.blend(bg, Image.composite(bg, tex, Image.new("L", (w, h), 255 - noise * 3)), 0.12)
    return bg


def shadow(img, radius=10, offset=(0, 8), opacity=150):
    """RGBA 이미지 아래에 부드러운 그림자를 깐 새 RGBA (여백 포함)."""
    pad = radius * 3
    w, h = img.size
    base = Image.new("RGBA", (w + pad * 2, h + pad * 2), (0, 0, 0, 0))
    a = img.getchannel("A").point(lambda v: v * opacity // 255)
    sh = Image.new("RGBA", img.size, (0, 0, 0, 255))
    sh.putalpha(a)
    base.paste(sh, (pad + offset[0], pad + offset[1]), sh)
    base = base.filter(ImageFilter.GaussianBlur(radius))
    base.paste(img, (pad, pad), img)
    return base, pad


def glow_text(img, xy, text, fnt, fill, glow=(0, 0, 0), radius=6, anchor="mm", stroke=0, stroke_fill=None):
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(layer).text(xy, text, font=fnt, fill=glow + (255,), anchor=anchor,
                               stroke_width=max(2, radius // 2), stroke_fill=glow + (255,))
    layer = layer.filter(ImageFilter.GaussianBlur(radius))
    img.paste(layer, (0, 0), layer)
    ImageDraw.Draw(img).text(xy, text, font=fnt, fill=fill, anchor=anchor,
                             stroke_width=stroke, stroke_fill=stroke_fill)


def gradient_box(w, h, top, bottom, radius=18, outline=None, width=3):
    g = Image.new("RGBA", (w, h))
    d = ImageDraw.Draw(g)
    for y in range(h):
        t = y / max(1, h - 1)
        d.line((0, y, w, y), fill=tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3)) + (255,))
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, w - 1, h - 1), radius, fill=255)
    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    out.paste(g, (0, 0), mask)
    if outline:
        ImageDraw.Draw(out).rounded_rectangle((1, 1, w - 2, h - 2), radius, outline=outline, width=width)
    # 위쪽 광택
    gl = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(gl).rounded_rectangle((4, 3, w - 5, h // 2), radius, fill=(255, 255, 255, 38))
    out.paste(gl, (0, 0), Image.composite(gl, Image.new("RGBA", (w, h), (0, 0, 0, 0)), mask))
    return out


def paste_center(dst, src, cx, cy, scale=1.0, alpha=1.0):
    if scale != 1.0:
        w, h = max(1, int(src.width * scale)), max(1, int(src.height * scale))
        src = src.resize((w, h), Image.BICUBIC)
    if alpha < 1.0:
        src = src.copy()
        src.putalpha(src.getchannel("A").point(lambda v: int(v * alpha)))
    dst.paste(src, (int(cx - src.width / 2), int(cy - src.height / 2)), src)


# ---------------------------------------------------------------- 아래 베팅 정보 띠
FOOT_H = 104


def _fit(d, text, size, w, heavy=True):
    """w 안에 들어가도록 글자 크기를 줄인 글꼴."""
    n = d.textlength(text, font=ko(size, heavy))
    return ko(size if n <= w else max(12, int(size * w / n)), heavy)


def draw_footer(frame, top_text, result=None, t_res=0.0):
    """frame 아래 FOOT_H 영역에 베팅 정보. result=(글, 색, 이김여부) 이면 결과를 올려 보여줌."""
    w, h = frame.size
    y0 = h - FOOT_H
    bar = gradient_box(w, FOOT_H, (30, 30, 40), (12, 12, 18), radius=0)
    frame.paste(bar, (0, y0), bar)
    d = ImageDraw.Draw(frame)
    d.line((0, y0, w, y0), fill=GOLD, width=3)
    if result is None or t_res <= 0:
        d.text((w // 2, y0 + FOOT_H // 2), top_text, font=_fit(d, top_text, 30, w - 48), fill=(235, 235, 240), anchor="mm")
        return
    k = ease_out(t_res)
    d.text((w // 2, y0 + 28), top_text, font=_fit(d, top_text, 24, w - 48, False), fill=(175, 175, 185), anchor="mm")
    text, color, won = result
    ty = y0 + 70 + int((1 - k) * 30)
    glow_text(frame, (w // 2, ty), text, _fit(d, text, 40, w - 48), color + (255,) if len(color) == 3 else color,
              glow=(120, 80, 0) if won else (0, 0, 0), radius=10 if won else 4)


# ---------------------------------------------------------------- 영상 만들기
def encode(frames_iter, w, h, hold=0) -> bytes:
    """hold: 마지막 장면에서 멈춰 있는 초 (움짤은 되풀이되므로)."""
    with tempfile.NamedTemporaryFile(suffix=".mp4", delete=False) as tf:
        path = tf.name
    cmd = [FFMPEG, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}",
           "-r", str(FPS), "-i", "-", "-an", *(["-vf", f"tpad=stop_mode=clone:stop_duration={hold}", "-g", "3000"] if hold else []), "-c:v", "libx264", "-preset", "veryfast", "-crf", "26",
           "-pix_fmt", "yuv420p", "-movflags", "+faststart", path]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    try:
        for fr in frames_iter:
            p.stdin.write(fr.convert("RGB").tobytes())
        p.stdin.close()
        p.wait(timeout=60)
        with open(path, "rb") as f:
            return f.read()
    finally:
        try:
            os.unlink(path)
        except OSError:
            pass


def confetti(n=70, w=960, h=600, seed=None):
    rng = random.Random(seed)
    cols = [(255, 215, 90), (255, 90, 110), (110, 200, 255), (140, 255, 160), (255, 255, 255)]
    return [(rng.uniform(0, w), rng.uniform(-h, 0), rng.uniform(140, 320), rng.uniform(-60, 60),
             rng.choice(cols), rng.uniform(0, 6.28), rng.uniform(5, 10)) for _ in range(n)]


def draw_confetti(frame, parts, t, h_limit):
    d = ImageDraw.Draw(frame)
    for x, y, vy, vx, col, ph, sz in parts:
        yy = y + vy * t
        if yy < -20 or yy > h_limit:
            continue
        xx = x + vx * t + math.sin(ph + t * 5) * 12
        a = math.sin(ph + t * 7)
        d.polygon([(xx - sz, yy - sz * a * 0.5), (xx + sz, yy + sz * a * 0.5),
                   (xx + sz * 0.6, yy + sz), (xx - sz * 0.6, yy - sz * 0.2)], fill=col)


# ================================================================ 바카라
BW, BH = 960, 640  # 테이블 영역 (아래 띠 제외)
CARD_W, CARD_H = 118, 166
_bac_bg = None
_card_cache: dict = {}


def _bac_background():
    global _bac_bg
    if _bac_bg is not None:
        return _bac_bg
    bg = radial_bg(BW, BH, (22, 120, 74), (4, 40, 24), cy=BH * 0.35, seed=3).convert("RGBA")
    d = ImageDraw.Draw(bg)
    # 테이블 가장자리 (나무 + 금테)
    d.rounded_rectangle((-40, -40, BW + 40, BH - 4), 60, outline=(70, 40, 18), width=46)
    d.rounded_rectangle((8, -10, BW - 9, BH - 30), 40, outline=GOLD, width=3)
    # 바닥에 인쇄된 글씨
    layer = Image.new("RGBA", (BW, BH), (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    ld.text((BW // 2, 46), "J E J U   B A C C A R A T", font=font(SERIF, 30), fill=(236, 200, 110, 210), anchor="mm")
    ld.line((BW // 2 - 230, 70, BW // 2 + 230, 70), fill=(236, 200, 110, 120), width=2)
    for i, (lab, col, pay) in enumerate((("PLAYER", (120, 180, 255), "PAYS 1 : 1"),
                                         ("BANKER", (255, 120, 120), "PAYS 0.95 : 1"))):
        cx = BW // 4 + i * BW // 2
        ld.rounded_rectangle((cx - 210, 96, cx + 210, 430), 26, outline=col + (150,), width=3)
        ld.text((cx, 124), lab, font=font(SERIF, 34), fill=col + (235,), anchor="mm")
        ld.text((cx, 156), pay, font=font(SANS, 15), fill=(236, 220, 180, 150), anchor="mm")
    ld.text((BW // 2, 470), "TIE PAYS 8 : 1", font=font(SERIF, 20), fill=(236, 200, 110, 160), anchor="mm")
    bg.paste(layer, (0, 0), layer)
    # 카드 슈 (오른쪽 위)
    shoe = gradient_box(120, 70, (60, 30, 20), (25, 12, 8), radius=12, outline=GOLD_D, width=2)
    peek = C._card_back((CARD_W // 2, CARD_H // 2)).rotate(90, expand=True).crop((0, 0, CARD_H // 2, 34))
    shoe.paste(peek, (60 - peek.width // 2, 8), peek)
    s2, pad = shadow(shoe, 8, (0, 6), 160)
    bg.paste(s2, (BW - 150 - pad, 18 - pad), s2)
    _bac_bg = bg
    return bg


def _card(rank, suit):
    return C._card_face(rank, suit, (CARD_W, CARD_H))


_back_big = None


def _back():
    global _back_big
    if _back_big is None:
        _back_big = C._card_back((CARD_W, CARD_H))
    return _back_big


def _shadowed(img):
    s, pad = shadow(img, 9, (4, 10), 150)
    return s


def _score_badge(n, col):
    b = Image.new("RGBA", (84, 84), (0, 0, 0, 0))
    d = ImageDraw.Draw(b)
    d.ellipse((2, 2, 81, 81), fill=(10, 30, 20, 235), outline=col, width=4)
    d.text((42, 43), str(n), font=font(SANS, 44), fill=(255, 255, 255), anchor="mm")
    return b


def baccarat_video(p_cards, b_cards, p_vals, b_vals, winner, footer_top, footer_res) -> bytes:
    """p_cards: [(rank, suit)], winner: 플/뱅/타이, footer_res: (글, 색, 이김여부)."""
    bg = _bac_background()
    W, H = BW, BH + FOOT_H
    slot = {}
    for side, cs in ((0, p_cards), (1, b_cards)):
        cx = BW // 4 + side * BW // 2
        n = len(cs)
        gap = CARD_W + 14
        for i in range(n):
            # 세 번째 카드는 가로로 눕혀서 오른쪽에 (실제 바카라처럼)
            if n == 2:
                slot[(side, i)] = (cx - gap / 2 + i * gap, 262)
            elif i < 2:
                slot[(side, i)] = (cx - 150 + i * gap, 262)
            else:
                slot[(side, i)] = (cx + 122, 262)
    # 시간표
    ev = []  # (시작, 종류, side, idx)
    t = 0.35
    for i in range(2):
        for side in (0, 1):
            ev.append((t, "deal", side, i)); t += 0.24
    t += 0.35
    flips = {}
    for side in (0, 1):
        for i in range(2):
            flips[(side, i)] = t; t += 0.34
        t += 0.25
    score_t = {0: flips[(0, 1)] + 0.32, 1: flips[(1, 1)] + 0.32}
    third = []
    if len(p_cards) > 2:
        ev.append((t, "deal", 0, 2)); flips[(0, 2)] = t + 0.45; third.append((0, t + 0.8)); t += 1.15
    if len(b_cards) > 2:
        ev.append((t, "deal", 1, 2)); flips[(1, 2)] = t + 0.45; third.append((1, t + 0.8)); t += 1.15
    t_result = t + 0.2
    t_end = t_result + 2.6
    deal_t = {(s, i): st for st, kind, s, i in ev}
    shoe_xy = (BW - 90, 40)
    p_col, b_col = (120, 180, 255), (255, 120, 120)
    win_side = {"플": 0, "뱅": 1}.get(winner)
    banner_txt = {"플": "PLAYER WIN", "뱅": "BANKER WIN", "타이": "TIE"}[winner]
    banner_ko = {"플": "플레이어 승", "뱅": "뱅커 승", "타이": "타이"}[winner]
    banner_col = {"플": ((60, 120, 240), (20, 50, 140)), "뱅": ((230, 60, 70), (120, 15, 25)),
                  "타이": ((220, 170, 60), (120, 80, 20))}[winner]
    parts = confetti(80, W, BH, seed=random.random()) if footer_res and footer_res[2] else None

    def score_at(side, now):
        cs = p_vals if side == 0 else b_vals
        n = 2
        for s, tt in third:
            if s == side and now >= tt:
                n = 3
        return sum(cs[:n]) % 10

    def frames():
        nframes = int(t_end * FPS)
        for f in range(nframes):
            now = f / FPS
            fr = Image.new("RGBA", (W, H), (0, 0, 0, 255))
            fr.paste(bg, (0, 0))
            # 이긴 쪽 구역 빛나기
            if win_side is not None and now >= t_result:
                k = ease_out(prog(now, t_result, 0.4)) * (0.75 + 0.25 * math.sin((now - t_result) * 6))
                cx = BW // 4 + win_side * BW // 2
                gl = Image.new("RGBA", (W, H), (0, 0, 0, 0))
                col = p_col if win_side == 0 else b_col
                ImageDraw.Draw(gl).rounded_rectangle((cx - 214, 92, cx + 214, 434), 28, outline=col + (255,), width=10)
                gl = gl.filter(ImageFilter.GaussianBlur(10))
                gl.putalpha(gl.getchannel("A").point(lambda v: int(v * k)))
                fr.paste(gl, (0, 0), gl)
            # 카드
            for (side, i), (tx, ty) in slot.items():
                st = deal_t[(side, i)]
                if now < st:
                    continue
                k = ease_out(prog(now, st, 0.42))
                x = shoe_xy[0] + (tx - shoe_xy[0]) * k
                y = shoe_xy[1] + (ty - shoe_xy[1]) * k
                rot = (1 - k) * 35 + (90 if i == 2 else 0) * k
                ft = prog(now, flips[(side, i)], 0.3)
                if ft <= 0:
                    img = _back()
                    sx = 1.0
                else:
                    img = _back() if ft < 0.5 else _card(*(p_cards if side == 0 else b_cards)[i])
                    sx = abs(math.cos(math.pi * ft))
                lift = math.sin(math.pi * ft) * 0.12 if 0 < ft < 1 else 0
                w2 = max(2, int(img.width * sx * (1 + lift)))
                h2 = int(img.height * (1 + lift))
                im2 = img.resize((w2, h2), Image.BICUBIC)
                if rot:
                    im2 = im2.rotate(rot, resample=Image.BICUBIC, expand=True)
                sh = _shadowed(im2)
                paste_center(fr, sh, x, y + 6 - lift * 40)
            # 점수
            for side in (0, 1):
                if now >= score_t[side]:
                    sc = score_at(side, now)
                    pop = back_out(prog(now, score_t[side], 0.35))
                    for s, tt in third:
                        if s == side and now >= tt:
                            pop = back_out(prog(now, tt, 0.35))
                    badge = _score_badge(sc, p_col if side == 0 else b_col)
                    cx = BW // 4 + side * BW // 2
                    paste_center(fr, badge, cx, 392, scale=max(0.05, pop))
            # 결과 배너
            if now >= t_result:
                k = back_out(prog(now, t_result, 0.45))
                ban = gradient_box(520, 112, banner_col[0], banner_col[1], radius=26, outline=GOLD, width=4)
                bd = ImageDraw.Draw(ban)
                bd.text((260, 40), banner_txt, font=font(SERIF, 40), fill=(255, 245, 220), anchor="mm")
                bd.text((260, 84), banner_ko, font=ko(28), fill=(255, 255, 255), anchor="mm")
                sban = _shadowed(ban)
                paste_center(fr, sban, BW // 2, 540, scale=max(0.05, k))
            if parts and now >= t_result:
                draw_confetti(fr, parts, now - t_result, BH)
            draw_footer(fr, footer_top, footer_res, prog(now, t_result, 0.5) if now >= t_result else 0)
            yield fr

    return encode(frames(), W, H)


def gif_to_video(gif: bytes) -> bytes:
    """움짤을 한 번만 재생되는 동영상으로 (끝 장면에서 멈춤, 무음 소리 트랙 포함)."""
    with tempfile.TemporaryDirectory() as td:
        src, dst = os.path.join(td, "a.gif"), os.path.join(td, "v.mp4")
        with open(src, "wb") as f:
            f.write(gif)
        subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-i", src, "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono",
                        "-filter_complex", f"[0:v]scale=trunc(iw/2)*2:trunc(ih/2)*2:flags=lanczos,"
                                           f"tpad=stop_mode=clone:stop_duration={HOLD},format=yuv420p[v]",
                        "-map", "[v]", "-map", "1:a", "-shortest", "-c:v", "libx264", "-preset", "veryfast",
                        "-crf", "26", "-c:a", "aac", "-b:a", "32k", "-movflags", "+faststart", dst],
                       check=True, timeout=60)
        with open(dst, "rb") as f:
            return f.read()
