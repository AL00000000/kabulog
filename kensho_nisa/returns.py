# -*- coding: utf-8 -*-
"""candidates_2026.csv（300億円未満）と candidates_mid_2026.csv（300〜1000億円）と candidates_ipo_2026.csv（直近1年のIPO）の銘柄に、株価・期間ごとの騰落率・年初来の最大上昇率を足す。出力: data/candidates_2026_ret.csv
Yahooの日足（分割調整済み）を取り直す。基準日は candidates と同じ 2026-12-23 の終値。"""
import json, time, urllib.request
from datetime import datetime, timedelta
from pathlib import Path
import pandas as pd
H = Path(__file__).parent / "data"; RAW = H / "cand_bars.json"
D = pd.concat([pd.read_csv(H / n, encoding="utf-8-sig", dtype={"code": str}) for n in ("candidates_2026.csv", "candidates_mid_2026.csv", "candidates_ipo_2026.csv")], ignore_index=True).drop_duplicates("code", ignore_index=True)
assert D.code.is_unique
B = json.loads(RAW.read_text()) if RAW.exists() else {}
for code in D.code:
    if code in B: continue
    for t in range(4):
        try:
            u = f"https://query1.finance.yahoo.com/v8/finance/chart/{code}.T?range=2y&interval=1d&events=split"
            r = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=30))["chart"]["result"][0]
            q = r["indicators"]["quote"][0]
            B[code] = dict(bars=[[str((datetime(1970, 1, 1) + timedelta(seconds=a + 32400)).date()), h, c] for a, h, c in zip(r["timestamp"], q["high"], q["close"]) if c],
                           split=[[str((datetime(1970, 1, 1) + timedelta(seconds=v["date"] + 32400)).date()), v["splitRatio"]] for v in r.get("events", {}).get("splits", {}).values()])
            break
        except Exception as e: err = e; time.sleep(3 * (t + 1))
    else: print("取得できず", code, err)
    time.sleep(.35)
RAW.write_text(json.dumps(B))
T = pd.Timestamp("2026-12-23"); rows = []
for code in D.code:
    b = pd.DataFrame(B[code]["bars"], columns=["d", "h", "c"]); b.index = pd.to_datetime(b.d); b = b.loc[:T]; c = b.c; px = c.iloc[-1]
    def ret(d):  # d 以前の最後の終値から。その時点で上場前なら空欄
        x = c.loc[:d]; return px / x.iloc[-1] - 1 if len(x) else None
    h = b.h.loc["2026-01-01":]; p = c.loc[:"2025-12-31"]; new = not len(p)
    if new: p = c.iloc[:1]  # 今年上場した銘柄は、上場初日の終値を起点にする
    rows.append(dict(code=code, last=c.index[-1].date(), px=px, m1=ret(T - pd.DateOffset(months=1)), m3=ret(T - pd.DateOffset(months=3)), m6=ret(T - pd.DateOffset(months=6)),
                     y=px / p.iloc[-1] - 1 if len(p) else None, mx=h.max() / p.iloc[-1] - 1 if len(p) else None, mxd=h.idxmax().date(), new=new, d0=c.index[0].date(), dd=px / h.max() - 1,
                     jump=(c / c.shift() - 1).loc["2026-01-01":].abs().max(), split=";".join(f"{a} {s}" for a, s in B[code]["split"] if a >= "2026")))
R = pd.DataFrame(rows); R.to_csv(H / "candidates_2026_ret.csv", index=False)
if __name__ == "__main__":
    import sys; sys.stdout.reconfigure(encoding="utf8")
    M = D.merge(R, on="code"); M["diff"] = M.ytd - M.y * 100
    print(len(R), R["last"].value_counts().to_dict(), R.isna().sum().to_dict())
    print("年初来のずれ1pt超\n", M[(M["diff"].abs() > 1) | (M.ytd.isna() != M.y.isna())][["code", "name", "ytd", "y", "px", "cap", "split"]].to_string())
    print("1日で45%超動いた\n", M[M.jump > .45][["code", "name", "jump", "mx", "split"]].to_string())
    print(M.sort_values("mx", ascending=False)[["code", "name", "px", "m1", "m3", "m6", "y", "mx", "mxd", "dd"]].head(8).to_string())
    print((R.mx.dropna() < R.y.dropna()).sum(), R[["m1", "m3", "m6", "y", "mx", "dd"]].describe().round(2).to_string())
