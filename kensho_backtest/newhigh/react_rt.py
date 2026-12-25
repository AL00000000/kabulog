# 本決算の発表日を「決算期末+20〜58日で売買代金が20日平均の何倍になったかが最大の日」で近似し、その日の対TOPIXの騰落を反応とする
from common import *
import pickle
irb=pickle.load(open(f'{D}/irb.pkl','rb'))
Cf=C.ffill(); CV=Cf.values; CR=C.values
turn=(C*V); t20=turn.rolling(20,min_periods=10).mean().shift(1).values; tv=turn.values
TP=TPX.reindex(cal).ffill().values
T,N=CV.shape
RE=np.full((T,N),np.nan); RD=np.full((T,N),np.nan)  # 最新の反応と、その日からの日数のための反応日index
rows=[]
for j,c in enumerate(stocks):
    if c not in irb: continue
    fys=sorted(set().union(*[set(v) for v in irb[c][0].values()])) if irb[c][0] else []
    for f in fys:
        y,m=map(int,f.split('/')); end=pd.Timestamp(y,m,1)+pd.offsets.MonthEnd(0)
        a=cal.searchsorted(end+pd.Timedelta(days=20)); b=cal.searchsorted(end+pd.Timedelta(days=58))
        if b>=T or a<1: continue
        r=tv[a:b,j]/t20[a:b,j]
        if np.all(np.isnan(r)): continue
        best=-1
        for i in range(len(r)):
            if np.isnan(r[i]) or r[i]<=best: continue
            best=r[i]; k=a+i
            RE[k:,j]=(CV[k,j]/CV[k-2,j]-1)-(TP[k]/TP[k-2]-1); RD[k:,j]=k
        continue
        rx=(CV[k,j]/CV[k-1,j]-1)-(TP[k]/TP[k-1]-1)
        # 2日で見る(発表が引け後なら翌日に出るため、最大出来高日とその前日の合計)
        rx2=(CV[k,j]/CV[k-2,j]-1)-(TP[k]/TP[k-2]-1)
        RE[k:,j]=rx2; RD[k:,j]=k
        rows.append((c,f,cal[k],rx,rx2,r[k-a]))
pickle.dump(dict(RE=RE,RD=RD),open(f'{D}/react_rt.pkl','wb'),protocol=4)
pd.DataFrame(rows,columns=['code','fy','day','r1','r2','surge']).to_pickle(f'{D}/react_rt_list.pkl')
print(len(rows))
