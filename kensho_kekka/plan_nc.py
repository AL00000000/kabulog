"""決算の4案・C-2＋決算・ネットキャッシュ2案を res_all.py と同じ条件で走らせ、掲載中の年ごとの騰落率と一致するか確かめてから保有銘柄を書き出す。"""
import sys,json; sys.path.insert(0,'.')
exec(open('earn_unbiased.py').read().split("print('件数")[0])
import rk
sys.path.insert(0,'/home/user/kabulog/kensho_kekka'); from plan_export import export, frame
names=pd.read_csv('/home/user/kabulog/sector33.csv',encoding='utf-8-sig',dtype=str).set_index('コード')['銘柄名'].to_dict()
D=json.load(open('/home/user/kabulog/docs/data_kenshokekka/data.json',encoding='utf-8'))
S1='2026-12-31'; BAD={}
import rk as _rk
px=pd.DataFrame(np.cumprod(1+_rk.R,axis=0),index=cal,columns=bt.stocks).where(bt.Cf.notna())  # rk と同じく1日5倍超の誤った値動きは0にした値段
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
