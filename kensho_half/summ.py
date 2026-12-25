import pandas as pd, numpy as np
from pathlib import Path
E = pd.read_pickle(Path(__file__).resolve().parent.parent / "cache_period/half_events.pkl")
E["y"] = E.d.str[:4].astype(int)
HOR = [125, 250, 500, 750, 1250]
def row(x, q):
    z = x[x[f"r{q}"].notna()]; n = len(z)
    if n < 15: return dict(n=n)
    f = lambda c: round((z[c].fillna(1e9) <= q).mean() * 100, 1)
    # 同じ月に固まるので月単位で復元抽出した区間
    ms = [g[f"r{q}"].values for _, g in z.groupby(z.d.str[:7])]; rng = np.random.default_rng(0)
    bs = [np.median(np.concatenate([ms[j] for j in rng.integers(0, len(ms), len(ms))])) for _ in range(300)]
    return dict(n=n, 中央値=round(z[f"r{q}"].median()*100,1), 区間=f"{np.percentile(bs,2.5)*100:.0f}〜{np.percentile(bs,97.5)*100:.0f}", 平均=round(z[f"r{q}"].mean()*100,1),
        プラス=round((z[f"r{q}"]>0).mean()*100,1), 倍=round((z[f"r{q}"]>=1).mean()*100,1), 指数差=round(z[f"x{q}"].median()*100,1), 指数勝=round((z[f"x{q}"]>0).mean()*100,1),
        他株差=round((z[f"r{q}"]-z[f"c{q}"]).median()*100,1), 半戻し=f("t_half"), 全戻し=f("t_full"), さらに半値=f("t_down"), 途中最安=round(z[f"min{q}"].median()*100,1))
def show(t, groups, hs=(125,250,750)):
    print("\n##", t)
    print(pd.DataFrame([dict(g=g, h=q, **row(x, q)) for g, x in groups for q in hs]).to_string(index=False))
pd.set_option("display.width", 250); pd.set_option("display.unicode.east_asian_width", True)
show("全体", [("all", E)], HOR)
B = [(0,100),(100,500),(500,3000),(3000,1e9)]
show("規模", [(f"{a}-{b:.0f}", E[(E.cap>=a)&(E.cap<b)]) for a,b in B])
show("速さ(高値からの営業日)", [(f"{a}-{b}", E[(E.days>a)&(E.days<=b)]) for a,b in [(0,60),(60,125),(125,250)]])
show("相場(日経1年高値比)", [("-20%以下", E[E.bdd<=-.2]), ("-10~-20", E[(E.bdd>-.2)&(E.bdd<=-.1)]), ("-10%以内", E[E.bdd>-.1])])
show("高値前1年の上昇倍率", [(f"{a}-{b}", E[(E.run>=a)&(E.run<b)]) for a,b in [(1,1.5),(1.5,2.5),(2.5,5),(5,999)]])
show("年代", [(f"{a}-{b}", E[(E.y>=a)&(E.y<=b)]) for a,b in [(2001,2004),(2005,2007),(2008,2009),(2010,2012),(2013,2017),(2018,2020),(2021,2023),(2024,2026)]])
show("500億以上×年代", [(f"{a}-{b}", E[(E.cap>=500)&(E.y>=a)&(E.y<=b)]) for a,b in [(2001,2009),(2010,2019),(2020,2026)]])
print(E.groupby("y").size().to_dict())
z = E[E.r750.notna() & E.t_full.notna()]
print("全戻しした件の日数 四分位", z.t_full.quantile([.25,.5,.75]).tolist())
o = E[E.y<=2016]; print("2016年以前: いつかは全戻し", round(o.t_full.notna().mean()*100,1), "10年以内", round((o.t_full.fillna(1e9)<=2450).mean()*100,1), len(o))
# 1年後の成績で以後が分かれるか
z = E[E.r250.notna()&E.r750.notna()]; print("1年後-20%以下→3年後プラス%", round((z[z.r250<=-.2].r750>0).mean()*100,1), " 1年後プラス→", round((z[z.r250>0].r750>0).mean()*100,1))
