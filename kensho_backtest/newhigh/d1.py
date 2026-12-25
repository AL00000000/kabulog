from sim2 import *
import csv, json
nm={r[2]:r[3] for r in list(csv.reader(open('../../sector33.csv',encoding='utf-8-sig')))[1:]}
ev=pd.read_pickle(f'{D}/ev3.pkl'); ev['score']=ev.t20
m=(ev.mcap>=1000e8)&(ev.secshare>0.33)&(ev.og0>0.2)
e=ev[m]
r=run(e,'2010-01-04','2026-12-25',w=0.1,maxhold=120,trace=True)
nav=pd.Series(r['navs'],index=cal[(cal>='2010-01-04')&(cal<='2026-12-25')])
tp=TPX.reindex(nav.index).ffill(); nk=N225.reindex(nav.index).ffill()
yr=pd.DataFrame({'D-1':nav,'TOPIX':tp,'日経':nk}).resample('YE').last()
yr0=pd.DataFrame({'D-1':nav,'TOPIX':tp,'日経':nk}).iloc[0]
yr=pd.concat([yr0.to_frame().T,yr]).pct_change().dropna()*100
yr.index=yr.index.year
print(yr.round(1).to_string())
print('通し',nav.iloc[-1]-1,tp.iloc[-1]/tp.iloc[0]-1,nk.iloc[-1]/nk.iloc[0]-1,'MDD',(nav/nav.cummax()-1).min(),'TPX MDD',(tp/tp.cummax()-1).min())
tr=pd.DataFrame(r['trades'],columns=['code','a','b','ret']); tr['name']=tr.code.map(nm); tr['buy']=cal[tr.a]; tr['sell']=cal[tr.b]
tr['tpx']=TP[tr.b]/TP[tr.a]-1; tr['ex']=tr.ret-tr.tpx
ee=e.set_index(['ti','code'])
tr['mcap']=[ee.loc[(a,c)].mcap/1e8 if (a,c) in ee.index else np.nan for a,c in zip(tr.a,tr.code)]
tr['t20']=[ee.loc[(a,c)].t20/1e8 if (a,c) in ee.index else np.nan for a,c in zip(tr.a,tr.code)]
tr['sec']=[ee.loc[(a,c)].sec if (a,c) in ee.index else '' for a,c in zip(tr.a,tr.code)]
print(len(tr),'勝率',(tr.ret>0).mean(),'対TOPIX勝率',(tr.ex>0).mean(),'平均',tr.ret.mean(),'中央',tr.ret.median(),'対TOPIX平均',tr.ex.mean())
print(tr.groupby(tr.buy.dt.year).agg(n=('ret','size'),mean=('ret','mean'),ex=('ex','mean'),win=('ex',lambda s:(s>0).mean())).round(3).to_string())
print(tr.sort_values('ret',ascending=False).head(15)[['buy','sell','code','name','sec','mcap','t20','ret','ex']].round(2).to_string(index=False))
print(tr.sort_values('ret').head(10)[['buy','sell','code','name','sec','mcap','t20','ret','ex']].round(2).to_string(index=False))
print(tr.sec.value_counts().head(12))
tr.to_pickle(f'{D}/d1_trades.pkl'); nav.to_pickle(f'{D}/d1_nav.pkl')
