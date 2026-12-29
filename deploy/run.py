"""깃허브에서 봇 돌리기 (이어 달리기).

1. 새 실행은 준비를 다 끝낸 뒤 자료 저장소에 ready-<번호> 표시를 올리고 기다린다.
2. 돌던 실행은 그 표시를 보면 게임이 쉬는 틈에 봇을 끄고, 마지막 자료와 함께 released 를 올린다.
3. 새 실행이 자료를 받아 자기 번호(lease.json)를 올리는 데 성공하면 봇을 켠다.
번호를 가진 실행만 저장할 수 있어서(force-with-lease) 둘이 동시에 켜지거나 옛 자료가 새 자료를 덮지 않는다.
비밀값은 Secrets 로만 받고, 봇 기록은 공개되는 실행 화면에 내보내지 않는다."""
import base64, datetime as dt, glob, hashlib, json, os, shutil, signal, sqlite3, subprocess, sys, tempfile, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB, LOG = os.path.join(ROOT, "jeju.db"), os.path.expanduser("~/Library/Logs/jeju-bot.log")
ENV = lambda k, d: int(os.environ.get(k) or d)
NEXT, HARD = ENV("NEXT_SECONDS", 14400), ENV("HARD_SECONDS", 20700)  # 다음 실행 부르기 / 아무도 안 와도 끄기
GRACE, EVERY, LOOK, POLL = ENV("GRACE_SECONDS", 300), ENV("SAVE_SECONDS", 60), ENV("LOOK_SECONDS", 10), ENV("POLL_SECONDS", 2)
WAIT, CLAIM = ENV("WAIT_SECONDS", 2400), ENV("CLAIM_SECONDS", 60)
ME, REPO = ENV("GITHUB_RUN_ID", 1), os.environ.get("GITHUB_REPOSITORY", "")
T0 = time.time()
stop = False
sha = last = None  # 내가 아는 자료 저장소의 마지막 번호 / 마지막으로 저장한 내용


def say(s):
    print(dt.datetime.now().strftime("%H:%M:%S"), s, flush=True)


def on_signal(*_):
    global stop
    stop = True


def run(*a, t=60):
    try:
        r = subprocess.run(a, capture_output=True, text=True, timeout=t)
        return r.returncode == 0, r.stdout.strip()
    except (subprocess.TimeoutExpired, OSError):
        return False, ""


def git(*a, t=60):
    return run("git", "-C", DATA, *a, t=t)


def refs():
    """자료 저장소의 (main 번호, 준비된 실행들). 못 읽으면 (None, [])."""
    ok, out = git("ls-remote", "origin", "refs/heads/*", t=20)
    d = {b.split("refs/heads/")[1]: a for a, b in (x.split("\t") for x in out.splitlines())} if ok else {}
    return d.get("main"), sorted((int(k[6:]) for k in d if k.startswith("ready-") and k[6:].isdigit()), reverse=True)


def alive(rid):
    """그 실행이 아직 돌고 있나. 확인이 안 되면 돌고 있다고 봄 (둘이 켜지는 것보다 기다리는 게 안전)."""
    ok, out = run("gh", "api", f"repos/{REPO}/actions/runs/{rid}", "--jq", ".status", t=20)
    return not ok or out != "completed"


def going():
    """이 봇의 끝나지 않은 다른 실행 번호들. 확인이 안 되면 None."""
    ok, out = run("gh", "api", f"repos/{REPO}/actions/workflows/bot.yml/runs?per_page=30", "--jq", '.workflow_runs[]|select(.status == "in_progress" or (.status != "completed" and now - (.created_at|fromdate) < 1800))|.id', t=20)  # 30분 넘게 줄만 선 것은 고장 난 것으로 봄
    return [int(x) for x in out.split() if int(x) != ME] if ok else None


def setup():
    key = os.path.join(TMP, "key")
    with open(os.open(key, os.O_WRONLY | os.O_CREAT, 0o600), "wb") as f:
        f.write(base64.b64decode(os.environ["DATA_DEPLOY_KEY"]))
    os.environ["GIT_SSH_COMMAND"] = f"ssh -i {key} -o IdentitiesOnly=yes -o StrictHostKeyChecking=accept-new -o ConnectTimeout=15"
    with open(os.open(os.path.join(ROOT, ".env"), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f:
        f.write(os.environ["DOTENV"] + "\n")
    os.makedirs(DATA)
    git("init", "-q", "-b", "main")
    git("remote", "add", "origin", f"git@github.com:{os.environ['DATA_REPO']}.git")
    git("config", "user.name", "bot")
    git("config", "user.email", "bot@users.noreply.github.com")
    for k in ("DOTENV", "DATA_DEPLOY_KEY", "DATA_REPO"):
        os.environ.pop(k, None)


def pull():
    """최신 자료를 받고 번호표를 돌려줌. 실패하면 None."""
    global sha
    if not git("fetch", "-q", "--depth", "1", "origin", "main")[0] or not git("reset", "-q", "--hard", "FETCH_HEAD")[0]:
        return None
    sha = git("rev-parse", "HEAD")[1]
    try:
        with open(os.path.join(DATA, "lease.json")) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {"run": 0, "released": False}  # 번호표가 없던 예전 방식


def push(released=False):
    """내 번호로 자료를 올림. 그 사이 다른 실행이 넘겨받았으면 'lost'."""
    global sha
    with open(os.path.join(DATA, "lease.json"), "w") as f:
        json.dump({"run": ME, "released": released}, f)
    git("add", "-A")
    git("commit", "-q", "--amend", "--allow-empty", "-m", f"data {dt.datetime.now():%m-%d %H:%M}")
    new = git("rev-parse", "HEAD")[1]
    if not git("push", "-q", f"--force-with-lease=main:{sha}", "origin", "HEAD:refs/heads/main")[0]:
        now = refs()[0]
        if now != new:  # 올라간 게 내 것이 아님
            return "lost" if now and now != sha else False
    sha = new
    return True


def claim():
    """자료가 온전한지 보고 번호를 차지함."""
    src = os.path.join(DATA, "jeju.db")
    if not os.path.exists(src) or sqlite3.connect(src).execute("PRAGMA integrity_check").fetchone()[0] != "ok":
        say("자료가 없거나 깨져 있어 봇을 켜지 않음")
        sys.exit(1)
    if push() is not True:
        return False
    shutil.copy(src, DB)
    return True


def gone(owner):
    """자리를 가진 실행이 끝났나."""
    if owner:
        return not alive(owner)
    g = going()
    return g is not None and not any(x < ME for x in g)


def standby():
    """차례가 올 때까지 기다림. → True 면 봇을 켜도 됨."""
    lease = None
    for i in range(5):
        lease = pull()
        if lease:
            break
        time.sleep(3 * (i + 1))
    if not lease:
        say("자료 저장소에 연결하지 못함")
        sys.exit(1)
    mine, seen, checked = f"HEAD:refs/heads/ready-{ME}", sha, 0
    raised = git("push", "-qf", "origin", mine)[0]
    say("준비 끝, 차례를 기다림")
    try:
        while not stop and time.time() - T0 < WAIT:
            if lease["run"] > ME:
                say("더 새로운 실행이 맡고 있어 물러남")
                return False
            owner, dead = lease["run"], False
            if not lease["released"] and time.time() - checked > (20 if owner else 5):
                dead, checked = gone(owner), time.time()
            if lease["released"] or dead:
                new = pull()  # 끝나기 직전에 올린 자료까지 다시 받음
                if new:
                    lease, seen = new, sha
                    if (new["released"] or (dead and new["run"] == owner)) and claim():  # 그 사이 주인이 바뀌었으면 계속 기다림
                        return True
            time.sleep(POLL)
            raised = raised or git("push", "-qf", "origin", mine)[0]
            now = refs()[0]
            if now and now != seen:
                new = pull()
                if new:
                    lease, seen = new, sha
        return False
    finally:
        git("push", "-q", "origin", f":refs/heads/ready-{ME}", t=15)


def save(released=False, force=False):
    """바뀐 게 있을 때만 저장. 기록 하나를 계속 덮어쓰고, 날짜별 사본은 7일 치만 둠. → True / False / 'lost'"""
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
        if h == last and not force:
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
        r = push(released)
        if r is True:
            last = h
        else:
            say("다른 실행이 넘겨받음" if r else "저장 실패, 다시 시도")
        return r
    except Exception as e:
        say(f"저장 오류 {type(e).__name__}, 다시 시도")
        return False


def busy():
    """진행 중인 판이 있으면 True."""
    try:
        c = sqlite3.connect(DB, timeout=5)
        r = c.execute("SELECT 1 FROM kv WHERE k LIKE 'bj:%' OR k LIKE 'reveal:%' OR k LIKE 'fight:%' OR (k LIKE 'ox:%' AND v LIKE '%\"phase\": \"ask\"%')").fetchone()
        c.close()
        return bool(r)
    except sqlite3.Error:
        return False


def start():
    os.makedirs(os.path.dirname(LOG), exist_ok=True)
    env = {k: v for k, v in os.environ.items() if k not in ("GH_TOKEN", "GIT_SSH_COMMAND")}
    return subprocess.Popen([sys.executable, "-u", "bot.py"], cwd=ROOT, env=env, stdout=open(LOG, "a"), stderr=subprocess.STDOUT)


def halt(bot):
    if bot.poll() is None:
        bot.terminate()
        try:
            bot.wait(4 if stop else 25)  # 취소되면 10초 안에 저장까지 끝내야 함
        except subprocess.TimeoutExpired:
            bot.kill()
            bot.wait()


def hand_over(bot):
    """봇을 끄고 자료를 넘김. 받아 가는 실행이 없으면 False (봇은 꺼진 상태)."""
    halt(bot)
    for _ in range(6):
        r = save(released=True, force=True)
        if r == "lost":
            return True
        if r:
            break
        time.sleep(2)
    else:
        return False
    say("봇 끔, 자료 넘김")
    t = time.time()
    while not stop and time.time() - t < CLAIM:
        time.sleep(POLL)
        now = refs()[0]
        if now and now != sha:
            say("다음 실행이 넘겨받음")
            return True
    return False


def main():
    signal.signal(signal.SIGTERM, on_signal)
    signal.signal(signal.SIGINT, on_signal)
    setup()
    if not standby():
        return 0
    bot, tries, called, ready_at = start(), 0, 0, 0
    say("봇 켬")
    saved = looked = time.time()
    while not stop:
        time.sleep(1)
        now, age = time.time(), time.time() - T0
        if bot.poll() is not None:
            tries += 1
            say(f"봇이 꺼져서 다시 켬 ({tries}번째, 코드 {bot.returncode})")
            time.sleep(min(60, 5 * tries))
            if stop:
                break
            bot = start()
        if now - saved >= EVERY:
            if save() == "lost":
                halt(bot)
                return 0
            saved = now
        if age >= HARD:
            break
        if now - looked >= LOOK:
            looked = now
            nxt = [r for r in refs()[1] if r > ME and alive(r)]
            ready_at = (ready_at or now) if nxt else 0
            if nxt and (not busy() or now - ready_at >= GRACE):
                if hand_over(bot):
                    return 0
                if stop:
                    break
                if push() == "lost":  # 아무도 안 받아 갔으니 다시 맡음
                    return 0
                say("받아 가는 실행이 없어 다시 켬")
                bot, ready_at = start(), 0
            elif not nxt and age >= NEXT and now - called >= 120:
                called, g = now, going()
                if g is not None and not any(x > ME for x in g):  # 이미 오고 있는 실행이 없을 때만
                    if run("gh", "workflow", "run", "bot.yml", "-R", REPO, "--ref", os.environ.get("GITHUB_REF_NAME") or "main")[0]:
                        say("다음 실행을 부름")
    halt(bot)
    for _ in range(6):
        r = save(released=True, force=True)
        if r:
            break
        time.sleep(1)
    say("봇 끔, 마지막 저장 " + ("완료" if r is True else "넘어감" if r else "실패"))
    return 0 if r else 1


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as TMP:
        DATA = os.path.join(TMP, "data")
        code = main()
    sys.exit(code)
