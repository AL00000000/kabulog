# -*- coding: utf-8 -*-
"""「注目銘柄」タブの海外株(東証コードでない銘柄)の日足を Yahoo から取る。
米国株はティッカーをそのまま、それ以外は items の "yahoo" に Yahoo の記号を書く(例: NOTA → 486990.KQ)。
通貨は Yahoo の meta.currency を見て、円換算のレート(USD→JPY=X、KRW→KRWJPY=X)を銘柄ごとに持たせる。
アジア(日本時間で東証の引けまでに終わる市場)は same_day=true で、東証の日付と同じ日の終値を当てはめる。

入力: docs/data_personal/bottom-up.json(items の code が東証コードの形でないもの＝米国のティッカー)
出力: docs/data_groups/us_prices.json
      {"updated": 取得時刻, "fx": ドル円, "stocks": {"OKLO": {"d": [米国の日付], "c": [終値ドル], "v": [出来高]}}}

build_group_prices.py が build_attention_ts.py の前に呼ぶ。単独でも `py fetch_us_prices.py` で作り直せる。
朝の速報: GitHub Actions(attention-live.yml)が米国の引け後(日本時間6:15以降)に
`python fetch_us_prices.py --out docs/data_groups/us_morning.json` で別ファイルに書く。
PCの夕方のタスクが書く us_prices.json とぶつからないよう、朝の分は us_morning.json にだけ書く(本人の依頼 2026-12-15)。
日付は米国の取引日(ニューヨーク時間)。東証の日付への当てはめは build_attention_ts.py / attention-ts.js がする。
"""
import datetime
import json
import re
import sys
import time
import urllib.request
from pathlib import Path

BASE = Path(__file__).parent
LIST = BASE / "docs" / "data_personal" / "bottom-up.json"
OUT = BASE / "docs" / "data_groups" / "us_prices.json"
JST = datetime.timezone(datetime.timedelta(hours=9))
TSE = re.compile(r"\d[0-9A-Z]{3}")
UA = {"User-Agent": "Mozilla/5.0"}


def chart(sym):
    last = None
    for host in ("query1", "query2"):
        try:
            url = f"https://{host}.finance.yahoo.com/v8/finance/chart/{sym}?range=3mo&interval=1d"
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
                res = json.load(r)["chart"]["result"][0]
            q = res["indicators"]["quote"][0]
            tz = datetime.timezone(datetime.timedelta(seconds=res["meta"].get("gmtoffset", 0)))
            meta = res["meta"]
            d, c, v = [], [], []
            rows = list(zip(res["timestamp"], q["close"], q["volume"]))
            # 韓国株などは最新日の日足が終値 None で来ることがある(2026-12-10 確認)。同じ日の meta の現在値で埋める
            if rows and rows[-1][1] is None and meta.get("regularMarketPrice") and meta.get("regularMarketTime"):
                day = lambda x: datetime.datetime.fromtimestamp(x, tz).date()  # noqa: E731
                if day(rows[-1][0]) == day(meta["regularMarketTime"]):
                    rows[-1] = (rows[-1][0], meta["regularMarketPrice"], rows[-1][2] or meta.get("regularMarketVolume") or 0)
            for t, cl, vo in rows:
                if cl is None:
                    continue
                d.append(datetime.datetime.fromtimestamp(t, tz).date().isoformat())
                c.append(round(cl, 4))
                v.append(vo or 0)
            return {"d": d, "c": c, "v": v, "cur": meta.get("currency") or "USD",
                    "gmtoffset": meta.get("gmtoffset", 0)}
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(1)
    raise last


def main(out_path=None):
    out_path = Path(out_path) if out_path else OUT
    lst = json.loads(LIST.read_text(encoding="utf-8"))
    items = lst.get("items") or []
    syms = {str(x.get("code") or "").upper(): x.get("yahoo") or str(x.get("code") or "").upper() for x in items}
    codes = [c for c in dict.fromkeys(syms) if c and not TSE.fullmatch(c)]
    old = {}
    if out_path.exists():
        try:
            old = json.loads(out_path.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            old = {}
    stocks = {}
    for c in codes:
        try:
            stocks[c] = chart(syms[c])
            stocks[c]["sym"] = syms[c]
        except Exception as e:  # noqa: BLE001
            print(f"  {c}: 取得失敗 {e}", flush=True)
            if c in (old.get("stocks") or {}):
                stocks[c] = old["stocks"][c]          # 取れなかった日は前回の分を残す
        time.sleep(0.3)
    try:
        fxs = chart("JPY=X")
        fx = fxs["c"][-1]
    except Exception as e:  # noqa: BLE001
        print(f"  ドル円: 取得失敗 {e}", flush=True)
        fx = old.get("fx")
    rates = {"USD": fx}
    for st in stocks.values():
        cur = st.get("cur") or "USD"
        if cur not in rates:
            try:
                rates[cur] = chart(f"{cur}JPY=X")["c"][-1]
            except Exception as e:  # noqa: BLE001
                print(f"  {cur}円: 取得失敗 {e}", flush=True)
                rates[cur] = None
        st["fx"] = rates[cur]
        st["same_day"] = st.get("gmtoffset", 0) >= 8 * 3600     # アジアの市場は東証と同じ日付で当てはめる
    # 時刻は日本時間で書く(Actions の実行環境は UTC のため)
    now = datetime.datetime.now(JST).replace(tzinfo=None)
    out = {"updated": now.isoformat(timespec="seconds"), "fx": fx, "stocks": stocks}
    out_path.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{out_path.name}: {len(stocks)} 銘柄 / ドル円 {fx}", flush=True)


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    args = sys.argv[1:]
    main(args[args.index("--out") + 1] if "--out" in args else None)
