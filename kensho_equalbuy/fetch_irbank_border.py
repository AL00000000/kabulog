# 今も上場している銘柄のうち、株式数が起点より後の値しか無く、境界(100億・500億の±25%)近くの銘柄だけ、
# IRBANKの当時の時価総額で確かめる
import json, time, urllib.request, urllib.error
from pathlib import Path
H = Path(__file__).parent
E = json.load(open(H / "data/est_mcap.json"))
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124.0"
Y = {"2021-12-20": "2022-01-20", "2022-12-20": "2023-01-20"}
todo = []
for c, r in E.items():
    for s, y in Y.items():
        x = r.get(s)
        if x and x["shares_from"] > s and (80 <= x["mcap"] < 125 or 400 <= x["mcap"] < 625):
            todo.append((c, y))
print(len(todo), flush=True)
for k, (c, y) in enumerate(todo):
    d = H / "data/irbank" / c; d.mkdir(parents=True, exist_ok=True); f = d / f"{y}.html"
    if f.exists(): continue
    for t in range(4):
        try:
            f.write_text(urllib.request.urlopen(urllib.request.Request(f"https://irbank.net/{c}/chart?y={y}", headers={"User-Agent": UA}), timeout=60).read().decode("utf8", "replace"), "utf8"); break
        except urllib.error.HTTPError as e:
            if e.code == 404: break
            time.sleep(10 * (t + 1))
        except Exception:
            time.sleep(10 * (t + 1))
    time.sleep(1.5)
    if k % 50 == 0: print(k, flush=True)
print("done")
