# 今も上場している銘柄の発行済株式数(Yahoo・分割調整済み)を取り直す
import json, threading, time, urllib.request
from pathlib import Path
H = Path(__file__).parent
C = json.load(open(H / "data/codes.json", encoding="utf8"))
OUT = H / "data/shares"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0 Safari/537.36"
URL = "https://query1.finance.yahoo.com/ws/fundamentals-timeseries/v1/finance/timeseries/{c}.T?type=annualShareIssued,quarterlyShareIssued&period1=1577836800&period2={b}"
def live(c):
    b = json.load(open(H / f"data/yahoo/{c}.json"))["bars"]; return b and b[-1][0] >= "2026-12-18"
todo = [c for c in C if live(c) and not (OUT / f"{c}.json").exists()]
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
                        if x and x.get("reportedValue"): v[x["asOfDate"]] = x["reportedValue"]["raw"]
                (OUT / f"{c}.json").write_text(json.dumps(sorted(v.items())), encoding="utf8"); break
            except Exception:
                time.sleep(5 * (t + 1))
ts = [threading.Thread(target=work) for _ in range(6)]
[t.start() for t in ts]; [t.join() for t in ts]
print("done", len(list(OUT.glob("*.json"))))
