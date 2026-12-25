import pandas as pd, numpy as np
ev=pd.read_pickle('data/events.pkl')
ev=ev.sort_values(['code','ti'])
ev['gap']=ev.groupby('code').ti.diff()
ev['fresh']=ev.gap.isna()|(ev.gap>60)
ev['ex250']=ev.f250-ev.ft250; ev['ex120']=ev.f120-ev.ft120; ev['ex60']=ev.f60-ev.ft60
ev['big']=ev.fmax>=1.0; ev['big250']=ev.f250>=1.0
ev['ttb']=np.select([ev.t20<1e8,ev.t20<5e8,ev.t20<30e8],['a<1億','b1-5億','c5-30億'],'d30億+')
ev['yr']=ev.date.dt.year
ev.to_pickle('data/ev2.pkl')
f=ev[ev.fresh&(ev.date<='2025-12-25')]
print(len(f))
g=lambda x: pd.Series(dict(n=len(x),p2x=x.big.mean()*100,p2x250=x.big250.mean()*100,mean_ex=x.ex250.mean()*100,med_ex=x.ex250.median()*100))
print(f.groupby(['ttb','ath']).apply(g).round(1))
