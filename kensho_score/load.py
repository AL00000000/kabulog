# -*- coding: utf-8 -*-
"""kensho_yearly/data/bars(2000〜、Yahoo日足・分割調整済み)を 2015年以降だけ行列にして pickle に固める。
出力: data/panel.pkl = {"close","high","volume": DataFrame(日付×コード), "names","mkt","shares"}
"""
import json
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
BARS = ROOT / "kensho_yearly" / "data" / "bars"
START = "2015-01-01"

U = json.loads((ROOT / "kensho_size" / "data" / "universe.json").read_text(encoding="utf8"))
SH = json.loads((ROOT / "kensho_yearly" / "data" / "shares_now.json").read_text(encoding="utf8"))

close, high, vol = {}, {}, {}
for code in U:
    p = BARS / f"{code}.json"
    if not p.exists():
        continue
    b = json.loads(p.read_text(encoding="utf8"))
    b = [x for x in b if x[0] >= START and x[4]]
    if len(b) < 60:
        continue
    idx = pd.to_datetime([x[0] for x in b])
    close[code] = pd.Series([x[4] for x in b], index=idx)
    high[code] = pd.Series([x[2] if x[2] else x[4] for x in b], index=idx)
    vol[code] = pd.Series([x[5] or 0 for x in b], index=idx)

C = pd.DataFrame(close)
# 半分以上の銘柄に値がある日だけを営業日とみなす(Yahooの飛び日を除く)
days = C.index[C.notna().sum(axis=1) > C.shape[1] * 0.5]
# 東証は12/31〜1/3が休み。Yahooが前日値を複製した足を置くことがあるので落とす
days = days[~(((days.month == 12) & (days.day == 31)) | ((days.month == 1) & (days.day <= 3)))]
C = C.reindex(days)
H = pd.DataFrame(high).reindex(days)
V = pd.DataFrame(vol).reindex(days).fillna(0)
# 上場前は NaN のまま。上場後の売買なし日は直前終値で埋める(5日まで)
C = C.ffill(limit=5)
H = H.fillna(C)
pd.to_pickle({"close": C, "high": H, "volume": V,
              "names": {c: U[c]["name"] for c in C.columns},
              "mkt": {c: U[c].get("mkt", "") for c in C.columns},
              "shares": {c: SH.get(c) for c in C.columns}}, HERE / "data" / "panel.pkl")
print(C.shape, C.index[0].date(), C.index[-1].date())
