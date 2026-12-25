from common import *
Cf=C.ffill(); Cv=Cf.values; Hv=H.values; Craw=C.values
T,N=Cv.shape
hist=C.notna().cumsum().values
turn=(C*V)
t20=turn.rolling(20,min_periods=10).mean().shift(1).values
t250=turn.rolling(250,min_periods=60).mean().shift(1).values
tday=turn.values
Hz=H.fillna(0).values
prevATH=np.maximum.accumulate(Hz,axis=0); prevATH=np.vstack([np.zeros((1,N)),prevATH[:-1]])
# 52週
h250=H.rolling(250,min_periods=1).max().shift(1).values
# ATH age and base depth: track index of last ATH and min close since
age=np.zeros((T,N)); depth=np.zeros((T,N))
last=np.full(N,-1); mn=np.full(N,np.inf); ath=np.zeros(N)
for t in range(T):
    age[t]=np.where(last>=0,t-last,np.nan)
    depth[t]=np.where(ath>0,mn/ath-1,np.nan)
    h=Hz[t]; c=Craw[t]
    new=h>ath
    last=np.where(new,t,last); ath=np.where(new,h,ath)
    mn=np.where(new,np.inf,np.minimum(mn,np.where(np.isnan(c),np.inf,c)))
    mn=np.where(new,np.where(np.isnan(c),np.inf,c),mn)
# 52w new high flags and counts
nh52=(Hv>h250)&(hist>=250)
nh52_df=pd.DataFrame(nh52,index=cal,columns=stocks)
cnt60=nh52_df.rolling(60,min_periods=1).sum().shift(1).values
# market breadth
alive=(hist>=250)&~np.isnan(Craw)&(np.nan_to_num(t20)>=1e8)
breadth=(nh52&alive).sum(1)/np.maximum(alive.sum(1),1)
# sector: share of sector stocks with 52w high in last 20 days
secs=np.array([SEC.get(c,'?') for c in stocks])
nh20=nh52_df.rolling(20,min_periods=1).max().values.astype(bool)
secshare=np.zeros((T,N))
for s in np.unique(secs):
    m=secs==s
    a=alive[:,m]; num=(nh20[:,m]&a).sum(1); den=np.maximum(a.sum(1),1)
    secshare[:,m]=(num/den)[:,None]
tp=TPX.reindex(cal).values
tma200=pd.Series(tp).rolling(200).mean().values
def ret(k):  # past return
    r=np.full((T,N),np.nan); r[k:]=Cv[k:]/Cv[:-k]-1; return r
rets={k:ret(k) for k in (5,20,60,120,250,500)}
tpr={k:np.r_[np.full(k,np.nan),tp[k:]/tp[:-k]-1] for k in (20,60,120,250)}
lr=np.log(Cf).diff().values
vol60=pd.DataFrame(lr).rolling(60,min_periods=40).std().values*np.sqrt(250)
ma200=Cf.rolling(200,min_periods=150).mean().values
ma50=Cf.rolling(50,min_periods=40).mean().values
# forward
def fwd(k):
    r=np.full((T,N),np.nan); r[:-k]=Cv[k:]/Cv[:-k]-1
    r[:-k][np.isnan(Craw[k:])]=np.nan  # 未来日に値がない(廃止等)はnan
    return r
fw={k:fwd(k) for k in (20,60,120,250)}
ftp={k:np.r_[tp[k:]/tp[:-k]-1,np.full(k,np.nan)] for k in (20,60,120,250)}
fmax=pd.DataFrame(Cf.values[::-1]).rolling(250,min_periods=1).max().values[::-1]  # includes t
fmax=np.vstack([fmax[1:],np.full((1,N),np.nan)])/Cv-1
fmin=pd.DataFrame(Cf.values[::-1]).rolling(250,min_periods=1).min().values[::-1]
fmin=np.vstack([fmin[1:],np.full((1,N),np.nan)])/Cv-1
isATH=(Hz>prevATH)&(hist>=60)&~np.isnan(Craw)&(prevATH>0)
valid=~np.isnan(Craw)&(np.nan_to_num(t20)>=1e7)
sel=(isATH|nh52)&valid
sel[:cal.get_loc(cal[cal>='2010-01-04'][0])]=False
ti,ji=np.nonzero(sel)
d=dict(date=cal[ti],code=np.array(stocks)[ji],ath=isATH[ti,ji],nh52=nh52[ti,ji],hist=hist[ti,ji],
 t20=t20[ti,ji],t250=t250[ti,ji],tday=tday[ti,ji],close=Craw[ti,ji],high=Hv[ti,ji],prevc=np.r_[[np.nan]*0,Cv[np.maximum(ti-1,0),ji]],
 age=age[ti,ji],depth=depth[ti,ji],cnt60=cnt60[ti,ji],breadth=breadth[ti],secshare=secshare[ti,ji],sec=secs[ji],
 tpx_ma=(tp/tma200-1)[ti],vol60=vol60[ti,ji],ma200=Cv[ti,ji]/ma200[ti,ji]-1,ma50=Cv[ti,ji]/ma50[ti,ji]-1)
for k,v in rets.items(): d[f'r{k}']=v[ti,ji]
for k,v in tpr.items(): d[f'tr{k}']=v[ti]
for k,v in fw.items(): d[f'f{k}']=v[ti,ji]; d[f'ft{k}']=ftp[k][ti]
d['fmax']=fmax[ti,ji]; d['fmin']=fmin[ti,ji]; d['ti']=ti
ev=pd.DataFrame(d)
ev.to_pickle(f'{D}/events.pkl'); print(len(ev), ev.ath.sum(), ev.nh52.sum())
