"""良かった案の点検（本人の指示 2026-12-31「一般的に考えられる選択肢は極力試す」）。測り方は結果論タブと同じ（使わないお金は現金・上場廃止なし・2026/12/22まで）。"""
import sys,json; sys.path.insert(0,'.')
exec(open('earn_unbiased.py').read().split("print('件数")[0])
import numpy as np,pandas as pd
S1='2026-12-22'; cal=bt.cal
T=bt.TPX.reindex(cal).ffill(); NK=bt.N225.reindex(cal).ffill()
def stats(nav,start):
    nav=nav[(nav.index>=start)&(nav.index<=S1)].dropna(); nav=nav/nav.iloc[0]; t=T[nav.index]/T[nav.index[0]]
    yrs=(nav.index[-1]-nav.index[0]).days/365.25
    d=[]
    for y in range(nav.index[0].year if nav.index[0].month==1 else nav.index[0].year+1,2025):
        a=nav.index[nav.index<=pd.Timestamp(f'{y-1}-12-31')]; a=a[-1] if len(a) else nav.index[0]; b=nav.index[nav.index<=pd.Timestamp(f'{y+1}-12-31')][-1]
        d.append((nav[b]/nav[a])-(t[b]/t[a]))
    r3=nav.index[nav.index>=pd.Timestamp('2023-04-01')][0]
    post=(nav.iloc[-1]/nav[r3])**(365.25/(nav.index[-1]-r3).days)-1; tpost=(t.iloc[-1]/t[r3])**(365.25/(nav.index[-1]-r3).days)-1
    return dict(通し=f"{(nav.iloc[-1]-1)*100:+.0f}%",年率=f"{(nav.iloc[-1]**(1/yrs)-1)*100:+.1f}%",TOPIX年率=f"{(t.iloc[-1]**(1/yrs)-1)*100:+.1f}%",二年平均=f"{np.mean(d)*100:+.1f}",勝ち=f"{sum(x>0 for x in d)}/{len(d)}",最悪=f"{min(d)*100:+.0f}",要請後年率=f"{post*100:+.1f}%（TOPIX{tpost*100:+.1f}%）")
OUT=[]
def rec(grp,nm,nav,start,mark=''):
    s=stats(nav,start); OUT.append(dict(grp=grp,name=nm,mark=mark,**s)); print(grp,nm,mark,s,flush=True)
# ---- 1. 逆張り（合図の指数・しきい値・戻りの線）
def contra(idx,th,x,exit_kind):
    dd=idx/idx.rolling(250).max()-1
    crash=pd.DataFrame(np.repeat((dd<=-th).values[:,None],len(bt.stocks),1),index=cal,columns=bt.stocks)
    sig=bc.quality(5e9,above200=False)&bc.entry('hi',0.25)&crash
    bc.TPX=idx
    P=dict(exit_kind='tpxrec',x=x,max_hold=10**9) if exit_kind=='rec' else dict(exit_kind='tp',tp=0.3,max_hold=250)
    nav=bc.run('2012-01-04',S1,sig,unit=0.1,cap=1.3,base=False,**P)[0]; bc.TPX=bt.TPX; return nav
for nm_i,idx in [('TOPIX',T),('日経平均',NK)]:
    for th in (0.10,0.15,0.20):
        rec('逆張り微反発売り',f'{nm_i}・合図−{th*100:.0f}%・戻り−10%',contra(idx,th,0.10,'rec'),'2012-01-04','掲載中' if th==0.15 else '')
        rec('逆張り+30%売り',f'{nm_i}・合図−{th*100:.0f}%',contra(idx,th,0.10,'tp'),'2012-01-04','掲載中' if th==0.15 else '')
    for x in (0.05,0.15):
        rec('逆張り微反発売り',f'{nm_i}・合図−15%・戻り−{x*100:.0f}%',contra(idx,0.15,x,'rec'),'2012-01-04')
# どちらかの指数が−15%なら買う（戻りはTOPIX）
EITHER=pd.Series(np.minimum((T/T.rolling(250).max()).values,(NK/NK.rolling(250).max()).values)*T.rolling(250).max().values,index=cal)
rec('逆張り微反発売り','どちらかの指数が−15%で買う・戻りはTOPIX−10%',(lambda:(lambda dd:(lambda crash:bc.run('2012-01-04',S1,bc.quality(5e9,above200=False)&bc.entry('hi',0.25)&crash,unit=0.1,cap=1.3,base=False,exit_kind='tpxrec',x=0.10,max_hold=10**9)[0])(pd.DataFrame(np.repeat((dd<=-0.15).values[:,None],len(bt.stocks),1),index=cal,columns=bt.stocks)))(np.minimum(T/T.rolling(250).max(),NK/NK.rolling(250).max())-1))(),'2012-01-04')
# ---- 2. A-1（買わない日の判定）
sigA=bt.make_signal(min_turn=5e9,min_hist=60)
bt.REG[('nk',200)]=(NK<NK.rolling(200).mean()).values
for nm,rg in [('TOPIXが200日線の下では買わない',('ma',200)),('日経平均が200日線の下では買わない',('nk',200)),('TOPIXが100日線の下では買わない',('ma',100)),('判定なし（いつでも買う）',None)]:
    nav=bt.run('2012-01-04',S1,sigA,cut_mode='trail',trail=0.5,n_cut=3,regime=rg,cost=0.0)[0]
    rec('A-1 高値買い増し',nm,nav,'2012-01-04','掲載中' if rg==('ma',200) else '')
# ---- 3. 小型決算見買い（比べる指数・しきい値）
Nr=(NK/NK.shift(1)-1).values
Q['n1']=[Nr[int(k)] for k in Q.k]; Q['exn']=Q.r1-Q.n1
base=Q[H&(Q.mc<3e10)]
for nm,q,mk in [('TOPIXより+5%',base[base.ex1>=0.05],'掲載中'),('日経平均より+5%',base[base.exn>=0.05],''),('指数と比べず+5%',base[base.r1>=0.05],''),('TOPIXより+3%',base[base.ex1>=0.03],''),('TOPIXより+10%',base[base.ex1>=0.10],'')]:
    nav=bc.run('2014-01-06',S1,sigm(q),unit=0.05,cap=1.0,base=False,exit_kind='mask',max_hold=90,cost=0.005)[0]
    rec('小型決算見買い跨がず売り 〜300億',nm,nav,'2014-01-06',mk)
json.dump(OUT,open('audit_variants.json','w'),ensure_ascii=False,indent=0)
print('done')
