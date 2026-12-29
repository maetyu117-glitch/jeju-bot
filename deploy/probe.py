"""깃허브 컴퓨터에서 그림·소리·영상이 제대로 나오는지 시험 (텔레그램에는 아무것도 안 보냄). 가짜 자료만 씀."""
import os, subprocess, sys, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
OUT = os.path.join(ROOT, "probe_out"); os.makedirs(OUT, exist_ok=True)
import fx, fx_misc, fx_power, voice

def run(name, f, ext="mp4"):
    t = time.time()
    try:
        v = f()
        if isinstance(v, bytes):
            open(os.path.join(OUT, f"{name}.{ext}"), "wb").write(v)
        print(f"OK  {name} {time.time() - t:.1f}초 {len(v) if v is not None else '없음'}", flush=True)
    except Exception as e:
        print(f"!!! {name} {time.time() - t:.1f}초 {e!r}", flush=True)

rows = [["가나다", "123회"], ["라마바", "98회"], ["사아자", "77회"]]
print("ffmpeg", fx.FFMPEG, "· 글꼴", os.path.exists(fx.KO), os.path.exists(fx.SERIF), os.path.exists(fx.SANS))
run("podium3d", lambda: fx_misc._podium3d("오늘의 채팅왕", rows))
run("podium2d", lambda: fx_misc._podium2d("오늘의 채팅왕", rows))
import fx_fight
run("fight_poster", lambda: fx_fight.poster("돌하르방", "우도 땅콩"), "jpg")
for k, (w, e) in enumerate(((0, "KO"), (1, "SUB"), (0, "DEC"))):
    run(f"fight_{e}", lambda: fx_fight.video("한라산 불주먹", "성산포 회오리", w, e, k))
run("power", lambda: fx_power.video("시험이", "상대방"))
run("money", lambda: fx_misc.money("시험", 100000000, "제주유흥도감"))
print("Yuna", [l for l in subprocess.run(["say", "-v", "?"], capture_output=True, text=True).stdout.splitlines() if "ko_KR" in l])
s = voice.mac("안녕하세요. 제주 아홉 시 뉴스입니다.")
print("음성", None if s is None else f"{len(s) / voice.SR:.1f}초")
