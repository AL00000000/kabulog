import sys,json; sys.path.insert(0,'.')
import rk, bt, numpy as np, pandas as pd
cal=rk.cal; C=bt.C; Cf=bt.Cf; V=bt.V
TV=(C*V)                          # その日の売買代金
T20=bt.turn20                     # 前日までの20日平均売買代金
hist=bt.hist
START=pd.Timestamp('2009-07-01')
RES=[]
def go(label,tg,lag=0):
    nav,g=rk.run(tg,lag=lag); r=rk.evaluate(label,nav,g); RES.append(r); return r
def topn(score,dates,n,univ=None,w=1.0,asc=False):
    tg={}
    for d in dates:
        if d<START: continue
        s=score.loc[d]
        if univ is not None: s=s[univ.loc[d]]
        s=s.dropna(); s=s[np.isfinite(s)]
        if len(s)==0: tg[d]={'TPX':w}; continue
        pick=(s.nsmallest(n) if asc else s.nlargest(n)).index
        tg[d]={c:w/len(pick) for c in pick}
    return tg
D=rk.rebal_dates('D'); W=rk.rebal_dates('W'); M=rk.rebal_dates('M')
big=(T20>=5e9)&(hist>=60)
# 1. 売買代金1位を買う（その日の売買代金、終値で入れて次の入れ替えまで）
for n in [1,3,5,10]:
    go(f'売買代金{n}位までを毎日入れ替え',topn(TV,D,n))
go('売買代金1位を毎日（翌日の終値で入る）',topn(TV,D,1),lag=1)
for n in [1,5,10,20]:
    go(f'売買代金{n}位までを毎週入れ替え',topn(TV,W,n))
    go(f'売買代金{n}位までを毎月入れ替え',topn(TV,M,n))
# 2. 出来高急増（その日の売買代金 / 20日平均）の上位、大型のみ
sp=TV/T20
for n in [5,10,20]:
    go(f'売買代金の急増（20日平均比）上位{n}・大型・毎週',topn(sp,W,n,big))
# 3. モメンタム（12か月−1か月）・大型・毎月
mom=Cf.shift(21)/Cf.shift(252)-1
for n in [10,20,30]:
    go(f'モメンタム12-1上位{n}・大型・毎月',topn(mom,M,n,big&(hist>=260)))
mom6=Cf/Cf.shift(126)-1
go('6か月上昇率 上位20・大型・毎月',topn(mom6,M,20,big&(hist>=130)))
# 4. 人の行く裏に道あり（1年で一番下げた大型）
for n in [10,20]:
    go(f'1年騰落率の下位{n}・大型・毎月（逆張り）',topn(Cf/Cf.shift(252)-1,M,n,big&(hist>=260),asc=True))
# 5. 低ボラ
vol=Cf.pct_change().rolling(60,min_periods=40).std()
go('値動きの小さい順30・大型・毎月',topn(vol,M,30,big,asc=True))
go('値動きの大きい順30・大型・毎月',topn(vol,M,30,big))
json.dump(RES,open('ideas_results_1.json','w'),ensure_ascii=False)
