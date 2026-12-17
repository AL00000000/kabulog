# -*- coding: utf-8 -*-
"""時価総額500億円以上の全銘柄について、その日の終値と前日比(%)を記録する(本人の指示・2026-12-17)。

  py fetch_ret500.py            引け後(16:00以降)に実行。今日の分を docs/data_ret500/<日付>.json に書く
  py fetch_ret500.py --check    保存せず、株数の抜け・ずれだけを調べて株探から取り直す(引け前でも可)

定義
- 対象: 国内の取引所に上場する普通株(東証のほか名証・福証・札証の単独上場も含む)。ETF・REIT・優先株/種類株・TOKYO PRO Market は含まない
- 時価総額: その日の終値 × 発行済株式数(株探・自己株式を含む)。株ログのほかのタブの「500億円」と同じ数え方
- 騰落率: 前営業日の終値 → その日の終値。分割は調整、配当落ちは調整しない
- その日に取引が無かった銘柄は、騰落率を空にして最後に付いた終値だけ残す
取得元: TradingView のスクリーナー(約20分遅れ。非公式なので仕様変更で止まりうる)、株数は株探
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import statistics
import sys
import time
import urllib.request

import fetch_period as fp
from fetch_po import BASE, HOLIDAYS, JST, URL, sectors
from short_name import short

OUT = BASE / "docs" / "data_ret500"
MIN_CAP = 500          # 億円
COLS = ["name", "description", "close", "change", "change_abs", "volume", "exchange", "typespecs", "time",
        "total_shares_outstanding", "is_primary"]
PRO: list[dict] = []
MARKET = {"TSE": "東証", "NAG": "名証", "FSE": "福証", "SAPSE": "札証"}


def scan() -> dict[str, dict]:
    body = json.dumps({"columns": COLS, "filter": [{"left": "type", "operation": "equal", "right": "stock"}],
                       "options": {"lang": "ja"}, "sort": {"sortBy": "name", "sortOrder": "asc"},
                       "range": [0, 8000]}).encode()
    for i in range(4):
        try:
            req = urllib.request.Request(URL, data=body, headers={
                "Content-Type": "application/json", "User-Agent": "Mozilla/5.0 kabulog/ret500"})
            with urllib.request.urlopen(req, timeout=60) as r:
                d = json.load(r)
            break
        except Exception as e:  # noqa: BLE001
            if i == 3:
                raise
            print(f"  retry {i + 1}: {e}", file=sys.stderr)
            time.sleep(10 * (i + 1))
    assert d["totalCount"] == len(d["data"]), "一部しか返っていない"
    out = {}
    for x in d["data"]:
        s = dict(zip(COLS, x["d"]))
        if "common" not in (s["typespecs"] or []) or not s["close"]:
            continue
        if s["description"].startswith("Ｐ−"):      # TOKYO PRO Market(プロ向け市場)。株探に株数が無い
            PRO.append(s)
            continue
        old = out.get(s["name"])      # 重複上場は東証を優先、無ければ主市場
        rank = (s["exchange"] == "TSE", bool(s["is_primary"]), s["volume"] or 0)
        if old is None or rank > old["rank"]:
            out[s["name"]] = {**s, "rank": rank}
    return out


def fix_shares(uni: dict[str, dict]) -> dict:
    """株数の抜け・ずれを株探で取り直す。TradingViewの株数(自己株を除く)と比べ、分割などで桁が変わったものも拾う"""
    sh = fp.load_json(fp.SHARES, {}) or {}
    today = dt.datetime.now(JST).date().isoformat()
    todo = []
    for c, s in uni.items():
        n, tv = (sh.get(c) or {}).get("n"), s["total_shares_outstanding"]
        est = s["close"] * max(n or 0, tv or 0) / 1e8
        if (n or tv) and est < MIN_CAP * 0.6:
            continue
        near = n and abs(s["close"] * n / 1e8 / MIN_CAP - 1) < 0.1      # 境目の前後10%は新しい株数で判定
        if not n or (tv and not 0.98 <= n / tv <= 1.35) or near:
            if (sh.get(c) or {}).get("d") != today:
                todo.append(c)
    print(f"株数を株探で確認 {len(todo)}銘柄", flush=True)
    for c in todo:
        n = None
        for _ in range(3):
            try:
                n = fp.fetch_shares(c)
                break
            except Exception as e:  # noqa: BLE001
                print(f"  {c}: {e}", file=sys.stderr)
                time.sleep(5)
        old = (sh.get(c) or {}).get("n")
        if n and old and n != old:
            print(f"  {c} {uni[c]['description']}: {old:,} → {n:,}")
        if n:
            sh[c] = {"n": n, "d": today}
        else:
            print(f"  {c} {uni[c]['description']}: 株探で株数が取れない")
        time.sleep(3)
    if todo:
        cur = fp.load_json(fp.SHARES, {}) or {}
        cur.update({c: sh[c] for c in todo if c in sh})
        fp.save_json(fp.SHARES, cur, compact=True)
    return sh


def not_stock(c: str, desc: str, exch: str, sec: dict) -> bool:
    """普通株でないもの。TradingViewはREITや外国株も common で返すので自前で落とす(2026-12-17 に混入を見つけて追加)。
    REIT・インフラファンド = 名前に「投資法人」。東証で業種が無い数字だけのコード = 外国株など(1773 ワイ・ティー・エル等)。
    新規上場はアルファベット入りのコードで業種がまだ無いことがあるので残す。名証などの単独上場はもともと業種が無いので東証だけで見る"""
    if "投資法人" in desc:
        return True
    return exch == "TSE" and not sec.get(c) and c.isdigit()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    now = dt.datetime.now(JST)
    today = now.date().isoformat()
    hol = fp.load_json(HOLIDAYS, {}) or {}
    hol = set(hol if isinstance(hol, list) else (hol.get("dates") or hol.keys()))
    if not a.check:
        if now.weekday() >= 5 or today in hol:
            print("休場日なので何もしない")
            return 0
        if now.strftime("%H:%M") < "16:00":
            print("終値がまだ出ていない(16:00以降に実行)", file=sys.stderr)
            return 1
    uni = scan()
    sh = fix_shares(uni)
    sec = sectors()
    rows, unk = [], []
    for c, s in uni.items():
        if not_stock(c, s["description"], s["exchange"], sec):
            continue
        n = (sh.get(c) or {}).get("n")
        if not n:
            if s["close"] * (s["total_shares_outstanding"] or 0) / 1e8 >= MIN_CAP or not s["total_shares_outstanding"]:
                unk.append(f"{c} {s['description']}")
            continue
        cap = s["close"] * n / 1e8
        if cap < MIN_CAP:
            continue
        day = dt.datetime.fromtimestamp(s["time"], JST).date().isoformat() if s["time"] else None
        on = day == today and bool(s["volume"])
        rows.append({"c": c, "n": short(c, s["description"]), "m": MARKET.get(s["exchange"], s["exchange"]), "s": sec.get(c, ""),
                     "cap": round(cap, 1), "close": s["close"], "chg": round(s["change"], 2) if on and s["change"] is not None else None,
                     "diff": round(s["change_abs"], 1) if on and s["change_abs"] is not None else None,
                     "tv": round(s["close"] * (s["volume"] or 0) / 1e8, 2) if on else 0, "last": None if on else day})
    rows.sort(key=lambda r: (r["chg"] is None, -(r["chg"] or 0)))
    v = [r["chg"] for r in rows if r["chg"] is not None]
    out = {"date": today, "fetched": now.isoformat(timespec="minutes"), "min_cap": MIN_CAP, "unknown": unk,
           "up": sum(x > 0 for x in v), "down": sum(x < 0 for x in v), "flat": sum(x == 0 for x in v),
           "none": len(rows) - len(v), "mean": round(statistics.mean(v), 2) if v else None,
           "median": round(statistics.median(v), 2) if v else None, "rows": rows}
    print({k: x for k, x in out.items() if k != "rows"}, "銘柄", len(rows))
    if a.check:
        print("PRO Market", len(PRO), sorted((round(s["close"] * (s["total_shares_outstanding"] or 0) / 1e8), s["description"]) for s in PRO)[-4:])
        print([(r["c"], r["n"], r["chg"]) for r in rows[:5] + rows[-12:]])
        return 0
    if len(v) < 1000:        # 取得元がまだ今日の足に切り替わっていない等。中途半端な記録を残さない
        print("今日の値が1,000銘柄に満たないので保存しない", file=sys.stderr)
        return 1
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{today}.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    dates = sorted(p.stem for p in OUT.glob("20*.json"))
    hist = sorted(p.stem for p in (OUT / "h").glob("20*.json"))   # 2017〜2026-12-16 の再現分(cache_period/ret500_build.py)
    (OUT / "index.json").write_text(json.dumps({"updated": dates[-1], "dates": dates, "hist": hist}), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
