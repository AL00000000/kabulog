import json,re,html,os,urllib.request,concurrent.futures as cf,time
ev=json.load(open("events_raw.json"))
codes=sorted({e["code"] for e in ev})
def get(c):
    fn=f"disc/{c}.json"
    if os.path.exists(fn):return
    out=[]
    for p in range(1,40):
        url=f"https://kabutan.jp/stock/news?code={c}&nmode=3&page={p}"
        for k in range(3):
            try:t=urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0"}),timeout=20).read().decode("utf-8","ignore");break
            except Exception:time.sleep(3)
        else: return
        items=[]
        for m in re.finditer(r'<tr>(.*?)</tr>',t,re.S):
            r=m.group(1);d=re.search(r'<time datetime="([^"]+)"',r)
            if not d:continue
            s=re.sub(r'\s+',' ',html.unescape(re.sub(r'<[^>]+>',' ',r))).strip()
            items.append((d.group(1)[:16],s))
        # drop the first header-ish item(s) with 15:30 today stamp duplicates? keep all
        out+=items
        if not items or min(i[0] for i in items)<"2024-12-20":break
        time.sleep(0.3)
    json.dump(out,open(fn,"w"),ensure_ascii=False)
with cf.ThreadPoolExecutor(16) as ex:list(ex.map(get,codes))
print(len(codes),len(os.listdir("disc")))
