# 全コードの2021-11以降の日足(分割調整済み終値)と配当をYahooから。途中再開可。
import json, time, threading, urllib.request, urllib.error
from pathlib import Path
H = Path(__file__).parent
C = json.load(open(H / "data/codes.json", encoding="utf8"))
OUT = H / "data/yahoo"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0 Safari/537.36"
URL = "https://query1.finance.yahoo.com/v8/finance/chart/{c}.T?period1=1635692400&period2={b}&interval=1d&events=div"
P2 = int(time.time())
todo = [c for c in C if not (OUT / f"{c}.json").exists()]
lock = threading.Lock()
def work():
    while True:
        with lock:
            if not todo: return
            c = todo.pop()
        for t in range(4):
            try:
                d = json.load(urllib.request.urlopen(urllib.request.Request(URL.format(c=c, b=P2), headers={"User-Agent": UA}), timeout=30))
                r = d["chart"]["result"]; bars = []; divs = []
                if r and r[0].get("timestamp"):
                    q = r[0]["indicators"]["quote"][0]
                    for i, ts in enumerate(r[0]["timestamp"]):
                        if q["close"][i]:
                            bars.append([time.strftime("%Y-%m-%d", time.gmtime(ts + 9*3600)), round(q["close"][i], 4), q["volume"][i] or 0])
                    for v in ((r[0].get("events") or {}).get("dividends") or {}).values():
                        divs.append([time.strftime("%Y-%m-%d", time.gmtime(v["date"] + 9*3600)), v["amount"]])
                (OUT / f"{c}.json").write_text(json.dumps({"bars": bars, "divs": sorted(divs)}), encoding="utf8")
                break
            except urllib.error.HTTPError as e:
                if e.code == 404:
                    (OUT / f"{c}.json").write_text('{"bars":[],"divs":[]}', encoding="utf8"); break
                time.sleep(5*(t+1))
            except Exception:
                time.sleep(5*(t+1))
ts = [threading.Thread(target=work) for _ in range(6)]
[t.start() for t in ts]; [t.join() for t in ts]
print("done", len(list(OUT.glob("*.json"))))
