# -*- coding: utf-8 -*-
"""「注目銘柄」タブの見出しの「◯か月前比・年初来・◯年前比」用に、各銘柄の基準日の終値を Yahoo から取る。

本人の依頼(2026-12-21)：売買代金・株価の下に年初来などを入れ、ボタンで
3か月前比・6か月前比・年初来・2年前比・3年前比を切り替える。

基準日の決め方(Claudeが決めた。本人の指定ではない):
  ◯か月前比・◯年前比 … Yahoo の最新の日付から暦でNか月(N年)さかのぼった日の、その日以前で最後の取引日の終値
  年初来             … 前の年の最後の取引日(大納会)の終値
  基準日より後に上場した銘柄は値なし(表では「—」)。
  Yahoo に無い名証だけの銘柄は prices.json(2026-03〜)で取れる分だけ(3か月・6か月)。
株価は Yahoo の close(分割・併合だけ遡って調整、配当は調整しない)。比べる相手は表の株価(同じ日に作る
prices.json / us_prices.json の終値)なので、分割の調整は同じ日の時点でそろう。

入力: docs/data_personal/bottom-up.json(items)
出力: docs/data_groups/attention_long.json
      {"updated": 取得時刻, "keys": [...], "stocks": {"6856": {"m3": [基準日, 終値], ...}}}

build_group_prices.py が build_attention_ts.py の前に呼ぶ。単独でも `py fetch_attention_long.py` で作り直せる。
"""
import datetime
import json
import re
import sys
import time
import urllib.request
from pathlib import Path

BASE = Path(__file__).parent
LIST = BASE / "docs" / "data_personal" / "bottom-up.json"
OUT = BASE / "docs" / "data_groups" / "attention_long.json"
PRICES = BASE / "docs" / "data_groups" / "prices.json"
JST = datetime.timezone(datetime.timedelta(hours=9))
TSE = re.compile(r"\d[0-9A-Z]{3}")
UA = {"User-Agent": "Mozilla/5.0"}
KEYS = [("m3", 3), ("m6", 6), ("ytd", None), ("y2", 24), ("y3", 36)]


def chart(sym):
    last = None
    for host in ("query1", "query2"):
        try:
            url = f"https://{host}.finance.yahoo.com/v8/finance/chart/{sym}?range=5y&interval=1d"
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
                res = json.load(r)["chart"]["result"][0]
            off = (res.get("meta") or {}).get("gmtoffset", 0)
            cl = res["indicators"]["quote"][0].get("close") or []
            out = []
            for t, c in zip(res.get("timestamp") or [], cl):
                if c is None:
                    continue
                d = datetime.datetime.fromtimestamp(t + off, tz=datetime.timezone.utc).date().isoformat()
                out.append((d, float(c)))
            return out
        except Exception as e:                      # noqa: BLE001
            last = e
    raise last


def months_back(day, n):
    y, m = int(day[:4]), int(day[5:7]) - n
    while m <= 0:
        y, m = y - 1, m + 12
    d = min(int(day[8:10]), [31, 29 if y % 4 == 0 and (y % 100 or y % 400 == 0) else 28,
                              31, 30, 31, 30, 31, 31, 30, 31, 30, 31][m - 1])
    return f"{y:04d}-{m:02d}-{d:02d}"


def bases(bars):
    if not bars:
        return {}
    last = bars[-1][0]
    out = {}
    for key, n in KEYS:
        lim = f"{int(last[:4]) - 1}-12-31" if n is None else months_back(last, n)
        if bars[0][0] > lim:                        # 基準日に上場前(または5年より前)
            continue
        hit = [b for b in bars if b[0] <= lim]
        d, c = hit[-1]
        out[key] = [d, round(c, 4)]
    return out


def local_bars(code):
    try:
        pr = json.loads(PRICES.read_text(encoding="utf-8"))
    except Exception:                               # noqa: BLE001
        return []
    s = (pr.get("stocks") or {}).get(code) or {}
    return [(d, c) for d, c in zip(pr.get("dates") or [], s.get("c") or []) if c]


def main():
    lst = json.loads(LIST.read_text(encoding="utf-8"))
    stocks, listed = {}, set()
    for x in lst.get("items") or []:
        code = str(x.get("code") or "").upper()
        if not code or code in listed:
            continue
        listed.add(code)
        sym = f"{code}.T" if TSE.fullmatch(code) else (x.get("yahoo") or code)
        try:
            stocks[code] = bases(chart(sym))
        except Exception as e:                      # noqa: BLE001
            print(f"  ! {code} ({sym}): {e}", file=sys.stderr)
            if TSE.fullmatch(code):                 # 名証だけの銘柄(岡谷鋼機など)は Yahoo に無い。表の株価ファイル(2026-03〜)で取れる分だけ
                b = local_bars(code)
                if b:
                    stocks[code] = bases(b)
        time.sleep(0.4)
    old = {}
    if OUT.exists():                                # 取れなかった銘柄は前回の値を残す
        try:
            old = json.loads(OUT.read_text(encoding="utf-8")).get("stocks") or {}
        except Exception:                           # noqa: BLE001
            old = {}
    for code, v in old.items():
        if code in listed:
            stocks.setdefault(code, v)
    out = {"updated": datetime.datetime.now(JST).strftime("%Y-%m-%dT%H:%M"), "keys": [k for k, _ in KEYS],
           "stocks": stocks}
    OUT.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"attention_long.json: {len(stocks)} 銘柄", flush=True)


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
