# -*- coding: utf-8 -*-
"""POランキングの過去分を、毎年の「年初(大発会)」と「7/1(当日か直後の営業日)」で再現する。

  py build_po_history.py            株価側の候補を作り、IRBANKの業績キャッシュで絞って書き出す
  py build_po_history.py --fetch    足りないIRBANK業績(年次CSV)をゆっくり取ってから同上

条件(fetch_po.py と同じチロ方式をできる範囲で):
  終値 > SMA10 > SMA20 > SMA50 > SMA100 > SMA200(日足・分割調整済み)
  時価総額 > 300億円(終値 × 発行済株式数の概算)
  10日平均出来高 50万株以上(分割調整済みの株数)
  EPS > 0・ROE 10%以上(IRBANKの年次実績。期末から3か月たった決算だけを使う=当時わかっていた値)

再現の限界(ページの注記にも書く):
- 日足は kensho_yearly/data/bars(Yahoo・今上場している銘柄だけ)。上場廃止した銘柄は入らない
- 株式数は2023年以降はYahooの期末値、それより前は今の株式数。増資・自社株買いの分だけ時価総額がずれる
- 出来高は後の株式分割で調整済み。当時の画面の出来高とは分割の分だけ違う
- TradingViewはEPS・ROEを直近12か月(TTM)で見るが、ここは直近の通期実績
- テクニカル評価(強い買い等)は TradingView が過去値を出さないので、tvrating.py で日足から計算し直す。
  2026-12-04の実値33件との照合: 移動平均の評価は33件一致、オシレーターと総合は31件一致(残り2件はオシレーター1個分のずれ)
出力: docs/data_po/history.json
"""
from __future__ import annotations

import csv
import io
import json
import sys
import time
import urllib.request
from pathlib import Path

from tvrating import ratings

import numpy as np
import pandas as pd

BASE = Path(__file__).resolve().parent
BARS = BASE / "kensho_yearly" / "data" / "bars"
SH_NOW = BASE / "kensho_yearly" / "data" / "shares_now.json"
SH_HIST = BASE / "kensho_yearly" / "data" / "shares_hist"
NAMES = BASE / "docs" / "data_sector33" / "prices.json"
SECTOR = BASE / "sector33.csv"
IRB = BASE / "cache_irbank_fy"
OUT = BASE / "docs" / "data_po" / "history.json"
CAND = BASE / "cache_period" / "po_history_candidates.json"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0 Safari/537.36"
LAG_MONTHS = 3


def load_panel():
    close, vol = {}, {}
    for p in BARS.glob("*.json"):
        b = json.loads(p.read_text(encoding="utf8"))
        b = [x for x in b if x[4]]
        if len(b) < 210:
            continue
        idx = pd.to_datetime([x[0] for x in b])
        close[p.stem] = pd.Series([x[4] for x in b], index=idx)
        vol[p.stem] = pd.Series([x[5] or 0 for x in b], index=idx)
    C = pd.DataFrame(close)
    days = C.index
    # Yahooが休場日に前日値を複製することがあるので、12/31〜1/3 を落とす
    days = days[~(((days.month == 12) & (days.day == 31)) | ((days.month == 1) & (days.day <= 3)))]
    # 値のある銘柄が前後の日より極端に少ない日(Yahooの飛び日)を落とす
    cnt = C.reindex(days).notna().sum(axis=1)
    med = cnt.rolling(21, center=True, min_periods=1).median()
    days = days[(cnt >= med * 0.8).values]
    C = C.reindex(days)
    V = pd.DataFrame(vol).reindex(days)
    return C, V


def snapshot_days(idx: pd.DatetimeIndex) -> list[pd.Timestamp]:
    out = []
    for y in range(idx[0].year, idx[-1].year + 1):
        for m in (1, 7):
            s = idx[idx >= pd.Timestamp(y, m, 1)]
            s = s[s < pd.Timestamp(y, m, 1) + pd.Timedelta(days=10)]
            if len(s):
                out.append(s[0])
    return out


def shares_at(code: str, day: str, now: dict) -> float | None:
    p = SH_HIST / f"{code}.json"
    if p.exists():
        h = json.loads(p.read_text(encoding="utf8"))
        past = [v for d, v in h if d <= day]
        if past:
            return past[-1]
        if h and day >= "2023-01-01":
            return h[0][1]
    return now.get(code)


def build_candidates():
    C, V = load_panel()
    now = json.loads(SH_NOW.read_text(encoding="utf8"))
    ma = {n: C.rolling(n, min_periods=n).mean() for n in (10, 20, 50, 100, 200)}
    v10 = V.fillna(0).rolling(10, min_periods=10).mean()
    chg = C.pct_change(fill_method=None) * 100
    snaps = {}
    for d in snapshot_days(C.index):
        i = C.index.get_loc(d)
        if i < 200:
            continue
        c = C.loc[d]
        ok = c.notna() & (c > ma[10].loc[d]) & (ma[10].loc[d] > ma[20].loc[d]) & (ma[20].loc[d] > ma[50].loc[d]) \
            & (ma[50].loc[d] > ma[100].loc[d]) & (ma[100].loc[d] > ma[200].loc[d]) & (v10.loc[d] >= 500_000)
        ds = d.strftime("%Y-%m-%d")
        rows = []
        for code in c.index[ok.fillna(False).values]:
            sh = shares_at(code, ds, now)
            if not sh:
                continue
            mcap = c[code] * sh / 1e8
            if mcap <= 300:
                continue
            rows.append({
                "code": code, "close": round(float(c[code]), 1), "chg": None if pd.isna(chg.at[d, code]) else round(float(chg.at[d, code]), 2),
                "vol": int(V.at[d, code] or 0), "tv": round(float(c[code]) * float(V.at[d, code] or 0) / 1e8, 1),
                "mcap": round(mcap), "gap200": round((float(c[code]) / float(ma[200].at[d, code]) - 1) * 100, 1),
                "listed": int(C[code].iloc[:i + 1].notna().sum()),
            })
        snaps[ds] = rows
        print(ds, len(rows), "(株価・出来高・時価総額の条件まで)")
    CAND.parent.mkdir(exist_ok=True)
    CAND.write_text(json.dumps(snaps, ensure_ascii=False), encoding="utf8")
    return snaps


def fetch_irbank(codes: list[str]):
    IRB.mkdir(exist_ok=True)
    todo = [c for c in codes if not (IRB / f"{c}.csv").exists()]
    print(f"IRBANK 取得 {len(todo)} 銘柄(取得済み {len(codes) - len(todo)})", flush=True)
    wait = 4.0
    for n, code in enumerate(todo, 1):
        for t in range(40):
            try:
                req = urllib.request.Request(f"https://f.irbank.net/files/{code}/fy-profit-and-loss.csv", headers={"User-Agent": UA})
                with urllib.request.urlopen(req, timeout=30) as r:
                    s = r.read().decode("utf-8-sig", "replace")
            except urllib.error.HTTPError as e:
                if e.code == 404:
                    s = ""
                else:
                    s = None
            except Exception:  # noqa: BLE001
                s = None
            if s is not None and "表示制限中" not in s:
                (IRB / f"{code}.csv").write_text(s, encoding="utf8")
                break
            wait = min(wait * 1.5, 30)
            print(f"  制限中 {code} 待ち{wait * 10:.0f}秒", flush=True)
            time.sleep(wait * 10)
        else:
            print("  取れないので中断", flush=True)
            return
        time.sleep(wait)
        if n % 50 == 0:
            wait = max(4.0, wait * 0.8)
            print(f"  {n}/{len(todo)}", flush=True)


def fy_table(code: str) -> list[tuple[str, float | None, float | None]]:
    """[(決算期末 YYYY-MM-末日, EPS, ROE)]。読めない値は None"""
    p = IRB / f"{code}.csv"
    if not p.exists():
        return []
    out = []
    lines = [l for l in p.read_text(encoding="utf8").splitlines() if l.strip()]
    hdr = next((i for i, l in enumerate(lines) if l.startswith("年度,")), None)
    if hdr is None:
        return []
    for r in csv.DictReader(io.StringIO("\n".join(lines[hdr:]))):
        y = (r.get("年度") or "").strip()
        if len(y) != 7 or "/" not in y:
            continue
        def num(k):
            v = (r.get(k) or "").strip()
            try:
                return float(v)
            except ValueError:
                return None
        end = (pd.Timestamp(y.replace("/", "-") + "-01") + pd.offsets.MonthEnd(0)).strftime("%Y-%m-%d")
        out.append((end, num("EPS"), num("ROE")))
    return sorted(out)


def known_fy(tbl, day: str):
    lim = (pd.Timestamp(day) - pd.DateOffset(months=LAG_MONTHS)).strftime("%Y-%m-%d")
    past = [x for x in tbl if x[0] <= lim]
    return past[-1] if past else None


def main() -> int:
    snaps = build_candidates()
    codes = sorted({r["code"] for rows in snaps.values() for r in rows})
    if "--fetch" in sys.argv:
        fetch_irbank(codes)
    names = {}
    with SECTOR.open(encoding="utf-8-sig") as fh:
        sec = {r["コード"]: r["33業種"] for r in csv.DictReader(fh)}
        fh.seek(0)
        names2 = {r["コード"]: r.get("銘柄名", "") for r in csv.DictReader(fh)}
    out, missing, RT = {}, set(), {}

    def rating(code, day):
        if code not in RT:
            b = json.loads((BARS / f"{code}.json").read_text(encoding="utf8"))
            df = pd.DataFrame([x for x in b if x[4]], columns=list("dohlcv")).set_index("d")
            df["v"] = df["v"].fillna(0)
            RT[code] = ratings(df, ichi_shift=0, trend="sma50")
        t = RT[code]
        return t.loc[day] if day in t.index else None
    for day, rows in snaps.items():
        keep = []
        for r in rows:
            tbl = fy_table(r["code"])
            if not tbl:
                missing.add(r["code"])
                continue
            fy = known_fy(tbl, day)
            if not fy or fy[1] is None or fy[2] is None or fy[1] <= 0 or fy[2] < 10:
                continue
            x = rating(r["code"], day)
            tv = {} if x is None else {"ra": round(float(x["all"]), 2), "rm": round(float(x["ma"]), 2), "ro": round(float(x["osc"]), 2)}
            keep.append({**r, **tv, "name": names.get(r["code"]) or names2.get(r["code"]) or r["code"],
                         "sector": sec.get(r["code"], ""), "roe": round(fy[2], 1), "fy": fy[0][:7]})
        keep.sort(key=lambda x: -x["vol"])
        out[day] = keep
        print(day, f"候補{len(rows)} → 業績条件後 {len(keep)}")
    if missing:
        print(f"IRBANK業績が無い銘柄 {len(missing)}(除外した)。--fetch で取る")
    meta = {"generated": pd.Timestamp.now(tz="Asia/Tokyo").strftime("%Y-%m-%d %H:%M"),
            "missing_fundamentals": len(missing)}
    OUT.write_text(json.dumps({"meta": meta, "days": out}, ensure_ascii=False, separators=(",", ":")), encoding="utf8")
    print("書き出し", OUT)
    return 0


if __name__ == "__main__":
    sys.exit(main())
