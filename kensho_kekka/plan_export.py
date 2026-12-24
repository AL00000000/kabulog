# -*- coding: utf-8 -*-
"""案ごとの詳しいページ（docs/kensho_plan.html?k=案）用に、保有銘柄のデータを docs/data_kenshoplan/<案>.json に書く。本人の依頼 2026-12-24。

export(key, W, px, names, asof)
  W    : DataFrame（日付×銘柄コード）。毎日の引け後の保有額÷資産。持っていない日は0かNaN
  px   : DataFrame（日付×銘柄コード）。欠けを前の値で埋めた終値（分割調整済み）
  names: {コード: 銘柄名}
どの案もこの関数を通すので、数え方がそろう。"""
import json
from pathlib import Path
import numpy as np, pandas as pd

OUT = Path(__file__).resolve().parent.parent / "docs" / "data_kenshoplan"


def export(key, W, px, names, note=""):
    W = W.fillna(0).loc[:, lambda d: (d > 1e-9).any()]
    idx, n = W.index, len(W)
    P = px.reindex(index=idx, columns=W.columns)
    con = W.shift(1).fillna(0) * P.pct_change(fill_method=None).fillna(0)     # その日の値動きが資産を何%動かしたか
    spells, holds = [], []
    d = lambda i: str(idx[i].date())
    for c in W.columns:
        w = W[c].values; on = w > 1e-9; p = P[c].values
        e = np.flatnonzero(np.diff(np.r_[0, on.astype(int), 0]))
        mine = []
        for a, b in zip(e[::2], e[1::2]):               # a日の引けで買い、b日の引けで売り切った（b==n は今も保有）
            z = min(b, n - 1)
            mine.append(dict(code=c, name=names.get(c, c), buy=d(a), sell=None if b == n else d(b), days=int(b - a),
                             r=round(float(p[z] / p[a] - 1), 4), avgw=round(float(w[a:b].mean()), 4), maxw=round(float(w[a:b].max()), 4), con=round(float(con[c].values[a + 1:z + 1].sum()), 4)))
        spells += mine
        holds.append(dict(code=c, name=names.get(c, c), days=int(on.sum()), times=len(mine), first=mine[0]["buy"], last=mine[-1]["sell"], avgw=round(float(w[on].mean()), 4), maxw=round(float(w.max()), 4),
                          wd=round(float(w.sum()), 2), con=round(float(con[c].sum()), 4)))
    inv = W.sum(axis=1); k = (W > 1e-9).sum(axis=1)
    top = {}
    for y, g in W.groupby(W.index.year):
        m = g.mean().sort_values(ascending=False)
        top[str(y)] = [dict(code=c, name=names.get(c, c), w=round(float(v), 4)) for c, v in m.head(5).items() if v > 0.0005]
    mon = pd.DataFrame({"k": k, "inv": inv}).resample("ME").mean()
    r = np.array([s["r"] for s in spells])
    keep = {h["code"] for m in ("days", "wd", "con") for h in sorted(holds, key=lambda x: -x[m])[:30]}   # ページの3つの並べ方の上位
    holds.sort(key=lambda x: -x["days"])
    J = dict(key=key, a=d(0), b=d(n - 1), note=note, ndays=n, hold_avg=round(float(k.mean()), 1), hold_max=int(k.max()), cash=round(float((1 - inv).clip(lower=0).mean()), 4), lev=round(float((inv > 1.0001).mean()), 4),
             nspell=len(spells), win=round(float((r > 0).mean()), 4), avg=round(float(r.mean()), 4), med=round(float(np.median(r)), 4), dmed=int(np.median([s["days"] for s in spells])),
             holds=[h for h in holds if h["code"] in keep],
             long=sorted(spells, key=lambda x: -x["days"])[:30], now=sorted([s | {"w": round(float(W[s["code"]].iloc[-1]), 4)} for s in spells if s["sell"] is None], key=lambda x: -x["w"]),
             top=top, months=[x.strftime("%Y-%m") for x in mon.index], hn=[round(float(x), 1) for x in mon.k], ncodes=len(holds))
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{key}.json").write_text(json.dumps(J, ensure_ascii=False, separators=(",", ":")), encoding="utf-8", newline="\n")
    print(key, {a: J[a] for a in ("a", "b", "hold_avg", "hold_max", "cash", "lev", "nspell", "win", "avg", "med", "dmed", "ncodes")})
    print("  長く持った:", [(h["name"], h["days"]) for h in J["holds"][:6]], " 今:", [(h["name"], h["w"]) for h in J["now"][:6]])
    return J


def frame(posw):
    return pd.DataFrame({d: w for d, w in posw}).T.sort_index() if posw else pd.DataFrame()
