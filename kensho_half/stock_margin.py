# -*- coding: utf-8 -*-
"""銘柄別の信用買い残(週次・2021年4月〜)から、半値になった週の「銘柄別の信用評価損益率(推計)」と買い残の減り方を出し、戻りと比べる。
推計の作り方と本物とのずれは calib.py。銘柄別の過去の損益率は公表されていないので、水準ではなく順番(3等分)で比べる。"""
import json, sys, numpy as np, pandas as pd
from calib import cost, R
from rates import rates, inf
sys.stdout.reconfigure(encoding="utf-8"); pd.set_option("display.width",250)
X=pd.read_pickle(R/"cache_period/half_events_ext.pkl"); X["dt"]=pd.to_datetime(X.d); X=X[X.dt>="2021-10-01"]; o=[]
for c,g in X.groupby("c"):
    b={}
    for f in (R/"kensho_nisa/data/margin"/f"{c}.json", R/"cache_period/half_margin"/f"{c}.json"):
        if f.exists():
            for x in json.load(open(f)):
                if len(x)>=5 and x[1]: b[x[0]]=x
    b=[b[k] for k in sorted(b)]; ds=[pd.Timestamp(x[0]) for x in b]
    for e in g.itertuples():
        j=next((i for i,t in enumerate(ds) if t>=e.dt),None)
        if j is None or (ds[j]-e.dt).days>10 or j<20: continue
        w=b[max(0,j-26):j+1]
        if (ds[j]-ds[max(0,j-26)]).days>26*7+30 or not w[-1][4] or not w[-5][4]: continue
        pk=max(x[4] or 0 for x in w[-14:])
        o.append(dict(c=c,d=e.d,spl=(w[-1][1]/cost(w,.02)-1)*100,sb4=(w[-1][4]/w[-5][4]-1)*100,unw=(w[-1][4]/pk-1)*100,
                      heavy=w[-5][4]*w[-5][1]/1e8/e.tv if e.tv else np.nan))
S=pd.DataFrame(o); S.to_pickle(R/"cache_period/half_stock_margin.pkl")
Z=X.merge(S,on=["c","d"]); M=pd.read_pickle(R/"cache_period/half_market.pkl")[["c","d","pl","b4","w"]]; Z=Z.merge(M,on=["c","d"],how="left")
print("推計できた件",len(S),"/",len(X)); print(S[["spl","sb4","unw","heavy"]].quantile([.1,.33,.5,.67,.9]).round(1).to_string())
c=["n","n125","half125","full125","n250","half250","full250"]
def t(n,col,q=3):
    z=Z[Z[col].notna()]; lab=pd.qcut(z[col],q,labels=False,duplicates="drop"); print("\n##",n)
    print(pd.DataFrame({f"{k}:{z[lab==k][col].min():.0f}~{z[lab==k][col].max():.0f}":rates(z[lab==k]) for k in sorted(lab.dropna().unique())}).T[c].to_string())
t("銘柄別の推計損益率","spl"); t("銘柄の買い残4週変化","sb4"); t("13週最大からの減り","unw"); t("買い残が売買代金の何日分か","heavy")
sh=Z.d.str[:7].isin(["2024-08","2025-04"])
print("\n## 銘柄の買い残が4週で20%以上減 × 急落局面"); print(pd.DataFrame({f"{a}・{b}":rates(Z[m&k]) for a,m in(("2024-08と2025-04",sh),("それ以外",~sh)) for b,k in(("減った",Z.sb4<=-20),("減っていない",Z.sb4>-20))}).T[c].to_string())
print("\n週の中での順位相関(同じ週の株どうし)")
for q in (125,250):
    g=Z[Z[f"r{q}"].notna()&Z.w.notna()].copy(); g["h"]=(inf(g.t_half)<=q).astype(float); g=g[g.groupby("w").c.transform("size")>=8]
    for k in ("spl","sb4","unw","heavy"):
        r=g[g[k].notna()]; a=r.groupby("w")[k].rank(pct=True); r=r.assign(a=a-.5,rr=r[f"r{q}"]-r.groupby("w")[f"r{q}"].transform("median"))
        print(q,k,len(r),"半戻し",round(r.a.corr(r.h-r.groupby("w").h.transform("mean")),3),"騰落率",round(r.a.corr(r.rr,method="spearman"),3))
