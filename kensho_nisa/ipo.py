# -*- coding: utf-8 -*-
"""直近1年のIPOが最速日に上がったか（本人の依頼 2026-12-24）。
IPO＝ipokiso.com の年別一覧（data/ipo/年.html）にコードが載っていて、最初に値が付いた日が最速日の前1年以内。コードが載るのは2016年分から。
流動性＝最速日の11営業日前までの60日（上場後が短ければある分だけ、最低5日）の1日売買代金の中央値。
出力: data/ipo.json, data/candidates_ipo_2026.csv"""
import json, re
import numpy as np, pandas as pd
import analyze as A
Cf, O, C, V, days = A.Cf, A.O, A.C, A.V, A.days
D = A.HERE / "data"
def w(s):
    """IPOは数が少ないので5銘柄から平均を出す（analyze.py の w は10銘柄から）"""
    s = s.dropna()
    return s.clip(s.quantile(.01), s.quantile(.99)).mean() * 100 if len(s) >= 5 else np.nan
A.w = w
CAPFIX = {"674A": 111}  # 株数データが無い銘柄の時価総額（億円、株探 2026-12-24）
CODES = set()
for p in sorted((D / "ipo").glob("*.html")): CODES |= set(re.findall(r"[（(](\d{3}[0-9A-Z])[）)]", p.read_text(encoding="utf8", errors="replace")))
FIRST = C.apply(lambda s: s.first_valid_index())
isipo = pd.Series([c in CODES for c in C.columns], index=C.columns)
TV = (C * V).rolling(60, min_periods=5).median() / 1e8
def groups(ok, k, day):
    tv = TV.iloc[k]; new = isipo & (FIRST > day - pd.DateOffset(years=1)); ip = ok & new
    al = ok & (tv >= tv[ok].quantile(.8)); g = ok & A.G & ~new
    return {"直近1年のIPO": ip, "IPOで流動性が全体の上位20%": ip & al, "IPOの中で流動性上位20%": ip & (tv >= tv[ip].quantile(.8)), "IPOでそれ以外の80%": ip & (tv < tv[ip].quantile(.8)),
            "IPO以外のグロース": g, "IPO以外のグロースで流動性が全体の上位20%": g & al, "全体の流動性上位20%": al}
rows = []
for y in range(2016, 2026):
    i = A.E(y); k = i - 11; f, r = A.feats(i), A.rets(i); base = r[f.ok].apply(A.w)
    L = pd.DataFrame({"5日前引け→当日引け": Cf.iloc[i]/Cf.iloc[i-5], "前日引け→当日引け": Cf.iloc[i]/Cf.iloc[i-1], "当日寄り→当日引け": C.iloc[i]/O.iloc[i], "当日寄り→翌日引け": Cf.iloc[i+1]/O.iloc[i]}).sub(1)
    for n, m in groups(f.ok, k, days[i]).items():
        x = r["当日計"][m]; rows.append(dict(年=y, 条件=n, n=int(m.sum()), **(r[m].apply(A.w) - base).round(3), 絶対=A.w(x), 中央=x.median()*100, 上昇率=(x > 0).mean()*100, 代金=TV.iloc[k][m].median(), 規模=f.cap[m].median(), spr=f.spr[m].median(), **{"L_"+c: A.w(L[c][m]) for c in L}))
T = pd.DataFrame(rows); W = ["前10〜6", "前5〜2", "前日", "寄り", "日中", "当日計", "翌日", "2日後", "3〜7", "8〜20"]
for nm, a, b in (("2023-25", 2023, 2025), ("2019-22", 2019, 2022), ("2016-18", 2016, 2018)):
    g = T[T.年.between(a, b)].groupby("条件", sort=False); t = g[["n", *W, "絶対", "上昇率", "代金", "規模", "spr"]].mean().round(2); t["+の年"] = g["当日計"].apply(lambda s: f"{(s > 0).sum()}/{s.notna().sum()}"); print("\n■", nm); print(t.to_string())
print(T[T.条件.isin(["直近1年のIPO", "IPOで流動性が全体の上位20%", "IPOの中で流動性上位20%"])].sort_values(["条件", "年"]).round(2).to_string())
dist = {}
for i in range(days.searchsorted(pd.Timestamp("2019-07-16")), len(days) - 1):
    k = i - 11; ok = C.iloc[k].notna() & C.iloc[i].notna() & (V.iloc[i] > 0); x = Cf.iloc[i]/Cf.iloc[i-1] - 1; b = A.w(x[ok]); dist[days[i]] = {n: A.w(x[m]) - b for n, m in groups(ok, k, days[i]).items()}
Q = pd.DataFrame(dist).T; ev = {days[A.E(y)]: y for y in range(2019, 2026)}; U = {}
for c in Q:
    o = Q[c].drop(list(ev)).dropna(); U[c] = dict(mean=o.mean(), sd=o.std(), pct={y: float((o >= Q[c][d]).mean()*100) for d, y in ev.items()}); print(c, f"普段 平均{o.mean():+.2f} SD{o.std():.2f}", {y: f"{Q[c][d]:+.2f}(上位{U[c]['pct'][y]:.0f}%)" for d, y in ev.items()})
(D / "ipo.json").write_text(json.dumps(dict(T=json.loads(T.to_json(orient="records", force_ascii=False)), usual=U), ensure_ascii=False), encoding="utf8")
# 2026年（12/23終値、最速日は12/29）
B = json.loads((A.HERE.parent/"cache_period"/"bars.json").read_text(encoding="utf8")); LAST = "2026-12-23"
c = pd.DataFrame({k: {r[0]: r[1] for r in v if r[0] <= LAST} for k, v in B.items()}).sort_index(); v = pd.DataFrame({k: {r[0]: r[2] for r in v if r[0] <= LAST} for k, v in B.items()}).sort_index()
tv = (c*v).iloc[-60:]; tv = tv.median().where(tv.notna().sum() >= 5)/1e8; cut = tv.quantile(.8)
first = pd.Series({k: FIRST[k].strftime("%Y-%m-%d") if k in FIRST.index else c[k].first_valid_index() for k in c if c[k].notna().any()}); co = [k for k in first.index if k in CODES and "2025-12-29" < first[k] <= "2026-12-14" and (k in FIRST.index or first[k] > "2026-06-02")]
# 株価の保存は多くが2026-06-02からなので、過去データ(panel)に無くてその日から始まる銘柄は昔からあるREIT等とみなして外す。12/14＝最速日の11営業日前
SH = json.loads((A.HERE.parent/"kensho_yearly"/"data"/"shares_now.json").read_text(encoding="utf8")); S2 = json.loads((A.HERE.parent/"cache_period"/"shares.json").read_text(encoding="utf8"))
sh = pd.Series({k: SH.get(k) or S2.get(k, {}).get("n") for k in co}, dtype="float64"); px = c[co].ffill().iloc[-1]; sh = sh.fillna(pd.Series(CAPFIX, dtype="float64")*1e8/px).reindex(co)
m = {k: max(q)[1] for k in co if (q := [(a[0], a[4]) for a in A.SM.get(k, []) if a[4] is not None and a[0] >= "2026-11-27"])}
nm = {k: r.get("name") for k, r in json.loads((A.HERE.parent/"docs"/"data_lockup"/"lockup.json").read_text(encoding="utf8"))["stocks"].items()}
z = pd.DataFrame({"first": first[co], "cap": px*sh/1e8, "tv": tv[co], "to": v[co].iloc[-60:].where(c[co].notna()).median()/sh*24500, "sd": c[co].pct_change(fill_method=None).iloc[-60:].std()*100, "mr": pd.Series(m, dtype="float64")/sh*100}, index=co)
z["name"] = [A.P["name"].get(k) or nm.get(k) for k in co]; z["top"] = z.tv >= cut
z["dec"] = [any(x[5:7] == "12" and x[8:10] >= "24" for x in A.div.get(k, ())) for k in co]
print("2026 IPO", len(z), "株数なし", z.index[z.cap.isna()].tolist(), "名前なし", z.index[z.name.isna()].tolist(), "売買代金なし", z.index[z.tv.isna()].tolist(), "12月権利", z.index[z.dec].tolist(), "一覧にあり株価なし", sorted(k for k in set(re.findall(r"[（(](\d{3}[0-9A-Z])[）)]", (D/"ipo"/"2026.html").read_text(encoding="utf8", errors="replace"))) if k not in c), "全体上位20%の境目 億円", round(cut, 2))
z = z[~z.dec].sort_values("tv", ascending=False); z.index.name = "code"; z.round(3).to_csv(D/"candidates_ipo_2026.csv", encoding="utf-8-sig"); print(z.round(2).to_string())
