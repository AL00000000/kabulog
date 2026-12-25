# 銘柄別の平均建値の推計を、株探の日次ページ(金額÷株数=本物の平均建値)で較正する。
# 推計: 毎週、前週の建玉の割合kが今週の株価で入れ替わり、増えた分も今週の株価で建つと仮定。
import json, sys, numpy as np, pandas as pd
from pathlib import Path
R=Path(__file__).resolve().parent.parent
def cost(b, k):           # b=[[日付,終値,売買高,売残,買残]] 古い順
    c=None; B0=0
    for i,x in enumerate(b):
        p=x[1]; q=x[4] or 0
        if not p: continue
        pv=np.mean([y[1] for y in b[max(0,i-1):i+1] if y[1]])   # その週の平均的な値段の代わり(前週末と今週末の平均)
        if c is None: c=pv; B0=q; continue
        if q<=0: B0=0; continue
        keep=min(B0*(1-k),q); c=(c*keep+pv*(q-keep))/q; B0=q
    return c
if __name__=="__main__":
    sys.stdout.reconfigure(encoding="utf-8"); D=[]
    for f in (R/"cache_period/half_direct").glob("*.json"):
        d=json.load(open(f)); m=R/"kensho_nisa/data/margin"/f.name
        if not d or not m.exists(): continue
        d={x[0]:x for x in d if len(x)>=7 and x[5] and x[6]}
        b=sorted(json.load(open(m))); b=[x for x in b if x[0]>="2025-12-01"]
        if len(b)<30 or b[-1][0] not in d: continue
        x=d[b[-1][0]]; D.append((f.stem,b,x[6]/x[5],x[1],x[5],b[-1][4]))
    print("n",len(D),"残高の一致",sum(abs(a[4]/a[5]-1)<.01 for a in D if a[5]))
    y=np.array([a[3]/a[2]-1 for a in D])
    for k in (0,.02,.05,.08,.12,.18,.25,.4):
        e=np.array([a[3]/cost(a[1],k)-1 for a in D]); print(k,"順位相関",round(pd.Series(e).corr(pd.Series(y),method="spearman"),2),"誤差の中央値pt",round(np.median(abs(e-y))*100,1),"偏り",round(np.median(e-y)*100,1))
