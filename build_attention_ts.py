# -*- coding: utf-8 -*-
"""「注目銘柄」タブの騰落率時系列(直近20営業日の前日比%)と20日平均売買代金(百万円・終値×出来高)を作る。

入力: docs/data_personal/bottom-up.json(銘柄と列の並び timeseries_order)
      docs/data_groups/prices.json(build_group_prices.py が毎日書く終値。分割補正済み)
出力: docs/data_groups/attention_ts.json

build_group_prices.py の最後に呼ばれる。単独でも `py build_attention_ts.py` で作り直せる。
ネットワークには出ない。
"""
import json
import re
import sys
from pathlib import Path

BASE = Path(__file__).parent
LIST = BASE / "docs" / "data_personal" / "bottom-up.json"
PRICES = BASE / "docs" / "data_groups" / "prices.json"
OUT = BASE / "docs" / "data_groups" / "attention_ts.json"
DAYS = 20


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def build():
    lst = load(LIST)
    items = lst.get("items") or []
    order = [str(c).upper() for c in lst.get("timeseries_order") or []]
    codes = list(dict.fromkeys(order + [str(x.get("code") or "").upper() for x in items]))
    names = {str(x.get("code") or "").upper(): x.get("name") or "" for x in items}
    themes = {str(x.get("code") or "").upper(): x.get("theme") or "" for x in items}
    codes = [c for c in codes if c in names]          # リストから消した銘柄は出さない

    pr = load(PRICES)
    dates, stocks = pr["dates"], pr["stocks"]
    n = min(DAYS, len(dates) - 1)
    out_dates = dates[-n:]
    cols, skipped = [], []
    for code in codes:
        if not re.fullmatch(r"\d[0-9A-Z]{3}", code):
            skipped.append({"code": code, "name": names[code], "why": "東証コードではない"})
            continue
        s = stocks.get(code)
        if not s:
            skipped.append({"code": code, "name": names[code], "why": "株価データがまだ無い"})
            continue
        c = s["c"]
        pct = []
        for i in range(len(dates) - n, len(dates)):
            a, b = c[i - 1], c[i]
            pct.append(round((b / a - 1) * 100, 2) if a and b else None)
        cols.append({"code": code, "name": names[code], "close": c[-1], "tv": s.get("tv"), "theme": themes[code], "p": pct})
    out = {"updated": dates[-1], "dates": out_dates, "stocks": cols, "skipped": skipped,
           "groups": lst.get("timeseries_groups") or []}
    OUT.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"attention_ts.json: {len(cols)} 銘柄 / {len(out_dates)} 日 ({out_dates[0]}〜{out_dates[-1]})"
          + (f" / 対象外 {len(skipped)}" if skipped else ""), flush=True)


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    build()
