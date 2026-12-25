from common import *
import pickle
Cf=C.ffill(); CV=Cf.values; CR=C.values
TP=TPX.reindex(cal).ffill().values; NK=N225.reindex(cal).ffill().values
FM=pickle.load(open(f'{D}/fmat.pkl','rb')); OG=FM['OG']; EPS=FM['EPS']
code_idx={c:i for i,c in enumerate(stocks)}
ST=[(y,f'{y}-01-01',f'{y+1}-12-31') for y in range(2010,2026)]
def run(evs,start,end,w=0.05,cap=1.0,sl=None,tr=None,maxhold=None,og_exit=None,per_exit=None,base='tpx',cost=0.001,score='score',trace=False,rate=0.028):
    ti0=cal.searchsorted(pd.Timestamp(start)); ti1=cal.searchsorted(pd.Timestamp(end),side='right')-1
    e=evs[(evs.ti>=ti0)&(evs.ti<=ti1)]
    byday={t:list(zip(g.code,g[score])) for t,g in e.sort_values(score,ascending=False).groupby('ti')}
    pos={}; cashpart=1.0; navs=[]; expo=[]; trades=[]
    for t in range(ti0,ti1+1):
        if t>ti0:
            if base=='tpx': cashpart*=TP[t]/TP[t-1]
            if cashpart<0: cashpart-= -cashpart*rate/245
        for j in list(pos):
            s,en,pk,tin=pos[j]; p=CV[t,j]
            if np.isnan(CR[t,j]):
                if np.isnan(CR[t:min(t+30,len(cal)),j]).all():
                    cashpart+=s*p*(1-cost); trades.append((stocks[j],tin,t,p/en-1)); del pos[j]
                continue
            pk=max(pk,p); pos[j][2]=pk
            out=(sl is not None and p<=en*(1-sl)) or (tr is not None and p<=pk*(1-tr)) or (maxhold is not None and t-tin>=maxhold)
            if og_exit is not None and OG[t,j]<og_exit and t-tin>5: out=True
            if per_exit is not None and EPS[t,j]>0 and p/EPS[t,j]>per_exit: out=True
            if per_exit is not None and not (EPS[t,j]>0) and t-tin>5: out=True
            if out:
                cashpart+=s*p*(1-cost); trades.append((stocks[j],tin,t,p/en-1)); del pos[j]
        mv=sum(v[0]*CV[t,j] for j,v in pos.items()); nav=cashpart+mv
        for c,_ in byday.get(t,[]):
            j=code_idx[c]
            if j in pos: continue
            if mv+w*nav>cap*nav+1e-9: break
            amt=w*nav; pos[j]=[amt*(1-cost)/CV[t,j],CV[t,j],CV[t,j],t]; cashpart-=amt; mv+=amt
        navs.append(cashpart+mv); expo.append(mv/(cashpart+mv))
    navs=np.array(navs); dd=(navs/np.maximum.accumulate(navs)-1).min()
    res=dict(ret=navs[-1]-1,tpx=TP[ti1]/TP[ti0]-1,n225=NK[ti1]/NK[ti0]-1,mdd=dd,expo=np.mean(expo),ntr=len(trades))
    if trace: res['navs']=navs; res['trades']=trades; res['open']={stocks[j]:v for j,v in pos.items()}
    return res
def multi(evs,label,quiet=False,**kw):
    rs=[run(evs,s,e,**kw) for _,s,e in ST]
    d=np.array([r['ret']-r['tpx'] for r in rs]); dn=np.array([r['ret']-r['n225'] for r in rs])
    full=run(evs,'2010-01-01','2026-12-25',**kw)
    line=f"{label:55s} 平均{d.mean()*100:+6.1f}pt 勝{(d>0).sum():2d}/16 最悪{d.min()*100:+6.1f} 10年代{d[:10].mean()*100:+6.1f} 20年代{d[10:].mean()*100:+6.1f} 対日経{dn.mean()*100:+5.1f} MDD{min(r['mdd'] for r in rs)*100:4.0f} 株{np.mean([r['expo'] for r in rs])*100:3.0f}% 取引{full['ntr']} 通し{full['ret']*100:+6.0f}%(TPX{full['tpx']*100:+.0f})"
    print(line,flush=True)
    return dict(label=label,d=d.tolist(),dn=dn.tolist(),full=full['ret'],tpxfull=full['tpx'],mdd=[r['mdd'] for r in rs],expo=[r['expo'] for r in rs])

SECS=None
def set_secshare():
    global SECS
    import pickle
