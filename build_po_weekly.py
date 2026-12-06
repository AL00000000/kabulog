# -*- coding: utf-8 -*-
"""パーフェクトオーダーの「連続週」を出すための、毎週末(その週の最後の営業日)時点の銘柄リストを作る。

  py build_po_weekly.py            毎日の記録(data.json)から、終わった週の週末リストを足す(タスクで毎日実行・金曜に週が確定)
  py build_po_weekly.py --rebuild  2026-06-01 以降の週末を日足から再現し直してから、記録の週を足す

週末リストの出どころ:
- 記録: data.json にその週の最後の営業日の記録があれば、それ(TradingView の取得値)を使う
- 再現: 記録が無い週(記録開始の2026-12-04より前)は、日足から build_po_history.py と同じ条件で再現した値
  (分割調整済みの日足・EPS/ROEはYahooの通期実績・時価総額は株式数の概算。TradingViewの当時の画面とは少しずれうる)
出力: docs/data_po/weekly.json = {"meta", "src": {週末: "rec"|"recon"}, "days": {週末: [コード]}, "days5": {...}}
"""
from __future__ import annotations

import datetime as dt
import json
import sys
from pathlib import Path

import pandas as pd

BASE = Path(__file__).resolve().parent
OUT = BASE / "docs" / "data_po" / "weekly.json"
DATA = BASE / "docs" / "data_po" / "data.json"
HOL = BASE / "docs" / "holidays.json"
START = "2026-06-01"
PATTERNS = {"days": [10, 20, 50, 100, 200], "days5": [5, 25, 75]}


def holidays() -> set[str]:
    try:
        return set(json.loads(HOL.read_text(encoding="utf8"))["dates"])
    except Exception:  # noqa: BLE001
        return set()


def is_bday(d: dt.date, hol: set[str]) -> bool:
    return d.weekday() < 5 and d.isoformat() not in hol


def week_end(d: dt.date, hol: set[str]) -> dt.date:
    """d を含む週(月〜金)の最後の営業日"""
    x = d + dt.timedelta(days=4 - d.weekday())
    while not is_bday(x, hol):
        x -= dt.timedelta(days=1)
    return x


def reconstruct() -> dict:
    import build_po_history as H
    C, V = H.load_panel()
    C = C[C.index >= pd.Timestamp("2025-01-01")]
    V = V.reindex(C.index)
    now = json.loads(H.SH_NOW.read_text(encoding="utf8"))
    ma = {n: C.rolling(n, min_periods=n).mean() for n in (5, 10, 20, 25, 50, 75, 100, 200)}
    v10 = V.fillna(0).rolling(10, min_periods=10).mean()
    idx = C.index[C.index >= pd.Timestamp(START)]
    ends = pd.Series(idx, index=idx).groupby([idx.isocalendar().year, idx.isocalendar().week]).last().tolist()
    last = C.index[-1]
    hol = holidays()
    # 日足の最終日がまだ週の途中なら、その週は入れない
    if last.date() != week_end(last.date(), hol):
        ends = [e for e in ends if e != ends[-1] or e.date() == week_end(e.date(), hol)]
    out = {k: {} for k in PATTERNS}
    codes_all = set()
    for d in ends:
        ds = d.strftime("%Y-%m-%d")
        c = C.loc[d]
        for key, chain in PATTERNS.items():
            ok = c.notna() & (c > ma[chain[0]].loc[d]) & (v10.loc[d] >= 500_000)
            for a, b in zip(chain, chain[1:]):
                ok &= ma[a].loc[d] > ma[b].loc[d]
            keep = []
            for code in c.index[ok.fillna(False).values]:
                sh = H.shares_at(code, ds, now)
                if not sh or c[code] * sh / 1e8 <= 300:
                    continue
                keep.append(code)
            out[key][ds] = keep
            codes_all |= set(keep)
    H.fetch_yahoo_fy(sorted(codes_all))    # 足りない業績だけ取る
    n_unj = 0
    for key in out:
        for ds, keep in out[key].items():
            res = []
            for code in keep:
                fy = H.known_fy(H.fy_table(code), ds)
                if fy and fy[1] is not None and fy[2] is not None:
                    if fy[1] <= 0 or fy[2] < 10:
                        continue
                else:
                    n_unj += 1          # 業績が取れない銘柄は株価条件だけで残す
                res.append(code)
            out[key][ds] = sorted(res)
            print("再現", key, ds, len(res), flush=True)
    print("業績が取れず株価条件だけで残した件数(延べ)", n_unj)
    return out


def main() -> int:
    hol = holidays()
    W = json.loads(OUT.read_text(encoding="utf8")) if OUT.exists() else {"src": {}}
    W.setdefault("src", {})
    if "--rebuild" in sys.argv or not OUT.exists():
        rec = reconstruct()
        for key, weeks in rec.items():
            W[key] = weeks
            for ds in weeks:
                W["src"][ds] = "recon"
    D = json.loads(DATA.read_text(encoding="utf8"))
    for key in PATTERNS:
        days = D.get(key) or {}
        W.setdefault(key, {})
        for ds, rows in days.items():
            d = dt.date.fromisoformat(ds)
            if ds < START or d != week_end(d, hol) or not rows:
                continue                # 週の途中の記録は使わない(金曜=週末の記録で確定)
            W[key][ds] = sorted(r["code"] for r in rows)
            W["src"][ds] = "rec"
    for key in PATTERNS:
        W[key] = dict(sorted(W.get(key, {}).items()))
    W["src"] = dict(sorted(W["src"].items()))
    W["meta"] = {"generated": dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).strftime("%Y-%m-%d %H:%M"), "start": START}
    OUT.write_text(json.dumps(W, ensure_ascii=False, separators=(",", ":")), encoding="utf8")
    print("書き出し", OUT, {k: len(W.get(k, {})) for k in PATTERNS})
    return 0


if __name__ == "__main__":
    sys.exit(main())
