# Yahooの発行済株式数(分割調整済み・年次と四半期、2021年頃以降)を取る。途中再開可。
import json, threading, time, urllib.request
from pathlib import Path
HERE = Path(__file__).parent
U = json.loads((HERE.parent / "kensho_size/data/universe.json").read_text(encoding="utf8"))
OUT = HERE / "data/shares_hist"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0 Safari/537.36"
URL = "https://query1.finance.yahoo.com/ws/fundamentals-timeseries/v1/finance/timeseries/{c}.T?type=annualShareIssued,quarterlyShareIssued&period1=946684800&period2={b}"
todo = [c for c in U if not (OUT / f"{c}.json").exists()]
lock = threading.Lock()
def work():
    while True:
        with lock:
            if not todo: return
            c = todo.pop()
        for t in range(4):
            try:
                d = json.load(urllib.request.urlopen(urllib.request.Request(URL.format(c=c, b=int(time.time())), headers={"User-Agent": UA}), timeout=30))
                v = {}
                for r in d["timeseries"]["result"] or []:
                    for x in r.get(r["meta"]["type"][0]) or []:
                        if x and x.get("reportedValue"):
                            v[x["asOfDate"]] = x["reportedValue"]["raw"]
                (OUT / f"{c}.json").write_text(json.dumps(sorted(v.items())), encoding="utf8")
                break
            except Exception:
                time.sleep(5 * (t + 1))
ts = [threading.Thread(target=work) for _ in range(6)]
[t.start() for t in ts]; [t.join() for t in ts]
print("done", len(list(OUT.glob("*.json"))))
