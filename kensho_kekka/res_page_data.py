import pickle,json,numpy as np,pandas as pd
O=pickle.load(open('data/res_all.pkl','rb'))
keys=list(O)
nav=pd.DataFrame({k:O[k]['nav'] for k in keys}).ffill().bfill(); W=pd.DataFrame({k:O[k]['w'] for k in keys}).fillna(0)
start={k:(pd.Timestamp('2016-07-01') if k.startswith('NC') else nav.index[0]) for k in keys}
yrs=list(range(2014,2027))
def ret(k,a,b):
    s=nav[k][(nav.index>=a)&(nav.index<=b)]
    if s.index[0]<start[k]-pd.Timedelta(days=5) and start[k]>nav.index[0] and a<start[k]: return None
    return float(s.iloc[-1]/s.iloc[0]-1)
Y={}
for y in yrs:
    a=pd.Timestamp(f'{y-1}-12-31') if y>2014 else nav.index[0]; b=pd.Timestamp(f'{y}-12-31')
    # 前年の最終営業日から
    a=nav.index[nav.index<=a][-1] if y>2014 else nav.index[0]
    Y[y]={k:ret(k,a,b) for k in keys}
    Y[y]['_w']={k:float(W[k][str(y)].mean()) for k in keys}
R2=[]
for y in range(2014,2026):
    a=nav.index[nav.index<=pd.Timestamp(f'{y-1}-12-31')][-1] if y>2014 else nav.index[0]; b=pd.Timestamp(f'{y+1}-12-31')
    R2.append(dict(y=y,r={k:ret(k,a,b) for k in keys}))
last=nav.index[-1]; TR={}
for nm,yy in [('1年',1),('3年',3),('5年',5),('2016年7月から',None),('2014年から',0)]:
    a=pd.Timestamp('2016-07-01') if yy is None else (nav.index[0] if yy==0 else last-pd.DateOffset(years=yy))
    a=nav.index[nav.index>=a][0]
    TR[nm]=dict(a=str(a.date()),r={k:ret(k,a,last) for k in keys})
cash={k:float((W[k]<0.1).mean()) for k in keys}
wk=nav.resample('W-FRI').last().dropna(how='all').ffill(); ww=W.resample('ME').mean().fillna(0)
D=dict(updated=str(last.date()),names={k:O[k]['name'] for k in keys},notes={k:O[k]['note'] for k in keys},
       years={str(y):Y[y] for y in yrs},roll2=R2,trail=TR,cash=cash,
       wd=[str(d.date()) for d in wk.index],wnav={k:[round(float(v),4) for v in wk[k]] for k in keys},
       md=[d.strftime('%Y-%m') for d in ww.index],mw={k:[round(float(v),3) for v in ww[k]] for k in keys})
json.dump(D,open('/home/user/kabulog/docs/data_kenshokekka/data.json','w'),ensure_ascii=False)
for y in yrs:
    rr=sorted([(v,k) for k,v in Y[y].items() if k!='_w' and v is not None],reverse=True)
    print(y,' '.join(f"{k}{v*100:+.0f}" for v,k in rr[:4]))
for nm,t in TR.items():
    rr=sorted([(v,k) for k,v in t['r'].items() if v is not None],reverse=True); print(nm,t['a'],' '.join(f"{k}{v*100:+.0f}" for v,k in rr[:5]))
print({k:round(v*100) for k,v in cash.items()})
