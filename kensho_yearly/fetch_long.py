# 内国株(kensho_size/data/universe.json)の2000年以降の日足をYahooから取る。途中再開可。
import json, sys, time, threading, urllib.request
from pathlib import Path
HERE = Path(__file__).parent
U = json.loads((HERE.parent / "kensho_size/data/universe.json").read_text(encoding="utf8"))
OUT = HERE / "data/bars"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0 Safari/537.36"
URL = "https://query1.finance.yahoo.com/v8/finance/chart/{c}.T?period1=946684800&period2={b}&interval=1d"
P2 = int(time.time())
todo = [c for c in U if not (OUT / f"{c}.json").exists()]
lock = threading.Lock(); n = [0]
def work():
    while True:
        with lock:
            if not todo: return
            c = todo.pop(); n[0] += 1; k = n[0]
        for t in range(4):
            try:
                d = json.load(urllib.request.urlopen(urllib.request.Request(URL.format(c=c, b=P2), headers={"User-Agent": UA}), timeout=30))
                r = d["chart"]["result"]
                bars = []
                if r and r[0].get("timestamp"):
                    q = r[0]["indicators"]["quote"][0]
                    for i, ts in enumerate(r[0]["timestamp"]):
                        cl = q["close"][i]
                        if cl:
                            bars.append([time.strftime("%Y-%m-%d", time.gmtime(ts + 9 * 3600)), q["open"][i], q["high"][i], q["low"][i], cl, q["volume"][i] or 0])
                (OUT / f"{c}.json").write_text(json.dumps(bars), encoding="utf8")
                break
            except urllib.error.HTTPError as e:
                if e.code == 404:
                    (OUT / f"{c}.json").write_text("[]", encoding="utf8"); break
                time.sleep(5 * (t + 1))
            except Exception:
                time.sleep(5 * (t + 1))
        if k % 200 == 0: print(k, flush=True)
ts = [threading.Thread(target=work) for _ in range(6)]
[t.start() for t in ts]; [t.join() for t in ts]
print("done", len(list(OUT.glob("*.json"))))
