import sys,json,pickle,collections; sys.path.insert(0,'.'); sys.path.insert(1,'/home/user/kabulog/kensho_kekka')
import bt,bc,numpy as np,pandas as pd
from plan_export import export, frame
K='/home/user/kabulog/docs/data_kenshokekka/data.json'
D=json.load(open(K)); O=pickle.load(open('data/res_all.pkl','rb'))
NEW=['C2N','C1N']
# --- data.json に足す（res_page_data.py と同じ数え方。週・月の並びは既存の wd・md に合わせる）
keys=list(O); start={k:pd.Timestamp(O[k]['start']) for k in keys}
nav=pd.DataFrame({k:O[k]['nav'] for k in keys}).ffill(); W=pd.DataFrame({k:O[k]['w'] for k in keys})
nav=nav[nav.index<=D['updated']]; W=W[W.index<=D['updated']]
def ret(k,a,b):
    if a<start[k]-pd.Timedelta(days=7): return None
    s=nav[k][(nav.index>=a)&(nav.index<=b)].dropna(); return float(s.iloc[-1]/s.iloc[0]-1)
for y in D['years']:
    yy=int(y); a=nav.index[nav.index<=pd.Timestamp(f'{yy-1}-12-31')][-1] if yy>2012 else nav.index[0]; b=pd.Timestamp(f'{yy}-12-31')
    for k in NEW: D['years'][y][k]=ret(k,a,b); D['years'][y]['_w'][k]=float(W[k][y].mean())
    if 'C2' in D['years'][y] and D['years'][y]['C2'] is not None: assert abs(ret('C2',a,b)-D['years'][y]['C2'])<1e-6,y
for o in D['roll2']:
    yy=o['y']; a=nav.index[nav.index<=pd.Timestamp(f'{yy-1}-12-31')][-1] if yy>2012 else nav.index[0]; b=pd.Timestamp(f'{yy+1}-12-31')
    for k in NEW: o['r'][k]=ret(k,a,b)
for nm,t in D['trail'].items():
    a=pd.Timestamp(t['a'])
    for k in NEW: t['r'][k]=ret(k,a,nav.index[-1])
for k in NEW:
    D['names'][k]=O[k]['name']; D['notes'][k]=O[k]['note']; D['cash'][k]=float((W[k].dropna()<0.1).mean()); D['start'][k]=str(start[k].date())
wk=nav.resample('W-FRI').last().dropna(how='all'); assert [str(d.date()) for d in wk.index]==D['wd']
ww=W.resample('ME').mean(); assert [d.strftime('%Y-%m') for d in ww.index]==D['md']
for k in NEW:
    D['wnav'][k]=[None if pd.isna(v) else round(float(v),4) for v in wk[k]]; D['mw'][k]=[None if pd.isna(v) else round(float(v),3) for v in ww[k]]
    n=nav[k].dropna(); a=n[n.index<='2025-12-31']; m=n[n.index<='2026-06-30']
    D['half']['2026前'][k]=float(m.iloc[-1]/a.iloc[-1]-1); D['half']['2026後'][k]=float(n.iloc[-1]/m.iloc[-1]-1)
    w=W[k]; D['halfcash']['2026前'][k]=max(0,1-float(w[(w.index>'2025-12-31')&(w.index<='2026-06-30')].clip(upper=1).mean())); D['halfcash']['2026後'][k]=max(0,1-float(w[w.index>'2026-06-30'].clip(upper=1).mean()))
    print(k,{y:round(D['years'][y][k]*100) for y in D['years']},'通し',round(D['trail']['2012年から']['r'][k]*100))
json.dump(D,open(K,'w'),ensure_ascii=False)
# --- 詳しいページ用の保有銘柄
names=pd.read_csv('/home/user/kabulog/sector33.csv',encoding='utf-8-sig',dtype=str).set_index('コード')['銘柄名'].to_dict()
cal=bt.cal; NK=bt.N225.reindex(cal).ffill(); dd=(NK/NK.rolling(250).max()-1)
crash=pd.DataFrame(np.repeat((dd<=-0.15).values[:,None],len(bt.stocks),1),index=cal,columns=bt.stocks)
sig=bc.quality(5e9,above200=False)&bc.entry('hi',0.25)&crash; bc.TPX=NK
CB=json.load(open('/home/user/kabulog/docs/data_kenshoplan/cbuys.json'))
for key,P in [('C2N',dict(exit_kind='tpxrec',x=0.10,max_hold=10**9)),('C1N',dict(exit_kind='tp',tp=0.3,max_hold=250))]:
    bt.POSW=[]; nav1,g,tr=bc.run('2012-01-04',D['updated'],sig,unit=0.1,cap=1.3,base=False,**P); Wp=frame(bt.POSW).reindex(nav1.index)
    J=export(key,Wp,bt.Cf,names)
    b=collections.Counter(str(t[1].date()) for t in tr)
    for x in J['now']: b[x['buy']]+=1
    s=collections.Counter(str(t[2].date()) for t in tr)
    CB[key]=dict(buy=sorted(b.items()),sell=sorted(s.items()))
wkn=NK[NK.index>='2012-01-01'].resample('W-FRI').last().reindex(pd.to_datetime(CB['tpx']['d']))
CB['nk']=dict(v=[round(float(v),0) for v in wkn.values]); D2=dd.resample('W-FRI').last().reindex(pd.to_datetime(CB['tpx']['d']))
CB['nkdd']=[None if pd.isna(v) else round(float(v),4) for v in D2.values]
json.dump(CB,open('/home/user/kabulog/docs/data_kenshoplan/cbuys.json','w'),ensure_ascii=False)
