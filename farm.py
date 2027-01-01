"""게임 영상 공장: 영상을 따로 켜 둔 일꾼 프로그램들이 나눠 만듦.
한 프로그램 안에서는 여러 명이 동시에 게임해도 코어 하나만 쓰게 돼서(파이썬 한계) 줄이 밀림 → 코어 수만큼 일꾼을 둠."""
import atexit
import importlib
import logging
import os
import pickle
import queue
import struct
import subprocess
import sys
import threading

log = logging.getLogger("jejubot")
HERE = os.path.dirname(os.path.abspath(__file__))
N = max(2, min(6, os.cpu_count() or 2))
LIMIT = 150          # 이보다 오래 걸리면 일꾼이 멈춘 것으로 보고 새로 켬
WARM = ("fx_thunder", "fx_pearl", "fx_bac", "fx_slot", "fx_dt")
LONG = {("fx_thunder", "freespin_video"), ("fx_pearl", "video")}   # 오래 걸리는 영상은 N개까지만 → 나머지 한 자리는 바카라 같은 짧은 게임 몫
_idle, _lock, _all, _long = queue.LifoQueue(), threading.Lock(), [], threading.BoundedSemaphore(N)


def _write(f, obj):
    b = pickle.dumps(obj, protocol=4)
    f.write(struct.pack(">Q", len(b)) + b)
    f.flush()


def _read(f):
    h = f.read(8)
    if len(h) < 8:
        raise EOFError("일꾼이 꺼짐")
    return pickle.loads(f.read(struct.unpack(">Q", h)[0]))


def _spawn():
    p = subprocess.Popen([sys.executable, os.path.abspath(__file__)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, cwd=HERE)
    _all.append(p)
    return p


def start():
    """일꾼을 미리 켜 둠 (한 번만)"""
    with _lock:
        if not _all:
            for _ in range(N + 1):
                _idle.put(_spawn())


def _stop():
    for p in _all:
        try:
            p.kill()
        except OSError:
            pass


atexit.register(_stop)


def run(mod, fn, *args, **kw):
    """mod.fn(*args) 을 빈 일꾼에게 맡기고 결과 영상을 받음. 일꾼이 안 되면 여기서 직접 만듦. (to_thread 안에서 부름)"""
    start()
    if (mod, fn) in LONG:
        with _long:
            return _run(mod, fn, args, kw)
    return _run(mod, fn, args, kw)


def _run(mod, fn, args, kw):
    p = _idle.get()
    timer = threading.Timer(LIMIT, p.kill)
    timer.start()
    try:
        _write(p.stdin, (mod, fn, args, kw))
        ok, data, reveal = _read(p.stdout)
    except Exception as e:
        log.warning("video worker died: %r", e)
        p.kill()
        p.wait()
        _all.remove(p)
        p = _spawn()
        ok, data, reveal = False, "worker died", 0
    finally:
        timer.cancel()
        _idle.put(p)
    if not ok:
        log.warning("video worker failed %s.%s: %s", mod, fn, data)
        return getattr(importlib.import_module(mod), fn)(*args, **kw)
    import fx_bac
    v = fx_bac.Video(data)
    v.reveal = reveal
    return v


def _main():
    inp, out = sys.stdin.buffer, os.fdopen(os.dup(1), "wb")
    os.dup2(2, 1)   # 일하는 동안 찍히는 글이 결과에 섞이지 않게
    for m in WARM:
        try:
            importlib.import_module(m)
        except Exception:
            pass
    while True:
        try:
            mod, fn, args, kw = _read(inp)
        except EOFError:
            return
        try:
            v = getattr(importlib.import_module(mod), fn)(*args, **kw)
            r = (True, bytes(v), getattr(v, "reveal", 0.0))
        except Exception as e:
            r = (False, repr(e), 0.0)
        _write(out, r)


if __name__ == "__main__":
    _main()
