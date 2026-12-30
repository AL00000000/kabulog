# -*- coding: utf-8 -*-
"""1日の不自然な飛びが分割・併合かをYahooの分割記録で確かめる。出力: data/splits.json, data/jumps.csv"""
import json, time, urllib.request, urllib.error
from pathlib import Path
import pandas as pd
H = Path(__file__).resolve().parent
P = pd.read_pickle(H.parent / "kensho_nisa/data/panel.pkl"); C = P["c"]
r = C / C.ffill().shift(1)
bad = (((r > 1.6) | (r < 0.55)) & (C >= 100)) | (r > 2.2) | (r < 0.4)
J = r.where(bad).stack().dropna()
codes = sorted(set(J.index.get_level_values(1))); f = H / "data/splits.json"
S = json.loads(f.read_text()) if f.exists() else {}
fail = []
for c in codes:
    if c in S: continue
    u = f"https://query1.finance.yahoo.com/v8/finance/chart/{c}.T?period1=1000000000&period2=1798300000&interval=1d&events=split"
    for t in range(3):
        try:
            q = json.loads(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=30).read())["chart"]["result"][0]
            S[c] = [(str((pd.Timestamp(e["date"], unit="s") + pd.Timedelta(hours=9)).date()), e["numerator"], e["denominator"]) for e in q.get("events", {}).get("splits", {}).values()]; break
        except Exception as e: err = repr(e); time.sleep(3)
    else: fail.append((c, err))
    time.sleep(.25)
f.write_text(json.dumps(S))
out = []
for (d, c), x in J.items():
    m = [s for s in S.get(c, []) if abs((pd.Timestamp(s[0]) - d).days) <= 7 and s[1] and s[2] and 0.75 < x * s[1] / s[2] < 1.33]
    out.append((d.date(), c, P["name"][c], round(x, 4), C.at[d, c], bool(m), m[0][1] / m[0][2] if m else None))
R = pd.DataFrame(out, columns="date code name r close split factor".split()); R.to_csv(H / "data/jumps.csv", index=False, encoding="utf-8-sig")
print("銘柄", len(codes), "取得失敗", fail[:5], len(fail)); R["y"] = [d.year for d in R.date]
print(R.groupby(["y", "split"]).size().unstack(fill_value=0).T.to_string()); print(R[R.split].tail(40).to_string()); print(R[(R.y >= 2013) & ~R.split].to_string())
