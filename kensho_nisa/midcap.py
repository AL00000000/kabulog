# -*- coding: utf-8 -*-
"""時価総額の区切りごとに、個人に人気の株が最速日に上がったかを集計し直す（本人の依頼 2026-12-24。500〜1000億円が中心）。
個人人気スコア＝analyze.py と同じ（買い残÷株数・回転率・値動きSD の順位の平均、区切りの中の上位2割）。
信用残のない2019〜22年と「ふだんの日」は、回転率と値動きの2つだけのスコアで比べる。売買代金の上限は付けない（下限500万円）。
出力: data/midcap.json, data/midcap.txt（標準出力）, data/candidates_mid_2026.csv"""
import json
import numpy as np, pandas as pd
import analyze as A
Cf, O, C, V, days = A.Cf, A.O, A.C, A.V, A.days
BANDS = [("100億円未満", 0, 100), ("100〜300億円", 100, 300), ("300〜500億円", 300, 500), ("500〜1000億円", 500, 1000), ("1000〜3000億円", 1000, 3000), ("3000億円〜", 3000, 1e9)]
FE = {}
def F(i):
    if i not in FE: FE[i] = (A.feats(i), A.rets(i))
    return FE[i]
def top(f, m, cols, p=.8):
    z = f.loc[m, cols].dropna(); sc = z.rank(pct=True).mean(axis=1); t = pd.Series(False, index=f.index)
    if len(sc) >= 30: t[sc.index[sc >= sc.quantile(p)]] = True
    return t
def masks(f, lo, hi):
    b = f.ok & (f.cap >= lo) & (f.cap < hi) & (f.tv >= .05)
    o = {"全部": b, "人気2": top(f, b, ["to", "sd"])}
    if "mr" in f and f.mr[b].notna().mean() > .7:
        o["人気3"] = top(f, b, ["mr", "to", "sd"]); q = o["人気3"]
        o["人気3・下落"] = q & (f.ytd <= f.ytd[b].quantile(.4)); o["人気3以外"] = b & ~q
        o["買い残上位"] = b & (f.mr >= f.mr[b].quantile(.8))
    return o
def leg(i):
    r = {"5日前引け→当日引け": Cf.iloc[i]/Cf.iloc[i-5], "前日引け→当日引け": Cf.iloc[i]/Cf.iloc[i-1], "当日寄り→当日引け": C.iloc[i]/O.iloc[i], "当日寄り→翌日引け": Cf.iloc[i+1]/O.iloc[i]}
    return pd.DataFrame(r).sub(1).replace([np.inf, -np.inf], np.nan)
rows = []
for y in range(2013, 2026):
    i = A.E(y); f, r = F(i); base = r[f.ok].apply(A.w); L = leg(i)
    for n, lo, hi in BANDS:
        for k, m in masks(f, lo, hi).items():
            ex = r[m].apply(A.w) - base; x = r["当日計"][m]
            rows.append(dict(年=y, 帯=n, 条件=k, n=int(m.sum()), **ex.round(3), 絶対=A.w(x), 上昇率=(x > 0).mean()*100, 中央=x.median()*100, spr=f.spr[m].median(), 買い残有=f.mr[m].notna().mean() if "mr" in f else np.nan, **{"L_"+q: A.w(L[q][m]) for q in L}))
T = pd.DataFrame(rows)
W = ["前5〜2", "前日", "寄り", "日中", "当日計", "翌日", "2日後", "3〜7"]
for nm, ys, ks in (("2023-25", (2023, 2025), ["全部", "人気3", "人気3・下落", "人気3以外", "買い残上位", "人気2"]), ("2019-22", (2019, 2022), ["全部", "人気2"]), ("2013-18", (2013, 2018), ["全部", "人気2"])):
    X = T[T.年.between(*ys)]
    print(f"\n■ {nm} 平均（全銘柄平均との差、pt）"); g = X[X.条件.isin(ks)].groupby(["条件", "帯"], sort=False)
    t = g[["n", *W, "絶対", "上昇率", "spr", "買い残有"]].mean().round(2); t["+の年"] = g["当日計"].apply(lambda s: f"{(s > 0).sum()}/{s.notna().sum()}"); print(t.to_string())
print("\n■ 500〜1000億 年ごと"); print(T[(T.帯 == "500〜1000億円")].drop(columns=["帯"]).round(2).to_string())
print("\n■ 300〜500億 人気3 年ごと"); print(T[(T.帯 == "300〜500億円") & T.条件.isin(["人気3"])].round(2).to_string())
# ふだんの日：人気2の当日超過の分布
cols = ["to", "sd"]; SD = Cf.pct_change(fill_method=None).rolling(60).std() * 100; dist = {}
for i in range(days.searchsorted(pd.Timestamp("2019-07-16")), len(days) - 1):
    k = i - 11; ok = C.iloc[k].notna() & C.iloc[i].notna() & (V.iloc[i] > 0); x = Cf.iloc[i]/Cf.iloc[i-1] - 1; b0 = A.w(x[ok])
    f = pd.DataFrame({"cap": A.CAP.iloc[k], "tv": A.TV60.iloc[k], "to": A.TO.iloc[k], "sd": SD.iloc[k]}); d = {}
    for n, lo, hi in BANDS:
        b = ok & (f.cap >= lo) & (f.cap < hi) & (f.tv >= .05); d[n+"|全部"] = A.w(x[b]) - b0; d[n+"|人気2"] = A.w(x[top(f, b, cols)]) - b0
    dist[days[i]] = d
Q = pd.DataFrame(dist).T; ev = {days[A.E(y)]: y for y in range(2019, 2026)}; usual = {}
print("\n■ ふだんの日（2019-07〜）との比較")
for c in Q:
    o = Q[c].drop(list(ev)).dropna(); usual[c] = dict(mean=o.mean(), sd=o.std(), pct={y: float((o >= Q[c][d]).mean()*100) for d, y in ev.items()}, v={y: float(Q[c][d]) for d, y in ev.items()})
    print(c, f"平均{o.mean():+.2f} SD{o.std():.2f}", {y: f"{Q[c][d]:+.2f}(上位{(o >= Q[c][d]).mean()*100:.0f}%)" for d, y in ev.items()})
# 2026年の該当銘柄（trade.py と同じ作り方、12/23終値）
B = json.loads((A.HERE.parent/"cache_period"/"bars.json").read_text(encoding="utf8")); LAST = "2026-12-23"
c = pd.DataFrame({k: {r[0]: r[1] for r in v if r[0] <= LAST} for k, v in B.items()}).sort_index(); v = pd.DataFrame({k: {r[0]: r[2] for r in v if r[0] <= LAST} for k, v in B.items()}).sort_index()
co = [k for k in c if k in A.P["shares"].index and pd.notna(A.P["shares"][k])]; c, v = c[co], v[co].fillna(0); sh = A.P["shares"][co]
f = pd.DataFrame({"cap": c.ffill().iloc[-1]*sh/1e8, "tv": (c*v).iloc[-60:].median()/1e8, "to": v.iloc[-60:].median()/sh*24500, "sd": c.pct_change(fill_method=None).iloc[-60:].std()*100})
m = {k: max(q)[1] for k in co if (q := [(a[0], a[4]) for a in A.SM.get(k, []) if a[4] is not None and a[0] >= "2026-11-27"])}
f["mr"] = pd.Series(m)/sh*100; f["name"] = [A.P["name"][k] for k in co]; f["mkt"] = [A.P["mkt"][k] for k in co]
f["dec"] = [any(x[5:7] == "12" and x[8:10] >= "24" and x[:4] >= "2023" for x in A.div.get(k, ())) for k in co]
out = []
for n, lo, hi in BANDS[2:4]:
    s = (f.cap >= lo) & (f.cap < hi) & (f.tv >= .05) & ~f.dec; print("\n2026", n, "土台", int(s.sum()), "買い残あり", int(f.mr[s].notna().sum()), "12月権利で除外", int(((f.cap >= lo) & (f.cap < hi) & f.dec).sum()))
    z = f[s & f.mr.notna()].copy(); z["score"] = z[["mr", "to", "sd"]].rank(pct=True).mean(axis=1)*100; z = z[z.score >= z.score.quantile(.8)].sort_values("score", ascending=False); z["band"] = n; out.append(z)
Z = pd.concat(out); Z.index.name = "code"; Z.round(2).to_csv(A.HERE/"data"/"candidates_mid_2026.csv", encoding="utf-8-sig"); print(len(Z)); print(Z.groupby("band").head(15)[["name", "cap", "tv", "to", "mr", "sd", "score", "band"]].round(1).to_string())
(A.HERE/"data"/"midcap.json").write_text(json.dumps(dict(T=json.loads(T.to_json(orient="records", force_ascii=False)), usual=usual), ensure_ascii=False), encoding="utf8")
