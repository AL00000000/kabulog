import sys, json, pandas as pd, numpy as np
from pathlib import Path
R=Path(__file__).resolve().parent.parent; sys.path.insert(0,str(R/"kensho_ma25bounce")); import ma25bounce as M
sys.stdout.reconfigure(encoding="utf-8")
E=pd.read_pickle(R/"cache_period/half_events.pkl"); E["y"]=E.d.str[:4].astype(int)
t,n=M.bench_series()
for nm,s in (("1305",t),("nk",n)):
    r=s.pct_change(); print(nm,s.index[0].date(),s.index[-1].date(),"大きい日次変化",r[r.abs()>.11].round(3).to_dict()); print(s.groupby(s.index.year).last().round(0).to_dict())
for lab,m in (("日経-20%以下",E.bdd<=-.2),("日経-10%以内",E.bdd>-.1)):
    z=E[m]; print(lab); print(z.groupby("y").agg(n=("c","size"),r250=("r250","median"),x250=("x250","median"),r750=("r750","median"),x750=("x750","median")).round(2).to_string())
z=E[E.r250.notna()&E.r750.notna()].copy(); z["f"]=(1+z.r750)/(1+z.r250)-1
for a,b in [(-1,-.3),(-.3,0),(0,.3),(.3,99)]:
    q=z[(z.r250>a)&(z.r250<=b)]; print("1年後",a,b,"n",len(q),"その後2年 中央値",round(q.f.median()*100,1),"プラス%",round((q.f>0).mean()*100,1),"3年以内に全戻し%",round((q.t_full.fillna(1e9)<=750).mean()*100,1))
z=E[E.r250.notna()]; h=z.t_half.fillna(1e9)
g=z[z.r750.notna()]; hh=g.t_half.fillna(1e9)
print("半年以内に半戻し→3年以内に全戻し", round((g[hh<=125].t_full.fillna(1e9)<=750).mean()*100,1), "しなかった→", round((g[hh>125].t_full.fillna(1e9)<=750).mean()*100,1))
U=json.load(open(R/"kensho_size/data/universe.json",encoding="utf8"))
B=json.load(open(R/"cache_period/bars.json",encoding="utf8")); SH=json.load(open(R/"cache_period/shares.json",encoding="utf8"))
print("bars型",type(B),str(B)[:300]); print("shares型",str(SH)[:200])
C,H,L,V=M.build_panel(); S=M.shares_panel(C); lc=C.ffill().iloc[-1]; cap=(lc*S.iloc[-1]/1e8); tv=(C*V).iloc[-20:].mean()/1e8
E["name"]=E.c.map(lambda c:U.get(c,{}).get("name")); E["今cap"]=E.c.map(cap).round(0); E["今tv20"]=E.c.map(tv).round(1)
cols=["c","name","hd","d","cap","r125","r250","r500","r750","t_half","t_full","t_down","今cap","今tv20"]
pd.set_option("display.width",260)
Z=E[(E.cap>=3000)&(E.y>=2008)&E.r250.notna()]
print("早い全戻し(1年以内)"); print(Z[Z.t_full<=250].sort_values("cap",ascending=False)[cols].round(2).head(15).to_string())
print("2年以上かけて全戻し"); print(Z[Z.t_full.between(500,1300)].sort_values("cap",ascending=False)[cols].round(2).head(15).to_string())
print("戻らず"); print(Z[(Z.y<=2022)&Z.t_full.isna()].sort_values("cap",ascending=False)[cols].round(2).head(18).to_string())
