import sys; sys.path.insert(0,'.')
import bt, bc, numpy as np, pandas as pd
from common import ST, summarize
T=bt.TPX; dd=(T/T.rolling(250).max()-1)
crash=pd.DataFrame(np.repeat((dd<=-0.15).values[:,None],len(bt.stocks),1),index=bt.cal,columns=bt.stocks)
sig=bc.quality(5e9,above200=False)&bc.entry('hi',0.25)&crash
out={}
def ev(label,**p):
    res=[bc.measure_from_start(*bc.run(s,e,sig,**p)[:2]) for _,s,e in ST]
    nav,g,tr=bc.run('2010-01-01','2026-12-31',sig,**p); full=bc.measure_from_start(nav,g)
    m=pd.DataFrame(bc.MAINT,index=nav.index,columns=['maint','stockw']); m['gross']=g
    summarize(label,res,full)
    lev=m[m.gross>1.0001]
    w=lev.maint.idxmin() if len(lev) else None
    print(f'   レバ日{len(lev)/len(m)*100:.0f}% 維持率の最低 {lev.maint.min()*100:.1f}%（{w.date() if w is not None else "-"}、その日の建て{m.gross[w]*100:.0f}%）'
          f' 30%割れの日{(lev.maint<0.30).sum()} 20%割れの日{(lev.maint<0.20).sum()} | 最大の下落(日次) {(nav/nav.cummax()-1).min()*100:.0f}%',flush=True)
    out[label]=m
for name,P in [('逆張り+30%売り',dict(exit_kind='tp',tp=0.3,max_hold=250)),('逆張り微反発売り',dict(exit_kind='tpxrec',x=0.10,max_hold=10**9))]:
    for cap in [1.3,1.5,2.0]:
        ev(f'{name} 上限{int(cap*100)}%',unit=0.1,cap=cap,base=True,base_cap=1.0,**P)
    for cap in [1.5,2.0]:
        ev(f'{name} 上限{int(cap*100)}% 普段のTOPIXも{int(cap*100)}%',unit=0.1,cap=cap,base=True,base_cap=cap,**P)
pd.to_pickle(out,'lev_maint.pkl')
