import sys,json; sys.path.insert(0,'.')
import bt,bc,numpy as np,pandas as pd,collections
cal=bt.cal
dd=(bt.TPX/bt.TPX.rolling(250).max()-1)
crash=pd.DataFrame(np.repeat((dd<=-0.15).values[:,None],len(bt.stocks),1),index=cal,columns=bt.stocks)
sigC=bc.quality(5e9,above200=False)&bc.entry('hi',0.25)&crash
out={}
for key,P in [('C2',dict(exit_kind='tpxrec',x=0.10,max_hold=10**9)),('C1',dict(exit_kind='tp',tp=0.3,max_hold=250))]:
    nav,g,tr=bc.run('2012-01-04','2026-12-31',sigC,unit=0.1,cap=1.3,base=False,**P)
    w=pd.Series(bc.STOCKW,nav.index)
    b=collections.Counter(str(t[1].date()) for t in tr)
    # still-open positions: weight >0 at end; find entries via plan json
    J=json.load(open(f'/home/user/kabulog/docs/data_kenshoplan/{key}.json'))
    for x in J['now']: b[x['buy']]+=1
    s=collections.Counter(str(t[2].date()) for t in tr)
    out[key]=dict(buy=sorted(b.items()),sell=sorted(s.items()))
    print(key,len(b),sum(b.values()),list(sorted(b.items()))[:8])
T=bt.TPX.reindex(cal).ffill(); T=T[T.index>='2012-01-01']
wk=T.resample('W-FRI').last().dropna()
out['tpx']=dict(d=[str(x.date()) for x in wk.index],v=[round(float(v),2) for v in wk.values])
D=dd.reindex(wk.index); out['dd']=[None if pd.isna(v) else round(float(v),4) for v in D.values]
json.dump(out,open('cbuys.json','w'),ensure_ascii=False)
