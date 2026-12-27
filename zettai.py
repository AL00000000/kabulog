# -*- coding: utf-8 -*-
"""株ログの「絶対確認」タブ(NEW欄に常に置く通知用タブ)に出す内容を書く。

本人の言葉(2026-12-27、原文ママ)：「カブログのニューのところに絶対確認っていう通知用のタブを追加して、そこに出すようにしてほしいな。」
最初の見張り：富士フイルムの バイオCDMO(薬の受託製造)・ビジネスイノベーション(複合機・プリンター)の切り離し。

  python3 zettai.py check fujifilm-split                     … 確認したが動きなし(最終確認日だけ進む。NEWは付かない)
  python3 zettai.py add fujifilm-split --title "…" --detail "…" --status 正式発表|報道・未確定 --date YYYY-MM-DD --src URL [URL…]
                                                             … お知らせを載せる。タブに NEW が付く
  python3 zettai.py watch ID --code 4901 --name 富士フイルム --what "…" --now "…"   … 見張りを足す/書き換える
  共通: --no-push で commit/push しない

同じ見張り・同じ題名のお知らせは二重に載せない。出力: docs/data_zettai/data.json
  updated … 最後に確認した日 / new_at … 最後にお知らせを載せた日時(index.html のNEWの判定に使う。確認だけでは進まない)
時価総額・売買代金は docs/data_period/prices.json の終値と20日平均、docs/data_kenshoc/shares.json の株数から入れる。
"""
import argparse
import datetime as dt
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "docs" / "data_zettai" / "data.json"
JST = dt.timezone(dt.timedelta(hours=9))


def git(*a):
    return subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")


def quote(code):
    """時価総額(億円)と20日平均売買代金(億円)。取れないものは None(画面では「不明」)"""
    q = {"asof": None, "cap_oku": None, "tv_oku": None}
    try:
        p = json.loads((ROOT / "docs/data_period/prices.json").read_text(encoding="utf-8"))
        s = p["stocks"][code]
        q["asof"], q["tv_oku"] = p["updated"], round(s["tv"] / 100)
        sh = json.loads((ROOT / "docs/data_kenshoc/shares.json").read_text(encoding="utf-8"))
        n = sh.get(code) or sh.get("shares", {}).get(code)
        n = n.get("n") if isinstance(n, dict) else n
        last = next(c for c in reversed(s["c"]) if c is not None)
        q["cap_oku"] = round(last * float(n) / 1e8) if n else None
    except (OSError, KeyError, TypeError, ValueError, StopIteration) as e:
        print(f"時価総額・売買代金の一部が取れない: {e!r}", file=sys.stderr)
    return q


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("check"); p.add_argument("id")
    p = sub.add_parser("add"); p.add_argument("id")
    p.add_argument("--title", required=True); p.add_argument("--detail", required=True)
    p.add_argument("--status", required=True, choices=["正式発表", "報道・未確定"])
    p.add_argument("--date", required=True); p.add_argument("--src", nargs="+", required=True)
    p = sub.add_parser("watch"); p.add_argument("id")
    for k in ("code", "name", "what", "now"):
        p.add_argument("--" + k, required=True)
    for sp in sub.choices.values():
        sp.add_argument("--no-push", action="store_true")
    a = ap.parse_args()
    if not a.no_push and git("pull", "--rebase", "--autostash").returncode:
        sys.exit("pull に失敗")
    now = dt.datetime.now(JST)
    d = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {"updated": "", "new_at": "", "watches": [], "alerts": []}
    w = next((x for x in d["watches"] if x["id"] == a.id), None)
    if a.cmd == "watch":
        if not w:
            w = {"id": a.id}
            d["watches"].append(w)
        w.update(code=a.code, name=a.name, what=a.what, now=a.now)
    elif not w:
        sys.exit(f"見張りが無い: {a.id}")
    if a.cmd == "add":
        dt.date.fromisoformat(a.date)
        if any(not u.startswith(("https://", "http://")) for u in a.src):
            sys.exit("--src は http(s) のアドレスだけ")
        if any(x["watch"] == a.id and x["title"] == a.title for x in d["alerts"]):
            print("同じお知らせが既にある。載せない")
            a.cmd = "check"
        else:
            d["alerts"].insert(0, {"watch": a.id, "at": now.isoformat(timespec="minutes"), "date": a.date,
                                   "status": a.status, "title": a.title, "detail": a.detail, "src": a.src})
            d["new_at"] = now.strftime("%Y-%m-%dT%H:%M")
    w.update(quote(w["code"]), checked=now.isoformat(timespec="minutes"))
    d["updated"] = now.date().isoformat()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    if a.no_push:
        return
    git("add", str(OUT.relative_to(ROOT)))
    git("commit", "-m", f"zettai: {a.cmd} {a.id}")
    for _ in range(3):
        if git("push").returncode == 0:
            print("pushed")
            return
        git("pull", "--rebase", "--autostash")
    sys.exit("push に失敗")


if __name__ == "__main__":
    main()
