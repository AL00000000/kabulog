# -*- coding: utf-8 -*-
"""第4版の入る日(本人確認 2026-12-07): 上場来高値の更新(6か月の条件なし) かつ パーフェクトオーダー(終値>5日線>25日線>75日線)
かつ 20営業日平均売買代金30億円以上・時価総額500億円以上。cache_period/pyr_ath_v2.json(上場来高値+売買代金+時価総額)にPOを足す。
出力: cache_period/pyr_signals_v4.json {日: [コード]}
"""
import json, pickle
from pathlib import Path
import pandas as pd
ROOT = Path(__file__).resolve().parent.parent
C, H, V = pickle.load(open(ROOT / "cache_period" / "ss_panel.pkl", "rb"))
ath = json.loads((ROOT / "cache_period" / "pyr_ath_v2.json").read_text())
codes = sorted({c for v in ath.values() for c in v})
ma = {n: pd.DataFrame({c: C[c].dropna().rolling(n, min_periods=n).mean() for c in codes}).reindex(C.index) for n in (5, 25, 75)}
out = {}
for d, cs in ath.items():
    t = pd.Timestamp(d)
    keep = [c for c in cs if C.at[t, c] > ma[5].at[t, c] > ma[25].at[t, c] > ma[75].at[t, c]]
    if keep:
        out[d] = keep
print("日数", len(out), "延べ", sum(len(v) for v in out.values()))
json.dump(out, open(ROOT / "cache_period" / "pyr_signals_v4.json", "w"))
