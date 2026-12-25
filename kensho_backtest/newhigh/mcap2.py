from common import *
import pickle
SH=pickle.load(open(f'{D}/shares_hist.pkl','rb'))
def fy_avail(fy):
    y,m=map(int,fy.split('/')); return pd.Timestamp(y,m,1)+pd.offsets.MonthEnd(0)+pd.Timedelta(days=60)
T,N=len(cal),len(stocks); SHm=np.full((T,N),np.nan)
for j,c in enumerate(stocks):
    s=SH.get(c)
    if not s: continue
    fys=sorted(s)
    SHm[:,j]=s[fys[0]]
    for f in fys:
        t=cal.searchsorted(fy_avail(f))
        if t<T: SHm[t:,j]=s[f]
pickle.dump(SHm,open(f'{D}/shm.pkl','wb'),protocol=4)
ev=pd.read_pickle(f'{D}/ev3.pkl')
ci={c:i for i,c in enumerate(stocks)}
ev['mcap_old']=ev.mcap
m2=ev.close.values*SHm[ev.ti.values,ev.code.map(ci).values]
ev['mcap']=np.where(np.isnan(m2),ev.mcap_old,m2)
ev.to_pickle(f'{D}/ev3.pkl')
r=(ev.mcap/ev.mcap_old)
print(r.describe()); print('1000億の判定が変わる割合',((ev.mcap>=1000e8)!=(ev.mcap_old>=1000e8)).mean())
