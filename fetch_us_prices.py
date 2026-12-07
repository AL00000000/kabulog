# -*- coding: utf-8 -*-
"""「注目銘柄」タブの米国株(東証コードでない銘柄)の日足を Yahoo から取る。

入力: docs/data_personal/bottom-up.json(items の code が東証コードの形でないもの＝米国のティッカー)
出力: docs/data_groups/us_prices.json
      {"updated": 取得時刻, "fx": ドル円, "stocks": {"OKLO": {"d": [米国の日付], "c": [終値ドル], "v": [出来高]}}}

build_group_prices.py が build_attention_ts.py の前に呼ぶ。単独でも `py fetch_us_prices.py` で作り直せる。
日付は米国の取引日(ニューヨーク時間)。東証の日付への当てはめは build_attention_ts.py / attention-ts.js がする。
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
OUT = BASE / "docs" / "data_groups" / "us_prices.json"
TSE = re.compile(r"\d[0-9A-Z]{3}")
UA = {"User-Agent": "Mozilla/5.0"}


def chart(sym):
    last = None
    for host in ("query1", "query2"):
        try:
            url = f"https://{host}.finance.yahoo.com/v8/finance/chart/{sym}?range=3mo&interval=1d"
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
                res = json.load(r)["chart"]["result"][0]
            q = res["indicators"]["quote"][0]
            tz = datetime.timezone(datetime.timedelta(seconds=res["meta"].get("gmtoffset", 0)))
            d, c, v = [], [], []
            for t, cl, vo in zip(res["timestamp"], q["close"], q["volume"]):
                if cl is None:
                    continue
                d.append(datetime.datetime.fromtimestamp(t, tz).date().isoformat())
                c.append(round(cl, 4))
                v.append(vo or 0)
            return {"d": d, "c": c, "v": v}
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(1)
    raise last


def main():
    lst = json.loads(LIST.read_text(encoding="utf-8"))
    codes = [str(x.get("code") or "").upper() for x in lst.get("items") or []]
    codes = [c for c in dict.fromkeys(codes) if c and not TSE.fullmatch(c)]
    old = {}
    if OUT.exists():
        try:
            old = json.loads(OUT.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            old = {}
    stocks = {}
    for c in codes:
        try:
            stocks[c] = chart(c)
        except Exception as e:  # noqa: BLE001
            print(f"  {c}: 取得失敗 {e}", flush=True)
            if c in (old.get("stocks") or {}):
                stocks[c] = old["stocks"][c]          # 取れなかった日は前回の分を残す
        time.sleep(0.3)
    try:
        fxs = chart("JPY=X")
        fx = fxs["c"][-1]
    except Exception as e:  # noqa: BLE001
        print(f"  ドル円: 取得失敗 {e}", flush=True)
        fx = old.get("fx")
    out = {"updated": datetime.datetime.now().isoformat(timespec="seconds"), "fx": fx, "stocks": stocks}
    OUT.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"us_prices.json: {len(stocks)} 銘柄 / ドル円 {fx}", flush=True)


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
