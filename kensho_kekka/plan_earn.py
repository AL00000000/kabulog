"""決算の4案・C-2＋決算・ネットキャッシュ2案を res_all.py と同じ条件で走らせ、掲載中の年ごとの騰落率と一致するか確かめてから保有銘柄を書き出す。"""
import sys,json; sys.path.insert(0,'.')
exec(open('earn_unbiased.py').read().split("print('件数")[0])
import rk
sys.path.insert(0,'/home/user/kabulog/kensho_kekka'); from plan_export import export, frame
names=pd.read_csv('/home/user/kabulog/sector33.csv',encoding='utf-8-sig',dtype=str).set_index('コード')['銘柄名'].to_dict()
D=json.load(open('/home/user/kabulog/docs/data_kenshokekka/data.json',encoding='utf-8'))
S1='2026-12-31'; px=bt.Cf; BAD={}
def go_plan(key,start,f,note=''):
    bt.POSW=[]
    nav=f()[0]; nav=nav[nav.index>=start]; nav=nav/nav.iloc[0]
    W=frame(bt.POSW).reindex(nav.index)
    y=nav.groupby(nav.index.year).last(); prev=y.shift(1); prev.iloc[0]=nav.iloc[0]
    mine=(y/prev-1); pub=pd.Series({int(k):v[key] for k,v in D['years'].items() if v[key] is not None})
    diff=(mine.reindex(pub.index)-pub).abs()
    print('\n',key,'年ごとの差の最大 %.4f'%diff.max()); print(pd.DataFrame({'手元':mine.round(3),'掲載':pub.round(3)}).T.to_string())
    if diff.max()>0.005: BAD[key]=float(diff.max()); print('  → 合わないので書き出さない'); return
    export(key,W,px,names,note)
dd=(bt.TPX/bt.TPX.rolling(250).max()-1)
crash=pd.DataFrame(np.repeat((dd<=-0.15).values[:,None],len(bt.stocks),1),index=cal,columns=bt.stocks)
sigC=bc.quality(5e9,above200=False)&bc.entry('hi',0.25)&crash
B=Q[H&(Q.ex1>=0.05)]
for key,q in [('E300',B[B.mc<3e10]),('E100_300',B[(B.mc>=1e10)&(B.mc<3e10)]),('E300L',B[(B.mc<3e10)&(B.turn>=1e8)]),('E1000',B[B.mc>=1e11])]:
    go_plan(key,'2014-01-06',lambda q=q: bc.run('2014-01-06',S1,sigm(q),unit=0.05,cap=1.0,base=False,exit_kind='mask',max_hold=90,cost=0.005))
go_plan('C2E','2014-01-06',lambda: bc.run('2014-01-06',S1,sigC,sig2=sigm(B[(B.mc>=1e10)&(B.mc<3e10)]),unit=0.1,unit2=0.05,cap=1.3,base=False,exit_kind='tpxrec',x=0.10,max_hold=10**9,cost=0.005))
V=pd.read_pickle('data/value_mats2.pkl'); NCG=V['NCG']; MC=V['MCO']; ROE=V['ROE']
src=open('nc_gen_bt.py').read(); exec(src.split("V=pd.read_pickle")[0].split("import sys,json; sys.path.insert(0,'.')")[1])
Mx=pd.DatetimeIndex(rk.rebal_dates('M')); basem=(hist>=250)&(T20>=1e7)
def eqw(mask):
    tg={}
    for d in Mx:
        if d<pd.Timestamp('2012-01-04'): continue
        s=list(mask.loc[d][mask.loc[d]].index) if d>=pd.Timestamp('2016-07-01') else []
        tg[d]={c:1/len(s) for c in s} if len(s)>=3 else {}
    return tg
for key,m in [('NC08',basem&(ROE>0)&(NCG>=0.8)),('NC06S',basem&(ROE>0)&(NCG>=0.6)&(MC>=1e10)&(MC<3e10))]:
    go_plan(key,'2016-07-01',lambda m=m: rk.run(eqw(m)))
print('\n合わなかった案:',BAD)
