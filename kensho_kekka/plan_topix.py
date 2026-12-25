# -*- coding: utf-8 -*-
"""急落買い系の「TOPIXあり」版（使わない現金でTOPIXを持つ）。TOPIXなしと同じ条件・同じ区切りで計算し、docs/data_kenshokekka/topix.json へ。
逆張り微反発売り＋決算は元データがここに無いので、kensho_good.html に公開済みのTOPIX持ち版（年ごとは1%単位）を使う。年の途中から始まる期間と週ごとの値は空。"""
import json, os, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
os.environ.setdefault("BT_DATA", str(ROOT / "kensho_kekka" / "data"))
sys.path[:0] = [str(ROOT / "kensho_backtest")]
import numpy as np, pandas as pd, bt, bc
D = json.loads((ROOT / "docs/data_kenshokekka/data.json").read_text(encoding="utf-8"))
S0, S1 = "2012-01-04", D["updated"]
dd = bt.TPX / bt.TPX.rolling(250).max() - 1
crash = pd.DataFrame(np.repeat((dd <= -0.15).values[:, None], len(bt.stocks), 1), index=bt.cal, columns=bt.stocks)
sig = bc.quality(5e9, above200=False) & bc.entry("hi", 0.25) & crash
P = {"C2": dict(exit_kind="tpxrec", x=.10, max_hold=10**9), "C1": dict(exit_kind="tp", tp=.3, max_hold=250)}
def stats(n):
    r = lambda a, b: float(n[a:b].iloc[-1] / n[a:b].iloc[0] - 1)
    prev = lambda y: n.index[0] if y == 2012 else n.index[n.index <= f"{y-1}-12-31"][-1]
    return dict(years={y: r(prev(int(y)), f"{y}-12-31") for y in D["years"]},
                roll2=[r(prev(q["y"]), f"{q['y']+1}-12-31") for q in D["roll2"]],
                trail={k: r(pd.Timestamp(v["a"]), n.index[-1]) for k, v in D["trail"].items()},
                wnav=[round(float(v), 4) for v in n.resample("W-FRI").last().ffill().reindex(pd.to_datetime(D["wd"])).ffill()])
out = {}
for k, p in P.items():
    for base in (False, True):
        s = stats(bc.run(S0, S1, sig, unit=.1, cap=1.3, base=base, **p)[0])
        print(k, "あり" if base else "なし", {y: round(v * 100, 1) for y, v in s["years"].items()}, {a: round(v * 100) for a, v in s["trail"].items()})
        if base: out[k] = s
        else:
            gap = max(abs(s["years"][y] - D["years"][y][k]) for y in s["years"]); print("  なし版と掲載値の差（年の最大）%.2fpt" % (gap * 100)); assert gap < .005
good = dict(zip(map(str, range(2014, 2027)), [.34, .30, .03, .74, -.14, .55, .11, .26, -.09, .46, .16, .53, .06]))
out["C2E"] = dict(years=good, trail={"2014年から": 13.59}, wnav=None, rounded=True,
                  roll2=[(1 + good[str(q["y"])]) * (1 + good[str(q["y"] + 1)]) - 1 if q["y"] >= 2014 else None for q in D["roll2"]])
(ROOT / "docs/data_kenshokekka/topix.json").write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
