import json, sys, os, time, subprocess, datetime as D, bisect, collections
base = sys.argv[1]; ev_path = sys.argv[2]; px_dir = os.path.join(base,'dl_px')
JST = D.timezone(D.timedelta(hours=9))
def load(sym):
    p = os.path.join(px_dir, sym+'.json')
    if not os.path.exists(p) or os.path.getsize(p) < 500:
        subprocess.run(['curl','-s','-m','30','-A','Mozilla/5.0','-o',p,
          f'https://query1.finance.yahoo.com/v8/finance/chart/{sym}?period1=1664582400&period2=1797000000&interval=1d'])
        time.sleep(0.6)
    try:
        r = json.load(open(p))['chart']['result'][0]
        ts = r['timestamp']; c = r['indicators']['quote'][0]['close']; a = r['indicators']['adjclose'][0]['adjclose']
    except Exception: return None
    rows = [(D.datetime.fromtimestamp(t,JST).date(), cc, aa) for t,cc,aa in zip(ts,c,a) if cc is not None and aa is not None]
    return rows
bench = load('1306.T'); bd = [r[0] for r in bench]
evs = [json.loads(l) for l in open(ev_path)]
seen=set(); out=[]
for e in sorted(evs, key=lambda x:x['dt']):
    dt = D.datetime.fromisoformat(e['dt']); key=(e['code'], dt.date())
    if key in seen: continue
    seen.add(key)
    rows = load(e['code']+'.T')
    if not rows or len(rows)<50: continue
    days=[r[0] for r in rows]
    close_t = D.time(15,30) if dt.date() >= D.date(2024,11,5) else D.time(15,0)
    # reaction day
    i = bisect.bisect_left(days, dt.date())
    if i>=len(days): continue
    if days[i]==dt.date() and dt.time() >= close_t: i+=1
    if i<=0 or i>=len(days): continue
    react = (rows[i][1]-rows[i-1][1])/rows[i-1][1]
    # baseline: first trading day after announcement calendar date
    j = bisect.bisect_right(days, dt.date())
    if j>=len(days): continue
    bdate = days[j]
    tgt = (bdate.replace(day=1)+D.timedelta(days=32)).replace(day=1)
    import calendar
    tday = min(bdate.day, calendar.monthrange(tgt.year,tgt.month)[1]); tgt = tgt.replace(day=tday)
    k = bisect.bisect_left(days, tgt)
    if k>=len(days): continue
    r1 = rows[k][1]/rows[j][1]-1; r1a = rows[k][2]/rows[j][2]-1
    bj = bisect.bisect_left(bd, bdate); bk = bisect.bisect_left(bd, days[k])
    if bk>=len(bd) or bd[bj]!=bdate: continue
    rb = bench[bk][2]/bench[bj][2]-1
    out.append(dict(e, react_day=str(days[i]), react=react, base_day=str(bdate), end_day=str(days[k]), r1=r1, r1a=r1a, rb=rb, same=(i==j)))
json.dump(out, open(os.path.join(base,'results.json'),'w'), ensure_ascii=False, indent=0)
def summ(xs, label):
    n=len(xs)
    if not n: print(label,'n=0'); return
    up=sum(x['r1']>0 for x in xs); dn=sum(x['r1']<0 for x in xs); fl=n-up-dn
    upa=sum(x['r1a']>0 for x in xs); exc=sum(x['r1a']-x['rb']>0 for x in xs)
    med=sorted(x['r1'] for x in xs)[n//2]; mean=sum(x['r1'] for x in xs)/n
    bup=sum(x['rb']>0 for x in xs)
    print(f"{label}: n={n} 上={up}({up/n:.1%}) 下={dn}({dn/n:.1%}) 変わらず={fl} | 配当込み上={upa/n:.1%} | TOPIX超過プラス={exc/n:.1%} | 平均{mean:+.2%} 中央値{med:+.2%} | 同期間TOPIX上昇={bup/n:.1%}")
pos=[x for x in out if x['react']>0]; neg=[x for x in out if x['react']<=0]
summ(out,'全増配'); summ(pos,'発表時に株価上昇'); summ(neg,'発表時に横ばい/下落')
for th in (0.03,0.05):
    summ([x for x in pos if x['react']>=th], f'発表時+{th:.0%}以上')
for y in ('2023','2024','2025','2026'):
    summ([x for x in pos if x['base_day'].startswith(y)], f'上昇例 {y}年')
summ([x for x in pos if x['mkt']=='東証Ｐ'],'上昇例 プライム')
summ([x for x in pos if x['mkt']!='東証Ｐ'],'上昇例 プライム以外')
