# -*- coding: utf-8 -*-
"""「注目銘柄」タブの「今の値に更新」ボタンの受け口(本人の依頼 2026-12-28)。PCのタスク \\StockAutomation\\attention-now が
平日の場中に1分おきに C:\\Users\\yt\\automation\\kabulog-live(sparse の専用クローン)で動かす。

1. git ls-remote で main が進んだかだけを見る(進んでいなければすぐ終わる。GitHub API の回数制限を使わない)。
2. 進んでいれば pull し、docs/data_groups/attention_refresh.json(ボタンが書く)の requested が、前に処理した時刻より新しければ
   fetch_attention_now.py で現在値を取り、attention_now.json をコミット・push する。
Yahoo!ファイナンスは短時間に取りすぎると全ページが500になる(2026-12-28、5分で約160回で起きた)ので、前の取得から90秒は空ける。
GitHub Actions で動かさないのは、ワークフローを足す権限が無いのと、米国のサーバーから日本版 Yahoo を取れるか分からないため。
"""
import json
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

BASE = Path(__file__).parent
REQ = BASE / "docs" / "data_groups" / "attention_refresh.json"
OUT = "docs/data_groups/attention_now.json"
STATE = Path.home() / "automation" / "logs" / "attention_now_state.json"
LOG = Path.home() / "automation" / "logs" / "attention-now.log"
JST = timezone(timedelta(hours=9))
LOCK = Path.home() / "automation" / "logs" / "attention_now.lock"
GAP = 90          # 前の取得から空ける秒数
STALE = 600       # これより古い依頼は捨てる(PCが寝ていた等)


def log(msg):
    line = f"{datetime.now(JST):%Y-%m-%d %H:%M:%S} {msg}"
    print(line, flush=True)
    with LOG.open("a", encoding="utf-8") as f:
        f.write(line + "\n")


def git(*a, check=True):
    r = subprocess.run(["git", *a], cwd=BASE, capture_output=True, text=True, encoding="utf-8", timeout=120,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if check and r.returncode:
        raise RuntimeError(f"git {' '.join(a)}: {r.stderr.strip()}")
    return r.stdout.strip()


def main():
    try:
        st = json.loads(STATE.read_text(encoding="utf-8"))
    except Exception:                                       # noqa: BLE001
        st = {}
    remote = git("ls-remote", "origin", "refs/heads/main").split()[0]
    if remote == st.get("seen") and not st.get("pending"):
        return 0
    git("pull", "--rebase", "--autostash", "-q", check=False)
    st["seen"] = remote
    try:
        req = json.loads(REQ.read_text(encoding="utf-8")).get("requested", "")
    except Exception:                                       # noqa: BLE001
        req = ""
    now = datetime.now(timezone.utc)
    if not req or req <= st.get("done", ""):
        st.pop("pending", None)
        STATE.write_text(json.dumps(st), encoding="utf-8")
        return 0
    age = (now - datetime.fromisoformat(req.replace("Z", "+00:00"))).total_seconds()
    if age > STALE:
        log(f"古い依頼を捨てた {req}")
        st["done"], st["pending"] = req, False
        STATE.write_text(json.dumps(st), encoding="utf-8")
        return 0
    return fetch_and_push(st, req)


def lock():
    """1分おきのタスクと PC の受け口(kabulog_local_server.py)が同時に取らないようにする。"""
    import os
    for _ in range(150):
        try:
            os.close(os.open(LOCK, os.O_CREAT | os.O_EXCL))
            return True
        except FileExistsError:
            if time.time() - LOCK.stat().st_mtime > 300:   # 落ちて残ったもの
                LOCK.unlink(missing_ok=True)
                continue
            time.sleep(1)
    return False


def fetch_and_push(st, req):
    if not lock():
        log("ほかの取得が終わらないのでやめた")
        return 1
    try:
        return _fetch_and_push(st, req)
    finally:
        LOCK.unlink(missing_ok=True)


def _fetch_and_push(st, req):
    try:                                                    # 鍵を待つ間にほかが取っていたら、その時刻から数える
        st["last_fetch"] = max(st.get("last_fetch", 0), json.loads(STATE.read_text(encoding="utf-8")).get("last_fetch", 0))
    except Exception:                                       # noqa: BLE001
        pass
    wait = GAP - (time.time() - st.get("last_fetch", 0))
    if wait > 0:
        log(f"前の取得から{GAP}秒たっていないので {wait:.0f}秒待つ")
        time.sleep(wait)
    log(f"依頼 {req} を処理")
    sys.path.insert(0, str(BASE))
    import fetch_attention_now
    st["last_fetch"] = time.time()
    fetch_attention_now.main()
    st["done"], st["pending"] = req, False
    STATE.write_text(json.dumps(st), encoding="utf-8")
    git("add", OUT)
    if not git("diff", "--cached", "--name-only"):
        log("変化なし")
        return 0
    git("commit", "-q", "-m", f"Update attention now prices {datetime.now(JST):%Y-%m-%d %H:%M}")
    for i in range(4):
        if subprocess.run(["git", "push", "-q"], cwd=BASE, capture_output=True,
                          creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).returncode == 0:
            log("push した")
            st["seen"] = git("rev-parse", "HEAD")
            STATE.write_text(json.dumps(st), encoding="utf-8")
            return 0
        git("pull", "--rebase", "--autostash", "-q", check=False)
        time.sleep(2 + i * 2)
    log("push に失敗")
    return 1


def local():
    """PC の受け口から呼ばれる(トークン無しのボタン)。GitHub の依頼を経ずにすぐ取って push する。
    前の取得から GAP 秒たっていなければ取らずに今のファイルを使う(Yahoo に弾かれないため)。"""
    try:
        st = json.loads(STATE.read_text(encoding="utf-8"))
    except Exception:                                       # noqa: BLE001
        st = {}
    if time.time() - st.get("last_fetch", 0) < GAP:
        log("受け口: 前の取得から90秒たっていないので取らない")
        return 0
    git("pull", "--rebase", "--autostash", "-q", check=False)
    log("受け口から依頼")
    return fetch_and_push(st, datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"))


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    try:
        sys.exit(local() if "--local" in sys.argv else main())
    except Exception as e:                                  # noqa: BLE001
        log(f"ERROR {e}")
        sys.exit(1)
