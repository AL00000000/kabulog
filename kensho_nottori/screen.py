import json,glob,datetime,collections
ev=[];types=collections.Counter()
for fn in glob.glob("data/*.json"):
    try:d=json.load(open(fn))["chart"]["result"][0]
    except Exception:continue
    m=d["meta"];types[m.get("instrumentType")]+=1
    if m.get("instrumentType")!="EQUITY" or "timestamp" not in d:continue
    q=d["indicators"]["quote"][0];ts=d["timestamp"]
    rows=[(datetime.datetime.utcfromtimestamp(t+9*3600).date(),o,h,l,c,v) for t,o,h,l,c,v in zip(ts,q["open"],q["high"],q["low"],q["close"],q["volume"]) if c is not None and v is not None]
    for i in range(20,len(rows)):
        dt,o,h,l,c,v=rows[i]
        if dt<datetime.date(2025,1,1) or v==0:continue
        pc=rows[i-1][4];prev=rows[i-20:i]
        av=sum(r[5] for r in prev)/20;at=sum(r[4]*r[5] for r in prev)/20
        if av<=0:continue
        if v>=20*av and h>=pc*1.10 and (h-c)>=0.5*(h-pc) and at<1e8:
            ev.append(dict(code=m["symbol"][:-2],name=m.get("shortName") or m.get("longName"),date=str(dt),pc=pc,o=o,h=h,l=l,c=c,v=v,ratio=round(v/av,1),avgTO=round(at/1e6,1),TO=round(c*v/1e6,1)))
print(types)
json.dump(ev,open("events_raw.json","w"),ensure_ascii=False,indent=0)
print(len(ev))
cnt=collections.Counter(e["date"][:7] for e in ev)
for k in sorted(cnt):print(k,cnt[k])
print([e for e in ev if e["code"]=="9423"])
