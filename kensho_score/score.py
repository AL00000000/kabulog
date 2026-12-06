# -*- coding: utf-8 -*-
"""買いたい株の点数づけ(本人ルールの±1点の合計)を毎月末に過去へさかのぼって計算し、その後の騰落率で答え合わせする。

入力: data/panel.pkl(load.py)、data/topix1306.json
出力: data/result.pkl(月末ごとの特徴量・点数・その後の騰落率の長い表)

ルールは「その時点までの株価・出来高だけ」で判定する(先読みなし)。
時価総額は「その日の終値(分割調整済み)×現在の発行済株式数」の概算(増資・自社株買いの分はずれる)。
"""
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
P = pd.read_pickle(HERE / "data" / "panel.pkl")
C, H, V = P["close"], P["high"], P["volume"]
SH = pd.Series(P["shares"], dtype="float64").reindex(C.columns)

# ---- ルール定義: (キー, 名前, 本人の向き +1/-1, 説明) ----
RULES = [
    ("po",      "パーフェクトオーダー",     +1, "終値>10日線>20日線>50日線>100日線>200日線"),
    ("big_tv",  "売買代金100億円以上",       +1, "20日平均の売買代金が100億円以上"),
    ("small",   "時価総額500億円以下",       -1, "時価総額(概算)が500億円以下"),
    ("uptrend", "上がっている株",            +1, "終値が200日線より上、かつ200日線が1か月前より上"),
    ("downtrend", "下がっている株",          -1, "終値が200日線より下、かつ200日線が1か月前より下"),
    ("jiwa",    "ジワ下げ",                 -1, "3か月で-10%以下なのに、その間に1日で-7%を超える下げが無い"),
    ("crash",   "一気に下げた",             +1, "10営業日で-20%以下"),
    ("mom",     "異常に強いモメンタム",       +1, "3か月騰落率が全銘柄の上位3%"),
    ("newhigh", "52週新高値",               +1, "直近5営業日に終値で52週高値を更新"),
    ("volsurge", "出来高急増して上昇",        +1, "5日平均出来高が60日平均の2倍以上、かつ5日騰落率がプラス"),
    ("laggard", "出遅れ株",                 -1, "全体(中央値)の6か月騰落率がプラスなのに、全体より20pt以上下"),
    ("crashstrong", "暴落の日に強かった",     +1, "直近6か月で全体の中央値が-2.5%以下だった日の、全体比の平均が+1pt以上"),
]
HORIZONS = {"1m": 21, "3m": 63, "6m": 126, "1y": 252}

# ---- 月末の営業日(2016-01〜) ----
idx = C.index
ends = pd.Series(idx, index=idx).groupby([idx.year, idx.month]).last()
ends = [d for d in ends if d >= pd.Timestamp("2016-01-01")]

ret1 = C.pct_change(fill_method=None)
med1 = ret1.median(axis=1)
crash_days = med1 <= -0.025
sma = {n: C.rolling(n, min_periods=n).mean() for n in (10, 20, 50, 100, 200)}
tv = (C * V).rolling(20, min_periods=15).mean() / 1e8
v5 = V.rolling(5).mean()
v60 = V.rolling(60, min_periods=40).mean()
max252 = C.rolling(252, min_periods=200).max()
min1d63 = ret1.rolling(63, min_periods=40).min()
pos = {d: i for i, d in enumerate(idx)}

rows = []
for d in ends:
    i = pos[d]
    c = C.iloc[i]
    ok = c.notna() & C.iloc[max(0, i - 252)].notna() & (V.iloc[i - 20:i + 1].sum() > 0)
    f = pd.DataFrame(index=C.columns)
    f["close"] = c
    f["mcap"] = c * SH / 1e8
    f["tv20"] = tv.iloc[i]
    s200, s200p = sma[200].iloc[i], sma[200].iloc[i - 21]
    f["po"] = (c > sma[10].iloc[i]) & (sma[10].iloc[i] > sma[20].iloc[i]) & (sma[20].iloc[i] > sma[50].iloc[i]) & (sma[50].iloc[i] > sma[100].iloc[i]) & (sma[100].iloc[i] > s200)
    f["big_tv"] = f["tv20"] >= 100
    f["small"] = f["mcap"] <= 500
    f["uptrend"] = (c > s200) & (s200 > s200p)
    f["downtrend"] = (c < s200) & (s200 < s200p)
    r3 = c / C.iloc[i - 63] - 1
    r6 = c / C.iloc[i - 126] - 1
    f["r3"], f["r6"] = r3, r6
    f["jiwa"] = (r3 <= -0.10) & (min1d63.iloc[i] > -0.07)
    f["crash"] = (c / C.iloc[i - 10] - 1) <= -0.20
    f["mom"] = r3 >= r3[ok].quantile(0.97)
    f["newhigh"] = (C.iloc[i - 4:i + 1] >= max252.iloc[i - 4:i + 1]).any()
    f["volsurge"] = (v5.iloc[i] >= 2 * v60.iloc[i]) & (c > C.iloc[i - 5])
    m6 = r6[ok].median()
    f["laggard"] = (m6 > 0) & (r6 - m6 <= -0.20)
    win = slice(i - 125, i + 1)
    cd = crash_days.iloc[win]
    if cd.any():
        ex = ret1.iloc[win][cd.values].sub(med1.iloc[win][cd.values], axis=0).mean()
        f["crashstrong"] = ex >= 0.01
    else:
        f["crashstrong"] = False
    for k, h in HORIZONS.items():
        if i + h < len(idx):
            f["f" + k] = C.iloc[i + h] / c - 1
        else:
            f["f" + k] = np.nan
    f = f[ok & f["mcap"].notna()].copy()
    for k, _, _, _ in RULES:
        f[k] = f[k].fillna(False).astype(bool)
    f["score"] = sum(f[k].astype(int) * s for k, _, s, _ in RULES)
    for k in HORIZONS:
        f["x" + k] = f["f" + k] - f["f" + k].median()    # 同じ日の全銘柄の中央値との差
    f["date"] = d
    f.index.name = "code"
    rows.append(f.reset_index())
    if d.month == 12:
        print(d.date(), len(f), flush=True)

R = pd.concat(rows, ignore_index=True)
pd.to_pickle({"R": R, "rules": RULES, "horizons": HORIZONS}, HERE / "data" / "result.pkl")
print(R.shape)
