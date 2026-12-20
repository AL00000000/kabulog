import json,glob,os,datetime,collections
D=os.path.join(os.path.dirname(os.path.abspath(__file__)),'data')
TBL=[(100,30),(200,50),(500,80),(700,100),(1000,150),(1500,300),(2000,400),(3000,500),(5000,700),(7000,1000),(10000,1500),(15000,3000),(20000,4000),(30000,5000),(50000,7000),(70000,10000),(100000,15000),(150000,30000),(200000,40000),(300000,50000),(500000,70000),(700000,100000),(1000000,150000),(1500000,300000),(2000000,400000),(3000000,500000),(5000000,700000),(7000000,1000000),(10000000,1500000)]
def lim(p):
    for b,w in TBL:
        if p<b: return w
    return 3000000
JST=datetime.timezone(datetime.timedelta(hours=9))
def day(ts): return datetime.datetime.fromtimestamp(ts,JST).date()
def load(f):
    d=json.load(open(f)); rows=[]
    for i,t in enumerate(d['t']):
        o,h,l,c,v=d['o'][i],d['h'][i],d['l'][i],d['c'][i],d['v'][i]
        if c is None: continue
        rows.append([day(t),o,h,l,c,v or 0])
    # dedupe dates
    m={}
    for r in rows: m[r[0]]=r
    rows=[m[k] for k in sorted(m)]
    sp=[(day(s['date']),s['numerator']/s['denominator']) for s in d['splits']]
    for r in rows:
        f=1.0
        for sd,ratio in sp:
            if r[0]<sd: f*=ratio
        r.append(f)   # raw = adj*f
    return d['meta'],rows
# market calendar
cal=sorted({r[0] for code in ('7203','6758','8306','9984','1301') for r in load(f'{D}/yahoo/{code}.json')[1]})
calidx={d:i for i,d in enumerate(cal)}
out=[];types=collections.Counter()
START=datetime.date(2013,9,2)
for f in glob.glob(f'{D}/yahoo/*.json'):
    code=os.path.basename(f)[:-5]
    meta,rows=load(f); types[meta.get('instrumentType')]+=1
    if meta.get('instrumentType')!='EQUITY': continue
    for i in range(1,len(rows)):
        dt,o,h,l,c,v,fac=rows[i]
        if dt<START or v<=0 or h is None: continue
        pc=rows[i-1][4]*rows[i-1][6]; rc=c*fac; rh=h*fac
        if rows[i-1][5]<=0: pass
        w=lim(round(pc))
        if abs(rc-rh)>0.001*rc: continue
        diff=rc-pc
        ok=any(abs(diff-k*w)<=max(0.006*rc,0.5) for k in (1,2))
        if not ok: continue
        # first buyable open after T
        base=None
        for j in range(i+1,len(rows)):
            d2,o2,h2,l2,c2,v2,f2=rows[j]
            if v2<=0 or o2 is None: continue
            pc2=rows[j-1][4]*rows[j-1][6]; up=pc2+lim(round(pc2))
            if o2*f2 < up - max(0.003*up,0.5):
                base=j;break
        rec={'code':code,'name':meta.get('shortName'),'T':dt.isoformat(),'prev_raw':round(pc,2),'close_raw':round(rc,2),'gap_open_raw':(o*fac if o else None),'open_at_limit':(o is not None and abs(o-h)<=0.001*h)}
        if base is not None:
            bd=rows[base][0]; rec['base_date']=bd.isoformat(); rec['base_open_adj']=rows[base][1]
            rec['days_to_base']=calidx.get(bd,0)-calidx.get(dt,0)
            k=calidx.get(bd)
            if k is not None and k+40<len(cal):
                tgt=cal[k+40]; last=None
                for r in rows[base:]:
                    if r[0]<=tgt: last=r
                    else: break
                rec['exit_date']=tgt.isoformat(); rec['exit_close_adj']=last[4]; rec['exit_row_date']=last[0].isoformat()
                rec['ret']=last[4]/rows[base][1]-1
        out.append(rec)
json.dump(out,open(f'{D}/stophigh_all.json','w'),ensure_ascii=False)
print(types); print(len(out), sum('ret' in r for r in out))
c=collections.Counter(r['T'][:4] for r in out); print(sorted(c.items()))
