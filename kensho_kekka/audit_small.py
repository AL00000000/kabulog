import sys,json; sys.path.insert(0,'.')
exec(open('audit_variants.py').read().split("OUT=[]")[0])
OUT=[]
def rec(grp,nm,nav,start,mark=''):
    s=stats(nav,start); OUT.append(dict(grp=grp,name=nm,mark=mark,**s)); print(grp,nm,mark,s,flush=True)
MC=MCm.reindex(columns=bt.stocks).values; C=bt.Cf[bt.stocks].values
R=np.vstack([np.full((1,C.shape[1]),np.nan),C[1:]/C[:-1]-1]); R=np.where(np.abs(R)>0.5,np.nan,R)
M=np.vstack([np.full((1,C.shape[1]),np.nan),MC[:-1]])  # 前日の時価総額
sm=(M<3e10)&np.isfinite(R)
ew=np.nansum(np.where(sm,R,0),1)/np.maximum(sm.sum(1),1)
cw=np.nansum(np.where(sm,R*M,0),1)/np.maximum(np.nansum(np.where(sm,M,0),1),1)
j=json.load(open('../smidx/1563.T.json'))['chart']['result'][0]
g=pd.Series(j['indicators']['adjclose'][0]['adjclose'],index=pd.to_datetime(j['timestamp'],unit='s').normalize()+pd.Timedelta(hours=0)).dropna()
g.index=g.index.tz_localize(None) if g.index.tz is not None else g.index
g=g.groupby(g.index.date).last(); g.index=pd.to_datetime(g.index); g=g.reindex(cal).ffill(); gr=(g/g.shift(1)-1).values
ix=dict(ew=ew,cw=cw,gc=gr)
for nm,a in ix.items():
    s=pd.Series(a,index=cal); print(nm,{y:round(float((1+s[str(y)]).prod()-1)*100) for y in range(2014,2027)})
for nm,a in ix.items(): Q['x_'+nm]=Q.r1-np.array([a[int(k)] for k in Q.k])
base=Q[H&(Q.mc<3e10)]
for nm,col,mk in [('TOPIXより+5%','ex1','掲載中'),('300億未満の株の平均（同じ大きさ・均等）より+5%','x_ew',''),('300億未満の株の平均（時価総額加重）より+5%','x_cw',''),('東証グロース・コアETF（1563）より+5%','x_gc','')]:
    q=base[base[col]>=0.05]; print(nm,len(q))
    nav=bc.run('2014-01-06',S1,sigm(q),unit=0.05,cap=1.0,base=False,exit_kind='mask',max_hold=90,cost=0.005)[0]
    rec('小型決算見買い跨がず売り 〜300億（小型株と比べる）',nm,nav,'2014-01-06',mk)
json.dump(OUT,open('audit_small.json','w'),ensure_ascii=False,indent=0)
