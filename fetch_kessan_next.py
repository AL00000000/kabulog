# -*- coding: utf-8 -*-
"""「来週決算注目銘柄」タブのデータを作る。

本人の指示（2026-12-30・原文）「毎週金曜、17時に、注目銘柄タブの中で、来週決算の株があったら、それらを、
ニューのところに表示させる、来週決算注目銘柄タブを追加してほしい。」

- 対象: docs/data_personal/bottom-up.json の東証の銘柄（海外株は除く）。
- 決算日: 株探の個別ページの「決算発表予定日」（3秒間隔で取る）。発表予定日が出ていない銘柄は載らない。
- 「来週」: 実行日の次の月曜〜金曜（AIの解釈。金曜17時に動かすので翌週の月〜金）。
- 時価総額・売買代金(20日平均)は docs/data_groups/prices.json の値（毎営業日の夕方に更新）。
- new_at は来週決算の銘柄が1つ以上あったときの実行日。株ログの NEW 判定はこの値で行う。

出力: docs/data_groups/kessan_next.json
定時: Windowsタスク \\StockAutomation\\kessan-next（金曜17:00）。単独でも `py fetch_kessan_next.py` で作り直せる。
"""
import json
import re
import sys
import time
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

BASE = Path(__file__).parent
LIST = BASE / "docs" / "data_personal" / "bottom-up.json"
PRICES = BASE / "docs" / "data_groups" / "prices.json"
OUT = BASE / "docs" / "data_groups" / "kessan_next.json"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
JST = timezone(timedelta(hours=9))


def load(p, default=None):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return default


def kessan_date(code):
    req = urllib.request.Request(f"https://kabutan.jp/stock/?code={code}", headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as r:
        t = r.read().decode("utf-8", "replace")
    t = re.sub(r"<[^>]+>", " ", t)
    m = re.search(r"決算発表予定日\s*(\d{4})/(\d{2})/(\d{2})", t)
    return f"{m.group(1)}-{m.group(2)}-{m.group(3)}" if m else None


def group_of(code, theme, groups):
    for g in groups:
        if g.get("us"):
            continue
        if code in (g.get("codes") or []) or (theme and theme == g.get("theme")):
            return g.get("label") or g.get("theme") or ""
    return ""


def main():
    today = datetime.now(JST).date()
    mon = today + timedelta(days=7 - today.weekday())
    fri = mon + timedelta(days=4)
    lst = load(LIST)
    groups = lst.get("timeseries_groups") or []
    pr = (load(PRICES, {}) or {}).get("stocks") or {}
    old = load(OUT, {}) or {}
    prev = {x["code"]: x.get("date") for x in old.get("all") or []}

    rows, items, fails = [], [], []
    for it in lst.get("items") or []:
        code = str(it.get("code") or "").upper()
        if not re.fullmatch(r"\d[0-9A-Z]{3}", code):
            continue
        try:
            d = kessan_date(code)
        except Exception as e:                      # noqa: BLE001
            print(f"  ! {code}: {e}", file=sys.stderr, flush=True)
            fails.append(code)
            d = prev.get(code)                      # 取れなければ前回の値を使う
        time.sleep(3)
        rows.append({"code": code, "name": it.get("short") or it.get("name") or "", "date": d})
        if d and mon.isoformat() <= d <= fri.isoformat():
            s = pr.get(code) or {}
            c = s.get("c") or []
            items.append({"code": code, "name": it.get("name") or s.get("n") or "", "short": it.get("short") or "",
                          "date": d, "close": c[-1] if c else None, "mc": s.get("mc"), "tv": s.get("tv"),
                          "group": group_of(code, it.get("theme") or "", groups)})
    items.sort(key=lambda x: (x["date"], -(x["mc"] or 0)))
    out = {"updated": today.isoformat(), "week_from": mon.isoformat(), "week_to": fri.isoformat(),
           "new_at": today.isoformat() if items else old.get("new_at", ""),
           "items": items, "all": rows, "failed": fails}
    OUT.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"kessan_next.json: {mon}〜{fri} に決算 {len(items)} 銘柄 / 調べた {len(rows)} 銘柄"
          + (f" / 取れず {len(fails)}" if fails else ""), flush=True)
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
