# -*- coding: utf-8 -*-
"""半値イベントの前26週〜後8週の週次信用残を株探から取る(1本ずつ・3秒間隔)。kensho_nisa の取得済みページは再利用。
先に direct(日次ページの金額つき信用残=平均建値が分かる)を60銘柄。403/429が3回続いたら止める。"""
import json,re,sys,time,random,urllib.request,urllib.error
from pathlib import Path
import pandas as pd
R=Path(__file__).resolve().parent.parent; OUT=R/"cache_period/half_margin"; DIR=R/"cache_period/half_direct"; OLD=R/"kensho_nisa/data/margin"
UA={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130 Safari/537.36"}
bad=0
def get(u):
    global bad
    for k in range(3):
        try:
            h=urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=30).read().decode("utf8","replace"); bad=0; time.sleep(3); return h
        except urllib.error.HTTPError as e:
            if e.code in (403,429,503):
                bad+=1
                if bad>=3: sys.exit(f"stop {e.code}")
                time.sleep(60)
            else: time.sleep(3); return ""
        except Exception: time.sleep(10)
    return ""
def num(s):
    try: return float(re.sub(r"[,\s]","",s))
    except ValueError: return None
def rows(h):
    out=[]
    for t in re.findall(r'<table class="stock_kabuka[^>]*>(.*?)</table>',h,re.S):
        if "買い残" not in t: continue
        for tr in re.findall(r"<tr[^>]*>(.*?)</tr>",t,re.S):
            c=[re.sub(r"<[^>]+>","",x).strip() for x in re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>",tr,re.S)]
            m=re.match(r"(\d\d)/(\d\d)/(\d\d)",c[0]) if c else None
            if m: out.append(["20%s-%s-%s"%m.groups()]+[num(x) for x in c[1:]])
    return out
E=pd.read_pickle(R/"cache_period/half_events.pkl"); E["dt"]=pd.to_datetime(E.d); E=E[E.dt>="2021-10-01"]
last=pd.Timestamp("2026-12-18"); jobs=[]
for c,g in E.groupby("c"):
    p=set()
    for t in g.dt:
        a=int((last-t).days/7); p|=set(range(max(0,a-8)//30+1,min(10,(a+26)//30+1)+1))
    if (OLD/f"{c}.json").exists(): p-={1,2,4,6}
    jobs.append((c,sorted(p)))
random.Random(1).shuffle(jobs)
if sys.argv[1]=="direct":
    for c,_ in jobs[:60]:
        f=DIR/f"{c}.json"
        if not f.exists(): f.write_text(json.dumps(rows(get(f"https://kabutan.jp/stock/kabuka?code={c}&ashi=shin"))))
    print("direct",len(list(DIR.glob("*.json"))))
else:
    n=0
    for c,p in jobs:
        f=OUT/f"{c}.json"
        if f.exists(): continue
        r=[]
        for q in p: r+=[[x[0],x[1],x[4],x[5],x[6]] for x in rows(get(f"https://kabutan.jp/stock/kabuka?code={c}&margin_balances=1&ashi=wek&page={q}")) if len(x)>=7]
        f.write_text(json.dumps(r)); n+=1
        if n%50==0: print(n,flush=True)
    print("done",n)
