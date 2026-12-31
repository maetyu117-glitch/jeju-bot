"""실제 사진 속을 달리는 공룡 1인칭 영상을 미리 만들어 둠. 사용: python assets/make_dino_film.py 사진폴더 [이름...]
사진 출처는 assets/shop/credits.json. 글자는 방에서 틀 때 얹음."""
import functools, math, os, random, subprocess, sys
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from PIL import Image, ImageFilter
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import fx, fx_dino as D
from fx_park import FPS, H, W
SRC, OUT = os.environ.setdefault("FILM_SRC", sys.argv[1] if len(sys.argv) > 1 else ""), os.path.join(ROOT, "assets/shop/dino/film")
Blur = ImageFilter.GaussianBlur
A = H / W
# 사진: 자를 곳(x, y, 폭), 소실점(자른 뒤 0~1), 통로 모양(바닥, 왼벽, 오른벽, 천장: 화면 폭 기준), 가장 먼 곳, 보정
PHOTO = {
    "trail": ((0, 1000, 4200), (.40, .47), (.33, .34, .20, .60), 9.0),
    "tunnel": ((450, 820, 4800), (.47, .50), (.33, .24, .22, .42), 8.0),
    "jungle": ((0, 0, 4992), (.24, .52), (.30, 2.2, 2.6, 2.4), 3.4),
    "lava": ((276, 380, 3480), (.52, .40), (.34, 9, 9, 9), 8.0),
    "canopy": ((0, 0, 5596), (.50, .24), (.55, 9, 9, 9), 9.0),
    "ridge": ((0, 0, 5142), (.60, .36), (.50, .75, 9, 9), 9.0),
    "reef": ((0, 0, 4608), (.62, .34), (.60, .55, 3, 9), 3.6),
}
TEXW = 2880


@functools.lru_cache(8)
def tex(key):
    (x, y, w), *_ = PHOTO[key]
    im = Image.open(os.path.join(SRC, key + ".jpg")).convert("RGB")
    h = min(int(w * A), im.height - y)
    im = im.crop((x, y, x + w, y + h)).resize((TEXW, int(TEXW * A)), Image.LANCZOS)
    if key == "reef":
        im = im.filter(Blur(2.2))
    big = np.asarray(im, np.float32)
    small = np.asarray(im.resize((TEXW // 3, int(TEXW * A) // 3), Image.LANCZOS), np.float32)
    return big, small


def sample(t, u, v):
    """t[v, u] 를 부드럽게 읽음. u, v = 0~1. 밖은 거울처럼 접음"""
    h, w = t.shape[:2]
    u, v = 1 - np.abs(1 - np.abs(u) % 2), 1 - np.abs(1 - np.abs(v) % 2)
    x, y = np.clip(u * w - .5, 0, w - 1.001), np.clip(v * h - .5, 0, h - 1.001)
    i, j = x.astype(np.int32), y.astype(np.int32)
    fx_, fy = (x - i)[..., None], (y - j)[..., None]
    return (t[j, i] * (1 - fx_) + t[j, i + 1] * fx_) * (1 - fy) + (t[j + 1, i] * (1 - fx_) + t[j + 1, i + 1] * fx_) * fy


@functools.lru_cache(16)
def _bumps(seed):
    r = np.random.RandomState(seed)
    return [(k, r.rand() * 6.28, .05 / k ** .5) for k in (3, 5, 8, 13, 21)]


def view(key, dz, dx=0.0, dy=0.0, yaw=0.0, pitch=0.0, roll=0.0, zoom=1.0, blur=0.0, flip=False):
    """사진 속으로 dz 만큼 들어간 화면. 통로(바닥·벽·천장)라고 보고 원근을 다시 계산함. → (float 배열, 사진 속 위치)"""
    _, (cu, cv), (fl, lw, rw, ce), far = PHOTO[key]
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    qx, qy = ((x + .5) / W - .5) / zoom, ((y + .5) / W - A / 2) / zoom
    c, s = math.cos(roll), math.sin(roll)
    qx, qy = qx * c - qy * s + yaw + .5 - cu, qx * s + qy * c + pitch + A / 2 - cv * A
    if flip:  # 좌우를 뒤집어 다른 숲처럼
        qx = -(((x + .5) / W - .5) / zoom + yaw) + .5 - cu
    an = np.arctan2(qy, qx)
    bump = 1 + sum(a * np.sin(k * an + p) for k, p, a in _bumps(len(key))) * np.clip(1 - np.clip(qy, 0, None) / (np.abs(qx) + .05), 0, 1)
    P = 6
    r = (np.clip(qy / fl, 0, None) ** P + np.clip(-qx / lw, 0, None) ** P + np.clip(qx / rw, 0, None) ** P + np.clip(-qy / ce, 0, None) ** P) ** (1 / P) * bump
    out = 0
    n = 5 if blur else 1
    for k in range(n):
        d = max(0, dz + blur * (k / max(1, n - 1) - .5))
        zz = 1 / np.maximum(r, 1e-4)
        zz = (zz ** -4 + max(.3, far - d) ** -4) ** -.25
        zs = zz + d
        px, py = (qx * zz + dx) / zs, (qy * zz + dy) / zs
        mag = zs / zz
        u, v = px + cu, py / A + cv
        big, small = tex(key)
        m = np.clip((mag - .5) * 1.0, 0, 1)[..., None]  # 멀어서 줄어드는 곳은 작은 그림으로 (자글거림 방지)
        out = out + sample(small, u, v) * (1 - m) + sample(big, u, v) * m
        if k == n // 2:
            dist = u, v
    return out / n, dist


TRUNK = ((.212, .300, .62), (.385, .432, .69), (.450, .530, .72), (.566, .640, .88))  # 앞쪽 나무: 왼쪽, 오른쪽, 밑동 (사진 속 0~1)


def cover(a, uv, foot, sy, w):
    """밀림: 공룡보다 앞에 있는 나무와 발치의 풀 (0~1)"""
    u, v = uv
    g = a[..., 1] - a[..., 0]
    m = np.zeros((H, W), np.float32)
    for x0, x1, b in TRUNK:
        if b > foot:
            e = np.clip(np.minimum(u - x0, x1 - u) / .010, 0, 1) * np.clip((b - v) / .02, 0, 1)
            bark = np.clip((112 - a.mean(-1)) / 40, 0, 1) * np.clip((44 - g) / 24, 0, 1)
            m = np.maximum(m, e * np.maximum(bark, np.clip(np.minimum(u - x0 - .018, x1 - u - .018) / .008, 0, 1)))
    y = np.mgrid[0:H, 0:W][0]
    low = np.clip((y - (sy - w * .11)) / (w * .10), 0, 1)
    m = np.maximum(m, np.clip(low * 1.7 - .75 + np.clip(a.mean(-1) / 90, 0, 1) * .75 * low, 0, 1))
    return np.asarray(D._img(np.repeat(m[..., None] * 255, 3, -1)).filter(Blur(1)), np.float32)[..., :1] / 255


def spot(key, X, Z, zoom=1.0, yaw=0.0, pitch=0.0):
    """바닥 위 (X, 거리 Z) → 화면 픽셀"""
    _, (cu, cv), (fl, *_), _ = PHOTO[key]
    return ((X / Z - yaw - .5 + cu) * zoom + .5) * W, ((fl / Z - pitch - A / 2 + cv * A) * zoom + A / 2) * W


def put(a, key, name, X, Z, size, flip, ph, dz, fog=.10, dark=.8, zoom=1.0, yaw=0.0, pitch=0.0, blur=0.0, uv=None):
    """공룡 한 마리를 사진의 빛에 맞춰 넣음. Z = 지금 카메라까지 거리"""
    if Z < .35:
        return
    w = int(size / Z * W * zoom) // 4 * 4
    sx, sy = spot(key, X, Z, zoom, yaw, pitch)
    if w < 20 or w > 3600 or abs(sx - W / 2) > W / 2 + w * .6:
        return
    big = min(w, 1500)
    b = D.beast(name, big, ph)
    x0, x1, y0, y1 = int(max(0, sx - w * .5)), int(min(W, sx + w * .5)), int(max(0, sy - w * .5)), int(min(H, sy + 4))
    back = a[y0:y1, x0:x1].reshape(-1, 3) if x1 - x0 > 8 and y1 - y0 > 8 else a.reshape(-1, 3)
    mean = back.mean(0)
    lum = float(mean.mean())
    tint = (mean / max(1, lum)) ** .32
    al = b[..., 3:] / 255
    c = b[..., :3]
    g = c.mean(-1, keepdims=True)
    c = 118 * (np.clip(c / np.maximum(al, .02), 0, 255) / 118) ** 1.18 * al  # 대비
    g = c.mean(-1, keepdims=True)
    c = (g + (c - g) * .85) * tint * min(1.05, .34 + lum / 150) * dark  # 색을 빼고 주변 빛으로 물들임
    v = np.linspace(1.14, .62, b.shape[0], dtype=np.float32)[:, None, None]  # 위에서 받는 빛, 배는 그늘
    k = 1 - math.exp(-fog * Z)
    haze = np.array(np.percentile(a.reshape(-1, 3)[::97], 78, axis=0), np.float32)
    c = c * v * (1 - k) + haze * k * al
    im = Image.fromarray(np.clip(np.dstack([c, b[..., 3]]), 0, 255).astype(np.uint8), "RGBA")
    if flip:
        im = im.transpose(Image.FLIP_LEFT_RIGHT)
    if big != w:
        im = im.resize((int(im.width * w / big), int(im.height * w / big)), Image.BICUBIC)
    im = im.filter(Blur(.7 + blur))
    top = sy - im.height + w * .055
    clean = a.copy() if uv else None
    shade(a, sx, sy + w * .004, w * .42, w * .050 + 2, .62)
    shade(a, sx, sy, w * .20, w * .022 + 1, .5)
    D._paste(a, np.asarray(im, np.float32), sx - im.width / 2, top)
    if uv:
        fy, fx_ = min(H - 1, max(0, int(sy))), min(W - 1, max(0, int(sx)))
        m = cover(clean, uv, uv[1][fy, fx_], sy, w)
        a[:] = a * (1 - m) + clean * m


def shade(a, cx, cy, rx, ry, k):
    x0, x1, y0, y1 = int(max(0, cx - rx * 1.6)), int(min(W, cx + rx * 1.6)), int(max(0, cy - ry * 1.6)), int(min(H, cy + ry * 1.6))
    if x1 - x0 < 3 or y1 - y0 < 3:
        return
    y, x = np.mgrid[y0:y1, x0:x1].astype(np.float32)
    a[y0:y1, x0:x1] *= 1 - k * np.exp(-(((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2) * 1.8)[..., None]


DUSK = {"trail": (.82, .54, .44), "tunnel": (.80, .55, .42), "jungle": (.98, .62, .44), "lava": (1.0, .95, .95)}


def grade(a, key, fire):
    if fire:
        g = a.mean(-1, keepdims=True)
        a = (g + (a - g) * .62) * np.array(DUSK[key], np.float32)
        a = a + np.clip(g - 120, 0, None) * np.array((.30, .10, .02), np.float32)
    elif key == "trail":
        a = a * .80 - np.clip(a - 150, 0, None) * .35
    elif key == "tunnel":
        a = a * np.array((.80, .86, .80), np.float32)
    return a


@functools.lru_cache(1)
def _vig():
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    return np.clip(1.16 - ((x / W - .5) ** 2 + (y / H - .5) ** 2) * 1.35, .3, 1)[..., None]


def lens(a, i):
    """카메라 느낌: 밝은 곳 번짐, 가장자리 어둠, 필름 알갱이, 부드러운 대비"""
    im = D._img(a)
    glow = np.asarray(im.resize((W // 4, H // 4), Image.BILINEAR).filter(Blur(9)).resize((W, H), Image.BILINEAR), np.float32)
    a = a + np.clip(glow - 150, 0, None) * .38
    a = a * _vig()
    x = np.clip(a / 255, 0, 1)
    a = (x * .55 + (x * x * (3 - 2 * x)) * .45) * 255
    r = np.random.RandomState(i)
    return a + r.normal(0, 3.2, (H, W, 1)).astype(np.float32)


# 공룡별: 눈높이, 걸음 빠르기, 출렁임, 불빛 여부, 마주치는 공룡 (컷, 이름, 시작 X, 빠르기, 거리, 크기, 시작 시각)
RUN = lambda sg, sz: [(0, "벨로시랩터", -1.0 * sg, 1.9 * sg, 2.5, sz, 0), (0, "벨로시랩터", -1.5 * sg, 1.9 * sg, 2.9, sz, 0), (2, "벨로시랩터", 1.0 * sg, -1.8 * sg, 2.3, sz, .1)]
LAND = {
    "벨로시랩터": (1.55, 2.9, .010, False, [(0, "스테고사우루스", 1.5, -1.5, 3.0, 1.3, 0), (3, "아르젠티노사우루스", 2.4, -.50, 3.6, 4.6, 0), (3, "트리케라톱스", -1.9, .62, 2.5, 1.5, 0)]),
    "스테고사우루스": (1.0, 1.5, .006, False, RUN(-1, .55) + [(3, "티라노사우루스", 2.0, -.62, 2.5, 1.9, 0)]),
    "트리케라톱스": (1.0, 1.9, .008, False, RUN(1, .55) + [(3, "스테고사우루스", 1.9, -.60, 2.5, 1.5, 0), (3, "스테고사우루스", 3.0, -.60, 3.1, 1.5, 0)]),
    "스피노사우루스": (.80, 2.0, .009, True, RUN(-1, .45) + [(3, "트리케라톱스", 1.35, -.50, 2.5, 1.15, 0), (3, "트리케라톱스", 2.1, -.50, 3.0, 1.15, 0)]),
    "아르젠티노사우루스": (.55, 1.1, .005, False, RUN(-1, .34) + [(3, "트리케라톱스", -1.7, .48, 2.5, .85, 0), (3, "트리케라톱스", -2.4, .48, 3.0, .85, 0)]),
    "티라노사우루스": (.75, 1.9, .010, True, RUN(1, .45) + [(3, "트리케라톱스", -1.35, .50, 2.5, 1.15, 0), (3, "트리케라톱스", -2.1, .50, 3.0, 1.15, 0)]),
}
SIDE, DIVE, END = 1.55, 2.1, 8.4
CUTS = (DIVE, 3.25, 4.35, 5.4, END)  # 숲길 → 숲 터널 → 숲길 → 탁 트인 곳


def land(name, t, i):
    size, st, bob, fire, herd = LAND[name]
    cut = sum(t >= c for c in CUTS[1:-1])
    last, key = cut == 3, ("trail", "tunnel", "trail", "lava" if fire else "jungle")[cut]
    u, turn = t - CUTS[cut], cut == 2
    ro = fx.ease_in_out(fx.prog(t, END - 1.35, .2)) * (1 - fx.ease_in_out(fx.prog(t, END - .3, .3))) if last else 0
    sp = 0 if last else .60 + .10 * min(2, st)
    ph = t * st
    dz = u * sp if not last else (.75 if fire else .55) * (1 - math.exp(-u * .8))
    sh = .010 * ro
    kick = max(0, math.cos(ph * 2 * math.pi)) ** 6
    yaw = bob * .9 * math.sin(ph * math.pi) + .012 * math.sin(t * 1.3) + sh * math.sin(t * 131)
    pitch = -bob * abs(math.sin(ph * math.pi)) + .3 * bob * kick * math.sin(t * 80) + sh * math.cos(t * 117)
    a, uv = view(key, dz, .03 * math.sin(t * 1.7), 0, yaw, pitch, bob * .8 * math.sin(ph * math.pi), 1.06, 0 if last else .035 * sp, turn)
    a = grade(a, key, fire)
    for c, n, x0, v, z, sz, at in sorted(herd, key=lambda h: -h[4]):
        if c == cut and u > at:
            put(a, key, n, x0 + v * (u - at), z - dz, sz * .62, v < 0, t * D.DINOS[n]["step"] * (1.5 if n == "벨로시랩터" else 1) + z, dz,
                fog=.07, dark=.80 if fire else .92, uv=uv if key == "jungle" else None, zoom=1.06, yaw=yaw, pitch=pitch, blur=0 if last else 1.0)
    if cut == 0:
        a = a * min(1, .25 + u * 3)
    for edge in CUTS[1:-1]:  # 나뭇잎을 헤치고 다음 숲으로
        k = 1 - abs(t - edge) / .13
        if k > 0:
            a = a * (1 - .85 * k) + leaves(edge, t) * np.array((1.2, .6, .4) if fire else (1, 1, 1), np.float32) * .85 * k
    if ro > .02:
        a = blast(a, ro, t)
    return a


@functools.lru_cache(4)
def _leafy():
    big, _ = tex("tunnel")
    im = D._img(big[int(.05 * big.shape[0]):int(.45 * big.shape[0]), :int(.42 * big.shape[1])]).resize((W * 2, H * 2)).filter(Blur(16))
    return np.asarray(im, np.float32) * .42


def leaves(edge, t):
    o = int(max(0, min(1, (t - edge + .14) / .28)) * W)
    return _leafy()[o // 3:o // 3 + H, o:o + W]


def blast(a, k, t):
    """내가 지르는 포효: 공기가 일렁이며 앞으로 퍼짐"""
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    dx, dy = x - W / 2, (y - H * .62) * 1.5
    r = np.sqrt(dx * dx + dy * dy) + 1
    w = np.sin(r / 26 - t * 34) * np.exp(-((r - 250) / 210) ** 2) * 7 * k
    return sample(a, (x + dx / r * w + .5) / W, (y + dy / r * w + .5) / H)


def sky(t, i):
    cut = 0 if t < 5.0 else 1
    key, u = ("canopy", "ridge")[cut], t - (DIVE if cut == 0 else 5.0)
    lean = math.sin(t * 1.05)
    a, _ = view(key, u * .52, .25 * math.sin(t * .8), -.10 * math.sin(t * .9), .02 * lean, .02 * math.sin(t * 1.6), .13 * math.cos(t * 1.05), 1.18, .04)
    for c, x0, v, y, w, at in ((0, -.25, .30, .30, 250, .2), (0, -.45, .30, .44, 180, .5), (0, 1.5, -.62, .52, 760, .9), (1, 1.2, -.26, .30, 300, 0), (1, 1.4, -.26, .42, 210, 0), (1, -.7, .75, .56, 900, 1.0)):
        if c == cut and u > at:
            flyer(a, W * (x0 + v * (u - at)), H * y + 14 * math.sin(t * 2 + w), w, v < 0, t * (1.0 if w > 500 else 1.5) + w * .01)
    r = random.Random(4)
    for k in range(7):  # 스쳐 가는 안개
        z = (k * .61 + 4 - t * 1.5) % 4.3 + .25
        q = int(560 / z)
        if q < 2600:
            m = D._clouds(700, 260, 3 + k % 3).resize((q, int(q * .5)), Image.BILINEAR).filter(Blur(min(30, 6 / z)))
            c = np.asarray(m, np.float32).copy()
            edge = np.sin(np.linspace(0, math.pi, c.shape[0], dtype=np.float32))[:, None, None] * np.sin(np.linspace(0, math.pi, c.shape[1], dtype=np.float32))[None, :, None]
            al = c[..., 3:] * edge * .60 * min(1, max(0, (z - .25) / .8)) / 255
            D._paste(a, np.dstack([np.full(c.shape[:2] + (3,), 226, np.float32) * al, al * 255]), W / 2 + (r.random() - .5) * 900 / z - q / 2, H * .42 + (r.random() - .3) * 260 / z - q * .25)
    if cut == 0:
        a = a * min(1, .25 + u * 3)
    k = 1 - abs(t - 5.0) / .22
    return a * (1 - k) + 232 * k if k > 0 else a


def flyer(a, sx, sy, w, flip, ph):
    b = D.beast("프테라노돈", w, ph)
    al = b[..., 3:] / 255
    g = b[..., :3].mean(-1, keepdims=True)
    k = .30 if w < 400 else .05
    c = (g + (b[..., :3] - g) * .7) * .80 * (1 - k) + np.array((196, 206, 204), np.float32) * k * al
    im = np.asarray(Image.fromarray(np.clip(np.dstack([c, b[..., 3]]), 0, 255).astype(np.uint8), "RGBA").filter(Blur(.7 if w < 400 else 1.6)), np.float32)
    D._paste(a, im, sx - b.shape[1] / 2, sy - b.shape[0] / 2, flip=flip)


def swim(name, a, sx, sy, w, flip, ph, deep):
    b = D.beast(name, w, ph)
    al = b[..., 3:] / 255
    g = b[..., :3].mean(-1, keepdims=True)
    v = np.linspace(1.15, .55, b.shape[0], dtype=np.float32)[:, None, None]
    c = (g * .7 + b[..., :3] * .3) * np.array((.42, .72, 1.05), np.float32) * v * (1 - deep) + np.array((8, 62, 178), np.float32) * deep * al
    im = np.asarray(Image.fromarray(np.clip(np.dstack([c, b[..., 3]]), 0, 255).astype(np.uint8), "RGBA").filter(Blur(1 + 3 * deep)), np.float32)
    D._paste(a, im, sx - b.shape[1] / 2, sy - b.shape[0] / 2, flip=flip)


def water(a, t):
    """물결 일렁임 + 햇살 + 떠다니는 알갱이"""
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    a = sample(a, (x + 3 * np.sin(y / 46 + t * 2.1) + .5) / W, (y + 2.4 * np.sin(x / 60 + t * 1.7) + .5) / H)
    an = np.arctan2(x - W * .62, y + 260)
    ray = np.clip(np.sin(an * 31 + t * .8) + np.sin(an * 47 - t * .6) - .5, 0, None) * np.clip(1 - y / (H * .95), 0, 1)
    a = a + ray[..., None] * np.array((7, 18, 24), np.float32)
    r = random.Random(7)
    im = Image.new("L", (W, H))
    d = D.ImageDraw.Draw(im)
    for k in range(90):
        z = (r.random() * 3 - t * .7) % 3 + .15
        px, py, e = W / 2 + (r.random() - .5) * 1500 / z, H / 2 + (r.random() - .5) * 1100 / z, min(5, 1.1 / z)
        d.ellipse((px - e, py - e, px + e, py + e), fill=int(min(130, 60 / z ** .4)))
    return a + np.asarray(im.filter(Blur(1.1)), np.float32)[..., None] * np.array((.5, .8, 1), np.float32)


def sea(t, i):
    u = t - DIVE
    a, _ = view("reef", u * .34, .22 * math.sin(t * .7), 0, .02 * math.sin(t * 1.4), .015 * math.sin(t * 1.9), .05 * math.sin(t * .9), 1.12, .02)
    for x0, v, y, w, at, deep in ((-.3, .22, .24, 340, .3, .72), (1.5, -.42, .46, 900, 2.0, .22)):
        if u > at:
            swim("모사사우루스", a, W * (x0 + v * (u - at)), H * y + 16 * math.sin(t * 1.4), w, v < 0, t * .8, deep)
    a = water(a, t)
    return a * min(1, .1 + u * 2.5)


EYE = D.EYE


def side(name, t):
    """옆모습 → 눈 속으로"""
    o = D.DINOS[name]
    k = fx.prog(t, SIDE, DIVE - SIDE)
    if o.get("swim"):
        a, _ = view("reef", .15 * t, .5 - .25 * t, 0, zoom=1.15)
        w, sx, sy = 860, W * (.30 + .13 * t), H * .46
        b = D.beast(name, w, t * .8)
        swim(name, a, sx, sy, w, False, t * .8, .12)
        a = water(a, t)
        ex, ey = sx - b.shape[1] / 2 + (b.shape[1] - w) / 2 + w * EYE[name][0], sy
        ey = sy - b.shape[0] / 2 + (b.shape[1] - w) / 2 + (b.shape[0] - (b.shape[1] - w)) * EYE[name][1]
    elif o.get("fly"):
        a, _ = view("ridge", .2 * t, .3 - .2 * t, 0, zoom=1.12)
        w, sx, sy = 820, W * (.40 + .06 * t), H * .45 + 16 * math.sin(t * 2)
        b = D.beast(name, w, t * .9)
        flyer(a, sx, sy, w, False, t * .9)
        p = (b.shape[1] - w) / 2
        ex, ey = sx - b.shape[1] / 2 + p + w * EYE[name][0], sy - b.shape[0] / 2 + p + (b.shape[0] - 2 * p) * EYE[name][1]
    else:
        fire = LAND[name][3]
        key = "lava" if fire else "jungle"
        X = .10 * t - .05
        a, _ = view(key, .25, X, 0, zoom=1.10)
        a = grade(a, key, fire)
        w = {"벨로시랩터": 620, "트리케라톱스": 760, "스테고사우루스": 760, "아르젠티노사우루스": 980}.get(name, 940)
        ph, sx, sy = t * o["step"] * 1.15, W * (.40 if w < 700 else .33 if w < 800 else .24) + W * .06 * t, H * .93
        b = D.beast(name, w, ph)
        body(a, name, b, sx, sy, w, fire)
        p = (b.shape[1] - w) / 2
        ex, ey = sx - b.shape[1] / 2 + p + w * EYE[name][0], sy - b.shape[0] + w * .055 + p + (b.shape[0] - 2 * p) * EYE[name][1]
    if k > 0:
        z = 22 ** (k * k)
        q = min(1, k * 2)
        cx, cy = W / 2 + (ex - W / 2) * q, H / 2 + (ey - H / 2) * q
        w2, h2 = W / z / 2, H / z / 2
        cx, cy = min(max(cx, w2), W - w2), min(max(cy, h2), H - h2)
        a = np.asarray(D._img(a).transform((W, H), Image.EXTENT, (cx - w2, cy - h2, cx + w2, cy + h2), Image.BICUBIC), np.float32) * (1 - max(0, k - .72) * 3.4)
    return a


def body(a, name, b, sx, sy, w, fire):
    al = b[..., 3:] / 255
    c = b[..., :3]
    g = c.mean(-1, keepdims=True)
    v = np.linspace(1.12, .58, b.shape[0], dtype=np.float32)[:, None, None]
    c = (g + (c - g) * .78) * v * np.array((1.02, .66, .48) if fire else (.74, .84, .76), np.float32)
    im = np.asarray(Image.fromarray(np.clip(np.dstack([c, b[..., 3]]), 0, 255).astype(np.uint8), "RGBA").filter(Blur(.8)), np.float32)
    shade(a, sx, sy, w * .42, w * .05, .7)
    shade(a, sx, sy, w * .22, w * .022, .5)
    D._paste(a, im, sx - b.shape[1] / 2, sy - b.shape[0] + w * .055)


def hunted(t):
    """포효: 숲에서 도망 → 돌아보니 나무 뒤로 티라노가 지나감 → 조용 → 옆에서 머리가 튀어나와 덮침 (글자는 나중에)"""
    n, tw = "티라노사우루스", 2 * math.pi
    thump = max(0, math.cos(t * 2.1 * tw)) ** 8
    q = (.002 + .010 * thump * min(1, t / 1.2)) if t < D.HUSH else .001 if t < D.NEAR else .011 if t < D.BITE else .024
    jx, jy = q * math.sin(t * 101), q * math.cos(t * 127)
    if t < D.LOOK:
        cut = t > .85
        key, u, ph = ("trail", "tunnel")[cut], t - .85 * cut, t * 2.9
        a, _ = view(key, u * 1.05, .06 * math.sin(ph * math.pi), 0, jx + .012 * math.sin(ph * math.pi), jy - .016 * abs(math.sin(ph * math.pi)), .03 * math.sin(ph * math.pi), 1.08, .05)
        a = grade(a, key, True)
        k = 1 - abs(t - .85) / .12
        if k > 0:
            a = a * (1 - .85 * k) + leaves(.85, t) * np.array((1.2, .6, .4), np.float32) * .85 * k
    else:
        u = t - D.LOOK
        yaw, pitch = jx + .010 * math.sin(t * 2), jy + .006 * math.sin(t * 3)
        dz = .25 - .10 * min(1, u)
        a, uv = view("jungle", dz, .05 * math.sin(t * 1.4), 0, yaw, pitch, .01 * math.sin(t * 2.2), 1.06)
        a = grade(a, "jungle", True)
        if t < D.HUSH:
            put(a, "jungle", n, -.75 + 3.5 * u / (D.HUSH - D.LOOK), 2.15, 2.6 * .62, False, t * 1.9, dz, fog=.05, dark=.80, zoom=1.06, yaw=yaw, pitch=pitch, uv=uv)
    k = 1 - abs(t - D.LOOK) / .14
    if k > 0:  # 홱 돌아봄
        m = int(150 * k) + 2
        a = np.asarray(D._img(a).resize((max(4, W // m), H), Image.BOX).resize((W, H), Image.BILINEAR), np.float32)
    if t >= D.NEAR:
        k = fx.ease_out(min(1, (t - D.NEAR) / .20))
        lunge = max(0, (t - D.BITE + .36) / .34) ** 2
        ro = min(1, (t - D.NEAR) / .3)
        w = min(4600, int(2700 * (.86 + .14 * k + .04 * math.sin(t * 9) + .95 * lunge)) // 8 * 8)
        b = D.beast(n, 1600, 1.05, ro)
        cut = b[:int(b.shape[0] * .74), int(b.shape[1] * .66):][:, ::-1]
        al = np.maximum(cut[..., 3:] / 255, .02)
        c = np.clip(cut[..., :3] / al, 0, 255)
        c = 112 * (c / 112) ** 1.25
        g = c.mean(-1, keepdims=True)
        yy, xx = np.mgrid[0:c.shape[0], 0:c.shape[1]].astype(np.float32)
        lit = np.clip(1.25 - .75 * yy / c.shape[0] - .35 * xx / c.shape[1], .25, 1.3)[..., None]
        c = (g + (c - g) * .8) * lit * np.array((1.06, .72, .54), np.float32) * (cut[..., 3:] / 255)
        im = Image.fromarray(np.clip(np.dstack([c, cut[..., 3]]), 0, 255).astype(np.uint8), "RGBA")
        z = w / 1600
        im = im.resize((int(im.width * z), int(im.height * z)), Image.BICUBIC)
        im = im.rotate(-7 * k + 5 * math.sin(t * 7) * (1 - min(1, lunge)), Image.BICUBIC, center=(im.width * .7, im.height * .5)).filter(Blur(.8 + 5 * (1 - k) + 2 * lunge))
        ex, ey = W * (1.05 - .86 * k + .10 * min(1.4, lunge) + jx * 2), H * .46 + jy * 2 * W + 34 * math.sin(t * 6)
        a = np.asarray(D._img(a).filter(Blur(3.2 * k)), np.float32) * (1 - .30 * k)  # 초점이 머리로
        D._paste(a, np.asarray(im, np.float32), ex - im.width * .12, ey - im.height * .46)
        y, x = np.mgrid[0:H, 0:W].astype(np.float32)  # 숨결에 공기가 일렁임
        dx, dy = x - ex, y - ey
        rr = np.sqrt(dx * dx + dy * dy) + 1
        o = np.sin(rr / 24 - t * 36) * np.exp(-((rr - 210) / 190) ** 2) * 6 * ro * (dx < 40)
        a = sample(a, (x + dx / rr * o + .5) / W, (y + dy / rr * o + .5) / H)
        rnd = random.Random(int(t * FPS) // 2)
        lay = Image.new("L", (W, H))
        d = D.ImageDraw.Draw(lay)
        for j in range(46):  # 침
            p, an = (t * 1.5 + j * .618) % 1, math.radians(150 + (j * j * 17 + j * 7) % 61)
            px, py, e = ex + w * .03 + math.cos(an) * 760 * p, ey + math.sin(an) * 620 * p + 130 * p * p, .8 + (j % 4) * (.6 + p)
            d.ellipse((px - e, py - e, px + e, py + e), fill=int(150 * ro * (1 - p)))
        a = a + np.asarray(lay.filter(Blur(1.4)), np.float32)[..., None] * np.array((.9, .72, .6), np.float32)
        if t > D.BITE - .12:
            k = fx.ease_in_out(min(1, (t - D.BITE + .12) / (D.DARK - D.BITE + .06)))
            fr = D._img(a * (1 - .5 * k))
            j = D._jaws(k, t)
            fr.paste(j, (0, 0), j)
            a = np.asarray(fr, np.float32)
    return a


def frame(name, i):
    t = i / FPS
    if name == "포효":
        return D._img(lens(hunted(t), i))
    if t < DIVE:
        a = side(name, t)
    else:
        o = D.DINOS[name]
        a = sky(t, i) if o.get("fly") else sea(t, i) if o.get("swim") else land(name, t, i)
    return D._img(lens(a, i))


def _job(a):
    return frame(*a).tobytes()


def film(name, ex):
    os.makedirs(OUT, exist_ok=True)
    p = subprocess.Popen([fx.FFMPEG, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-an", "-c:v", "libx264", "-preset", "slow", "-crf", "23", "-pix_fmt", "yuv420p",
                          os.path.join(OUT, name + ".mp4")], stdin=subprocess.PIPE)
    for b in ex.map(_job, [(name, i) for i in range(int(math.ceil(D.DARK * FPS)) if name == "포효" else int(END * FPS))], chunksize=4):
        p.stdin.write(b)
    p.stdin.close()
    p.wait()
    print(name, os.path.getsize(os.path.join(OUT, name + ".mp4")) // 1024, "KB", flush=True)


if __name__ == "__main__":
    with ProcessPoolExecutor(8) as ex:
        for n in sys.argv[2:] or [*D.DINOS, "포효"]:
            film(n, ex)
