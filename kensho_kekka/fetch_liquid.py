# -*- coding: utf-8 -*-
"""C-2・C-1・A-1 の再計算用に、20日平均売買代金が一度でも40億円を超えた銘柄だけ、Yahooの日足を全期間取る（kensho_backtest/fetch.py と同じ形式）。"""
import concurrent.futures as cf, json, time, urllib.error, urllib.request
from pathlib import Path
import pandas as pd
ROOT = Path(__file__).resolve().parent.parent
OUT = Path(__file__).parent / "data" / "yahoo"; OUT.mkdir(parents=True, exist_ok=True)
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"}
P = pd.read_pickle(ROOT / "kensho_nisa" / "data" / "panel.pkl")
m = (P["c"] * P["v"]).rolling(20, min_periods=5).mean().max()
codes = sorted(m[m >= 4e9].index) + ["1306"]
def raw(sym):
    u = f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}?period1=0&period2=9999999999&interval=1d&events=split%7Cdiv"
    for k in range(5):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=30))
        except urllib.error.HTTPError as e:
            if e.code == 404: return None
            time.sleep(3 * (k + 1))
        except Exception: time.sleep(3 * (k + 1))
def get(c):
    p = OUT / f"{c}.json"
    if p.exists(): return 0
    d = raw(c + ".T"); res = ((d or {}).get("chart") or {}).get("result")
    if not res or "timestamp" not in res[0]: return 1
    r = res[0]; q = r["indicators"]["quote"][0]
    p.write_text(json.dumps({"meta": {k: r["meta"].get(k) for k in ("instrumentType", "longName")}, "t": r["timestamp"], "o": q["open"], "h": q["high"], "l": q["low"], "c": q["close"], "v": q["volume"]}))
    return 0
(OUT.parent / "n225.json").write_text(json.dumps(raw("%5EN225")))
with cf.ThreadPoolExecutor(6) as ex: bad = sum(ex.map(get, codes))
print(len(codes), "取れず", bad)
