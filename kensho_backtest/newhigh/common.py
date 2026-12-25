import pickle, numpy as np, pandas as pd, csv
D='data'
M=pickle.load(open(f'{D}/mat.pkl','rb')); F=M['f']
C=F['c'].copy(); H=F['h'].copy(); L=F['l'].copy(); O=F['o'].copy(); V=F['v'].copy()
_t=C['1306'].copy(); _t[_t.index<'2015-01-05']*=0.1
_med=_t.rolling(21,center=True,min_periods=5).median()
TPX=_t.where((_t/_med).between(0.6,1.6)).ffill()
N225=M['n225']
stocks=[c for c in C.columns if c!='1306']
C,H,L,O,V=[x[stocks] for x in (C,H,L,O,V)]
cal=C.index
SEC={r[2]:r[1] for r in list(csv.reader(open('../../sector33.csv',encoding='utf-8-sig')))[1:]}
