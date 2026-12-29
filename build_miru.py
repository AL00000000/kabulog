# -*- coding: utf-8 -*-
"""「見るべきその他指数」タブのデータ(金・原油・ビットコイン・日米10年の実質金利の日足 1年分)を作り、最後に build_cds.py(AI関連企業のCDS)を呼ぶ。

出力: docs/data_miru/data.json
      {"updated": 最新の日付, "fetched": 取得時刻, "series": {key: {"name", "unit", "group", "d": [日付], "c": [終値]}}}

CDS は DTCC の公開約定データから build_cds.py が作る(docs/data_miru/cds.json)。
iTraxx Japan は JPX の利用条件で蓄積・再配信が禁止されているので載せない(2026-12-07確認)。
毎朝 09:30 にタスクスケジューラ(\\StockAutomation\\miru-index)が動かす。単独でも `py build_miru.py` で作り直せる。
"""
import datetime
import json
import sys
import time
import urllib.request
from pathlib import Path

BASE = Path(__file__).parent
OUT = BASE / "docs" / "data_miru" / "data.json"
UA = {"User-Agent": "Mozilla/5.0"}

SERIES = [
    # key, Yahooの記号, 表示名, 単位, 欄
    ("gold", "GC=F", "金先物（NY・期近）", "ドル/トロイオンス", "gold"),
    ("wti", "CL=F", "WTI原油先物（期近）", "ドル/バレル", "oil"),
    ("brent", "BZ=F", "北海ブレント原油先物（期近）", "ドル/バレル", "oil"),
    ("btc", "BTC-USD", "ビットコイン", "ドル", "btc"),
]


def chart(sym):
    last = None
    for host in ("query1", "query2"):
        try:
            url = f"https://{host}.finance.yahoo.com/v8/finance/chart/{sym}?range=1y&interval=1d"
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
                res = json.load(r)["chart"]["result"][0]
            tz = datetime.timezone(datetime.timedelta(seconds=res["meta"].get("gmtoffset", 0)))
            closes = res["indicators"]["quote"][0]["close"]
            d, c = [], []
            for t, cl in zip(res["timestamp"], closes):
                if cl is None:
                    continue
                day = datetime.datetime.fromtimestamp(t, tz).date().isoformat()
                if d and d[-1] == day:          # 同じ日が2本来ることがある(場中の足)。後の方を使う
                    c[-1] = round(cl, 3)
                    continue
                d.append(day)
                c.append(round(cl, 3))
            return {"d": d, "c": c}
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(1)
    raise last


def main():
    old = {}
    if OUT.exists():
        try:
            old = json.loads(OUT.read_text(encoding="utf-8")).get("series", {})
        except Exception:  # noqa: BLE001
            old = {}
    series = {}
    for key, sym, name, unit, group in SERIES:
        try:
            s = chart(sym)
        except Exception as e:  # noqa: BLE001
            print(f"  {sym}: 取得失敗 {e}", flush=True)
            if key not in old:
                continue
            s = {"d": old[key]["d"], "c": old[key]["c"]}     # 取れなかった日は前回の分を残す
        series[key] = {"name": name, "unit": unit, "group": group, "sym": sym, **s}
        print(f"  {sym}: {len(s['d'])}日 最新 {s['d'][-1]} {s['c'][-1]}", flush=True)
        time.sleep(0.3)
    try:                                   # 実質金利(10年)。米財務省と日本証券業協会から(build_real.py)
        import build_real
        got = build_real.series((datetime.date.today() - datetime.timedelta(days=372)).isoformat())
        for k in ("us_real", "jp_real"):
            if k in got:
                series[k] = got[k]
            elif k in old:
                series[k] = old[k]          # 取れなかった日は前回の分を残す
    except Exception as e:  # noqa: BLE001
        print(f"実質金利の作成に失敗: {e}", flush=True)
    if not series:
        raise SystemExit("1本も取れなかった")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    out = {"updated": max(s["d"][-1] for s in series.values()),
           "fetched": datetime.datetime.now().isoformat(timespec="seconds"), "series": series}
    OUT.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"data_miru/data.json: {len(series)}本", flush=True)
    try:
        import build_cds
        build_cds.main()
    except Exception as e:  # noqa: BLE001
        print(f"cds.json の作成に失敗: {e}", flush=True)
    try:
        import build_ramp_tokens
        build_ramp_tokens.main()
    except BaseException as e:  # noqa: BLE001  SystemExit も握りつぶして他を止めない
        print(f"ramp.json の作成に失敗: {e}", flush=True)


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
