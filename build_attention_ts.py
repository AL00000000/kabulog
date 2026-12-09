# -*- coding: utf-8 -*-
"""「注目銘柄」タブの騰落率時系列(直近20営業日の前日比%)と20日平均売買代金(百万円・終値×出来高)を作る。

入力: docs/data_personal/bottom-up.json(銘柄と列の並び timeseries_order)
      docs/data_groups/prices.json(build_group_prices.py が毎日書く終値。分割補正済み)
      docs/data_groups/us_prices.json(fetch_us_prices.py が書く米国株の終値。東証コードでない銘柄)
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
US = BASE / "docs" / "data_groups" / "us_prices.json"
OUT = BASE / "docs" / "data_groups" / "attention_ts.json"
DAYS = 20


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def us_col(u, dates, n, fx):
    """米国株を東証の日付に当てはめる。東証の日付Dには「Dより前に終わった最後の米国の取引日」の終値を使う
    (米国の取引は日本時間の翌朝に終わるため)。その間に米国の取引が無ければ空欄。"""
    ud, uc, uv = u["d"], u["c"], u["v"]
    same = bool(u.get("same_day"))          # アジアの市場は東証と同じ日付の終値
    fx = u.get("fx") or fx

    def idx(day):
        k = -1
        for j, x in enumerate(ud):
            if x < day or (same and x == day):
                k = j
        return k

    pct = []
    for i in range(len(dates) - n, len(dates)):
        a, b = idx(dates[i - 1]), idx(dates[i])
        pct.append(round((uc[b] / uc[a] - 1) * 100, 2) if a >= 0 and b > a and uc[a] else None)
    tv = None
    if fx and ud:
        k = len(ud)
        tv = round(sum(uc[j] * uv[j] for j in range(max(0, k - 20), k)) / min(20, k) * fx / 1e6, 1)
    return {"close": uc[-1] if uc else None, "tv": tv, "p": pct, "us": True, "us_date": ud[-1] if ud else None,
            "cur": u.get("cur") or "USD", "sym": u.get("sym") or ""}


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
    us = load(US) if US.exists() else {"stocks": {}}
    cols, skipped = [], []
    for code in codes:
        if not re.fullmatch(r"\d[0-9A-Z]{3}", code):
            u = (us.get("stocks") or {}).get(code)
            if not u or not u.get("d"):
                skipped.append({"code": code, "name": names[code], "why": "海外株の株価データがまだ無い"})
                continue
            cols.append({"code": code, "name": names[code], "theme": themes[code], **us_col(u, dates, n, us.get("fx"))})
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
