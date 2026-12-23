# -*- coding: utf-8 -*-
"""市場全体が同じくらい上がった「ふだんの日」と最速日の比較(小型低流動×回転率・値動き上位、グロース)。2019-07〜2026-10"""
import sys
import numpy as np, pandas as pd
import analyze as A
sys.stdout.reconfigure(encoding="utf8")
SD = A.Cf.pct_change(fill_method=None).rolling(60, min_periods=40).std()
ev = {A.E(y): y for y in range(2019, 2026)}
R = []
for i in range(A.days.searchsorted(pd.Timestamp("2019-07-16")), len(A.days) - 1):
    k = i - 11
    ok = A.C.iloc[k].notna() & A.C.iloc[i].notna() & (A.V.iloc[i] > 0)
    s = ok & (A.CAP.iloc[k] < 300) & A.TV60.iloc[k].between(.05, 2)
    x = A.Cf.iloc[i] / A.Cf.iloc[i - 1] - 1
    sc = (A.TO.iloc[k][s].rank(pct=True) + SD.iloc[k][s].rank(pct=True)) / 2
    yt = (A.Cf.iloc[k] / A.Cf.iloc[max(0, k - 230)] - 1)[s]
    b = A.w(x[ok])
    R.append((ev.get(i), b, A.w(x[sc.index[sc >= sc.quantile(.8)]]) - b, A.w(x[s & A.G]) - b, A.w(x[yt.index[yt <= yt.quantile(.2)]]) - b))
R = pd.DataFrame(R, columns=["ev", "市場", "回転×値動き上位", "グロース", "年初来下位2割"])
o = R[R.ev.isna()]
for _, r in R[R.ev.notna()].iterrows():
    z = o[(o["市場"] - r["市場"]).abs() < .3]
    print(int(r.ev), f"市場{r['市場']:+.2f} 似た日{len(z)}日", {c: f"{r[c]:+.2f} vs ふだん{z[c].mean():+.2f} 上位{(z[c] >= r[c]).mean() * 100:.0f}%" for c in R.columns[2:]})
