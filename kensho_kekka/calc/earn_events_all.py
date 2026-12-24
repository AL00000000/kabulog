"""IRBANKの開示一覧（株ログの kessan_jump/cache/ir）から決算短信の発表を取り出し、反応日と値動きを付ける。
反応日：発表が大引け前（2024-11-04までは15:00、以降は15:30）なら当日、大引け以降なら翌営業日（株ログの「決算で上げてその後も上げた株」と同じ）。"""
import sys,json,glob,os,re; sys.path.insert(0,'.')
import bt, numpy as np, pandas as pd
cal=bt.cal; Cf=bt.Cf; T=bt.TPX; ci={c:i for i,c in enumerate(bt.stocks)}
rows=[]
for f in glob.glob('data/ir_all/*.json'):
    code=os.path.basename(f)[:-5]
    if code not in ci: continue
    d=json.load(open(f))
    by_day={}
    for ts,title,_ in d: by_day.setdefault(ts[:10],[]).append(title)
    for ts,title,_ in d:
        if '決算短信' not in title or '訂正' in title: continue
        t=pd.Timestamp(ts); close=pd.Timestamp(ts[:10]+(' 15:00' if t<pd.Timestamp('2024-11-05') else ' 15:30'))
        day=pd.Timestamp(ts[:10]); k=cal.searchsorted(day)
        if k>=len(cal): continue
        if cal[k]!=day or t>=close: k=k if cal[k]>day else k+1   # 休日なら次の営業日、大引け以降なら翌営業日
        if k>=len(cal) or k<1: continue
        same=' '.join(by_day.get(ts[:10],[]))
        kind='本決算' if not re.search(r'四半期|中間',title) else ('中間' if re.search(r'第2四半期|中間',title) else '四半期')
        rows.append(dict(code=code,ann=ts,k=k,react=str(cal[k].date()),kind=kind,
            up=bool(re.search(r'上方修正|業績予想の修正|業績予想修正',same)) , buyback=('自己株式' in same and '取得' in same), div=bool(re.search(r'増配|配当予想の修正',same))))
E=pd.DataFrame(rows).drop_duplicates(['code','k']).sort_values(['code','k']).reset_index(drop=True)
# 次の決算の反応日
E['next_k']=E.groupby('code').k.shift(-1)
cv=Cf.values; tv=T.values; tu=bt.turn20.values
def px(k,j): return cv[k,j] if 0<=k<len(cal) else np.nan
J=E.code.map(ci).values; K=E.k.values
E['r1']=[px(k,j)/px(k-1,j)-1 for k,j in zip(K,J)]
E['t1']=[tv[k]/tv[k-1]-1 for k in K]
E['turn']=[tu[k,j] for k,j in zip(K,J)]
for n in (5,20,60,120):
    E[f'x{n}']=[(px(k+n,j)/px(k,j)-1)-(tv[k+n]/tv[k]-1) if k+n<len(cal) else np.nan for k,j in zip(K,J)]
# 次の決算の前日まで
E['xnext']=[(px(int(nk)-1,j)/px(k,j)-1)-(tv[int(nk)-1]/tv[k]-1) if nk==nk and nk-1>k else np.nan for k,j,nk in zip(K,J,E.next_k.values)]
E['hold_next']=E.next_k-E.k-1
E.to_pickle('data/earn_events_all.pkl')
print(len(E), E.react.min(), E.react.max(), E.code.nunique()); print(E.kind.value_counts().to_dict(), 'up',E.up.sum(),'buyback',E.buyback.sum(),'div',E.div.sum())
