# 株探の現在の発行済株式数を取り直す(kensho_sizeのは11/4時点で、その後の分割・併合が反映されていない)。
import json, re, threading, time, urllib.request
from pathlib import Path
HERE = Path(__file__).parent
U = json.loads((HERE.parent / "kensho_size/data/universe.json").read_text(encoding="utf8"))
P = HERE / "data/shares_now.json"
d = json.loads(P.read_text(encoding="utf8")) if P.exists() else {}
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0 Safari/537.36"
RE = re.compile(r"発行済株式数</th>\s*<td>([\d,]+)")
todo = [c for c in U if c not in d]
lock = threading.Lock()
def work():
    while True:
        with lock:
            if not todo: return
            c = todo.pop()
        for t in range(4):
            try:
                h = urllib.request.urlopen(urllib.request.Request(f"https://kabutan.jp/stock/?code={c}", headers={"User-Agent": UA}), timeout=30).read().decode("utf-8", "replace")
                m = RE.search(h)
                with lock:
                    d[c] = int(m.group(1).replace(",", "")) if m else None
                break
            except Exception:
                time.sleep(5 * (t + 1))
        time.sleep(0.3)
ts = [threading.Thread(target=work) for _ in range(4)]
[t.start() for t in ts]; [t.join() for t in ts]
P.write_text(json.dumps(d), encoding="utf8")
print("done", len(d), sum(1 for v in d.values() if v))
