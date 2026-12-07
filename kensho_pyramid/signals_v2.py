# -*- coding: utf-8 -*-
"""新新高値シグナル(本人指定ルール 2026-12-07 版)を2005年から作る。
条件: 上場来高値(日中高値)を更新・前回の上場来高値が6か月以上前・判定日より前20営業日の平均売買代金30億円以上・時価総額500億円以上。
パーフェクトオーダー・出来高・業績の条件は付けない。
注意: 日足パネルは2000年から・今も上場している銘柄だけ。2000年より前から上場している銘柄の「上場来」は2000年以降の最高値。
出力: cache_period/pyr_signals_v2.json [{day, code, prior, mcap, tv20}]
"""
import json, pickle
from pathlib import Path
import numpy as np, pandas as pd
ROOT = Path(__file__).resolve().parent.parent
C, H, V = pickle.load(open(ROOT / "cache_period" / "ss_panel.pkl", "rb"))
cm = H.cummax(); prev = cm.shift(1); newmax = H > prev
upd = newmax | (H.notna() & prev.isna())
dates = pd.DataFrame(np.where(upd, C.index.values[:, None], np.datetime64("NaT", "ns")), index=C.index, columns=C.columns).ffill().shift(1)
tv20 = (C * V).shift(1).rolling(20, min_periods=20).mean()
win = C.index[(C.index >= pd.Timestamp("2005-01-04")) & (C.index <= pd.Timestamp("2026-11-30"))]
sh = json.load(open(ROOT / "kensho_yearly" / "data" / "shares_now.json"))
hist = {}
def shares_at(c, day):
    if c not in hist:
        p = ROOT / "kensho_yearly" / "data" / "shares_hist" / f"{c}.json"
        hist[c] = json.load(open(p)) if p.exists() else []
    h = hist[c]; past = [v for d, v in h if d <= day]
    if past: return past[-1]
    if h: return h[0][1]
    return sh.get(c)
sig = []
for d in win:
    m = newmax.loc[d] & (tv20.loc[d] >= 30e8)
    cut = d - pd.DateOffset(months=6)
    for c in m.index[m.fillna(False).values]:
        p = dates.at[d, c]
        if pd.isna(p) or p > cut: continue
        ds = d.strftime("%Y-%m-%d")
        mc = C.at[d, c] * (shares_at(c, ds) or 0) / 1e8
        if mc < 500: continue
        sig.append({"day": ds, "code": c, "prior": p.strftime("%Y-%m-%d"), "mcap": round(mc), "tv20": round(tv20.at[d, c] / 1e8, 1)})
print(len(sig), sig[:2], sig[-2:])
import collections; print(collections.Counter(s["day"][:4] for s in sig))
json.dump(sig, open(ROOT / "cache_period" / "pyr_signals_v2.json", "w"))

# 買い直し用: 上場来高値を更新した日(6か月の条件なし)で、売買代金30億円以上・時価総額500億円以上
ath = {}
m_all = newmax & (tv20 >= 30e8)
for d in win:
    row = m_all.loc[d]
    ds = d.strftime("%Y-%m-%d")
    for c in row.index[row.fillna(False).values]:
        if C.at[d, c] * (shares_at(c, ds) or 0) / 1e8 >= 500:
            ath.setdefault(ds, []).append(c)
print("上場来高値の日(条件付き)", sum(len(v) for v in ath.values()))
json.dump(ath, open(ROOT / "cache_period" / "pyr_ath_v2.json", "w"))
