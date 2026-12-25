import re, os, glob, pandas as pd, numpy as np, pickle
D='data'
def num(s):
    s=s.replace(',','').strip()
    m=re.fullmatch(r'(-?)(?:([\d.]+)兆)?(?:([\d.]+)億)?(?:([\d.]+)万)?(?:([\d.]+))?(円)?',s)
    if not m or s in('','-') or not any(m.group(i) for i in (2,3,4,5)): return None
    sg=-1 if m.group(1) else 1
    v=0
    if m.group(2): v+=float(m.group(2))*1e12
    if m.group(3): v+=float(m.group(3))*1e8
    if m.group(4): v+=float(m.group(4))*1e4
    if m.group(5): v+=float(m.group(5))
    return sg*v
ITEMS={'売上高':'sales','営業利益':'op','経常利益':'ord','当期純利益':'ni','当期利益':'ni','純利益':'ni','EPS':'eps'}
def parse(t):
    tok=t.split('|')
    out={}; mc=None
    try:
        i=tok.index('時価'); mc=num(tok[i+1].replace('円',''))
    except Exception: pass
    # 詳細セクション: header table の後
    try: start=tok.index('販管費率')
    except ValueError: start=0
    i=start; cur=None
    while i<len(tok):
        x=tok[i].strip()
        if x in ITEMS and (i+1<len(tok)) and (re.fullmatch(r'\d{4}/\d{2}',tok[i+1].strip()) or tok[i+1].startswith('#')):
            cur=ITEMS[x]; i+=1; continue
        if x in ('ROE（自己資本利益率）','財務状況','BPS','ROA（総資産利益率）','営業利益率'):
            cur=None
            if x=='財務状況': break
        if cur and re.fullmatch(r'\d{4}/\d{2}',x):
            fy=x; j=i+1; vals=[]; fc=False
            while j<len(tok) and not re.fullmatch(r'\d{4}/\d{2}',tok[j].strip()) and tok[j].strip() not in ITEMS and j<i+5:
                if tok[j].strip()=='予': fc=True
                vals.append(tok[j].strip()); j+=1
            v=None
            for s in reversed(vals):
                if '%' in s: continue
                v=num(s)
                if v is not None: break
            if not fc and v is not None:
                out.setdefault(cur,{})[fy]=v
            i=j; continue
        i+=1
    return out,mc
res={}
for p in glob.glob(f'{D}/irb/*.txt'):
    c=os.path.basename(p)[:-4]
    t=open(p).read()
    if not t: continue
    try: res[c]=parse(t)
    except Exception as e: print(c,e)
pickle.dump(res,open(f'{D}/irb.pkl','wb'))
print(len(res)); print(res.get('5803')); print(res.get('6981',[None])[0].get('eps') if '6981' in res else '')
