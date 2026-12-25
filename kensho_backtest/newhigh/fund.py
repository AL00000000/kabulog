from common import *
import pickle
irb=pickle.load(open(f'{D}/irb.pkl','rb'))
ev=pd.read_pickle(f'{D}/ev2.pkl')
Cc=C.ffill()
ref=Cc.loc[:'2026-12-17'].iloc[-1]
shares={c:mc/ref[c] for c,(d,mc) in irb.items() if mc and c in ref and ref[c]>0}
ev['mcap']=ev.close*ev.code.map(shares)
def fy_avail(fy):
    y,m=map(int,fy.split('/')); return pd.Timestamp(y,m,1)+pd.offsets.MonthEnd(0)+pd.Timedelta(days=60)
rows=[]
for c,g in ev.groupby('code'):
    d=irb.get(c,({},None))[0]
    s=d.get('sales',{}); op=d.get('op',{}); eps=d.get('eps',{})
    fys=sorted(set(s)|set(op)|set(eps))
    if not fys:
        continue
    av=pd.Series([fy_avail(f) for f in fys],index=fys)
    for i,(idx,dt) in enumerate(zip(g.index,g.date)):
        k=[f for f in fys if av[f]<=dt]
        if not k: continue
        f0=k[-1]; f1=k[-2] if len(k)>1 else None; f2=k[-3] if len(k)>2 else None
        nx=[f for f in fys if av[f]>dt]; fn=nx[0] if nx else None
        def gr(dd,a,b):
            if a is None or b is None or a not in dd or b not in dd or dd[b]<=0: return np.nan
            return dd[a]/dd[b]-1
        r=dict(idx=idx,fy0=f0,days_since=(dt-av[f0]).days,
               sg0=gr(s,f0,f1),sg1=gr(s,f1,f2),og0=gr(op,f0,f1),og1=gr(op,f1,f2),eg0=gr(eps,f0,f1),
               opm0=op.get(f0,np.nan)/s[f0] if f0 in s and s.get(f0) else np.nan,
               opm1=op.get(f1,np.nan)/s[f1] if f1 in s and s.get(f1) else np.nan,
               op_pos=op.get(f0,np.nan)>0, eps0=eps.get(f0,np.nan),
               op_rec=(op.get(f0,-1e30)>=max([op[x] for x in k[:-1] if x in op],default=1e30)) if f0 in op else np.nan,
               eps_rec=(eps.get(f0,-1e30)>=max([eps[x] for x in k[:-1] if x in eps],default=1e30)) if f0 in eps else np.nan,
               nk=len(k),
               # 後知恵(選別には使わない): 次の通期
               og_next=gr(op,fn,f0), sg_next=gr(s,fn,f0), eg_next=gr(eps,fn,f0))
        rows.append(r)
fd=pd.DataFrame(rows).set_index('idx')
ev=ev.join(fd)
ev['per']=np.where(ev.eps0>0,ev.close/ev.eps0,np.nan)
ev.to_pickle(f'{D}/ev3.pkl'); print(ev[['mcap','sg0','og0','per']].notna().mean())
