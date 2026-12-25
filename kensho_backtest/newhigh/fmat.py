from common import *
import pickle
irb=pickle.load(open(f'{D}/irb.pkl','rb'))
def fy_avail(fy):
    y,m=map(int,fy.split('/')); return pd.Timestamp(y,m,1)+pd.offsets.MonthEnd(0)+pd.Timedelta(days=60)
T,N=len(cal),len(stocks)
OG=np.full((T,N),np.nan); EPS=np.full((T,N),np.nan); SG=np.full((T,N),np.nan); REC=np.full((T,N),np.nan)
for j,c in enumerate(stocks):
    if c not in irb: continue
    d=irb[c][0]; s=d.get('sales',{}); op=d.get('op',{}); eps=d.get('eps',{})
    fys=sorted(set(s)|set(op)|set(eps))
    prev=None; mx=-1e30
    for f in fys:
        t=cal.searchsorted(fy_avail(f))
        if t>=T: continue
        if prev is not None and prev in op and f in op and op[prev]>0: OG[t:,j]=op[f]/op[prev]-1
        elif f in op: OG[t:,j]=np.nan
        if prev is not None and prev in s and f in s and s[prev]>0: SG[t:,j]=s[f]/s[prev]-1
        if f in eps: EPS[t:,j]=eps[f]
        if f in op: REC[t:,j]=1.0 if op[f]>=mx else 0.0; mx=max(mx,op[f])
        prev=f
pickle.dump(dict(OG=OG,EPS=EPS,SG=SG,REC=REC),open(f'{D}/fmat.pkl','wb'),protocol=4)
print('ok')
