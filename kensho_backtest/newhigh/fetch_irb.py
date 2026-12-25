import re,html,os,time,urllib.request,concurrent.futures as cf,csv
OUT='data/irb'
UA={'User-Agent':'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36'}
codes=[r[2] for r in csv.reader(open('../../sector33.csv',encoding='utf-8-sig'))][1:]
def get(c):
    p=f'{OUT}/{c}.txt'
    if os.path.exists(p): return
    for k in range(4):
        try:
            t=urllib.request.urlopen(urllib.request.Request(f'https://irbank.net/{c}/results',headers=UA),timeout=30).read().decode('utf-8','ignore'); break
        except urllib.error.HTTPError as e:
            if e.code==404: open(p,'w').close(); return
            time.sleep(5*(k+1))
        except Exception: time.sleep(5*(k+1))
    else: return
    t=re.sub(r'<script.*?</script>|<style.*?</style>','',t,flags=re.S)
    t=html.unescape(re.sub(r'<[^>]+>','|',t)); t=re.sub(r'\|+\s*\|*','|',t); t=re.sub(r'\s+',' ',t)
    open(p,'w').write(t); time.sleep(0.5)
with cf.ThreadPoolExecutor(3) as ex: list(ex.map(get,codes))
print('done',len(os.listdir(OUT)))
