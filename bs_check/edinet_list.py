"""EDINETの書類一覧（有報・四半期・半期とその訂正だけ）を1日1ファイルで保存する。build.py --edlist に渡す。
  python3 bs_check/edinet_list.py OUTDIR [--days 3650]
保存済みの日は飛ばす。直近3日は書き足しがあり得るので毎回取り直す。キーはプロキシが付ける（EDINET_API_KEY があればそれを使う）。"""
import json, datetime as dt, urllib.request, time, sys, os, concurrent.futures as cf
from pathlib import Path
OUT=Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
NDAYS=int(sys.argv[sys.argv.index('--days')+1]) if '--days' in sys.argv else 3650
KEY=os.environ.get('EDINET_API_KEY','dummy')
RECENT={(dt.date.today()-dt.timedelta(days=i)).isoformat() for i in range(0,4)}
KEEP={'120','130','140','150','160','170'}
def one(d):
    f=OUT/f'{d}.json'
    if f.exists() and d not in RECENT: return 0
    url=f'https://api.edinet-fsa.go.jp/api/v2/documents.json?date={d}&type=2&Subscription-Key={KEY}'
    for i in range(6):
        try:
            j=json.load(urllib.request.urlopen(url,timeout=60))
            if j.get('metadata',{}).get('status')=='200': break
            if j.get('metadata',{}).get('status')=='404': j={'results':[]}; break
            time.sleep(10*(i+1))
        except Exception as e:
            time.sleep(5*(i+1))
    else: return -1
    time.sleep(0.5)
    r=[{k:x.get(k) for k in ('docID','secCode','edinetCode','filerName','docTypeCode','periodStart','periodEnd','submitDateTime','docDescription','csvFlag','xbrlFlag','withdrawalStatus')} for x in j.get('results',[]) if x.get('docTypeCode') in KEEP]
    f.write_text(json.dumps(r,ensure_ascii=False)); return len(r)
today=dt.date.today(); days=[(today-dt.timedelta(days=i)).isoformat() for i in range(0,NDAYS)]
with cf.ThreadPoolExecutor(1) as ex:
    n=0
    for i,c in enumerate(ex.map(one,days)):
        n+=max(c,0)
        if i%500==0: print(i,n,flush=True)
print('done',n)
