import json,os,sys,urllib.request,concurrent.futures as cf,string,time
OUT=os.path.join(os.path.dirname(os.path.abspath(__file__)),'data','yahoo')
UA={'User-Agent':'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36'}
codes=[str(c) for c in range(1300,10000)]+[f'{a}{b}{c}{L}' for a in '123456789' for b in '0123456789' for c in '0123456789' for L in 'AB']
def get(code):
    p=f'{OUT}/{code}.json'
    if os.path.exists(p) or os.path.exists(p+'.none'): return
    url=f'https://query1.finance.yahoo.com/v8/finance/chart/{code}.T?period1=0&period2=9999999999&interval=1d&events=split'
    for k in range(4):
        try:
            r=urllib.request.urlopen(urllib.request.Request(url,headers=UA),timeout=30); d=json.load(r); break
        except urllib.error.HTTPError as e:
            if e.code==404: open(p+'.none','w').close(); return
            time.sleep(2*(k+1))
        except Exception: time.sleep(2*(k+1))
    else: return
    res=(d.get('chart') or {}).get('result')
    if not res or 'timestamp' not in res[0]: open(p+'.none','w').close(); return
    r=res[0]; q=r['indicators']['quote'][0]
    json.dump({'meta':{k:r['meta'].get(k) for k in('instrumentType','longName','shortName','exchangeName','firstTradeDate')},
      't':r['timestamp'],'o':q['open'],'h':q['high'],'l':q['low'],'c':q['close'],'v':q['volume'],
      'splits':list((r.get('events') or {}).get('splits',{}).values())},open(p,'w'))
with cf.ThreadPoolExecutor(8) as ex: list(ex.map(get,codes))
print('done')
