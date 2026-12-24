# -*- coding: utf-8 -*-
"""投資部門別売買(東証1部/プライム・週次)から海外・個人・自己・その他の「売り+買い」を取り直し、
年末の各週を同じ年の10〜11月の平均と比べる。pbr_growth/parse_itype.py は海外の総額を持たず、
12月ファイルに翌1月の日付が入る週の年も直していないので、ここで別に読む。1日あたり=週合計/その週の立会日数。
出力: data/foreign.csv(週次), data/foreign_yearend.csv"""
import re, sys
from pathlib import Path
import numpy as np, pandas as pd
sys.stdout.reconfigure(encoding="utf8"); pd.set_option("display.width", 220); pd.set_option("display.max_columns", 40)
H = Path(__file__).resolve().parent; R = H.parent
days = pd.read_pickle(R / "kensho_nisa/data/panel.pkl")["c"].index
num = lambda x: float(str(x).replace(",", ""))
rows = {}
for p in sorted((R / "pbr_growth/itype_raw").glob("*.xls")):
    xl = pd.ExcelFile(p)
    sh = [s for s in xl.sheet_names if s.strip() in ("TSE Prime", "TSE 1st")]
    if not sh: print("シートなし", p.name); continue
    d = xl.parse(sh[0], header=None)
    y, m = map(int, re.search(r"(\d{4})年(\d{1,2})月", str(d.iat[3, 0])).groups())
    lab = [str(v).replace("　", "").replace(" ", "") for v in d[0]]
    f = lambda n: next(i for i, v in enumerate(lab) if v == n)
    ix = {"自己": f("自己計"), "総計": f("総計"), "個人": f("個人"), "海外": f("海外投資家")}
    for dc, vc in ((3, 4), (7, 8)):
        s = next((str(d.iat[i, dc]) for i in range(8, 13) if re.match(r"\d\d/\d\d", str(d.iat[i, dc]))), None)
        if not s: print("日付なし", p.name, dc); continue
        (m1, d1), (m2, d2) = re.findall(r"(\d\d)/(\d\d)", s)[:2]
        yy = lambda k: y - 1 if k - m > 6 else y + 1 if m - k > 6 else y
        a, b = (pd.Timestamp(yy(int(k)), int(k), int(q)) for k, q in ((m1, d1), (m2, d2)))
        r = {"start": a, "end": b, "n": int(((days >= a) & (days <= b)).sum())}
        for k, i in ix.items():
            sell, buy = num(d.iat[i, vc]), num(d.iat[i + 1, vc])
            r[k] = (sell + buy) / 1e5          # 億円(売り+買い)
            r[k + "差引"] = (buy - sell) / 1e5
        rows[b] = r
W = pd.DataFrame(rows.values()).sort_values("end").reset_index(drop=True)
gap = W.start.diff().dt.days
print(len(W), "週", W.start.min().date(), W.end.max().date(), "間隔が14日超:", [(str(W.end[i-1].date()), str(W.start[i].date())) for i in W.index[gap > 14]])
print("立会日数0の週", W[W.n == 0].end.dt.date.tolist())
W = W[W.n > 0].copy()
W["その他"] = W["総計"] - W["海外"] - W["個人"] - W["自己"]
W["fri"] = W.start + pd.to_timedelta(4 - W.start.dt.weekday, unit="D")
W.to_csv(H / "data/foreign.csv", index=False, encoding="utf-8-sig")
def bucket(t):
    k = (t.month, t.day)
    for n, a, b in (("12/1-7", 1, 7), ("12/8-14", 8, 14), ("12/15-21", 15, 21), ("12/22-28", 22, 28)):
        if k[0] == 12 and a <= k[1] <= b: return n
    if k >= (12, 29) or k <= (1, 4): return "12/29-1/4"
    if k <= (1, 11): return "1/5-11"
    if k <= (1, 18): return "1/12-18"
W["bk"] = W.fri.map(bucket); W["yr"] = np.where(W.fri.dt.month <= 6, W.fri.dt.year - 1, W.fri.dt.year)
out = []
for y in range(2015, 2026):
    b = W[(W.fri >= f"{y}-10-01") & (W.fri <= f"{y}-11-30")]; bn = b.n.sum()
    for k in ["12/1-7", "12/8-14", "12/15-21", "12/22-28", "12/29-1/4", "1/5-11", "1/12-18"]:
        z = W[(W.yr == y) & (W.bk == k)]
        if z.empty: continue
        n = z.n.sum(); r = {"yr": y, "bk": k, "n": n, "基準週": len(b)}
        for c in ("総計", "海外", "個人", "自己", "その他"): r[c] = (z[c].sum() / n) / (b[c].sum() / bn) * 100
        r["海外比率差"] = (z["海外"].sum() / z["総計"].sum() - b["海外"].sum() / b["総計"].sum()) * 100
        r["個人比率差"] = (z["個人"].sum() / z["総計"].sum() - b["個人"].sum() / b["総計"].sum()) * 100
        r["海外差引/総計%"] = z["海外差引"].sum() / z["総計"].sum() * 100
        out.append(r)
T = pd.DataFrame(out); T.to_csv(H / "data/foreign_yearend.csv", index=False, encoding="utf-8-sig")
o = ["12/1-7", "12/8-14", "12/15-21", "12/22-28", "12/29-1/4", "1/5-11", "1/12-18"]
print("基準週数", T.groupby("yr")["基準週"].first().to_dict())
print("\n1日あたり売買代金 (10〜11月平均=100) 中央値"); print(T.groupby("bk")[["総計", "海外", "個人", "自己", "その他", "海外比率差", "個人比率差", "海外差引/総計%"]].median().loc[o].round(1))
for c in ("総計", "海外", "個人", "海外比率差", "海外差引/総計%"):
    print("\n", c); print(T.pivot(index="yr", columns="bk", values=c)[o].round(1))
z = T[T.bk.isin(["12/22-28", "12/29-1/4"])]
g = z.groupby("bk"); print("\n海外<100 の年数", g["海外"].apply(lambda s: f"{(s<100).sum()}/{len(s)}").to_dict(), "比率低下", g["海外比率差"].apply(lambda s: f"{(s<0).sum()}/{len(s)}").to_dict(), "買い越し", g["海外差引/総計%"].apply(lambda s: f"{(s>0).sum()}/{len(s)}").to_dict())
