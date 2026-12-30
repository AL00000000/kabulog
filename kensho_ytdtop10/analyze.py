# -*- coding: utf-8 -*-
"""毎月末の年初来騰落率トップ10を翌営業日の始値で均等に買い、1/2/3/6/12か月後の月末終値まで持つ検証。
対象=全銘柄(今上場している株だけ)。その年の新規上場は除外(前年末の終値が必要)。配当・手数料なし。
入力: ../kensho_nisa/data/panel.pkl  出力: data/cohorts.csv, data/picks.csv"""
from pathlib import Path
import sys
import numpy as np, pandas as pd
H = Path(__file__).resolve().parent
P = pd.read_pickle(H.parent / "kensho_nisa/data/panel.pkl")
C, O, V = P["c"], P["o"], P["v"].fillna(0)
J = pd.read_csv(H / "data/jumps.csv", dtype={"code": str})   # splits.py: 飛びがYahooの分割記録と一致したものだけ調整、ほかは下で除外
for d, q, a in J[J.split][["date", "code", "factor"]].itertuples(index=False):
    w = C.index < pd.Timestamp(d); C.loc[w, q] /= a; O.loc[w, q] /= a; V.loc[w, q] *= a
F = C.ffill(limit=20)
r = C / C.ffill().shift(1)
bad = (((r > 1.6) | (r < 0.55)) & (C >= 100)) | (r > 2.2) | (r < 0.4)   # 値幅制限を超える飛び=調整漏れ・誤記とみなす
LOOSE = len(sys.argv) > 1   # 確認用: 2013年以降の+160%未満の上昇は値幅拡大の本物とみなして残す
if LOOSE: bad &= ~((r < 2.6) & (r > 0.6) & (r.index.year.to_numpy()[:, None] >= 2013))
B = bad.cumsum().to_numpy()
TV = (C * V).rolling(20, min_periods=10).mean()
c, f, o, v, tv = C.to_numpy(), F.to_numpy(), O.to_numpy(), V.to_numpy(), TV.to_numpy()
days = C.index
me = pd.Series(range(len(days)), index=days).groupby([days.year, days.month]).last()
if days[-1] < pd.Timestamp(2026, 11, 30): me = me.iloc[:-1]
keys = list(me.index); pos = me.to_list(); codes = np.array(C.columns)
HZ = [1, 2, 3, 6, 12]
rows, picks = [], []
for k, (y, m) in enumerate(keys):
    if y < 2004 or k + 1 >= len(pos): continue
    i = pos[k]; j = i + 1; base = pos[keys.index((y - 1, 12))]
    ytd = f[i] / f[base] - 1
    ok = np.isfinite(ytd) & (B[i] == B[base]) & np.isfinite(c[i])
    ent = np.where((o[j] > 0) & (v[j] > 0), o[j], np.nan)
    e2 = ent.copy()                                   # 翌日に商いが無ければ5営業日以内の最初の始値
    for t in range(j + 1, min(j + 5, len(days))):
        e2 = np.where(np.isnan(e2) & (o[t] > 0) & (v[t] > 0), o[t], e2)
    prev = pos[k - 1]
    for uni, mask in (("all", ok), ("tv1", ok & (tv[i] >= 1e8))):
        idx = np.where(mask)[0]; order = idx[np.argsort(-ytd[idx])]
        groups = {"top10": order[:10], "r11_30": order[10:30], "r31_100": order[30:100], "univ": idx}
        for h in HZ:
            if k + h >= len(pos): continue
            x = pos[k + h]
            ret = np.where((B[x] == B[i]), f[x] / e2 - 1, np.nan)
            row = dict(U=uni, ym=f"{y}-{m:02d}", y=y, m=m, h=h)
            for g, a in groups.items():
                z = ret[a]; row[g] = np.nanmean(z); row[g + "_med"] = np.nanmedian(z); row[g + "_n"] = int(np.isfinite(z).sum())
            t = ret[groups["top10"]]; s = np.sort(t[np.isfinite(t)]); row["top10_exbest"] = s[:-1].mean()
            if h == 1:
                a = groups["top10"]; ret0 = c[j] / c[i] - 1
                row.update(ytd_mean=np.nanmean(ytd[a]), prev1m=np.nanmean(f[i][a] / f[prev][a] - 1), prev1m_uni=np.nanmean((f[i] / f[prev] - 1)[idx]),
                           gap=np.nanmean((ent / c[i] - 1)[a]), gap_uni=np.nanmean((ent / c[i] - 1)[idx]),
                           intra=np.nanmean((c[j] / ent - 1)[a]), intra_uni=np.nanmean((c[j] / ent - 1)[idx]))
            rows.append(row)
            for q, a in enumerate(groups["top10"], 1):
                picks.append((uni, row["ym"], h, q, codes[a], P["name"][codes[a]], ytd[a], tv[i][a], ret[a]))
D = pd.DataFrame(rows); K = pd.DataFrame(picks, columns="uni ym h rank code name ytd tv20 ret".split())
D.to_csv(H / f"data/cohorts{'_loose' if LOOSE else ''}.csv", index=False); K.to_csv(H / f"data/picks{'_loose' if LOOSE else ''}.csv", index=False, encoding="utf-8-sig")
