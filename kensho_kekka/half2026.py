"""結果論ベースの3番：2026年だけ前（〜6/30）・後（7/1〜）に分けた数字を data.json（half, halfcash）と topix.json（half）に足す（本人の指示 2026-12-25）。
res_all.py の作業フォルダ（data/res_all.pkl と bt, bc がある所）で動かす。出力のキーは2026前半／2026後半で、掲載時に2026前／2026後へ直した。"""
import pickle,json,numpy as np,pandas as pd,sys
sys.path.insert(0,'.')
D=json.load(open('../docs/data_kenshokekka/data.json'))
O=pickle.load(open('data/res_all.pkl','rb'))
def halves(n):
    n=n.dropna(); a=n[n.index<='2025-12-31']; m=n[n.index<='2026-06-30']
    if not len(a) or not len(m): return None,None
    return float(m.iloc[-1]/a.iloc[-1]-1), float(n.iloc[-1]/m.iloc[-1]-1)
def wh(w,idx):
    w=w.reindex(idx); return float(w[(w.index>'2025-12-31')&(w.index<='2026-06-30')].clip(upper=1).mean()), float(w[w.index>'2026-06-30'].clip(upper=1).mean())
H={'2026前半':{},'2026後半':{}}; CW={'2026前半':{},'2026後半':{}}
for k,o in O.items():
    h1,h2=halves(o['nav']); H['2026前半'][k]=h1; H['2026後半'][k]=h2
    y=(1+h1)*(1+h2)-1; print(k,f"前半{h1*100:+.1f} 後半{h2*100:+.1f} 年{y*100:+.1f} 掲載{D['years']['2026'][k]*100:+.1f}")
    assert abs(y-D['years']['2026'][k])<0.005
    c1,c2=wh(o['w'],o['nav'].index); CW['2026前半'][k]=max(0,1-c1); CW['2026後半'][k]=max(0,1-c2)
import bt,bc
dd=bt.TPX/bt.TPX.rolling(250).max()-1
crash=pd.DataFrame(np.repeat((dd<=-0.15).values[:,None],len(bt.stocks),1),index=bt.cal,columns=bt.stocks)
sig=bc.quality(5e9,above200=False)&bc.entry("hi",0.25)&crash
P={"C2":dict(exit_kind="tpxrec",x=.10,max_hold=10**9),"C1":dict(exit_kind="tp",tp=.3,max_hold=250)}
TXH={}
T=json.load(open('../docs/data_kenshokekka/topix.json'))
for k,p in P.items():
    n=bc.run("2012-01-04",D["updated"],sig,unit=.1,cap=1.3,base=True,**p)[0]; h1,h2=halves(n); y=(1+h1)*(1+h2)-1
    print(k,'あり',f"{h1*100:+.1f} {h2*100:+.1f} 年{y*100:+.1f} 掲載{T[k]['years']['2026']*100:+.1f}"); assert abs(y-T[k]['years']['2026'])<0.005
    T[k]['half']={'2026前半':h1,'2026後半':h2}
D['half']=H; D['halfcash']=CW
json.dump(D,open('../docs/data_kenshokekka/data.json','w',encoding='utf-8'),ensure_ascii=False,separators=(',',':'))
json.dump(T,open('../docs/data_kenshokekka/topix.json','w',encoding='utf-8'),ensure_ascii=False)
