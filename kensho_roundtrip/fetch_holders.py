# 株探の大株主ページ(6時点: 24.03〜26.09、半年ごと)を全銘柄ぶん取る。途中再開可。
# data/holders/<code>.json = {"26.09中": [{"name","pct","shares"}, ...], ...}
import json, re, sys, threading, time, urllib.request
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, r"C:\Users\yt\jpx-5min-archive")
import rebalance_lib as R  # noqa: E402

U = json.loads((HERE.parent / "kensho_size/data/universe.json").read_text(encoding="utf8"))
OUT = HERE / "data/holders"
OUT.mkdir(parents=True, exist_ok=True)
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0 Safari/537.36"
URL = "https://kabutan.jp/stock/holder?code={c}&tab={t}"


def get(url):
    for k in range(4):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=30).read().decode("utf8", "replace")
        except Exception:
            time.sleep(3 * (k + 1))
    return ""


def labels(html):
    m = re.search(r'(?s)<div class="stock_holder_title date_menu">.*?</ul>', html)
    if not m:
        return [], None
    tabs = re.findall(r'<li( class="active")?><a href="[^"]*tab=(\d+)">([^<]+)</a>', m.group(0))
    act = next((lab for a, t, lab in tabs if a), None)
    return [(int(t), lab) for a, t, lab in tabs], act


todo = [c for c in U if not (OUT / f"{c}.json").exists()]
lock = threading.Lock()
n = [0]


def work():
    while True:
        with lock:
            if not todo:
                return
            c = todo.pop()
            n[0] += 1
            k = n[0]
        h0 = get(URL.format(c=c, t=0))
        tabs, act = labels(h0)
        res = {}
        if act:
            res[act] = R.parse_holders(h0)
        for t, lab in tabs:
            if lab in res:
                continue
            h = get(URL.format(c=c, t=t))
            _, a = labels(h)
            if a:
                res[a] = R.parse_holders(h)
            time.sleep(0.3)
        (OUT / f"{c}.json").write_text(json.dumps(res, ensure_ascii=False), encoding="utf8")
        if k % 100 == 0:
            print(k, len(todo), flush=True)


ts = [threading.Thread(target=work) for _ in range(4)]
[t.start() for t in ts]
[t.join() for t in ts]
print("done", len(list(OUT.glob("*.json"))))
