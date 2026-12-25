# -*- coding: utf-8 -*-
"""半値になった日の市場全体の信用評価損益率・買い残の減り方と、その後の戻り。
pl=半値の日を含む週の週末の評価損益率 / chg=その買い残(株数)の、過去13週の最大からの減り方。
週末値なので、半値の日より最大4営業日あとの情報を含む(当日には分からない値)。"""
import sys, pandas as pd, numpy as np
from pathlib import Path
sys.stdout.reconfigure(encoding="utf-8"); pd.set_option("display.width",250); pd.set_option("display.unicode.east_asian_width",True)
R=Path(__file__).resolve().parent.parent
E=pd.read_pickle(R/"cache_period/half_events.pkl"); E["dt"]=pd.to_datetime(E.d)
W=pd.read_csv(R/"docs/data_shinyo/weekly.csv",encoding="utf-8-sig"); W["w"]=pd.to_datetime(W.iloc[:,0])
f=lambda s:pd.to_numeric(s.astype(str).str.replace(",","").str.replace("+",""),errors="coerce")
W["pl"]=f(W["評価損益率(%)"]); W["b"]=f(W["買残_株数(百万株)"]); W=W.sort_values("w").reset_index(drop=True)
W["unw"]=(W.b/W.b.rolling(13,min_periods=8).max()-1)*100; W["b4"]=(W.b/W.b.shift(4)-1)*100; W["next4"]=(W.b.shift(-4)/W.b-1)*100
W["pl4"]=W.pl.rolling(5,min_periods=3).min()
print("欠け",W[["pl","b"]].isna().sum().to_dict(),"週の間隔",W.w.diff().dt.days.value_counts().head(5).to_dict())
print("評価損益率の分布",W.pl.quantile([.05,.1,.25,.5,.75,.9]).round(1).to_dict(),"unw",W.unw.quantile([.05,.1,.25,.5]).round(1).to_dict())
E=pd.merge_asof(E.sort_values("dt"),W[["w","pl","unw","b4","next4"]],left_on="dt",right_on="w",direction="forward",tolerance=pd.Timedelta("10D"))
E=E[E.pl.notna()].copy(); print("対象",len(E)); E.to_pickle(R/"cache_period/half_market.pkl")
inf=lambda s:s.fillna(1e9)
def row(z):
    z=z[z.r250.notna()]; n=len(z)
    if n<20: return dict(n=n)
    return dict(n=n,週数=z.w.nunique(),年数=z.dt.dt.year.nunique(),素早い半戻し60日=round((inf(z.t_half)<=60).mean()*100,1),全戻し125日=round((inf(z.t_full)<=125).mean()*100,1),
      半年=round(z.r125.median()*100,1),半年指数差=round(z.x125.median()*100,1),一年=round(z.r250.median()*100,1),一年プラス=round((z.r250>0).mean()*100,1),一年指数差=round(z.x250.median()*100,1),さらに半値1年=round((inf(z.t_down)<=250).mean()*100,1))
def show(t,g): print("\n##",t); print(pd.DataFrame([dict(g=k,**row(z)) for k,z in g]).to_string(index=False))
P=[(-99,-20),(-20,-15),(-15,-10),(-10,-5),(-5,99)]
show("評価損益率",[(f"{a}~{b}",E[(E.pl>a)&(E.pl<=b)]) for a,b in P])
U=[(-99,-15),(-15,-8),(-8,-3),(-3,1)]
show("買い残が13週最大から何%減ったか",[(f"{a}~{b}",E[(E.unw>a)&(E.unw<=b)]) for a,b in U])
show("組合せ",[(f"PL{p} 減{u}",E[(E.pl.between(*p))&(E.unw.between(*u))]) for p in [(-99,-15),(-15,-10),(-10,99)] for u in [(-99,-8),(-8,1)]])
show("組合せ(4週で5%以上減/それ以外)",[(f"PL{p} {l}",E[(E.pl.between(*p))&m]) for p in [(-99,-15),(-15,-10),(-10,99)] for l,m in (("減った",E.b4<=-5),("減ってない",E.b4>-5))])
show("日経-20%以下の中で",[(f"PL{p}",E[(E.bdd<=-.2)&E.pl.between(*p)]) for p in [(-99,-20),(-20,-15),(-15,99)]]+[(f"減{u}",E[(E.bdd<=-.2)&E.unw.between(*u)]) for u in [(-99,-15),(-15,-8),(-8,1)]])
show("日経-20%より浅い中で",[(f"PL{p}",E[(E.bdd>-.2)&E.pl.between(*p)]) for p in [(-99,-15),(-15,-10),(-10,99)]])
q=E[E.r250.notna()]
fast=inf(q.t_full)<=125; mid=(inf(q.t_full)<=250)&~fast; slow=(inf(q.t_full)<=750)&(inf(q.t_full)>250)&q.r750.notna(); nev=(inf(q.t_full)>750)&q.r750.notna()
print("\n## 戻りの速さ別の半値週の値(中央値)")
for l,m in (("半年以内に全戻し",fast),("半年〜1年",mid),("1〜3年",slow),("3年で戻らず",nev)):
    z=q[m]; print(l,len(z),"PL",z.pl.median(),"PL<=-15の割合",round((z.pl<=-15).mean()*100,1),"買残の減り",round(z.unw.median(),1),"その後4週の買残",round(z.next4.median(),1),"上位年",z.dt.dt.year.value_counts().head(4).to_dict())
g=q[q.t_half.notna()|True].groupby("w").agg(n=("c","size"),pl=("pl","first"),unw=("unw","first"),bdd=("bdd","mean"),r125=("r125","median"),r250=("r250","median"),fast=("t_half",lambda s:(inf(s)<=60).mean()))
g5=g[g.n>=5]; print("\n週単位(5件以上)",len(g5)); print(g5[["pl","unw","bdd","r125","r250","fast"]].corr("spearman").round(2).to_string())
import itertools
from numpy.linalg import lstsq
rk=g5.rank(); X=np.c_[np.ones(len(rk)),rk[["pl","unw","bdd"]]]; print("順位の重回帰 r250 ~ pl,unw,bdd",(lstsq(X,rk.r250,rcond=None)[0][1:]).round(2)," fast~",(lstsq(X,rk.fast,rcond=None)[0][1:]).round(2))
print("\n件数の多い週"); print(g.sort_values("n",ascending=False).head(24).sort_index().round(2).to_string())
