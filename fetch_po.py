# -*- coding: utf-8 -*-
"""パーフェクトオーダー(PO)銘柄を毎営業日記録し、株ログ「パーフェクトオーダー」タブへ出す。

  py fetch_po.py                     今日(日本時間)の直近営業日として記録
  py fetch_po.py --date 2026-12-04   記録日を指定(取得するのは常に今の値)

条件はチロ(@orit_tiro1618)方式(本人から受け取った perfect-order-screener スキルと同じ):
  終値 > SMA10 > SMA20 > SMA50 > SMA100 > SMA200(日足)  → data["days"]
  もう一つの数え方(2026-12-06 本人の指示で追加): 終値 > SMA5 > SMA25 > SMA75  → data["days5"]
  時価総額 > 300億円、10日平均出来高 50万株以上、EPS(希薄化・TTM) > 0、ROE 10%以上
- 取得元: TradingView のスクリーナー用エンドポイント(非公式・ログイン不要・約20分遅延)。仕様変更で止まりうる
- 業種は TradingView の英語表記ではなく sector33.csv(東証33業種)を引く
- 同じ日を取り直したらその日を丸ごと置き換える。休場日は何もせず終わる
- 定時実行: Windowsタスク \\StockAutomation\\po-ranking(平日16:20、C:\\Users\\yt\\automation\\tasks.json)
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import sys
import time
import urllib.request
from pathlib import Path

from short_name import short

BASE = Path(__file__).resolve().parent
OUT = BASE / "docs" / "data_po" / "data.json"
HOLIDAYS = BASE / "docs" / "holidays.json"
SECTOR = BASE / "sector33.csv"
URL = "https://scanner.tradingview.com/japan/scan"
JST = dt.timezone(dt.timedelta(hours=9))
KEEP_DAYS = 260       # 約1年分の営業日
PATTERNS = {"days": ["SMA10", "SMA20", "SMA50", "SMA100", "SMA200"],   # チロ方式
            "days5": ["SMA5", "SMA25", "SMA75"]}                       # 5日・25日・75日線
COLUMNS = [
    "name", "description", "close", "change", "volume", "market_cap_basic",
    "average_volume_10d_calc", "price_earnings_ttm", "earnings_per_share_diluted_ttm",
    "return_on_equity", "Recommend.All", "Recommend.MA", "Recommend.Other",
    "SMA5", "SMA10", "SMA20", "SMA25", "SMA50", "SMA75", "SMA100", "SMA200",
    "Perf.1M", "Perf.3M", "Perf.6M", "Perf.Y",
]


def query(mas: list[str]) -> dict:
    chain = ["close"] + mas
    f = [
        {"left": "exchange", "operation": "equal", "right": "TSE"},
        {"left": "type", "operation": "equal", "right": "stock"},
    ]
    f += [{"left": l, "operation": "greater", "right": r} for l, r in zip(chain, chain[1:])]
    f += [
        {"left": "market_cap_basic", "operation": "greater", "right": 300e8},
        {"left": "average_volume_10d_calc", "operation": "greater", "right": 500_000},
        {"left": "earnings_per_share_diluted_ttm", "operation": "greater", "right": 0},
        {"left": "return_on_equity", "operation": "greater", "right": 10},
    ]
    return {"columns": COLUMNS, "filter": f, "options": {"lang": "ja"},
            "sort": {"sortBy": "volume", "sortOrder": "desc"}, "range": [0, 500]}


def fetch(mas: list[str]) -> list[dict]:
    body = json.dumps(query(mas)).encode()
    for i in range(3):
        try:
            req = urllib.request.Request(URL, data=body, headers={
                "Content-Type": "application/json", "User-Agent": "Mozilla/5.0 kabulog/po"})
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.load(r).get("data", [])
        except Exception as e:  # noqa: BLE001
            if i == 2:
                raise
            print(f"  retry {i + 1}: {e}", file=sys.stderr)
            time.sleep(5 * (i + 1))
    return []


def sectors() -> dict[str, str]:
    with SECTOR.open(encoding="utf-8-sig") as fh:
        return {r["コード"]: r["33業種"] for r in csv.DictReader(fh)}


def r2(v, n=2):
    return None if v is None else round(float(v), n)


def last_bday(d: dt.date, hol: set[str]) -> dt.date:
    while d.weekday() >= 5 or d.isoformat() in hol:
        d -= dt.timedelta(days=1)
    return d


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--date")
    a = ap.parse_args()
    hol = set(json.loads(HOLIDAYS.read_text(encoding="utf-8"))["dates"])
    now = dt.datetime.now(JST)
    if a.date:
        day = dt.date.fromisoformat(a.date)
    else:
        today = now.date()
        if today.weekday() < 5 and today.isoformat() in hol:
            print("休場日なので何もしない")
            return 0
        day = last_bday(today, hol)

    sec = sectors()
    got = {}
    for key, mas in PATTERNS.items():
        got[key] = rows_of(fetch(mas), sec)
        if not got[key]:
            print(f"{key}: 0件だった。取得元の異常の可能性があるので保存しない", file=sys.stderr)
            return 1

    data = {"days": {}}
    if OUT.exists():
        data = json.loads(OUT.read_text(encoding="utf-8"))
    new = {"updated": day.isoformat(), "updated_at": now.strftime("%Y-%m-%d %H:%M")}
    for key, rows in got.items():
        days = data.get(key, {})
        days[day.isoformat()] = rows
        keep = sorted(days)[-KEEP_DAYS:]
        new[key] = {k: days[k] for k in keep}
        print(f"{key} {day}: {len(rows)}件を記録(記録日数 {len(keep)})")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(new, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return 0


def rows_of(items, sec):
    rows = []
    for item in items:
        d = dict(zip(COLUMNS, item["d"]))
        code = item["s"].split(":")[-1]
        rows.append({
            "code": code, "name": d["description"], "short": short(code, d["description"]), "sector": sec.get(code, ""),
            "close": d["close"], "chg": r2(d["change"]), "vol": d["volume"],
            "tv": round((d["close"] or 0) * (d["volume"] or 0) / 1e8, 1),   # 売買代金(億円)の概算
            "mcap": round((d["market_cap_basic"] or 0) / 1e8),
            "per": r2(d["price_earnings_ttm"], 1), "roe": r2(d["return_on_equity"], 1),
            "ra": r2(d["Recommend.All"]), "rm": r2(d["Recommend.MA"]), "ro": r2(d["Recommend.Other"]),
            "gap200": r2((d["close"] / d["SMA200"] - 1) * 100, 1) if d.get("SMA200") else None,
            # 騰落率(%): TradingView の Perf.*(1か月・3か月・6か月・1年前の終値比)
            "r1m": r2(d.get("Perf.1M"), 1), "r3m": r2(d.get("Perf.3M"), 1),
            "r6m": r2(d.get("Perf.6M"), 1), "r1y": r2(d.get("Perf.Y"), 1),
        })
    return rows


if __name__ == "__main__":
    sys.exit(main())
