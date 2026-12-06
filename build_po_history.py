# -*- coding: utf-8 -*-
"""パーフェクトオーダータブの過去分を、毎年の「年初(大発会)」と「7/1(当日か直後の営業日)」で再現する。

  py build_po_history.py            株価側の候補を作り、Yahoo業績キャッシュで絞って書き出す
  py build_po_history.py --fetch    足りないYahoo業績を取ってから同上(--reuse で株価側の候補を使い回す)

条件(fetch_po.py と同じチロ方式をできる範囲で):
  終値 > SMA10 > SMA20 > SMA50 > SMA100 > SMA200(日足・分割調整済み)  → "days"
  終値 > SMA5 > SMA25 > SMA75(2026-12-06 本人の指示で追加)            → "days5"
  時価総額 > 300億円(終値 × 発行済株式数の概算)
  10日平均出来高 50万株以上(分割調整済みの株数)
  EPS > 0・ROE 10%以上(Yahooの通期 純利益>0・純利益/期末自己資本。期末から3か月たった決算だけを使う=当時わかっていた値)
  ※無料で取れる業績は2023年度ぶん(4期)からしか無い(Yahoo・IRBANKとも)。それより前の時点は業績条件を判定できず、
    株価・出来高・時価総額の条件だけで載せて「業績未判定」の印を付ける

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
FYC = BASE / "cache_yahoo_fy"
OUT = BASE / "docs" / "data_po" / "history.json"
CAND = BASE / "cache_period" / "po_history_candidates.json"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0 Safari/537.36"
LAG_MONTHS = 3
PATTERNS = {"days": [10, 20, 50, 100, 200], "days5": [5, 25, 75]}   # days5 は 2026-12-06 本人の指示で追加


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
    ma = {n: C.rolling(n, min_periods=n).mean() for n in (5, 10, 20, 25, 50, 75, 100, 200)}
    v10 = V.fillna(0).rolling(10, min_periods=10).mean()
    chg = C.pct_change(fill_method=None) * 100
    allsnaps = {}
    for key, chain in PATTERNS.items():
      snaps = allsnaps[key] = {}
      for d in snapshot_days(C.index):
        i = C.index.get_loc(d)
        if i < 200:
            continue
        c = C.loc[d]
        ok = c.notna() & (c > ma[chain[0]].loc[d]) & (v10.loc[d] >= 500_000)
        for a, b in zip(chain, chain[1:]):
            ok &= ma[a].loc[d] > ma[b].loc[d]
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
                "mcap": round(mcap), "gap200": None if pd.isna(ma[200].at[d, code]) else round((float(c[code]) / float(ma[200].at[d, code]) - 1) * 100, 1),
                "listed": int(C[code].iloc[:i + 1].notna().sum()),
            })
        snaps[ds] = rows
        print(key, ds, len(rows), "(株価・出来高・時価総額の条件まで)")
    CAND.parent.mkdir(exist_ok=True)
    CAND.write_text(json.dumps(allsnaps, ensure_ascii=False), encoding="utf8")
    return allsnaps


def fetch_yahoo_fy(codes: list[str]):
    """Yahooの通期 純利益・自己資本(2023年度以降の4期ほど)を cache_yahoo_fy/{code}.json に置く"""
    import threading
    FYC.mkdir(exist_ok=True)
    todo = [c for c in codes if not (FYC / f"{c}.json").exists()]
    print(f"Yahoo 業績 取得 {len(todo)} 銘柄", flush=True)
    lock = threading.Lock()

    def work():
        while True:
            with lock:
                if not todo:
                    return
                c = todo.pop()
            url = (f"https://query1.finance.yahoo.com/ws/fundamentals-timeseries/v1/finance/timeseries/{c}.T"
                   f"?type=annualNetIncomeCommonStockholders,annualStockholdersEquity&period1=946684800&period2={int(time.time())}")
            for t in range(4):
                try:
                    d = json.load(urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=30))
                    v = {}
                    for r in d["timeseries"]["result"] or []:
                        k = r["meta"]["type"][0]
                        for x in r.get(k) or []:
                            if x and x.get("reportedValue"):
                                v.setdefault(x["asOfDate"], {})["ni" if "NetIncome" in k else "eq"] = x["reportedValue"]["raw"]
                    (FYC / f"{c}.json").write_text(json.dumps(sorted(v.items())), encoding="utf8")
                    break
                except Exception:  # noqa: BLE001
                    time.sleep(5 * (t + 1))

    ts = [threading.Thread(target=work) for _ in range(6)]
    [t.start() for t in ts]
    [t.join() for t in ts]


def fy_table(code: str) -> list[tuple[str, float | None, float | None]]:
    """[(決算期末, 純利益, ROE%)]"""
    p = FYC / f"{code}.json"
    if not p.exists():
        return []
    out = []
    for end, v in json.loads(p.read_text(encoding="utf8")):
        ni, eq = v.get("ni"), v.get("eq")
        roe = ni / eq * 100 if ni is not None and eq else None
        out.append((end, ni, roe))
    return sorted(out)


def known_fy(tbl, day: str):
    lim = (pd.Timestamp(day) - pd.DateOffset(months=LAG_MONTHS)).strftime("%Y-%m-%d")
    past = [x for x in tbl if x[0] <= lim]
    return past[-1] if past else None


def main() -> int:
    allsnaps = json.loads(CAND.read_text(encoding="utf8")) if "--reuse" in sys.argv and CAND.exists() else build_candidates()
    codes = sorted({r["code"] for snaps in allsnaps.values() for rows in snaps.values() for r in rows})
    if "--fetch" in sys.argv:
        fetch_yahoo_fy(codes)
    with SECTOR.open(encoding="utf-8-sig") as fh:
        rows_ = list(csv.DictReader(fh))
    sec = {r["コード"]: r["33業種"] for r in rows_}
    names = {r["コード"]: r.get("銘柄名", "") for r in rows_}
    res, RT = {}, {}

    def rating(code, day):
        if code not in RT:
            b = json.loads((BARS / f"{code}.json").read_text(encoding="utf8"))
            df = pd.DataFrame([x for x in b if x[4]], columns=list("dohlcv")).set_index("d")
            df["v"] = df["v"].fillna(0)
            RT[code] = ratings(df, ichi_shift=0, trend="sma50")
        t = RT[code]
        return t.loc[day] if day in t.index else None

    for key, snaps in allsnaps.items():
     out = res[key] = {}
     for day, rows in snaps.items():
        keep, n_unj = [], 0
        for r in rows:
            fy = known_fy(fy_table(r["code"]), day)
            if fy and fy[1] is not None and fy[2] is not None:
                if fy[1] <= 0 or fy[2] < 10:
                    continue
                biz = {"roe": round(fy[2], 1), "fy": fy[0][:7]}
            else:
                biz = {"roe": None, "unj": 1}   # その時点で分かる業績が手元に無い=業績条件は未判定
                n_unj += 1
            x = rating(r["code"], day)
            tv = {} if x is None else {"ra": round(float(x["all"]), 2), "rm": round(float(x["ma"]), 2), "ro": round(float(x["osc"]), 2)}
            keep.append({**r, **tv, **biz, "name": names.get(r["code"]) or r["code"], "sector": sec.get(r["code"], "")})
        keep.sort(key=lambda x: -x["vol"])
        out[day] = keep
        print(key, day, f"株価条件 {len(rows)} → 掲載 {len(keep)}(うち業績未判定 {n_unj})")
    add_short_and_returns(res)
    meta = {"generated": pd.Timestamp.now(tz="Asia/Tokyo").strftime("%Y-%m-%d %H:%M")}
    OUT.write_text(json.dumps({"meta": meta, **res}, ensure_ascii=False, separators=(",", ":")), encoding="utf8")
    print("書き出し", OUT)
    return 0


def add_short_and_returns(res: dict):
    """略称(short_name.py)と、1か月・3か月・6か月・1年前の終値からの騰落率(%・暦の月で数える)を足す"""
    from short_name import short
    S = {}
    for snaps in res.values():
        for day, rows in snaps.items():
            d = pd.Timestamp(day)
            for r in rows:
                r["short"] = short(r["code"], r.get("name"))
                if r["code"] not in S:
                    b = json.loads((BARS / f"{r['code']}.json").read_text(encoding="utf8"))
                    S[r["code"]] = pd.Series([x[4] for x in b if x[4]], index=pd.to_datetime([x[0] for x in b if x[4]]))
                c = S[r["code"]]
                now = c[c.index <= d]
                for k, m in (("r1m", 1), ("r3m", 3), ("r6m", 6), ("r1y", 12)):
                    base = c[c.index <= d - pd.DateOffset(months=m)]
                    r[k] = None if base.empty or now.empty else round((now.iloc[-1] / base.iloc[-1] - 1) * 100, 1)


if __name__ == "__main__":
    sys.exit(main())
