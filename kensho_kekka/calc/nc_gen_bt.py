"""ネットキャッシュ（一般的な定義：現金預金＋有価証券−借入金・社債・CP）÷時価総額（自己株を除く）の閾値で、黒字株を毎月等金額。時価総額の区分ごと。上場廃止株なし。"""
import sys,json; sys.path.insert(0,'.')
exec(open('ideas1.py').read().split('D=rk.rebal_dates')[0])
V=pd.read_pickle('data/value_mats2.pkl'); NCG=V['NCG']; MC=V['MCO']; ROE=V['ROE']
M=pd.DatetimeIndex(rk.rebal_dates('M'))
base=(hist>=250)&(T20>=1e7)
B=[(0,1e10,'〜100億'),(1e10,3e10,'100〜300億'),(3e10,1e20,'300億〜'),(0,1e20,'全部')]
def eqw(mask):
    tg={}
    for d in M:
        if d<pd.Timestamp('2016-07-01'): continue
        s=list(mask.loc[d][mask.loc[d]].index)
        tg[d]={c:1/len(s) for c in s} if len(s)>=3 else {'TPX':1}
    return tg
def yearly(nav):
    t=TPXs.reindex(nav.index); out=[]
    for y in range(2017,2027):
        a=nav[str(y)]; b=t[str(y)]
        if len(a)>5: out.append(f"{y}{'※' if y==2026 else ''}:{(a.iloc[-1]/a.iloc[0]-b.iloc[-1]/b.iloc[0])*100:+.0f}")
    return ' '.join(out)
import bt; TPXs=bt.TPX
rows=[]
for lo,hi,nm in B:
    u=base&(MC>=lo)&(MC<hi)
    for th in [None,0.3,0.6,0.8,1.0]:
        m=u&(ROE>0)&(NCG>=th) if th is not None else u&(ROE>0)
        lab=f'{nm}・黒字・'+('全部（比較）' if th is None else f'ネットキャッシュ≥時価総額×{th}')
        nav,g=rk.run(eqw(m)); n=int(m.loc[M[M>=pd.Timestamp('2016-07-01')]].sum(axis=1).median())
        tot=nav.iloc[-1]/nav.iloc[0]; tt=TPXs.reindex(nav.index); tt=tt.iloc[-1]/tt.iloc[0]
        print(f'{lab:44s} 銘柄数中央{n:4d}  2016/7〜通し {tot*100-100:+5.0f}%（TOPIX {tt*100-100:+.0f}%） 年ごと(pt): {yearly(nav)}',flush=True)
