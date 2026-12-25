import re, glob, os, pickle, numpy as np, pandas as pd
from parse_irb import num
D='data'
out={}
for p in glob.glob(f'{D}/irb/*.txt'):
    c=os.path.basename(p)[:-4]; t=open(p).read().split('|')
    try: i=t.index('総資産')
    except ValueError: continue
    if t[i-1].strip()!='年度': continue
    hdr=[]; k=i
    while not re.fullmatch(r'\d{4}/\d{2}',t[k].strip()): hdr.append(t[k].strip()); k+=1
    rows={}
    while k<len(t) and re.fullmatch(r'\d{4}/\d{2}',t[k].strip()):
        fy=t[k].strip(); vals=t[k+1:k+1+len(hdr)]
        if '予' in vals: k+=len(hdr)+2; continue
        rows[fy]=dict(zip(hdr,vals)); k+=1+len(hdr)
    sh={}
    for fy,r in rows.items():
        try:
            ta=num(r.get('総資産','-')); ratio=float(r.get('自己資本比率','-')); bps=float(r.get('BPS','-'))
        except Exception: continue
        if ta and bps>0: sh[fy]=ta*ratio/100/bps
    out[c]=sh
pickle.dump(out,open(f'{D}/shares_hist.pkl','wb'))
print(len(out), out.get('5803'), out.get('3350'))
