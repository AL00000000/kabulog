import sys,json; sys.path.insert(0,'.')
import bt, bc, numpy as np, pandas as pd
names=pd.read_csv('/home/user/kabulog/sector33.csv',encoding='utf-8-sig',dtype=str).set_index('コード')['銘柄名'].to_dict()
T=bt.TPX; dd=(T/T.rolling(250).max()-1)
crash=pd.DataFrame(np.repeat((dd<=-0.15).values[:,None],len(bt.stocks),1),index=bt.cal,columns=bt.stocks)
sig=bc.quality(5e9,above200=False)&bc.entry('hi',0.25)&crash
B=dict(unit=0.1,cap=1.3,base=True,base_cap=1.0)
out={}
for key,P in [('C2',dict(exit_kind='tpxrec',x=0.10,max_hold=10**9)),('C1',dict(exit_kind='tp',tp=0.3,max_hold=250))]:
    nav,g,tr=bc.run('2010-01-01','2026-12-31',sig,**B,**P); sw=pd.Series(bc.STOCKW,nav.index)
    on=sw>0.001; grp=(on!=on.shift()).cumsum(); eps=[]
    for _,seg in sw[on].groupby(grp[on]):
        a,b=seg.index[0],seg.index[-1]
        if len(seg)<3: continue
        ts=[x for x in tr if a<=x[1]<=b]
        cnt={}
        for c,bd,sd,r in ts: cnt[c]=cnt.get(c,0)+1
        top=sorted(cnt,key=lambda c:-cnt[c])[:4]
        rr=[x[3] for x in ts]
        eps.append(dict(a=str(a.date()),b=str(b.date()),days=len(seg),avg=round(seg.mean()*100),mx=round(seg.max()*100),
            tpx=round(float((1-seg).clip(lower=0).mean())*100),n=len(ts),win=sum(r>0 for r in rr),ret=round(float(np.mean(rr))*100,1) if rr else None,
            names=[names.get(c,c) for c in top], navchg=round((nav[b]/nav.iloc[nav.index.get_loc(a)-1]-1)*100,1), tchg=round((T.reindex(nav.index)[b]/T.reindex(nav.index).iloc[nav.index.get_loc(a)-1]-1)*100,1)))
    out[key]=dict(eps=eps,share_days=round(on.mean()*100))
    print(key,len(eps)); [print(' ',e) for e in eps]
# A-1
sigA=bt.make_signal(min_turn=5e9,min_hist=60)
nav,g=bt.run('2010-01-01','2026-12-31',sigA,cut_mode='trail',trail=0.5,n_cut=3,regime=('ma',200),cost=0.0,trace=True)[:2]
tn=pd.DataFrame(bt.TRACE_NAV,columns=['d','nav','mv','cash']).set_index('d'); tp=pd.DataFrame(bt.TRACE_POS,columns=['d','code','sh','px','val'])
tp=tp.merge(tn[['nav']],left_on='d',right_index=True); tp['w']=tp.val/tp.nav; tp['y']=pd.to_datetime(tp.d).dt.year
tn['w']=tn.mv/tn.nav; tn['y']=pd.to_datetime(tn.index).year
yrs=[]
for y,gq in tn.groupby('y'):
    p=tp[tp.y==y]; nd=len(gq); top=(p.groupby('code').w.sum()/nd).sort_values(ascending=False)
    nn=p.groupby('d').code.nunique().mean() if len(p) else 0
    yrs.append(dict(y=int(y),avg=round(gq.w.mean()*100),mx=round(gq.w.max()*100),mn=round(gq.w.min()*100),n=round(float(nn)),top=[(names.get(c,c),round(v*100)) for c,v in top.head(4).items()],
        ret=round((gq.nav.iloc[-1]/gq.nav.iloc[0]-1)*100)))
out['A1']=yrs
for r in yrs: print(r)
json.dump(out,open('timeline.json','w'),ensure_ascii=False,default=lambda o:o.item())
