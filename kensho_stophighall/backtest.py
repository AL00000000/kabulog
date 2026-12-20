import json,datetime,bisect,collections
import os
D=os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),'kensho_kessanstop','data')  # kensho_kessanstop の fetch_yahoo.py / detect.py の出力を使う
JST=datetime.timezone(datetime.timedelta(hours=9))
def day(t): return datetime.datetime.fromtimestamp(t,JST).date()
def load(code):
    d=json.load(open(f'{D}/yahoo/{code}.json')); m={}
    for i,t in enumerate(d['t']):
        c=d['c'][i]
        if c is None: continue
        m[day(t)]=(d['o'][i] if d['o'][i] else None, c, d['v'][i] or 0)
    return m
TODAY=datetime.date(2026,12,15)  # 12/15 is partial -> exclude
mk=sorted(d for d in load('7203') if d<TODAY)
ev=json.load(open(f'{D}/stophigh_all.json'))
PX={}
def px(code):
    if code not in PX: PX[code]=load(code)
    return PX[code]
def addm(d,n):
    y,m=d.year,d.month+n; y+= (m-1)//12; m=(m-1)%12+1
    import calendar; return datetime.date(y,m,min(d.day,calendar.monthrange(y,m)[1]))
def onbefore(d): return mk[bisect.bisect_right(mk,d)-1]
def run(start,end):
    days=[d for d in mk if start<=d<=end]
    buys=collections.defaultdict(list)
    for x in ev:
        T=datetime.date.fromisoformat(x['T'])
        if start<=T<=end and x.get('base_date'):
            b=datetime.date.fromisoformat(x['base_date'])
            if b<=end: buys[b].append(x['code'])
    hold={}  # code -> shares
    last={}  # code -> last close
    cash=1.0; nb=0
    for d in days:
        new=[c for c in dict.fromkeys(buys.get(d,[])) if c not in hold]
        if new:
            # value at open
            val=cash; op={}
            for c in list(hold)+new:
                r=px(c).get(d); o=r[0] if r and r[0] and r[2]>0 else last.get(c)
                if o is None: o=r[1] if r else None
                op[c]=o
            new=[c for c in new if op[c]]
            for c in hold: val+=hold[c]*op[c]
            names=list(hold)+new; w=val/len(names)
            hold={c:w/op[c] for c in names}; cash=0.0; nb+=len(new)
        for c in hold:
            r=px(c).get(d)
            if r: last[c]=r[1]
    v=cash+sum(hold[c]*last[c] for c in hold)
    return v-1,nb,len(hold),days[-1]
t=load('1306')
out=[]
for Y in (2021,2022,2023,2024,2025):
    s=[d for d in mk if d>=datetime.date(Y,1,1)][0]
    for lab,n in (('3ヶ月後',3),('半年後',6),('1年後',12),('2年後',24)):
        tgt=addm(s,n)
        if tgt>mk[-1]: out.append((Y,lab,None)); continue
        e=onbefore(tgt)
        r,nb,nh,ed=run(s,e)
        tp=t[e][1]/t[s][0]-1
        out.append((Y,lab,s.isoformat(),e.isoformat(),r,tp,nb))
        print(Y,lab,s,e,f'{r*100:+.1f}%',f'TOPIX {tp*100:+.1f}%','買った銘柄',nb,flush=True)
json.dump(out,open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'results.json'),'w'),default=str)
