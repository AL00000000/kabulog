"""Yahoo Finance から全上場株(プライム/スタンダード/グロース)の日足(2000年〜)と分割履歴を取得してキャッシュする。"""
import json, sys, time, urllib.request, pathlib
from concurrent.futures import ThreadPoolExecutor
import pandas as pd

OUT = pathlib.Path(__file__).parent / "cache"
OUT.mkdir(exist_ok=True)
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"
P2 = int(time.time())
URL = ("https://query1.finance.yahoo.com/v8/finance/chart/{c}.T"
       "?period1=946684800&period2={p2}&interval=1d&events=split")

d = pd.read_excel(r"C:\Users\yt\kabutan-ranking\cache_jpx\data_j_latest.xls", dtype=str)
d = d[d["市場・商品区分"].str.contains("株式")]
codes = sorted(d["コード"].tolist())
print(len(codes), "codes", flush=True)


def get(c):
    f = OUT / f"{c}.json"
    if f.exists():
        return "skip"
    for i in range(4):
        try:
            req = urllib.request.Request(URL.format(c=c, p2=P2), headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=30) as r:
                j = json.load(r)
            res = j["chart"]["result"][0]
            q = res["indicators"]["quote"][0]
            out = {
                "t": res.get("timestamp", []),
                "o": q.get("open", []), "h": q.get("high", []), "l": q.get("low", []),
                "c": q.get("close", []), "v": q.get("volume", []),
                "splits": res.get("events", {}).get("splits", {}),
            }
            f.write_text(json.dumps(out))
            return "ok"
        except urllib.error.HTTPError as e:
            if e.code == 404:
                f.write_text(json.dumps({"t": [], "splits": {}, "err": 404}))
                return "404"
            time.sleep(3 * (i + 1))
        except Exception:
            time.sleep(3 * (i + 1))
    return "fail"


n = 0
with ThreadPoolExecutor(4) as ex:
    for c, r in zip(codes, ex.map(get, codes)):
        n += 1
        if r not in ("ok", "skip") or n % 200 == 0:
            print(n, c, r, flush=True)
print("done", flush=True)
