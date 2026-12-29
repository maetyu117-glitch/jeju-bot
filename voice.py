"""뉴스 목소리. .env 에 TYPECAST_API_KEY 가 있으면 타입캐스트, 없거나 실패하면 맥 기본 음성.
TYPECAST_VOICE 에 목소리 이름이나 번호(tc_…)를 적으면 그 목소리를 씀. 키는 로그·대화에 남기지 않음."""
import io
import logging
import os
import subprocess
import tempfile
import wave

import httpx
import numpy as np

import fx

log = logging.getLogger("jejubot")
SR = 44100
API, MODEL = "https://api.typecast.ai", "ssfm-v30"
_pick = {}


def _wav(data):
    with wave.open(io.BytesIO(data)) as f:
        n, ch, w = f.getframerate(), f.getnchannels(), f.getsampwidth()
        raw = f.readframes(f.getnframes())
    if w != 2:
        raise ValueError(f"wav {w * 8}bit")
    s = np.frombuffer(raw, np.int16).astype(np.float32) / 32767
    if ch > 1:
        s = s.reshape(-1, ch).mean(1)
    if n != SR:
        s = np.interp(np.arange(int(len(s) * SR / n)) * n / SR, np.arange(len(s)), s).astype(np.float32)
    if len(s) < SR * .3:
        raise ValueError("too short")
    return s


def mac(text):
    with tempfile.TemporaryDirectory() as td:
        a, w = os.path.join(td, "a.aiff"), os.path.join(td, "a.wav")
        try:
            subprocess.run(["/usr/bin/say", "-v", "Yuna", "-r", "190", "-o", a, "--", text], check=True, timeout=60, capture_output=True)
            subprocess.run([fx.FFMPEG, "-y", "-loglevel", "error", "-i", a, "-ac", "1", "-ar", str(SR), w], check=True, timeout=60)
            with open(w, "rb") as f:
                return _wav(f.read())
        except Exception as e:
            log.warning("mac voice failed: %r", e)
            return None


def choose(voices, want=""):
    """원하는 이름·번호 → 없으면 뉴스·아나운서용 여자 목소리 → 아무 여자 목소리."""
    ok = [v for v in voices if any(m.get("version") == MODEL for m in v.get("models", []))]
    want = want.strip().lower()
    if want:
        for v in ok:
            if want in (v["voice_id"].lower(), *(str(x).lower() for x in (v.get("voice_name") or {}).values())):
                return v
        log.warning("typecast: 정한 목소리를 못 찾아 다른 목소리를 씀")

    def score(v):
        use = " ".join(v.get("use_cases") or []).lower()
        return (("news" in use) * 8 + ("announce" in use) * 8 + ("narrat" in use or "documentary" in use) * 3 + ("educat" in use) * 2
                + (v.get("age") in ("young_adult", "middle_age")))
    women = [v for v in ok if v.get("gender") == "female"]
    return max(women or ok, key=score) if ok else None


def typecast(lines, key):
    want = os.environ.get("TYPECAST_VOICE", "")
    with httpx.Client(base_url=API, headers={"X-API-KEY": key}, timeout=60) as c:
        if want not in _pick:
            r = c.get("/v3/voices", params={"model": MODEL})
            r.raise_for_status()
            v = choose(r.json(), want)
            if not v:
                raise ValueError("no voice")
            _pick[want] = v["voice_id"]
            log.info("typecast voice %s %s", v["voice_id"], (v.get("voice_name") or {}).get("kor"))
        out = []
        for s in lines:  # 무료 요금제는 동시에 2개까지라 한 줄씩
            r = c.post("/v1/text-to-speech", json={
                "voice_id": _pick[want], "text": s[:2000], "model": MODEL, "language": "kor",
                "prompt": {"emotion_type": "preset", "emotion_preset": "normal", "emotion_intensity": 1.0},
                "output": {"audio_format": "wav", "audio_tempo": 1.05}})
            r.raise_for_status()
            out.append(_wav(r.content))
        return out


def read(lines):
    """→ (소리들, 타입캐스트를 썼는지). 한 줄이라도 실패하면 전부 맥 음성으로 (목소리가 섞이지 않게)."""
    lines = [s.replace(",", "") for s in lines]
    key = os.environ.get("TYPECAST_API_KEY", "").strip()
    if key:
        try:
            return typecast(lines, key), True
        except httpx.HTTPStatusError as e:
            log.warning("typecast failed: HTTP %s", e.response.status_code)  # 401 키 틀림 · 402 크레딧 부족 · 429 너무 많음
        except Exception as e:
            log.warning("typecast failed: %s", type(e).__name__)
    return [mac(s) for s in lines], False
