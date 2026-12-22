import json,glob,datetime,collections,os
ev=json.load(open("events_raw.json"))
# previous trading date per stock from price data
prevd={}
for e in ev:
    d=json.load(open(f"data/{e['code']}.json"))["chart"]["result"][0]
    ds=[str(datetime.datetime.utcfromtimestamp(t+9*3600).date()) for t,v in zip(d["timestamp"],d["indicators"]["quote"][0]["volume"]) if v is not None]
    i=ds.index(e["date"]);e["prev"]=ds[i-1]
kept=[];drop=[];missing=[]
for e in ev:
    fn=f"disc/{e['code']}.json"
    if not os.path.exists(fn):missing.append(e);continue
    items=[x for x in json.load(open(fn)) if len(x[0])>=16 and not x[0].startswith("2026-12-22T15:30")]
    lo=e["prev"]+"T00:00";hi=e["date"]+"T15:30"
    hit=[x for x in items if lo<=x[0][:16]<hi]
    e["disc"]=hit
    (drop if hit else kept).append(e)
print("kept",len(kept),"dropped",len(drop),"missing",len(missing))
json.dump(kept,open("events_kept.json","w"),ensure_ascii=False,indent=0)
a=collections.Counter(e["date"][:7] for e in ev);k=collections.Counter(e["date"][:7] for e in kept)
s=collections.Counter(e["date"][:7] for e in kept)
for m in sorted(a):print(m,a[m],k[m],len({e['code'] for e in kept if e['date'][:7]==m}))
