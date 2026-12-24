import pickle,json,numpy as np,pandas as pd
O=pickle.load(open('data/res_all.pkl','rb'))
keys=list(O)
start={k:pd.Timestamp(O[k]['start']) for k in keys}
nav=pd.DataFrame({k:O[k]['nav'] for k in keys}).ffill(); W=pd.DataFrame({k:O[k]['w'] for k in keys})
for k in keys: W.loc[W.index<start[k],k]=np.nan; nav.loc[nav.index<start[k],k]=np.nan
yrs=list(range(2012,2027))
def ret(k,a,b):
    if a<start[k]-pd.Timedelta(days=7): return None
    s=nav[k][(nav.index>=a)&(nav.index<=b)].dropna()
    return float(s.iloc[-1]/s.iloc[0]-1)
Y={}
for y in yrs:
    a=pd.Timestamp(f'{y-1}-12-31') if y>2012 else nav.index[0]; b=pd.Timestamp(f'{y}-12-31')
    # 前年の最終営業日から
    a=nav.index[nav.index<=a][-1] if y>2012 else nav.index[0]
    Y[y]={k:ret(k,a,b) for k in keys}
    Y[y]['_w']={k:(None if W[k][str(y)].isna().all() else float(W[k][str(y)].mean())) for k in keys}
R2=[]
for y in range(2012,2026):
    a=nav.index[nav.index<=pd.Timestamp(f'{y-1}-12-31')][-1] if y>2012 else nav.index[0]; b=pd.Timestamp(f'{y+1}-12-31')
    R2.append(dict(y=y,r={k:ret(k,a,b) for k in keys}))
last=nav.index[-1]; TR={}
for nm,yy in [('1年',1),('3年',3),('5年',5),('2016年7月から','2016-07-01'),('2014年から','2014-01-06'),('2012年から','2012-01-04')]:
    a=pd.Timestamp(yy) if isinstance(yy,str) else last-pd.DateOffset(years=yy)
    a=nav.index[nav.index>=a][0]
    TR[nm]=dict(a=str(a.date()),r={k:ret(k,a,last) for k in keys})
cash={k:float((W[k].dropna()<0.1).mean()) for k in keys}
wk=nav.resample('W-FRI').last().dropna(how='all'); ww=W.resample('ME').mean()
for k in keys: wk.loc[wk.index>start[k],k]=wk.loc[wk.index>start[k],k].ffill()
D=dict(updated=str(last.date()),names={k:O[k]['name'] for k in keys},notes={k:O[k]['note'] for k in keys},
       years={str(y):Y[y] for y in yrs},roll2=R2,trail=TR,cash=cash,
       wd=[str(d.date()) for d in wk.index],wnav={k:[None if pd.isna(v) else round(float(v),4) for v in wk[k]] for k in keys},start={k:str(start[k].date()) for k in keys},
       md=[d.strftime('%Y-%m') for d in ww.index],mw={k:[None if pd.isna(v) else round(float(v),3) for v in ww[k]] for k in keys})
json.dump(D,open('/home/user/kabulog/docs/data_kenshokekka/data.json','w'),ensure_ascii=False)
for y in yrs:
    rr=sorted([(v,k) for k,v in Y[y].items() if k!='_w' and v is not None],reverse=True)
    print(y,' '.join(f"{k}{v*100:+.0f}" for v,k in rr[:4]))
for nm,t in TR.items():
    rr=sorted([(v,k) for k,v in t['r'].items() if v is not None],reverse=True); print(nm,t['a'],' '.join(f"{k}{v*100:+.0f}" for v,k in rr[:5]))
print({k:round(v*100) for k,v in cash.items()})
