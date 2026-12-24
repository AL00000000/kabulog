"""EDINETから取った有報の数字を、銘柄×年度の表にする。使える日＝その数字が初めて出た報告書の提出日（前期以前の数字は期末+3か月で近似）。"""
import json,glob,pandas as pd,numpy as np
OFF={'Current':0,'Prior1':1,'Prior2':2,'Prior3':3,'Prior4':4}
def num(x):
    try: return float(x)
    except: return np.nan
rec={}
for f in glob.glob('data/edinet/fin/*.json'):
    d=json.load(open(f)); pe=pd.Timestamp(d['periodEnd']); sub=pd.Timestamp(d['submit'][:10])
    for key,val in d['v'].items():
        el,ctx=key.split('|'); 
        if ctx=='FilingDateInstant': continue
        y=ctx.split('Year')[0]; nc='NonConsolidated' in ctx
        fy=pe-pd.DateOffset(years=OFF[y]); fy=pd.Timestamp(fy.year,fy.month,1)+pd.offsets.MonthEnd(0)
        avail=sub if OFF[y]==0 else fy+pd.DateOffset(months=3)
        k=(d['code'],fy)
        r=rec.setdefault(k,{'code':d['code'],'fy':fy,'avail':avail})
        r['avail']=min(r['avail'],avail)
        col=el+('_nc' if nc else '')
        if col not in r or OFF[y]==0: r[col]=num(val)
F=pd.DataFrame(rec.values())
def pick(*cols):
    out=pd.Series(np.nan,index=F.index)
    for c in cols:
        if c in F: out=out.fillna(F[c])
    return out
F['equity']=pick('EquityAttributableToOwnersOfParentIFRSSummaryOfBusinessResults','NetAssetsSummaryOfBusinessResults','NetAssetsSummaryOfBusinessResults_nc','NetAssets','NetAssets_nc')
F['assets']=pick('TotalAssetsIFRSSummaryOfBusinessResults','TotalAssetsSummaryOfBusinessResults','TotalAssetsSummaryOfBusinessResults_nc')
F['cash']=pick('CashAndCashEquivalentsIFRSSummaryOfBusinessResults','CashAndCashEquivalentsSummaryOfBusinessResults','CashAndDeposits','CashAndDeposits_nc')
F['shares']=pick('TotalNumberOfIssuedSharesSummaryOfBusinessResults_nc','TotalNumberOfIssuedSharesSummaryOfBusinessResults')
F['profit']=pick('ProfitLossAttributableToOwnersOfParentIFRSSummaryOfBusinessResults','ProfitLossAttributableToOwnersOfParentSummaryOfBusinessResults','NetIncomeLossSummaryOfBusinessResults_nc')
F['liab']=F['assets']-F['equity']
F['treasury']=pick('TotalNumberOfSharesHeldTreasurySharesEtc')
# 清原式に近いネットキャッシュ（貸借対照表がある年だけ）：現金預金＋有価証券＋投資有価証券×0.7−負債合計
bs=lambda c: pick(c,c+'_nc') if c in F or c+'_nc' in F else pd.Series(np.nan,index=F.index)
F['nc_bs']=bs('CurrentAssets')+bs('InvestmentSecurities').fillna(0)*0.7-bs('Liabilities')   # 清原式：流動資産＋投資有価証券×0.7−負債
F['nc_cash']=bs('CashAndDeposits').fillna(0)+bs('ShortTermInvestmentSecurities').fillna(0)+bs('Securities').fillna(0)+bs('InvestmentSecurities').fillna(0)*0.7-bs('Liabilities')   # もっと厳しい形（流動資産のうち現金・有価証券だけ）
F['nc_simple']=F['cash']-F['liab']
# 一般的なネットキャッシュ：現金預金＋有価証券（流動）−有利子負債（借入金・社債・CP）
cd=bs('CashAndDeposits')
F['debt']=sum(bs(c).fillna(0) for c in ['ShortTermLoansPayable','CurrentPortionOfLongTermLoansPayable','LongTermLoansPayable','BondsPayable','CurrentPortionOfBonds','CommercialPapersLiabilities'])
F['nc_gen']=(cd+bs('ShortTermInvestmentSecurities').fillna(0)+bs('Securities').fillna(0)-F['debt']).where(cd.notna())
F=F.sort_values(['code','fy']).reset_index(drop=True)
F[['code','fy','avail','equity','assets','cash','shares','profit','liab','nc_bs','nc_cash','nc_simple','treasury','debt','nc_gen']].to_pickle('data/fund.pkl')
print(len(F),F.code.nunique(),F.fy.min(),F.fy.max()); print(F[['equity','cash','shares','profit','nc_bs']].notna().mean().round(2).to_dict())
