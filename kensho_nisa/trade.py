# -*- coding: utf-8 -*-
"""①売り方別の損益(絶対値・コスト前後) ②流動性別 ③2026年の該当銘柄。analyze.py の条件をそのまま使う。"""
import json
import sys

import numpy as np
import pandas as pd

import analyze as A

sys.stdout.reconfigure(encoding="utf8")
Cf, O, C, V, days = A.Cf, A.O, A.C, A.V, A.days
SCR = ["小型低流動(土台)", "＋回転率上位2割", "＋グロース", "＋買い残/株数 上位2割", "個人人気スコア上位2割", "　うち年初来 上位4割", "　うち年初来 下位4割"]

print("■ 売り方別の平均損益(%, 市場込みの絶対値。上下1%丸め) コスト=推定スプレッドの中央値")
rows = []
for y in range(2019, 2026):
    i = A.E(y); f = A.feats(i); S = A.screens(f)
    legs = {"5日前引→当日引": Cf.iloc[i] / Cf.iloc[i - 5], "前日引→当日寄": O.iloc[i] / Cf.iloc[i - 1], "前日引→当日引": Cf.iloc[i] / Cf.iloc[i - 1],
            "当日寄→当日引": C.iloc[i] / O.iloc[i], "当日寄→翌日引": Cf.iloc[i + 1] / O.iloc[i],
            "当日引→大発会引": Cf.iloc[i + 2] / Cf.iloc[i], "当日引→7日後": Cf.iloc[i + 7] / Cf.iloc[i]}
    for k in ["全対象"] + SCR:
        if k != "全対象" and k not in S:
            continue
        m = f.ok if k == "全対象" else S[k]
        r = {n: A.w((v - 1).replace([np.inf, -np.inf], np.nan)[m]) for n, v in legs.items()}
        x = (Cf.iloc[i] / Cf.iloc[i - 1] - 1)[m]
        rows.append({"年": y, "条件": k, **r, "当日上昇率": (x > 0).mean() * 100, "当日中央値": x.median() * 100, "コスト": f.spr[m].median(),
                     "出来高倍率": (V.iloc[i] / A.VM60.iloc[i - 11])[m].median(), "n": int(m.sum())})
T = pd.DataFrame(rows)
print(T.round(2).to_string(index=False))
print("\n2023-25平均"); print(T[T["年"] >= 2023].groupby("条件", sort=False).mean(numeric_only=True).round(2).to_string())

print("\n■ 規模×売買代金 別の当日超過(2023-25平均 / 2019-22平均)")
for ys in (range(2023, 2026), range(2019, 2023)):
    g = []
    for y in ys:
        i = A.E(y); f = A.feats(i); x = Cf.iloc[i] / Cf.iloc[i - 1] - 1; b = A.w(x[f.ok])
        a = pd.cut(f.cap, [0, 50, 100, 300, 1000, 1e9], labels=["<50億", "50-100", "100-300", "300-1000", "1000-"])
        t = pd.cut(f.tv, [0, .05, .2, 1, 5, 1e9], labels=["<500万", "-2000万", "-1億", "-5億", "5億-"])
        g.append(pd.DataFrame({q: {p: A.w(x[f.ok & (a == p) & (t == q)]) - b for p in a.cat.categories} for q in t.cat.categories}))
    print(list(ys)); print((sum(g) / len(g)).round(2).to_string())

print("\n■ 信用残の有無と分位(2023-25, 小型低流動の中)")
for y in range(2023, 2026):
    i = A.E(y); f = A.feats(i); s = A.screens(f)["小型低流動(土台)"]; x = Cf.iloc[i] / Cf.iloc[i - 1] - 1; b = A.w(x[f.ok])
    q = pd.qcut(f.mr[s], 5, labels=False)
    print(y, "取得", int(f.mr[s].notna().sum()), "/", int(s.sum()), {f"Q{k + 1}(〜{f.mr[s][q == k].max():.1f}%)": round(A.w(x[s][q == k]) - b, 2) for k in range(5)})

print("\n■ 2026年 該当銘柄")
B = json.loads((A.HERE.parent / "cache_period" / "bars.json").read_text(encoding="utf8"))
c = pd.DataFrame({k: {r[0]: r[1] for r in v} for k, v in B.items()}).sort_index()
v = pd.DataFrame({k: {r[0]: r[2] for r in v} for k, v in B.items()}).sort_index()
print("最新日", c.index[-1])
cols = [k for k in c if k in A.P["shares"].index and pd.notna(A.P["shares"][k])]
c, v = c[cols], v[cols].fillna(0)
sh = A.P["shares"][cols]
f = pd.DataFrame({"cap": c.ffill().iloc[-1] * sh / 1e8, "tv": (c * v).iloc[-60:].median() / 1e8, "to": v.iloc[-60:].median() / sh * 245 * 100,
                  "sd": c.pct_change(fill_method=None).iloc[-60:].std() * 100})
last25 = Cf.loc[:"2025-12-30"].iloc[-1]
f["ytd"] = (c.ffill().iloc[-1] / last25.reindex(cols) - 1) * 100
m = {}
for k in cols:
    r = [(q[0], q[4]) for q in A.SM.get(k, []) if q[4] is not None and q[0] >= "2026-11-27"]
    if r:
        m[k] = max(r)[1]
f["mr"] = pd.Series(m) / sh * 100
f["name"] = [A.P["name"][k] for k in cols]; f["mkt"] = [A.P["mkt"][k] for k in cols]
# 12月末の権利落ち: 過去に12月下旬の配当落ちがある銘柄を除く
f["dec"] = [any(x[5:7] == "12" and x[8:10] >= "24" and x[:4] >= "2023" for x in A.div.get(k, ())) for k in cols]
s = (f.cap < 300) & f.tv.between(.05, 2) & ~f.dec & f.mr.notna()
z = f[s].copy()
z["score"] = z[["mr", "to", "sd"]].rank(pct=True).mean(axis=1) * 100
z = z[z.score >= z.score.quantile(.8)].sort_values("score", ascending=False)
print("土台", int(s.sum()), "該当", len(z), "境目", {k: round(float(f[s][k].quantile(.8)), 2) for k in ("mr", "to", "sd")})
z.index.name = "code"
z[["name", "mkt", "cap", "tv", "to", "mr", "sd", "ytd", "score"]].round(2).to_csv(A.HERE / "data" / "candidates_2026.csv", encoding="utf-8-sig")
print(z[["name", "mkt", "cap", "tv", "to", "mr", "sd", "ytd", "score"]].head(30).round(1).to_string())
