import pandas as pd, numpy as np, sys
from pathlib import Path
R=Path(__file__).resolve().parent.parent
Q=[125,250,500,750,1250]
inf=lambda s:s.fillna(1e9)
def load():
    E=pd.read_pickle(R/"cache_period/half_market.pkl"); A=pd.read_pickle(R/"cache_period/half_events.pkl"); return A,E
def rates(z):
    o={"n":len(z)}
    for q in Q:
        g=z[z[f"r{q}"].notna()]; o[f"n{q}"]=len(g)
        for k in ("half","full"): o[f"{k}{q}"]=round((inf(g["t_"+k])<=q).mean()*100,1) if len(g)>=20 else None
    return o
if __name__=="__main__":
    sys.stdout.reconfigure(encoding="utf-8"); pd.set_option("display.width",250)
    A,E=load(); print(rates(A))
    P=[(-99,-20),(-20,-15),(-15,-10),(-10,99)]
    c=["n"]+[f"{k}{q}" for k in("half","full") for q in (125,250,750)]
    print(pd.DataFrame({str(p):rates(E[(E.pl>p[0])&(E.pl<=p[1])]) for p in P}).T[c])
    m=E.b4<=-5
    print(pd.DataFrame({f"{p}{l}":rates(E[(E.pl>p[0])&(E.pl<=p[1])&x]) for p in [(-99,-15),(-15,-10),(-10,99)] for l,x in(("減",m),("非",~m))}).T[c])
    # 週を1点とした順位相関と、年ごとまとめて抜いたときの幅
    for q in (125,250,750):
        g=E[E[f"r{q}"].notna()]
        w=g.assign(h=inf(g.t_half)<=q,f=inf(g.t_full)<=q).groupby("w").agg(n=("c","size"),pl=("pl","first"),b4=("b4","first"),h=("h","mean"),f=("f","mean")); w=w[w.n>=5]
        yr=w.index.year; o=[w[yr!=y][["pl","b4","h","f"]].corr("spearman").loc["pl","h"] for y in set(yr)]
        r=w[["pl","b4","h","f"]].corr("spearman").round(2)
        print(q,"週",len(w),"pl-半",r.loc["pl","h"],"pl-全",r.loc["pl","f"],"買残4週-半",r.loc["b4","h"],"買残-全",r.loc["b4","f"],"1年抜き pl-半",round(min(o),2),round(max(o),2))
        x=E[E.dt.dt.year!=2020]; 
    print("2020年を除く"); x=E[E.dt.dt.year!=2020]; print(pd.DataFrame({str(p):rates(x[(x.pl>p[0])&(x.pl<=p[1])]) for p in P}).T[c])
    print("2020と2008を除く"); x=E[~E.dt.dt.year.isin([2020,2008])]; print(pd.DataFrame({str(p):rates(x[(x.pl>p[0])&(x.pl<=p[1])]) for p in P}).T[c])
