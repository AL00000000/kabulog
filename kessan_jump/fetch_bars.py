"""Yahoo の日足(分割調整済み)を 2013-06 から取って cache/bars/{code}.json に [日付, 始, 高, 安, 終, 出来高] で保存する。
使い方: python fetch_bars.py codes.json [--refresh]   (--refresh で既にある銘柄も取り直す)"""
import json, sys, time, threading, urllib.request, urllib.error
from pathlib import Path

HERE = Path(__file__).parent
OUT = HERE / "cache" / "bars"
OUT.mkdir(parents=True, exist_ok=True)
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0 Safari/537.36"
URL = "https://query1.finance.yahoo.com/v8/finance/chart/{c}.T?period1=1370044800&period2={b}&interval=1d"


def get(code):
    for t in range(4):
        try:
            d = json.load(urllib.request.urlopen(urllib.request.Request(URL.format(c=code, b=int(time.time())), headers={"User-Agent": UA}), timeout=30))
            r = d["chart"]["result"]
            bars = []
            if r and r[0].get("timestamp"):
                q = r[0]["indicators"]["quote"][0]
                for i, ts in enumerate(r[0]["timestamp"]):
                    cl = q["close"][i]
                    if cl:
                        bars.append([time.strftime("%Y-%m-%d", time.gmtime(ts + 9 * 3600)), q["open"][i], q["high"][i], q["low"][i], round(cl, 2), q["volume"][i] or 0])
            bars = drop_junk(bars)
            # 場中に取ると当日の途中の足が入る → 15:45より前は当日分を捨てる
            now = time.gmtime(time.time() + 9 * 3600)
            if time.strftime("%H%M", now) < "1545":
                bars = [b for b in bars if b[0] < time.strftime("%Y-%m-%d", now)]
            return bars
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return []
            time.sleep(5 * (t + 1))
        except Exception:
            time.sleep(5 * (t + 1))
    return None


def drop_junk(bars):
    """Yahoo がときどき返す壊れた足を捨てる: 直前5本・直後5本の中央値のどちらからも5倍超(5分の1未満)離れ、
    前後の中央値どうしは近い(=1本だけ飛んでいる)足。最後の足は直後が無いので、出来高0で直前から5倍超離れていたら捨てる"""
    def med(xs):
        xs = sorted(xs)
        return xs[len(xs) // 2] if xs else None
    cl = [b[4] for b in bars]
    out = []
    for i, b in enumerate(bars):
        pm, nm = med(cl[max(0, i - 5):i]), med(cl[i + 1:i + 6])
        far = lambda m: m and (b[4] > m * 5 or b[4] < m / 5)
        if pm and nm and far(pm) and far(nm) and 0.7 < pm / nm < 1.4:
            continue
        if pm and not nm and far(pm) and not b[5]:
            continue
        out.append(b)
    return out


def fetch_many(codes, refresh=False, threads=3):
    todo = [c for c in codes if refresh or not (OUT / f"{c}.json").exists()]
    lock = threading.Lock()

    def work():
        while True:
            with lock:
                if not todo:
                    return
                c = todo.pop()
            b = get(c)
            if b is not None:
                (OUT / f"{c}.json").write_text(json.dumps(b), encoding="utf-8")
            time.sleep(0.5)

    ts = [threading.Thread(target=work) for _ in range(threads)]
    [t.start() for t in ts]
    [t.join() for t in ts]


def load(code):
    p = OUT / f"{code}.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else []


if __name__ == "__main__":
    fetch_many(json.load(open(sys.argv[1])), "--refresh" in sys.argv)
    print("done")
