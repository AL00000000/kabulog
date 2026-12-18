"""IRBANK の銘柄別開示一覧(/{code}/ir)を取って cache/ir/{code}.json に [提出日時, 題名, 文書ID] で保存する。
決算短信は2013年11月から残っている。3秒間隔。途中再開可。
使い方: python fetch_ir.py codes.json [--refresh]"""
import json, re, sys, time
from html import unescape
from pathlib import Path
import requests

HERE = Path(__file__).parent
OUT = HERE / "cache" / "ir"
OUT.mkdir(parents=True, exist_ok=True)
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
PAT = re.compile(r'title="\w+ [^|"]*\| ([^"]*)（(\d{4}/\d\d/\d\d) (\d{1,2}:\d\d)提出）" href="/\w+/(\d+)"')
RAW = HERE / "cache" / "ir_raw"
RAW.mkdir(parents=True, exist_ok=True)


def parse(html):
    # 時刻は「8:00」のように時が1桁のことがある → 2桁にそろえる
    return [[d.replace("/", "-") + " " + t.zfill(5), unescape(a), i] for a, d, t, i in PAT.findall(html)]


def fetch(code):
    import gzip
    for k in range(4):
        try:
            r = requests.get(f"https://irbank.net/{code}/ir", headers=H, timeout=30)
            if r.status_code == 200:
                (RAW / f"{code}.html.gz").write_bytes(gzip.compress(r.text.encode("utf-8")))
                return parse(r.text)
            if r.status_code == 404:
                return []
        except requests.RequestException:
            pass
        time.sleep(10 * (k + 1))
    return None


def main():
    codes = json.load(open(sys.argv[1]))
    refresh = "--refresh" in sys.argv
    todo = [c for c in codes if refresh or not (OUT / f"{c}.json").exists()]
    for n, c in enumerate(todo, 1):
        rows = fetch(c)
        if rows is not None:
            (OUT / f"{c}.json").write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
        if n % 50 == 0:
            print(n, len(todo), flush=True)
        time.sleep(3)
    print("done", len(todo), flush=True)


if __name__ == "__main__":
    main()
