import sys,json; sys.path.insert(0,'.')
exec(open('ideas1.py').read().split('D=rk.rebal_dates')[0])
RAW=pd.read_pickle('data/rawclose.pkl')
F=pd.read_pickle('data/fund.pkl'); F=F[F.code.isin(C.columns)&F.shares.notna()&F.equity.notna()]
cols=C.columns
def step(field):
    """各銘柄、その日に使える一番新しい年度の値（18か月で切れる）"""
    out=pd.DataFrame(np.nan,index=cal,columns=cols)
    for code,g in F.groupby('code'):
        g=g.sort_values('avail'); g=g[g.fy==g.fy.cummax()]   # 古い年度が後から出てきても上書きしない
        s=pd.Series(g[field].values,index=g.avail.values); s=s[~s.index.duplicated(keep='last')]
        k=cal.searchsorted(s.index); s.index=cal[np.minimum(k,len(cal)-1)]; s=s[~s.index.duplicated(keep='last')]
        x=s.reindex(cal).ffill(limit=380); out[code]=x
    return out
# 時価総額：年度末の本当の株価×その年度末の株数を、その後は分割調整済みの値動きで伸ばす
F['fyk']=[cal[min(cal.searchsorted(f),len(cal)-1)] for f in F.fy]
F['raw_fy']=[RAW.at[k,c] if c in RAW.columns else np.nan for k,c in zip(F.fyk,F.code)]
F['adj_fy']=[Cf.at[k,c] for k,c in zip(F.fyk,F.code)]
F['mcap_fy']=F.shares*F.raw_fy
F['mcap_out_fy']=(F.shares-F.treasury.fillna(0))*F.raw_fy
F['anchor_out']=F.mcap_out_fy/F.adj_fy
F['anchor']=F.mcap_fy/F.adj_fy
MC=step('anchor')*Cf
EQ=step('equity'); PR=step('profit'); NCS=step('nc_simple'); NCB=step('nc_bs'); CASH=step('cash')
PBR=(MC/EQ).where(lambda x:x>0.05); PER=MC/PR.where(PR>0); NCR=NCB/MC; NCR2=NCS/MC; ROE=PR/EQ
MCO=step('anchor_out')*Cf; NCG=step('nc_gen')/MCO; DEBT=step('debt')
pd.to_pickle(dict(MC=MC,PBR=PBR,NCR=NCR,NCR2=NCR2,ROE=ROE,PER=PER,MCO=MCO,NCG=NCG),'data/value_mats2.pkl')
print('PBRがある銘柄数（各年6月末）',{y:int(PBR.loc[f'{y}-06'].iloc[-1].notna().sum()) for y in range(2013,2027)})
