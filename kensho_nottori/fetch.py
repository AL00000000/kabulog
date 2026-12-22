import json,os,sys,urllib.request,concurrent.futures as cf,time,string
P1=int(time.mktime((2024,11,1,0,0,0,0,0,0)));P2=int(time.time())
codes=[f"{i}" for i in range(1300,10000)]
# alnum codes: digit,digit,digit,letter e.g. 130A ; and dLdL forms rare
letters="ACDEFGHJKLMNPRSTUWXY"
codes+=[f"{a}{b}{c}{L}" for a in range(1,10) for b in range(10) for c in range(10) for L in letters if int(f"{a}{b}{c}")>=130]
def get(c):
    fn=f"data/{c}.json"
    if os.path.exists(fn):return
    url=f"https://query2.finance.yahoo.com/v8/finance/chart/{c}.T?period1={P1}&period2={P2}&interval=1d"
    for k in range(3):
        try:
            r=urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0"}),timeout=20).read()
            open(fn,"wb").write(r);return
        except urllib.error.HTTPError as e:
            if e.code==404:open(fn,"w").write("{}");return
            time.sleep(2)
        except Exception: time.sleep(2)
with cf.ThreadPoolExecutor(24) as ex: list(ex.map(get,codes))
