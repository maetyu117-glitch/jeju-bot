"""탈것 1인칭 영상 만들기: 내 물건 사진 → 실제로 타며 찍은 영상.

쓰는 법: python assets/make_ride_film.py <원본 영상 폴더> [이름…]
원본(위키미디어, 출처는 assets/shop/credits.json 의 '탈것 …')은 저장소에 넣지 않음.
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import fx  # noqa: E402
from fx_park import H, W  # noqa: E402

FPS, INTRO, FADE = 20, 1.5, .3
SRC = {"moto": "moto.webm", "snow": "snow.webm", "yacht": "yacht.webm", "plane": "plane.webm", "jet": "jet.webm", "heli": "heli.webm"}
WARM = "eq=contrast=1.14:saturation=1.45:brightness=-.02,colorbalance=rs=.05:bs=-.05"
COOL = "eq=contrast=1.16:saturation=1.3,colorbalance=rs=-.03:bs=.06"
ROAD = "eq=contrast=1.06:saturation=1.25"
SEA = "eq=contrast=1.04:saturation=1.15"
# (원본, 시작 초, 나올 길이 초, 빠르기, 가로로 자를 자리 0~1, 색)
FILMS = {
    "할리데이비슨": [("moto", 48, 4.2, 2.4, .5, WARM), ("snow", .5, 4.4, 1.7, .5, ROAD)],
    "두카티": [("snow", 18, 4.4, 2.4, .5, ROAD), ("moto", 61, 4.2, 2.8, .5, WARM)],
    "가와사키": [("moto", 65, 4.0, 3.0, .5, COOL), ("snow", 57, 4.6, 2.6, .5, ROAD)],
    "아구스타": [("snow", 70.5, 4.4, 2.6, .5, ROAD), ("moto", 97, 4.2, 3.0, .5, WARM)],
    "브로슈페리어": [("moto", 9, 4.2, 2.6, .5, WARM), ("snow", 38, 4.4, 2.0, .5, ROAD)],
    "요트": [("yacht", 68.8, 3.6, 2.0, .3, SEA), ("yacht", 102, 3.2, 1.6, .5, SEA), ("yacht", 126, 2.8, 2.5, .5, SEA)],
    "비행기": [("plane", 73.6, 5.0, 2.5, .3, "eq=gamma=1.2:saturation=1.3"), ("plane", 92.6, 3.6, 2.2, .5, "eq=gamma=1.15:saturation=1.3")],
    "헬기": [("heli", 8.9, 7.2, .8, .5, SEA)],
    "전투기": [("jet", 14, 1.8, 3.0, .3, SEA), ("jet", 150, 2.8, 2.4, .3, SEA), ("jet", 551, 5.0, 5.2, .3, SEA)],
}


def film(name, src):
    cmd, g = [fx.FFMPEG, "-y", "-loglevel", "error", "-i", os.path.join(HERE, "shop", name + ".jpg")], []
    n = round((INTRO + FADE) * FPS)
    # 물건 사진: 흐린 배경 위에 통째로, 천천히 다가가다 마지막에 확 빨려 듦
    g.append(f"[0]split[a][b];[a]scale={W*2}:{H*2}:force_original_aspect_ratio=increase,crop={W*2}:{H*2},gblur=40,eq=brightness=-.18[bg];"
             f"[b]scale={W*2}:{H*2}:force_original_aspect_ratio=decrease[ph];[bg][ph]overlay=(W-w)/2:(H-h)/2,"
             f"zoompan=z='1+.05*on/{n}+1.1*pow(max(0,(on-{n*.68:.1f})/{n*.32:.1f}),3)':x='(iw-iw/zoom)*.52':y='(ih-ih/zoom)*.45':d={n}:s={W}x{H}:fps={FPS},setsar=1,format=yuv420p,settb=AVTB[v0]")
    last, off = "v0", INTRO
    for i, (k, at, out, sp, cx, eq) in enumerate(FILMS[name], 1):
        cmd += ["-ss", str(at), "-t", str((out + FADE) * sp + .4), "-i", os.path.join(src, SRC[k])]
        blur = "tmix=frames=2," if sp >= 1.7 else ""
        g.append(f"[{i}]setpts=(PTS-STARTPTS)/{sp},{blur}fps={FPS},crop=ih*{W}/{H}:ih:(iw-ow)*{cx}:0,scale={W}:{H}:flags=lanczos,{eq},"
                 f"vignette=PI/6,trim=duration={out + FADE},setpts=PTS-STARTPTS,fps={FPS},setsar=1,format=yuv420p,settb=AVTB[v{i}]")
        g.append(f"[{last}][v{i}]xfade=transition={'fadewhite' if i == 1 else 'fade'}:duration={FADE}:offset={off:.3f}[x{i}]")
        last, off = f"x{i}", off + out
    os.makedirs(os.path.join(HERE, "shop", "ride"), exist_ok=True)
    to = os.path.join(HERE, "shop", "ride", name + ".mp4")
    subprocess.run(cmd + ["-filter_complex", ";".join(g), "-map", f"[{last}]", "-an", "-r", str(FPS), "-c:v", "libx264", "-preset", "slow", "-crf", "24",
                          "-pix_fmt", "yuv420p", "-movflags", "+faststart", to], check=True)
    print(name, round(os.path.getsize(to) / 1e6, 1), "MB", flush=True)


if __name__ == "__main__":
    for nm in sys.argv[2:] or FILMS:
        film(nm, sys.argv[1])
