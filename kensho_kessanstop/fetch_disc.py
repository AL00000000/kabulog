import json,os,re,html,datetime,urllib.request,time,concurrent.futures as cf,sys
D=os.path.join(os.path.dirname(os.path.abspath(__file__)),'data'); C=f'{D}/disc'; os.makedirs(C,exist_ok=True)
UA={'User-Agent':'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36'}
ev=json.load(open(f'{D}/stophigh_all.json'))
cal=sorted({r['T'] for r in ev})  # not full calendar; derive prev business day from yahoo 7203
y=json.load(open(f'{D}/yahoo/7203.json')); JST=datetime.timezone(datetime.timedelta(hours=9))
mk=sorted({datetime.datetime.fromtimestamp(t,JST).date() for t in y['t']})
def prevbd(d):
    import bisect; i=bisect.bisect_left(mk,d); return mk[i-1]
pairs=set()
for r in ev:
    T=datetime.date.fromisoformat(r['T']); p=prevbd(T); d=p
    while d<=T: pairs.add((r['code'],d.strftime('%Y%m%d'))); d+=datetime.timedelta(1)
pairs=sorted(pairs); print(len(pairs),flush=True)
def parse(s):
    i=s.find('s_news_list'); j=s.find('</table>',i)
    if i<0: return []
    return [(a,html.unescape(re.sub(r'<[^>]+>','',b)).strip()) for a,b in re.findall(r'datetime="([^"]+)".*?<td[^>]*>\s*<(?:span|a)[^>]*>(.*?)</(?:span|a)>',s[i:j],flags=re.S)]
def get(p):
    code,ds=p; f=f'{C}/{code}_{ds}.json'
    if os.path.exists(f): return 0
    rows=[];pg=1
    while True:
        url=f'https://kabutan.jp/stock/news?code={code}&nmode=3&date={ds}'+(f'&page={pg}' if pg>1 else '')
        for k in range(5):
            try: s=urllib.request.urlopen(urllib.request.Request(url,headers=UA),timeout=30).read().decode('utf-8','ignore'); break
            except Exception as e: time.sleep(3*(k+1))
        else: return 1
        rows+=parse(s)
        if f'date={ds}&amp;page={pg+1}' in s and pg<10: pg+=1
        else: break
    json.dump(rows,open(f,'w'),ensure_ascii=False); return 0
with cf.ThreadPoolExecutor(int(sys.argv[1]) if len(sys.argv)>1 else 6) as ex:
    fails=sum(ex.map(get,pairs))
print('done fails',fails)
