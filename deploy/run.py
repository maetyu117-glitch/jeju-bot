"""깃허브에서 봇 돌리기: 자료 받기 → 봇 켜기 → 1분마다 저장 → 약 5시간 45분 뒤 게임이 쉬는 틈에 끄고 마지막 저장.
비밀값은 저장소 Secrets 로만 받고, 봇 기록은 공개되는 실행 화면에 내보내지 않음."""
import base64, datetime as dt, glob, hashlib, os, shutil, signal, sqlite3, subprocess, sys, tempfile, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB, LOG = os.path.join(ROOT, "jeju.db"), os.path.expanduser("~/Library/Logs/jeju-bot.log")
RUN, GRACE, EVERY = int(os.environ.get("RUN_SECONDS") or 20700), 300, 60
stop = False


def say(s):
    print(dt.datetime.now().strftime("%H:%M:%S"), s, flush=True)


def on_signal(*_):
    global stop
    stop = True


def git(*a):
    return subprocess.run(["git", "-C", DATA, *a], capture_output=True, timeout=60).returncode == 0


def fetch():
    """비공개 자료 저장소를 받음. DB 가 없거나 깨졌으면 빈 상태로 시작하지 않고 멈춤."""
    key = os.path.join(TMP, "key")
    with open(os.open(key, os.O_WRONLY | os.O_CREAT, 0o600), "wb") as f:
        f.write(base64.b64decode(os.environ["DATA_DEPLOY_KEY"]))
    os.environ["GIT_SSH_COMMAND"] = f"ssh -i {key} -o IdentitiesOnly=yes -o StrictHostKeyChecking=accept-new -o ConnectTimeout=20"
    for i in range(5):
        shutil.rmtree(DATA, ignore_errors=True)
        if subprocess.run(["git", "clone", "-q", "--depth", "1", f"git@github.com:{os.environ['DATA_REPO']}.git", DATA], capture_output=True).returncode == 0:
            break
        time.sleep(5 * (i + 1))
    src = os.path.join(DATA, "jeju.db")
    if not os.path.exists(src):
        sys.exit("자료를 받지 못해 봇을 켜지 않음")
    if sqlite3.connect(src).execute("PRAGMA integrity_check").fetchone()[0] != "ok":
        sys.exit("자료가 깨져 있어 봇을 켜지 않음")
    shutil.copy(src, DB)
    git("config", "user.name", "bot")
    git("config", "user.email", "bot@users.noreply.github.com")


last = None


def save():
    """바뀐 게 있을 때만 저장. 자료 저장소가 커지지 않게 기록 하나를 계속 덮어쓰고, 날짜별 사본은 7일 치만 둠."""
    global last
    try:
        tmp = os.path.join(TMP, "snap.db")
        if os.path.exists(tmp):
            os.remove(tmp)
        a, b = sqlite3.connect(DB, timeout=20), sqlite3.connect(tmp)
        a.backup(b)
        a.close(), b.close()
        with open(tmp, "rb") as f:
            h = hashlib.md5(f.read()).hexdigest() + str(os.path.getsize(LOG) if os.path.exists(LOG) else 0)
        if h == last:
            return True
        shutil.copy(tmp, os.path.join(DATA, "jeju.db"))
        os.makedirs(os.path.join(DATA, "backup"), exist_ok=True)
        day = os.path.join(DATA, "backup", f"{dt.date.today()}.db")
        if not os.path.exists(day):
            shutil.copy(tmp, day)
            for old in sorted(glob.glob(os.path.join(DATA, "backup", "*.db")))[:-7]:
                os.remove(old)
        if os.path.exists(LOG):
            with open(LOG, errors="ignore") as f, open(os.path.join(DATA, "last_run.log"), "w") as g:
                g.writelines(f.readlines()[-2000:])
        git("add", "-A")
        git("commit", "-q", "--amend", "-m", f"data {dt.datetime.now():%m-%d %H:%M}")
        if git("push", "-q", "--force", "origin", "HEAD"):
            last = h
            say("저장")
            return True
        say("저장 실패, 1분 뒤 다시")
    except Exception as e:
        say(f"저장 오류 {type(e).__name__}, 1분 뒤 다시")
    return False


def busy():
    """진행 중인 판이 있으면 True."""
    try:
        c = sqlite3.connect(DB, timeout=5)
        r = c.execute("SELECT 1 FROM kv WHERE k LIKE 'bj:%' OR k LIKE 'reveal:%'").fetchone()
        c.close()
        return bool(r)
    except sqlite3.Error:
        return False


def start():
    os.makedirs(os.path.dirname(LOG), exist_ok=True)
    return subprocess.Popen([sys.executable, "-u", "bot.py"], cwd=ROOT, stdout=open(LOG, "a"), stderr=subprocess.STDOUT)


def main():
    signal.signal(signal.SIGTERM, on_signal)
    signal.signal(signal.SIGINT, on_signal)
    with open(os.open(os.path.join(ROOT, ".env"), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f:
        f.write(os.environ["DOTENV"] + "\n")
    fetch()
    env_secret = [os.environ.pop(k, None) for k in ("DOTENV", "DATA_DEPLOY_KEY")]  # 봇에는 .env 로만 전달
    del env_secret
    t0 = saved = time.time()
    bot, tries = start(), 0
    say("봇 켬")
    while not stop:
        time.sleep(1)
        now = time.time()
        if bot.poll() is not None:
            tries += 1
            say(f"봇이 꺼져서 다시 켬 ({tries}번째, 코드 {bot.returncode})")
            save()
            time.sleep(min(60, 5 * tries))
            if stop:
                break
            bot = start()
        if now - saved >= EVERY:
            save()
            saved = time.time()
        if now - t0 >= RUN and (not busy() or now - t0 >= RUN + GRACE):
            break
    if bot.poll() is None:
        bot.terminate()
        try:
            bot.wait(4 if stop else 25)  # 취소되면 10초 안에 저장까지 끝내야 함
        except subprocess.TimeoutExpired:
            bot.kill()
            bot.wait()
    ok = any(save() or time.sleep(3) for _ in range(6))
    say("봇 끔, 마지막 저장 " + ("완료" if ok else "실패"))
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as TMP:
        DATA = os.path.join(TMP, "data")
        main()
