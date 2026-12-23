# -*- coding: utf-8 -*-
"""Yahoo chart API から配当の権利落ち日だけを取る(最速日=12月末銘柄の権利落ち日なので除外に使う)。
出力: data/div.json = {code: ["YYYY-MM-DD", ...]}  取れない銘柄は入れない
"""
import concurrent.futures as cf
import datetime as dt
import json
import time
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
U = json.loads((HERE.parent / "kensho_size" / "data" / "universe.json").read_text(encoding="utf8"))
OUT = HERE / "data" / "div.json"
OUT.parent.mkdir(exist_ok=True)
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/130 Safari/537.36"}
JST = dt.timezone(dt.timedelta(hours=9))


def get(code):
    url = (f"https://query1.finance.yahoo.com/v8/finance/chart/{code}.T"
           "?period1=1041346800&period2=1798000000&interval=1mo&events=div")
    for k in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
                d = json.load(r)
            res = d["chart"]["result"][0]
            ev = (res.get("events") or {}).get("dividends", {})
            return code, sorted(dt.datetime.fromtimestamp(v["date"], JST).date().isoformat() for v in ev.values())
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return code, None
        except Exception:
            pass
        time.sleep(3 * (k + 1))
    return code, None


res = {}
with cf.ThreadPoolExecutor(6) as ex:
    for i, (c, v) in enumerate(ex.map(get, U)):
        if v is not None:
            res[c] = v
        if i % 500 == 0:
            print(i, len(res), flush=True)
OUT.write_text(json.dumps(res), encoding="utf8")
print("done", len(res), "/", len(U))
