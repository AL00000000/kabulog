# -*- coding: utf-8 -*-
"""新新高値×パーフェクトオーダー(株価条件だけ・業績条件なし)のシグナルを2005年から作る。
条件は cache_period/ss_bt.py と同じ: 上場来高値更新・前回の上場来高値が6か月以上前・売買代金10億円以上・
終値>10日線>20>50>100>200日線・10日平均出来高50万株以上・時価総額300億円超。
注意: 日足パネルは今も上場している銘柄だけ(上場廃止は入っていない=生き残りバイアス)。
"""
import json, os, pickle
from pathlib import Path
import numpy as np, pandas as pd
ROOT = Path(__file__).resolve().parent.parent
C, H, V = pickle.load(open(ROOT / "cache_period" / "ss_panel.pkl", "rb"))
cm = H.cummax(); prev = cm.shift(1); newmax = H > prev
upd = newmax | (H.notna() & prev.isna())
dates = pd.DataFrame(np.where(upd, C.index.values[:, None], np.datetime64("NaT", "ns")), index=C.index, columns=C.columns).ffill().shift(1)
tv = C * V
ma = {n: pd.DataFrame({c: C[c].dropna().rolling(n, min_periods=n).mean() for c in C.columns}).reindex(C.index) for n in (10, 20, 50, 100, 200)}
v10 = V.rolling(10, min_periods=10).mean()
popx = (C > ma[10]) & (ma[10] > ma[20]) & (ma[20] > ma[50]) & (ma[50] > ma[100]) & (ma[100] > ma[200])
win = C.index[(C.index >= pd.Timestamp("2005-01-04")) & (C.index <= pd.Timestamp("2026-11-30"))]
sh = json.load(open(ROOT / "kensho_yearly" / "data" / "shares_now.json"))
def shares_at(c, day):
    p = ROOT / "kensho_yearly" / "data" / "shares_hist" / f"{c}.json"
    if p.exists():
        h = json.load(open(p)); past = [v for d, v in h if d <= day]
        if past: return past[-1]
        if h: return h[0][1]
    return sh.get(c)
sig = []
for d in win:
    m = newmax.loc[d] & (tv.loc[d] >= 10e8) & popx.loc[d] & (v10.loc[d] >= 500000)
    cut = d - pd.DateOffset(months=6)
    for c in m.index[m.fillna(False).values]:
        p = dates.at[d, c]
        if pd.isna(p) or p > cut: continue
        ds = d.strftime("%Y-%m-%d")
        if C.at[d, c] * (shares_at(c, ds) or 0) / 1e8 <= 300: continue
        sig.append({"day": ds, "code": c, "prior": p.strftime("%Y-%m-%d")})
print(len(sig))
json.dump(sig, open(ROOT / "cache_period" / "pyr_signals_long.json", "w"))
