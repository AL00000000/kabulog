import sys,json; sys.path.insert(0,'.')
exec(open('earn_bt.py').read().split("Q=E[(E.turn>=1e9)]")[0])
V=pd.read_pickle('data/value_mats.pkl'); MCm=V['MC']
Q=E.copy()
Q['mc']=[MCm.iat[k-1,MCm.columns.get_loc(c)] if c in MCm.columns else np.nan for k,c in zip(Q.k,Q.code)]
H=(Q.kind=='本決算')
MCB=[(0,3e10,'〜300億円'),(3e10,1e11,'300億〜1000億'),(1e11,3e11,'1000億〜3000億'),(3e11,1e12,'3000億〜1兆'),(1e12,1e20,'1兆円〜')]
TB=[(0,3e8,'〜3億円'),(3e8,1e9,'3億〜10億'),(1e9,3e9,'10億〜30億'),(3e9,1e10,'30億〜100億'),(1e10,1e20,'100億円〜')]
print('■ 本決算でTOPIXより+5%以上（反応日）→ その後60営業日のTOPIXとの差（時価総額は前日、売買代金は前日までの20日平均）')
for col,B,lab in [('mc',MCB,'時価総額'),('turn',TB,'売買代金')]:
    print(f'\n[{lab}]  区分 / 件数 / 60日平均 / 中央 / 勝率 / 次の決算まで ‖ 比較：本決算すべての60日平均')
    for lo,hi,nm in B:
        a=Q[H&(Q[col]>=lo)&(Q[col]<hi)]; x=a[a.ex1>=0.05]
        if len(x)<20: print(f'  {nm:12s} 件数{len(x)}（少ない）'); continue
        print(f'  {nm:12s} {len(x):4d}件  {x.x60.mean()*100:+5.2f}%  {x.x60.median()*100:+5.2f}%  {(x.x60>0).mean()*100:3.0f}%  {x.xnext.mean()*100:+5.2f}% ‖ {a.x60.mean()*100:+5.2f}%（{len(a)}件）')
print('\n■ 戦略の形（2014〜の12起点、1銘柄5%、次の決算の前日に売る）を売買代金の区分ごとに')
for lo,hi,nm in TB:
    ev(f'本決算+5%以上・売買代金{nm}',Q[H&(Q.ex1>=0.05)&(Q.turn>=lo)&(Q.turn<hi)])
print('\n■ 時価総額の区分ごとに')
for lo,hi,nm in MCB:
    ev(f'本決算+5%以上・時価総額{nm}',Q[H&(Q.ex1>=0.05)&(Q.mc>=lo)&(Q.mc<hi)])
json.dump(RES,open('ideas_results_earnsize.json','w'),ensure_ascii=False)
