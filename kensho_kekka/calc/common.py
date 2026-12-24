import numpy as np
ST=[(y,f'{y}-01-01',f'{y+1}-12-31') for y in range(2010,2026)]
def summarize(label,res,full=None):
    d=np.array([m['ret']-m['tpx'] for m in res]); dn=np.array([m['ret']-m['n225'] for m in res])
    a=d[:10]; b=d[10:]
    line=(f"{label:44s} 10s平均{a.mean()*100:+6.1f}({(a>0).sum()}/10) 20s平均{b.mean()*100:+6.1f}({(b>0).sum()}/6) "
          f"全体{d.mean()*100:+6.1f}({(d>0).sum()}/16) 対日経{dn.mean()*100:+6.1f} 最悪{d.min()*100:+6.1f} MDD{min(m['mdd'] for m in res)*100:5.0f}")
    if full: line+=f" 通し{full['ret']*100:+6.0f}%(TOPIX{full['tpx']*100:+.0f} 日経{full['n225']*100:+.0f})"
    print(line,flush=True); return dict(label=label,d=d.tolist(),dn=dn.tolist(),mdd=[m['mdd'] for m in res],ret=[m['ret'] for m in res],tpx=[m['tpx'] for m in res])
