# -*- coding: utf-8 -*-
"""C-2・C-1・A-1 を res_all.py と同じ条件で走らせ直し、掲載中の成績と一致するか確かめてから保有銘柄を書き出す。"""
import json, os, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
os.environ.setdefault("BT_DATA", str(ROOT / "kensho_kekka" / "data"))
sys.path[:0] = [str(ROOT / "kensho_backtest"), str(ROOT / "kensho_kekka")]
import numpy as np, pandas as pd, bt, bc
from plan_export import export, frame
names = pd.read_csv(ROOT / "sector33.csv", encoding="utf-8-sig", dtype=str).set_index("コード")["銘柄名"].to_dict()
D = json.loads((ROOT / "docs/data_kenshokekka/data.json").read_text(encoding="utf-8"))
S0, S1 = "2012-01-04", D["updated"]
dd = bt.TPX / bt.TPX.rolling(250).max() - 1
crash = pd.DataFrame(np.repeat((dd <= -0.15).values[:, None], len(bt.stocks), 1), index=bt.cal, columns=bt.stocks)
sigC = bc.quality(5e9, above200=False) & bc.entry("hi", 0.25) & crash
def go(key, f):
    bt.POSW = []
    nav = f()[0]; W = frame(bt.POSW).reindex(nav.index)
    y = nav.groupby(nav.index.year).last(); prev = y.shift(1); prev.iloc[0] = nav.iloc[0]
    mine = (y / prev - 1).round(3); pub = pd.Series({int(k): v[key] for k, v in D["years"].items()}).round(3)
    print("\n", key, "全期間 手元%+.1f%% 掲載%+.1f%%" % ((nav.iloc[-1] / nav.iloc[0] - 1) * 100, D["trail"]["2012年から"]["r"][key] * 100))
    print(pd.DataFrame({"手元": mine, "掲載": pub}).T.to_string())
    export(key, W, bt.Cf, names)
go("C2", lambda: bc.run(S0, S1, sigC, unit=.1, cap=1.3, base=False, exit_kind="tpxrec", x=.10, max_hold=10**9))
go("C1", lambda: bc.run(S0, S1, sigC, unit=.1, cap=1.3, base=False, exit_kind="tp", tp=.3, max_hold=250))
go("A1", lambda: bt.run(S0, S1, bt.make_signal(min_turn=5e9, min_hist=60), cut_mode="trail", trail=.5, n_cut=3, regime=("ma", 200), cost=0.0))
