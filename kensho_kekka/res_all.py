"""結果論ベース：TOPIXを持つ部分を外し、使わないお金は現金（金利0、借りた分は年2.8%）にして各案を2014〜2026/12/22で走らせる。上場廃止株なし。"""
import sys,json; sys.path.insert(0,'.')
exec(open('earn_unbiased.py').read().split("print('件数")[0])
import rk, pickle
S0,S1='2012-01-04','2026-12-31'
PSTART={'E300':'2014-01-06','E100_300':'2014-01-06','E300L':'2014-01-06','E1000':'2014-01-06','C2E':'2014-01-06','NC08':'2016-07-01','NC06S':'2016-07-01'}
OUT={}
def put(key,name,nav,w,note):
    nav=nav[nav.index>=PSTART.get(key,S0)]; w=pd.Series(w,index=nav.index) if not isinstance(w,pd.Series) else w.reindex(nav.index)
    OUT[key]=dict(start=str(nav.index[0].date()),name=name,note=note,nav=(nav/nav.iloc[0]),w=w.fillna(0).clip(lower=0)); print(key,name,f"{(nav.iloc[-1]/nav.iloc[0]-1)*100:+.0f}%",f"株の割合の平均{w.mean()*100:.0f}%",flush=True)
T=bt.TPX.reindex(cal).ffill()
nk=pd.read_pickle('data/mat.pkl')['n225'].reindex(cal).ffill()
idx=cal[(cal>=S0)&(cal<=S1)]
put('TOPIX','TOPIX（持つだけ）',T.reindex(idx),pd.Series(1.0,idx),'比較')
put('N225','日経平均（持つだけ）',nk.reindex(idx),pd.Series(1.0,idx),'比較')
# C案（優良株の逆張り）
dd=(bt.TPX/bt.TPX.rolling(250).max()-1)
crash=pd.DataFrame(np.repeat((dd<=-0.15).values[:,None],len(bt.stocks),1),index=cal,columns=bt.stocks)
sigC=bc.quality(5e9,above200=False)&bc.entry('hi',0.25)&crash
for key,nm,P in [('C2','C-2（急落で優良株、TOPIXが戻ったら全部売る）',dict(exit_kind='tpxrec',x=0.10,max_hold=10**9)),('C1','C-1（急落で優良株、+30%か250日で売る）',dict(exit_kind='tp',tp=0.3,max_hold=250))]:
    nav,g,tr=bc.run(S0,S1,sigC,unit=0.1,cap=1.3,base=False,**P); put(key,nm,nav,pd.Series(bc.STOCKW,nav.index),'TOPIXが250日高値から−15%の日だけ買う。それ以外は現金')
# A-1
sigA=bt.make_signal(min_turn=5e9,min_hist=60)
nav,g=bt.run(S0,S1,sigA,cut_mode='trail',trail=0.5,n_cut=3,regime=('ma',200),cost=0.0)[:2]
put('A1','A-1（上場来高値の大型株を1%ずつ買い増す）',nav,g,'TOPIXが200日線の下では買わない')
# 決算の合図
none=pd.DataFrame(False,index=cal,columns=bt.stocks)
B=Q[H&(Q.ex1>=0.05)]
for key,nm,q in [('E300','決算見買い跨がず売り：時価総額300億円未満・本決算+5%',B[B.mc<3e10]),('E100_300','決算見買い跨がず売り：100〜300億円・本決算+5%',B[(B.mc>=1e10)&(B.mc<3e10)]),
                 ('E300L','決算見買い跨がず売り：300億円未満・売買代金1億円以上',B[(B.mc<3e10)&(B.turn>=1e8)]),('E1000','決算見買い跨がず売り：1000億円以上・本決算+5%',B[B.mc>=1e11])]:
    nav,g,tr=bc.run('2014-01-06',S1,sigm(q),unit=0.05,cap=1.0,base=False,exit_kind='mask',max_hold=90,cost=0.005); put(key,nm,nav,pd.Series(bc.STOCKW,nav.index),'反応日の終値で1銘柄5%、次の決算の前日に売る。コスト片道0.5%')
nav,g,tr=bc.run('2014-01-06',S1,sigC,sig2=sigm(B[(B.mc>=1e10)&(B.mc<3e10)]),unit=0.1,unit2=0.05,cap=1.3,base=False,exit_kind='tpxrec',x=0.10,max_hold=10**9,cost=0.005)
put('C2E','C-2＋決算見買い跨がず売り（100〜300億円）',nav,pd.Series(bc.STOCKW,nav.index),'コスト片道0.5%')
# ネットキャッシュ（毎月入れ替え、2016/7〜。それ以前と3銘柄未満の月は現金）
V=pd.read_pickle('data/value_mats2.pkl'); NCG=V['NCG']; MC=V['MCO']; ROE=V['ROE']
exec(open('ideas1.py').read().split('D=rk.rebal_dates')[0].split('import sys')[1].split('\n',1)[1]) if False else None
src=open('nc_gen_bt.py').read(); exec(src.split("V=pd.read_pickle")[0].split("import sys,json; sys.path.insert(0,'.')")[1])
Mx=pd.DatetimeIndex(rk.rebal_dates('M')); basem=(hist>=250)&(T20>=1e7)
def eqw(mask):
    tg={}
    for d in Mx:
        if d<pd.Timestamp(S0): continue
        s=list(mask.loc[d][mask.loc[d]].index) if d>=pd.Timestamp('2016-07-01') else []
        tg[d]={c:1/len(s) for c in s} if len(s)>=3 else {}
    return tg
for key,nm,m in [('NC08','ネットキャッシュ≥時価総額×0.8・黒字（全部の大きさ）',basem&(ROE>0)&(NCG>=0.8)),('NC06S','ネットキャッシュ≥0.6・黒字・100〜300億円',basem&(ROE>0)&(NCG>=0.6)&(MC>=1e10)&(MC<3e10))]:
    nav,g=rk.run(eqw(m)); put(key,nm,nav,g,'毎月入れ替え・等金額。2016年6月までは数字がなく現金')
pickle.dump(OUT,open('data/res_all.pkl','wb'))
