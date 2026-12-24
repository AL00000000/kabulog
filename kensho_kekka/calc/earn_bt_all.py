import sys,json; sys.path.insert(0,'.')
import bt, bc, numpy as np, pandas as pd
cal=bt.cal; ci={c:i for i,c in enumerate(bt.stocks)}
E=pd.read_pickle('data/earn_events_all.pkl'); E['ex1']=E.r1-E.t1
ST=[(y,f'{y}-01-01',f'{y+1}-12-31') for y in range(2014,2026)]   # 決算データが2013年9月からなので12起点
EX=np.zeros((len(cal),len(bt.stocks)),bool)
for k,j,nk in zip(E.k,E.code.map(ci),E.next_k):
    if nk==nk: EX[int(nk)-1,j]=True
bc.EXITMASK=EX
RES=[]
def sigm(q):
    S=np.zeros((len(cal),len(bt.stocks)),bool)
    for k,j in zip(q.k,q.code.map(ci)): S[k,j]=True
    return pd.DataFrame(S,index=cal,columns=bt.stocks)
def ev(label,q,**p):
    sig=sigm(q); P=dict(unit=0.05,cap=1.0,base=True,base_cap=1.0,exit_kind='mask',max_hold=90); P.update(p)
    res=[bc.measure_from_start(*bc.run(s,e,sig,**P)[:2]) for _,s,e in ST]
    nav,g,tr=bc.run('2014-01-01','2026-12-31',sig,**P); full=bc.measure_from_start(nav,g); sw=pd.Series(bc.STOCKW,nav.index)
    d=np.array([m['ret']-m['tpx'] for m in res])
    r=dict(label=label,avg=float(d.mean()),win=int((d>0).sum()),n=len(d),worst=float(d.min()),mdd=float(min(m['mdd'] for m in res)),full=float(full['ret']),tfull=float(full['tpx']),stockw=float(sw.mean()),trades=len(tr),d=d.tolist())
    print(f"{label:52s} 12起点{r['avg']*100:+6.1f}({r['win']}/12) 最悪{r['worst']*100:+6.1f} MDD{r['mdd']*100:4.0f} 通し(2014〜){r['full']*100:+6.0f}%(TOPIX{r['tfull']*100:+.0f}) 個別株平均{r['stockw']*100:.0f}% 売買{len(tr)}",flush=True)
    RES.append(r); return r
Q=E[(E.turn>=1e9)]
ev('比較：全部の決算で買う（反応を見ない）',Q)
for lo in [0.05,0.10,0.15]:
    ev(f'決算の日にTOPIXより+{lo*100:.0f}%以上上げたら買う',Q[Q.ex1>=lo])
ev('+10%以上・1銘柄10%',Q[Q.ex1>=0.10],unit=0.10)
ev('+5%以上・上限130%',Q[Q.ex1>=0.05],cap=1.3)
ev('+10%以上・上限130%',Q[Q.ex1>=0.10],cap=1.3)
ev('+5%以上・本決算だけ',Q[(Q.ex1>=0.05)&(Q.kind=='本決算')])
ev('+5%以上・同じ日に増配/配当予想の修正',Q[(Q.ex1>=0.05)&Q['div']])
ev('+5%以上・60営業日で売る（次の決算を待たない）',Q[Q.ex1>=0.05],exit_kind='none',max_hold=60)
ev('比較：−10%以下で買う（逆張り）',Q[Q.ex1<=-0.10])
json.dump(RES,open('ideas_results_earn1.json','w'),ensure_ascii=False)
