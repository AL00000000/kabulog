# -*- coding: utf-8 -*-
"""指数ごとの最速日の騰落率（本人の依頼 2026-12-24）。出力: data/indices_day.json
JPX月報 03_sisu（12月と翌1月、2016年分から公開）の日ごとの終値。列の並びが年で違うので、照合済みの年末値（docs/data_kenshokekka/indices.json）と一致する列を探して読む。
日経平均はYahoo(^N225、2004年〜)、JPX日経400はETF1591、日経ジャスダック平均は株探の日足（2021年だけ）。始値はJPX月報に無いのでETFで代用。"""
import json, re, sys, time, urllib.request
from datetime import datetime, timedelta
from pathlib import Path
import numpy as np, pandas as pd, pypdf
sys.stdout.reconfigure(encoding="utf8")
H = Path(__file__).parent / "data"; G = H / "geppo"
A = json.loads((H.parent.parent / "docs/data_kenshokekka/indices.json").read_text(encoding="utf8"))["rows"]
KEYS = [r["k"] for r in A if r["k"] not in ("N225", "NK400", "JQAVG")]
CL = {r["k"]: {int(y): v for y, v in r["close"].items()} for r in A}; NAME = {r["k"]: r["name"] for r in A}
nums = lambda l: [float(x.replace(",", "")) if x != "-" else None for x in re.findall(r"(?<![\d.,])(?:\d{1,3}(?:,\d{3})*\.\d\d(?!\d)|-(?=\s|$))", re.sub("[◎●○]", " ", l))]
def read(p, y, m):
    """{日: [数字…]} と、前年末の行（1月分の列さがしに使う）をページごとに返す"""
    pages = pypdf.PdfReader(p).pages; out = []
    for pg in pages[:2]:
        D, last = {}, []
        for l in pg.extract_text().splitlines():
            q = re.match(r"\s*(?:\d{1,2}\s*\.\s*)?(\d{1,2})\s+(?=[\d◎●])", l); v = nums(l)
            if re.match(r"\s*(?:\d\d\s*\()?20\d\d", l): last.append(v); continue
            if q and len(v) >= 8 and 1 <= int(q[1]) <= 31: D[pd.Timestamp(y, m, int(q[1]))] = v
        out.append((D, last))
    return out
S = {k: {} for k in KEYS}
for y in range(2016, 2026):
    for yy, m in ((y, 12), (y + 1, 1)):
        P = read(G / f"03_sisu{yy % 100:02d}{m:02d}.pdf", yy, m)
        for k in KEYS:
            t = CL[k].get(y)
            if t is None or (y == 2022 and k in ("T2", "JQ", "JQS", "JQG", "JQ20", "JSTOCK")) or y > 2022 and max(CL[k]) == 2022: continue
            hit = []
            for D, last in P:
                ref = [D[max(D)]] if m == 12 else last
                for v in ref: hit += [(D, len(v), j) for j, x in enumerate(v) if x == t]
            hit = [h for h in hit if any(len(v) == h[1] for v in h[0].values())]
            if not hit: print("列が見つからない", yy, m, k, t); continue
            D, n, j = hit[0]
            for d, v in D.items():
                if len(v) == n: S[k][d] = v[j]
                elif d.weekday() < 5 and d.day > 3: print("列数ちがい", d.date(), k, len(v), n)
def yahoo(s):
    p = H / f"yh_{s.strip('^')}.json"
    if not p.exists():
        p.write_bytes(urllib.request.urlopen(urllib.request.Request(f"https://query1.finance.yahoo.com/v8/finance/chart/{s}?period1=1000000000&period2=1798300000&interval=1d", headers={"User-Agent": "Mozilla/5.0"}), timeout=40).read()); time.sleep(.6)
    r = json.loads(p.read_text())["chart"]["result"][0]; q = r["indicators"]["quote"][0]
    return pd.DataFrame({"o": q["open"], "c": q["close"]}, index=pd.to_datetime([(datetime(1970, 1, 1) + timedelta(seconds=t + 32400)).date() for t in r["timestamp"]])).dropna()
S = {k: pd.Series(v).sort_index() for k, v in S.items()}; N = yahoo("^N225"); S["N225"] = N.c; F = yahoo("1591.T"); S["NK400"] = F.c
q = [l.split(",") for l in (H / "idx_csv" / "0100.csv").read_text(encoding="utf8", errors="replace").splitlines()]; S["JQAVG"] = pd.Series({pd.Timestamp(x[0]): float(x[4]) / 100 for x in q if len(x) > 4 and re.fullmatch(r"\d{8}", x[0]) and x[4]}).sort_index()
nd = N.index
for k in KEYS: S[k] = S[k][S[k].index.isin(nd)]  # 月報の過去年の行を日付と読み違えた分を、営業日だけに絞って外す
days = S["TOPIX"].index
print("営業日のずれ", [str(d.date()) for d in set(days) ^ set(d for d in nd if d.month in (1, 12) and pd.Timestamp("2016-12-01") <= d <= pd.Timestamp("2026-01-31"))])
print("日経平均の年末値のずれ", {y: (v, float(N.c[N.index.year == y].iloc[-1])) for y, v in CL["N225"].items() if 2004 <= y < 2026 and abs(N.c[N.index.year == y].iloc[-1] / v - 1) > 1e-4})
for k, s in S.items():
    j = s.pct_change(fill_method=None)[lambda x: x.index.to_series().diff().dt.days.fillna(99) < 8]
    if j.abs().max() > .1: print("1日10%超", k, j[j.abs() > .1].to_dict())
def E(ix, y): return np.flatnonzero(ix.year == y)[-2 if y >= 2019 else -3]
out = []
for r in A:
    k = r["k"]; ix = nd if k in ("N225", "NK400") else days; c = S[k].reindex(ix); yr = {}; oth = []
    for y in range(2004 if k == "N225" else 2016, 2026):
        i = E(ix, y); f = lambda a, b: c.iloc[b] / c.iloc[a] - 1
        if pd.isna(f(i - 1, i)): continue
        yr[y] = {n: None if pd.isna(v) else round(float(v) * 100, 3) for n, v in {"pre": f(i-6, i-2), "d1": f(i-2, i-1), "day": f(i-1, i), "n1": f(i, i+1), "n2": f(i+1, i+2)}.items()}
        if y >= 2016:
            w = [a for a in range(1, len(ix)) if (ix[a].year, ix[a].month) in ((y, 12), (y + 1, 1)) and a != i and (ix[a] - ix[a-1]).days < 8]; oth += [v for a in w if pd.notna(v := f(a - 1, a))]
    out.append(dict(k=k, name=r["name"], grp=r["grp"], dead=r["dead"], y=yr, oth=round(float(np.mean(oth)) * 100, 3), othup=round(float(np.mean(np.array(oth) > 0)) * 100, 1), othn=len(oth)))
etf = []
for n, s, a in (("日経平均", "^N225", 2016), ("TOPIX（ETF1306）", "1306.T", 2016), ("グロース250（ETF2516）", "2516.T", 2018), ("東証REIT（ETF1343）", "1343.T", 2016)):
    x = yahoo(s); g = []
    for y in range(a, 2026):
        i = x.index.get_loc(nd[E(nd, y)]); g.append((x.o.iloc[i] / x.c.iloc[i-1] - 1, x.c.iloc[i] / x.o.iloc[i] - 1, x.o.iloc[i+1] / x.c.iloc[i] - 1, x.c.iloc[i+1] / x.o.iloc[i+1] - 1))
    g = np.array(g) * 100; etf.append(dict(name=n, n=len(g), m=[round(float(v), 3) for v in g.mean(0)], up=[int((g[:, j] > 0).sum()) for j in range(4)])); print(etf[-1])
(H / "indices_day.json").write_text(json.dumps(dict(rows=out, etf=etf), ensure_ascii=False), encoding="utf8")
print("最速日", [str(nd[E(nd, y)].date()) for y in range(2004, 2026)], all(nd[E(nd, y)] == days[E(days, y)] for y in range(2016, 2026)))
print(pd.DataFrame({q["name"]: {y: v["day"] for y, v in q["y"].items()} for q in out}).T.round(2).to_string())
for q in out:
    Y = pd.DataFrame(q["y"]).T.astype(float).loc[2016:]; print(q["name"], f"{(Y.day > 0).sum()}/{len(Y)}", "他の日", q["oth"], q["othup"], q["othn"], Y.mean().round(2).to_dict())
