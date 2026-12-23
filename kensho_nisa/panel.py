# -*- coding: utf-8 -*-
"""kensho_yearly/data/bars を 2003年以降の O/H/L/C/V 行列にする。出力: data/panel.pkl"""
import json
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
U = json.loads((ROOT / "kensho_size" / "data" / "universe.json").read_text(encoding="utf8"))
SH = json.loads((ROOT / "kensho_yearly" / "data" / "shares_now.json").read_text(encoding="utf8"))
D = {k: {} for k in "ohlcv"}
for code in U:
    p = ROOT / "kensho_yearly" / "data" / "bars" / f"{code}.json"
    if not p.exists():
        continue
    b = [x for x in json.loads(p.read_text(encoding="utf8")) if x[0] >= "2003-01-01" and x[4]]
    if len(b) < 60:
        continue
    idx = pd.to_datetime([x[0] for x in b])
    for i, k in enumerate("ohlcv", 1):
        D[k][code] = pd.Series([x[i] for x in b], index=idx, dtype="float64")
C = pd.DataFrame(D["c"])
days = C.index[C.notna().sum(axis=1) > C.notna().sum(axis=1).rolling(250, min_periods=1).median() * 0.5]
days = days[~(((days.month == 12) & (days.day == 31)) | ((days.month == 1) & (days.day <= 3)))]
P = {k: pd.DataFrame(D[k]).reindex(days) for k in "ohlcv"}
# 出来高0の日はYahooが前日値を複製した足なので、休日の混入を「出来高0が9割」で落とす
live = (P["v"].fillna(0) > 0).sum(axis=1) > P["c"].notna().sum(axis=1) * 0.3
print("落とした日", [d.date().isoformat() for d in days[~live]][:40])
P = {k: v.loc[live] for k, v in P.items()}
P["mkt"] = {c: U[c].get("mkt", "") for c in P["c"].columns}
P["name"] = {c: U[c]["name"] for c in P["c"].columns}
P["shares"] = pd.Series({c: SH.get(c) for c in P["c"].columns}, dtype="float64")
(HERE / "data").mkdir(exist_ok=True)
pd.to_pickle(P, HERE / "data" / "panel.pkl")
print(P["c"].shape)
for y in range(2012, 2026):
    z = P["c"].index[P["c"].index.year == y][-4:]
    print(y, [d.strftime("%m/%d%a") for d in z], P["c"].index[P["c"].index.year == y + 1][0].date())
