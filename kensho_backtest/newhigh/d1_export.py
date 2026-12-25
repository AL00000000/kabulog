# D-1（大型株の新高値×業種の新高値の多さ×営業増益20%超）の結果を株ログのページ用に書き出す
from sim2 import *
import json,csv,pickle
OUT='../d1_data.json'
nm={r[2]:r[3] for r in list(csv.reader(open('../../sector33.csv',encoding='utf-8-sig')))[1:]}
ev=pd.read_pickle(f'{D}/ev3.pkl'); ev['score']=ev.t20
L=(ev.mcap>=1000e8)&(ev.t20>=1e8); m=L&(ev.secshare>0.33)&(ev.og0>0.2); e=ev[m]
rows=[]
for y,s,en in ST:
    r=run(e,s,en,w=0.1,maxhold=120)
    rows.append(dict(y=y,d1=r['ret'],d1_t=r['tpx'],d1_n=r['n225'],d1_mdd=r['mdd']))
full=run(e,'2010-01-04','2026-12-25',w=0.1,maxhold=120,trace=True)
idx=cal[(cal>='2010-01-04')&(cal<='2026-12-25')]
nav=pd.Series(full['navs'],index=idx)
cd=json.load(open('../tab_data.json'))['curve']['d']
curve=[round(float(nav.asof(pd.Timestamp(d))),4) for d in cd]
tp=TPX.reindex(idx).ffill(); nk=N225.reindex(idx).ffill()
yr=pd.DataFrame({'d':nav,'t':tp,'n':nk}); ye=yr.resample('YE').last(); ye=pd.concat([yr.iloc[[0]],ye]).pct_change().dropna()
years=[dict(y=int(i.year),d=float(r.d),t=float(r.t),n=float(r.n)) for i,r in ye.iterrows()]
ee=ev.set_index(['ti','code'])
tr=[]
for c,a,b,rt in full['trades']:
    x=ee.loc[(a,c)] if (a,c) in ee.index else None
    if isinstance(x,pd.DataFrame): x=x.iloc[0]
    tr.append(dict(code=c,name=nm.get(c,c),buy=str(cal[a].date()),sell=str(cal[b].date()),ret=round(rt,4),ex=round((TP[b]/TP[a]-1),4),
                   mcap=None if x is None else round(float(x.mcap)/1e8),t20=None if x is None else round(float(x.t20)/1e8,1)))
for t_ in tr: t_['ex']=round(t_['ret']-t_['ex'],4)
# 今の該当（直近120営業日）
T=len(cal)-1; Cf=C.ffill()
g=e[e.ti>T-120].sort_values('ti').groupby('code').agg(first=('date','first'),last=('date','last'),n=('ti','size'),mcap=('mcap','last'),t20=('t20','last'),og0=('og0','last'),per=('per','last'),ss=('secshare','last'))
now=[]
for c,r in g.sort_values('mcap',ascending=False).iterrows():
    p0=Cf.loc[r['first'],c]; now.append(dict(code=c,name=nm.get(c,c),sec=SEC.get(c,''),first=str(r['first'].date()),last=str(r['last'].date()),n=int(r.n),
        mcap=round(r.mcap/1e8),t20=round(r.t20/1e8,1),og0=round(float(r.og0),2),per=None if pd.isna(r.per) else round(float(r.per),1),ss=round(float(r.ss),2),
        since=round(float(Cf.iloc[-1][c]/p0-1),4),held=bool(T-int(e[(e.code==c)].ti.max())<120)))
open_=[dict(code=c,name=nm.get(c,c)) for c in full['open']]
json.dump(dict(rows=rows,curve=curve,years=years,trades=tr,now=now,open=open_,mdd=float((nav/nav.cummax()-1).min()),tmdd=float((tp/tp.cummax()-1).min()),
               full=float(nav.iloc[-1]-1),last=str(idx[-1].date())),open(OUT,'w'),ensure_ascii=False)
x=np.array([r['d1']-r['d1_t'] for r in rows]); print(x.mean(),(x>0).sum(),x.min(),nav.iloc[-1],len(tr),len(now),open_)
