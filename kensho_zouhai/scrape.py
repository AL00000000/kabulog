import re, sys, time, json, datetime, subprocess, os
out_dir = sys.argv[1]; start = sys.argv[2]; end = sys.argv[3]
res_path = os.path.join(out_dir, f'zouhai_{start}_{end}.jsonl')
done_path = os.path.join(out_dir, f'done_{start}_{end}.txt')
done = set(open(done_path).read().split()) if os.path.exists(done_path) else set()
ROW = re.compile(r'<tr>\s*<td class="tac"><a href="/stock/\?code=(\w+)">.*?</a></td>\s*<th scope="row" class="tal">(.*?)</th>\s*<td class="tac">(.*?)</td>\s*<td class="tal">(.*?)</td>\s*<td class="tal wsnormal"[^>]*><(?:a href="([^"]*)"|span)[^>]*>(.*?)<img.*?<time datetime="([^"]+)"', re.S)
def get(url):
    for i in range(4):
        r = subprocess.run(['curl','-s','-m','30','-A','Mozilla/5.0',url],capture_output=True)
        if r.returncode==0 and len(r.stdout)>5000: return r.stdout.decode('utf-8','ignore')
        time.sleep(5*(i+1))
    return ''
d = datetime.date.fromisoformat(start); e = datetime.date.fromisoformat(end)
with open(res_path,'a') as fo, open(done_path,'a') as fd:
    while d <= e:
        ds = d.strftime('%Y%m%d')
        if d.weekday() < 5 and ds not in done:
            page, last = 1, 1
            while page <= last:
                h = get(f'https://kabutan.jp/disclosures/?kubun=kgh&date={ds}&page={page}')
                time.sleep(1.0)
                if page == 1:
                    ps = [int(x) for x in re.findall(r'date=%s&amp;page=(\d+)'%ds, h)] + [int(x) for x in re.findall(r'[?&]page=(\d+)', h)]
                    last = max(ps) if ps else 1
                n=0
                for code,name,mkt,cat,url,title,dt in ROW.findall(h):
                    if not dt.startswith(d.isoformat()): continue
                    n+=1
                    if '増配' in title:
                        fo.write(json.dumps(dict(code=code,name=name,mkt=mkt,cat=cat,title=title.strip(),dt=dt),ensure_ascii=False)+'\n'); fo.flush()
                page += 1
            fd.write(ds+'\n'); fd.flush()
            print(ds, last, flush=True)
        d += datetime.timedelta(days=1)
