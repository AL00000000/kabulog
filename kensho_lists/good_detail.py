import sys,json,pickle; sys.path.insert(0,'.')
exec(open('earn_unbiased.py').read().split("print('件数")[0])
import rk
names=pd.read_csv('/home/user/kabulog/sector33.csv',encoding='utf-8-sig',dtype=str).set_index('コード')['銘柄名'].to_dict()
S0,S1='2014-01-06','2026-12-31'
O=pickle.load(open('data/res_all.pkl','rb'))
T=bt.TPX.reindex(cal).ffill()
def yearly(nav):
    nav=nav.ffill(); out={}
    for y in range(2014,2027):
        prev=nav[nav.index<pd.Timestamp(f'{y}-01-01')]; cur=nav[str(y)]
        if len(cur)<5: continue
        a=prev.iloc[-1] if len(prev) else cur.iloc[0]; out[y]=float(cur.iloc[-1]/a-1)
    return out
# TOPIX持ち版（良かった案タブと同じ）
dd=(bt.TPX/bt.TPX.rolling(250).max()-1)
crash=pd.DataFrame(np.repeat((dd<=-0.15).values[:,None],len(bt.stocks),1),index=cal,columns=bt.stocks)
sigC=bc.quality(5e9,above200=False)&bc.entry('hi',0.25)&crash
B=Q[H&(Q.ex1>=0.05)]
TB={}
TB['C2']=bc.run(S0,S1,sigC,unit=0.1,cap=1.3,base=True,base_cap=1.0,exit_kind='tpxrec',x=0.10,max_hold=10**9)[0]
TB['C1']=bc.run(S0,S1,sigC,unit=0.1,cap=1.3,base=True,base_cap=1.0,exit_kind='tp',tp=0.3,max_hold=250)[0]
EQ={'E300':B[B.mc<3e10],'E100_300':B[(B.mc>=1e10)&(B.mc<3e10)],'E300L':B[(B.mc<3e10)&(B.turn>=1e8)]}
TR={}
for k,q in EQ.items():
    nav,g,tr=bc.run(S0,S1,sigm(q),unit=0.05,cap=1.0,base=True,base_cap=1.0,exit_kind='mask',max_hold=90,cost=0.005); TB[k]=nav; TR[k]=tr
TB['C2E']=bc.run(S0,S1,sigC,sig2=sigm(EQ['E100_300']),unit=0.1,unit2=0.05,cap=1.3,base=True,base_cap=1.0,exit_kind='tpxrec',x=0.10,max_hold=10**9,cost=0.005)[0]
keys=['C2','C1','E300','E100_300','E300L','C2E','NC08','NC06S']
TBL={k:dict(name=O[k]['name'],cash=yearly(O[k]['nav']),tpxb=yearly(TB[k]) if k in TB else None) for k in keys}
TPXY=yearly(T[(T.index>=S0)])
# 直近5年の売買の中身（300億円未満、現金版と同じ売買）
nav,g,tr=bc.run(S0,S1,sigm(EQ['E300']),unit=0.05,cap=1.0,base=False,exit_kind='mask',max_hold=90,cost=0.005)
sw=pd.Series(bc.STOCKW,nav.index)
Qi=EQ['E300'].assign(d=[cal[k] for k in EQ['E300'].k]).set_index(['code','d'])
rows=[]
for c,a,b,r in tr:
    m=Qi.loc[(c,a)] if (c,a) in Qi.index else None
    if m is not None and isinstance(m,pd.DataFrame): m=m.iloc[0]
    hd=int(cal.get_loc(b)-cal.get_loc(a)); tt=T[b]/T[a]-1
    rows.append(dict(code=c,name=names.get(c,c),buy=str(a.date()),sell=str(b.date()),days=hd,r=r,tpx=float(tt),mc=None if m is None else float(m.mc)/1e8,turn=None if m is None else float(m.turn)/1e8,ex1=None if m is None else float(m.ex1)))
TD=pd.DataFrame(rows)
TD['y']=TD.buy.str[:4].astype(int)
DET={}
for y in range(2022,2027):
    d=TD[TD.y==y]; w=sw[str(y)]
    DET[y]=dict(n=len(d),avg=float(d.r.mean()),med=float(d.r.median()),win=float((d.r>0).mean()),days=float(d.days.mean()),ex=float((d.r-d.tpx).mean()),
        w=float(w.mean()),wmax=float(w.max()),nhold=None,
        best=d.sort_values('r',ascending=False).head(5).to_dict('records'),worst=d.sort_values('r').head(5).to_dict('records'))
# 同時に何銘柄持っていたか（現金版）
# PBR改善要請（2023-03-31）の前と後
REF=pd.Timestamp('2023-03-31')
PB={}
for k,q in EQ.items():
    nav,g,tr=bc.run(S0,S1,sigm(q),unit=0.05,cap=1.0,base=False,exit_kind='mask',max_hold=90,cost=0.005)
    r=pd.DataFrame([(a,b,x,T[b]/T[a]-1) for c,a,b,x in tr],columns=['a','b','r','t'])
    res={}
    for nm,msk,n0,n1 in [('前（2014/1〜2023/3）',r.a<REF,S0,'2023-03-31'),('後（2023/4〜2026/12※）',r.a>=REF,'2023-04-01',S1),('うち前の直近3年（2020/4〜2023/3）',(r.a>=pd.Timestamp('2020-04-01'))&(r.a<REF),'2020-04-01','2023-03-31')]:
        x=r[msk]; nv=nav[(nav.index>=n0)&(nav.index<=n1)]; tv=T[nv.index]
        yrs=(nv.index[-1]-nv.index[0]).days/365.25
        res[nm]=dict(n=len(x),avg=float(x.r.mean()),ex=float((x.r-x.t).mean()),win=float((x.r>0).mean()),
            cagr=float((nv.iloc[-1]/nv.iloc[0])**(1/yrs)-1),tcagr=float((tv.iloc[-1]/tv.iloc[0])**(1/yrs)-1),perm=float(len(x)/yrs/12))
    PB[k]=res
pickle.dump(dict(TBL=TBL,TPXY=TPXY,DET=DET,PB=PB,TD=TD),open('data/good_detail.pkl','wb'))
print('TOPIX',{y:round(v*100,1) for y,v in TPXY.items()})
for k,v in TBL.items(): print(k,v['name'],'現金',{y:round(x*100) for y,x in v['cash'].items()},'TOPIX持ち',{y:round(x*100) for y,x in (v['tpxb'] or {}).items()})
for y,d in DET.items(): print(y,{a:(round(b,3) if isinstance(b,float) else b) for a,b in d.items() if a not in('best','worst')}); print('  best',[(x['name'],round(x['r']*100),x['mc'] and round(x['mc']),x['turn'] and round(x['turn'],1)) for x in d['best']]); print('  worst',[(x['name'],round(x['r']*100)) for x in d['worst']])
for k,v in PB.items():
    for nm,x in v.items(): print(k,nm,{a:round(b,3) for a,b in x.items()})
