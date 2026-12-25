# -*- coding: utf-8 -*-
"""最速日の後5営業日の値動き（本人の依頼 2026-12-25）。指数20本と銘柄グループ。出力: data/after5.json
指数は indices_day.py の読み込みをそのまま使う。グループの条件は analyze / midcap / ipo と同じで、最速日の11営業日前までの数字で決める。"""
import json, re
import numpy as np, pandas as pd
import indices_day as X, analyze as A
D = A.HERE / "data"; YS = range(2016, 2026); N = 5
def path(c, i): return [c.iloc[i + k] / c.iloc[i + k - 1] - 1 for k in range(0, N + 1)] + [c.iloc[i + N] / c.iloc[i] - 1, c.iloc[i + N] / c.iloc[i - 1] - 1]
KEY = [f"d{k}" for k in range(N + 1)] + ["cum", "cum1"]   # d0=最速日, cum=最速日の引け→5営業日後, cum1=前日の引け→5営業日後
idx = []
for r in X.A:
    k = r["k"]; ix = X.nd if k in ("N225", "NK400") else X.days; c = X.S[k].reindex(ix); y_ = {}
    for y in (range(2004, 2026) if k == "N225" else YS):
        i = X.E(ix, y); p = path(c, i)
        if all(pd.notna(v) for v in p):
            assert (ix[i + N] - ix[i]).days <= 14, (k, y); y_[y] = dict(zip(KEY, [round(float(v) * 100, 3) for v in p]))
    idx.append(dict(k=k, name=r["name"], dead=r["dead"], y=y_))
Cf, C, V, days = A.Cf, A.C, A.V, A.days
CODES = set()
for p in (D / "ipo").glob("*.html"): CODES |= set(re.findall(r"[（(](\d{3}[0-9A-Z])[）)]", p.read_text(encoding="utf8", errors="replace")))
FIRST = C.apply(lambda s: s.first_valid_index()); isipo = pd.Series([c in CODES for c in C.columns], index=C.columns)
SD = Cf.pct_change(fill_method=None).rolling(60).std() * 100
def top(f, m, cols):
    s = f.loc[m, cols].dropna().rank(pct=True).mean(axis=1); t = pd.Series(False, index=f.index); t[s.index[s >= s.quantile(.8)]] = True; return t
def groups(f, day, mr):
    cols = ["mr", "to", "sd"] if mr else ["to", "sd"]; s = f.ok & (f.cap < 300) & f.tv.between(.05, 2); b = lambda a, z: f.ok & (f.cap >= a) & (f.cap < z) & (f.tv >= .05)
    return {"全銘柄": f.ok, "大型（1000億円〜）": f.ok & (f.cap >= 1000), "グロース株": f.ok & A.G, "小型・低流動": s, "小型・低流動の人気株": top(f, s, cols), "100〜300億円の人気株": top(f, b(100, 300), cols), "500〜1000億円の人気株": top(f, b(500, 1000), cols), "直近1年のIPO": f.ok & isipo & (FIRST > day - pd.DateOffset(years=1))}
def w(s):
    s = s.replace([np.inf, -np.inf], np.nan).dropna(); return round(float(s.clip(s.quantile(.01), s.quantile(.99)).mean() * 100), 3)
G = {}
for y in YS:
    i = A.E(y); f = A.feats(i); assert days[i] == X.nd[X.E(X.nd, y)]
    for n, m in groups(f, days[i], y >= 2023).items():
        P = path(Cf, i); G.setdefault(n, {})[y] = dict(zip(KEY, [w(p[m]) for p in P]), n=int(m.sum()), med=round(float(P[6][m].median() * 100), 3), up=round(float((P[6][m] > 0).mean() * 100), 1))
# ふだん：2019-07以降の全営業日の「引け→5営業日後の引け」（人気株は回転率と値動きだけの点数）
U = {}; ev = {A.E(y) for y in YS}
for i in range(days.searchsorted(pd.Timestamp("2019-07-16")), len(days) - N):
    if i in ev: continue
    k = i - 11; f = pd.DataFrame({"cap": A.CAP.iloc[k], "tv": A.TV60.iloc[k], "to": A.TO.iloc[k], "sd": SD.iloc[k], "ok": C.iloc[k].notna() & C.iloc[i].notna() & (V.iloc[i] > 0)}); x = Cf.iloc[i + N] / Cf.iloc[i] - 1
    for n, m in groups(f, days[i], False).items(): U.setdefault(n, []).append(w(x[m]))
usual = {n: dict(mean=round(float(np.mean(v)), 3), up=round(float((np.array(v) > 0).mean() * 100), 1), n=len(v)) for n, v in U.items()}
(D / "after5.json").write_text(json.dumps(dict(idx=idx, g=G, usual=usual), ensure_ascii=False), encoding="utf8")
print("\n#### 指数"); 
for q in idx:
    t = pd.DataFrame(q["y"]).T; t = t[t.index >= 2016]; print(q["name"], len(t), t.mean().round(2).to_dict(), "5日+", int((t["cum"] > 0).sum()), t["cum"].round(2).to_dict())
q = pd.DataFrame(idx[0]["y"]).T; print("日経2004-", len(q), q["cum"].mean().round(2), int((q["cum"] > 0).sum()))
for a, b in ((2016, 2025), (2016, 2018), (2019, 2022), (2023, 2025)):
    print("\n####", a, b)
    for n, v in G.items():
        t = pd.DataFrame(v).T.loc[a:b]; print(n, t[KEY + ["n", "med", "up"]].mean().round(2).to_dict(), "5日+", int((t["cum"] > 0).sum()), "全銘柄超え", int((t["cum"] > pd.DataFrame(G["全銘柄"]).T.loc[a:b]["cum"]).sum()))
print("\n年別 cum"); print(pd.DataFrame({n: {y: v[y]["cum"] for y in v} for n, v in G.items()}).round(2).to_string()); print(json.dumps(usual, ensure_ascii=False))
