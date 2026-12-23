# -*- coding: utf-8 -*-
"""タブの作成日（docs/index.html に初めてそのタブが入った日時）を docs/data_tabcreated/created.json に書く。
株ログの「新しい順 → 作成順」(docs/recent.js) が使う。本人の依頼 2026-12-23。

  python3 tab_created.py            … 今の index.html にあって created.json に無いタブを、今の日時で足す（タブを足したら実行）
  python3 tab_created.py --rebuild  … Gitの履歴を全部たどって作り直す（浅いcloneでは不可。--filter=blob:none のcloneで可）

created.json に無いタブは、recent.js 側で「掲載」の日付を使い、それも無ければ一番上（新しく追加）に出す。"""
import json, re, subprocess, sys
from datetime import datetime, timezone, timedelta
from pathlib import Path

BASE = Path(__file__).parent
OUT = BASE / "docs" / "data_tabcreated" / "created.json"
JST = timezone(timedelta(hours=9))
TAB_RE = re.compile(r'<button[^>]*class="tab[ "][^>]*data-tab="([^"]+)"|<button[^>]*data-tab="([^"]+)"[^>]*class="tab[ "]')


def tabs_in(html):
    return {a or b for a, b in TAB_RE.findall(html)}


def rebuild():
    log = subprocess.run(["git", "-C", str(BASE), "log", "--follow", "--reverse", "--name-only",
                          "--format=@%H %cI", "--", "docs/index.html"], capture_output=True, text=True, check=True).stdout
    commits, cur = [], None
    for line in log.splitlines():
        if line.startswith("@"):
            h, d = line[1:].split(); cur = [h, d, None]; commits.append(cur)
        elif line.strip() and cur:
            cur[2] = line.strip()
    first = {}
    for h, d, path in commits:
        html = subprocess.run(["git", "-C", str(BASE), "show", f"{h}:{path}"], capture_output=True, text=True).stdout
        when = datetime.fromisoformat(d).astimezone(JST).strftime("%Y-%m-%dT%H:%M")
        for t in tabs_in(html):
            first.setdefault(t, when)
    return first


def main():
    if "--rebuild" in sys.argv:
        data = rebuild()
    else:
        data = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
        now = datetime.now(JST).strftime("%Y-%m-%dT%H:%M")
        for t in tabs_in((BASE / "docs" / "index.html").read_text(encoding="utf-8")):
            data.setdefault(t, now)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(dict(sorted(data.items(), key=lambda x: (x[1], x[0]))), ensure_ascii=False, indent=0) + "\n", encoding="utf-8")
    print(len(data), "tabs ->", OUT)


if __name__ == "__main__":
    main()
