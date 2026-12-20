import json,os,datetime,bisect,statistics as st,collections,re,sys
D=os.path.join(os.path.dirname(os.path.abspath(__file__)),'data')
ev=json.load(open(f'{D}/stophigh_all.json'))
y=json.load(open(f'{D}/yahoo/7203.json')); JST=datetime.timezone(datetime.timedelta(hours=9))
mk=sorted({datetime.datetime.fromtimestamp(t,JST).date() for t in y['t']})
def prevbd(d): return mk[bisect.bisect_left(mk,d)-1]
def kind(t):
    if '訂正' in t: return None
    if '決算短信' in t: return 'kessan'
    if ('業績予想' in t or '業績見通し' in t or '業績予測' in t) and '修正' in t: return 'shusei'
    if '上方修正' in t or '下方修正' in t: return 'shusei'
    return None
res=[];missing=0
for r in ev:
    T=datetime.date.fromisoformat(r['T']); p=prevbd(T)
    close=datetime.time(15,30) if p>=datetime.date(2024,11,5) else datetime.time(15,0)
    lo=datetime.datetime.combine(p,close); hi=datetime.datetime.combine(T,datetime.time(9,0))
    titles=[];ok=True;d=p
    while d<=T:
        f=f"{D}/disc/{r['code']}_{d.strftime('%Y%m%d')}.json"
        if not os.path.exists(f): ok=False;break
        for ts,ti in json.load(open(f)):
            dt=datetime.datetime.fromisoformat(ts[:16])
            if lo<=dt<hi: titles.append((ts[:16],ti))
        d+=datetime.timedelta(1)
    if not ok: missing+=1; continue
    ks={kind(t) for _,t in titles}-{None}
    if not ks: continue
    r=dict(r); r['kinds']=sorted(ks); r['titles']=[t for _,t in titles]
    r['tob']=any('公開買付' in t for t in r['titles'])
    res.append(r)
json.dump(res,open(f'{D}/events_kessan.json','w'),ensure_ascii=False,indent=0)
print('missing',missing,'matched',len(res))
