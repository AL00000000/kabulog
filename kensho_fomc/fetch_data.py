"""FOMC直前の株価検証の元データを data/raw/ に取得する。

- USMPD.xlsx … SF連銀 US Monetary Policy Event-Study Database(MP1=発表30分の金利先物から見た政策金利の予想外の幅)
- om.html / oma.html … FRBの政策金利変更履歴(2003年以降 / それ以前)
- GSPC.json / N225.json … Yahoo の S&P500・日経平均の日足
"""
import time
import urllib.request
from pathlib import Path

RAW = Path(__file__).parent / "data" / "raw"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
P1 = 738892800                       # 1993-06-01
URLS = {
    "USMPD.xlsx": "https://www.frbsf.org/wp-content/uploads/USMPD.xlsx",
    "om.html": "https://www.federalreserve.gov/monetarypolicy/openmarket.htm",
    "oma.html": "https://www.federalreserve.gov/monetarypolicy/openmarket_archive.htm",
    "GSPC.json": "https://query1.finance.yahoo.com/v8/finance/chart/%5EGSPC?period1={p1}&period2={p2}&interval=1d",
    "N225.json": "https://query1.finance.yahoo.com/v8/finance/chart/%5EN225?period1={p1}&period2={p2}&interval=1d",
}


def main():
    RAW.mkdir(parents=True, exist_ok=True)
    for name, url in URLS.items():
        url = url.format(p1=P1, p2=int(time.time()))
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=60) as r:
            (RAW / name).write_bytes(r.read())
        print("ok", name)
        time.sleep(1)


if __name__ == "__main__":
    main()
