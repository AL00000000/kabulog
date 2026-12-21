# Yahooで今の取引が無い銘柄(上場廃止など)を IRBANK から取る。途中再開可。
# chart?y=D は D を末尾とする約100営業日(分割調整済み終値・時価総額)。廃止後のDなら最後の100日。
import json, re, time, threading, urllib.request, urllib.error
from pathlib import Path
H = Path(__file__).parent
C = json.load(open(H / "data/codes.json", encoding="utf8"))
OUT = H / "data/irbank"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124.0"
import sys
MIN = "--min" in sys.argv   # 仮の答え用: 起点(と1か月・1年・3年後)と最後の株価だけ。半年後と配当は後回し
YS = ["2026-12-18", "2022-01-20", "2022-06-20", "2023-01-20", "2023-06-20", "2024-01-19",
      "2024-06-20", "2025-01-20", "2025-06-20", "2025-12-19"]
def dead(c):
    b = json.load(open(H / f"data/yahoo/{c}.json"))["bars"]
    return not b or b[-1][0] < "2026-12-18"
codes = [c for c in C if dead(c)]
def get(url, f):
    if f.exists(): return f.read_text("utf8")
    for t in range(4):
        try:
            h = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=60).read().decode("utf8", "replace")
            f.write_text(h, "utf8"); time.sleep(1.0); return h
        except urllib.error.HTTPError as e:
            if e.code == 404: break
            time.sleep(10 * (t + 1))
        except Exception as e:
            time.sleep(10 * (t + 1))
    f.write_text("", "utf8"); return ""
def parse(h):
    t = re.sub(r"<script.*?</script>", " ", h, flags=re.S); out = []; year = None
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", t, flags=re.S):
        cs = [re.sub(r"\s+", "", re.sub("<[^>]+>", "", x)) for x in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", tr, flags=re.S)]
        if cs and re.fullmatch(r"20\d\d", cs[0]): year = cs[0]; continue
        if len(cs) >= 8 and year and re.fullmatch(r"\d\d/\d\d", cs[0]):
            try: out.append([f"{year}-{cs[0][:2]}-{cs[0][3:]}", float(cs[4].replace(",", "")), cs[7]])
            except ValueError: pass
    return out
lock = threading.Lock(); todo = list(codes); n = [0]
def work():
    while True:
        with lock:
            if not todo: return
            c = todo.pop(); n[0] += 1; k = n[0]
        d = OUT / c; d.mkdir(exist_ok=True)
        rows = parse(get(f"https://irbank.net/{c}/chart?y=2026-12-18", d / "2026-12-18.html"))
        last = max([r[0] for r in rows], default="0000")
        for y in YS[1:]:
            if MIN and y not in ("2022-01-20", "2023-01-20", "2024-01-19", "2025-01-20", "2025-12-19"): continue
            # その窓(約5か月前から)が最終取引日より前に始まるなら取る
            ystart = f"{int(y[:4]) - (1 if y[5:7] < '06' else 0)}-{'08' if y[5:7] < '06' else '01'}-01"
            if ystart <= last:
                get(f"https://irbank.net/{c}/chart?y={y}", d / f"{y}.html")
        if not MIN: get(f"https://irbank.net/{c}/dividend", d / "dividend.html")
        if k % 20 == 0: print(k, len(codes), flush=True)
ts = [threading.Thread(target=work) for _ in range(4)]
[t.start() for t in ts]; [t.join() for t in ts]
print("done")
