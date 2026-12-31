"""日経平均版の逆張り2案（本人の指示 2026-12-31）：TOPIX版と同じルールで、合図（250日高値から−15%）と全部売り（−10%以内に戻る）を日経平均で判定する。"""
import sys,json,pickle; sys.path.insert(0,'.')
import bt,bc,numpy as np,pandas as pd,collections
cal=bt.cal; NK=bt.N225.reindex(cal).ffill()
dd=(NK/NK.rolling(250).max()-1)
crash=pd.DataFrame(np.repeat((dd<=-0.15).values[:,None],len(bt.stocks),1),index=cal,columns=bt.stocks)
sig=bc.quality(5e9,above200=False)&bc.entry('hi',0.25)&crash
bc.TPX=NK   # 全部売りの判定（tpxrec）も日経平均で
O=pickle.load(open('data/res_all.pkl','rb'))
BUY={}
for key,nm,P in [('C2N','日経逆張り微反発売り（日経平均の急落で優良株、日経平均が戻ったら全部売る）',dict(exit_kind='tpxrec',x=0.10,max_hold=10**9)),('C1N','日経逆張り+30%売り（日経平均の急落で優良株、+30%か250日で売る）',dict(exit_kind='tp',tp=0.3,max_hold=250))]:
    nav,g,tr=bc.run('2012-01-04','2026-12-31',sig,unit=0.1,cap=1.3,base=False,**P)
    w=pd.Series(bc.STOCKW,nav.index)
    O[key]=dict(start=str(nav.index[0].date()),name=nm,note='日経平均が250日高値から−15%の日だけ買う。それ以外は現金',nav=nav/nav.iloc[0],w=w.fillna(0).clip(lower=0))
    b=collections.Counter(str(t[1].date()) for t in tr); s=collections.Counter(str(t[2].date()) for t in tr)
    BUY[key]=dict(buy=b,sell=s,tr=tr,w=w)
    print(key,f"{(nav.iloc[-1]-1)*100:+.0f}%",'株の割合平均',round(w.mean(),2),'買い',sum(b.values()))
pickle.dump(O,open('data/res_all.pkl','wb')); pickle.dump(BUY,open('data/nk_buys.pkl','wb'))
