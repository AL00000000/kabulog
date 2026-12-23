import sys,json; sys.path.insert(0,'.')
import bt, bc, numpy as np, pandas as pd
from common import ST
T=bt.TPX; dd=(T/T.rolling(250).max()-1)
crash=pd.DataFrame(np.repeat((dd<=-0.15).values[:,None],len(bt.stocks),1),index=bt.cal,columns=bt.stocks)
sig=bc.quality(5e9,above200=False)&bc.entry('hi',0.25)&crash
P2=dict(unit=0.1,cap=1.3,base=True,base_cap=1.0,max_hold=10**9,exit_kind='tpxrec',x=0.10)
P1=dict(unit=0.1,cap=1.3,base=True,base_cap=1.0,exit_kind='tp',tp=0.3,max_hold=250)
rows=[]
for y,s,e in ST:
    m2=bc.measure_from_start(*bc.run(s,e,sig,**P2)[:2]); m1=bc.measure_from_start(*bc.run(s,e,sig,**P1)[:2])
    rows.append(dict(y=y,c2=m2['ret'],c1=m1['ret'],t=m2['tpx'],n=m2['n225'],mdd=m2['mdd']))
n1=bc.run('2010-01-01','2026-12-31',sig,**P1)[0]
n2,g2,tr=bc.run('2010-01-01','2026-12-31',sig,**P2); sw=pd.Series(bc.STOCKW,n2.index)
tp=T.reindex(n2.index).ffill()
nk=pd.read_pickle('data/mat.pkl')['n225'].reindex(n2.index).ffill()
D=dict(rows=rows,d=[d.strftime('%Y-%m-%d') for d in n2.index],stock=[round(float(v),4) for v in sw],topix=[round(float(max(0,1-v)),4) for v in sw],
       dd=[None if np.isnan(v) else round(float(v),4) for v in dd.reindex(n2.index)],
       C2=[round(float(v),4) for v in n2/n2.iloc[0]],C1=[round(float(v),4) for v in n1/n1.iloc[0]],TOPIX=[round(float(v),4) for v in tp/tp.iloc[0]],N225=[round(float(v),4) for v in nk/nk.iloc[0]],
       trades=[(c,str(a.date()),str(b.date()),round(r,4)) for c,a,b,r in tr])
json.dump(D,open('c2_data.json','w'),ensure_ascii=False)
x=np.array([r['c2']-r['t'] for r in rows]); print(x.mean(),(x>0).sum(),x.min(),D['C2'][-1],len(tr))
