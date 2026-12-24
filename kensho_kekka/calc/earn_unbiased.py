import sys,json; sys.path.insert(0,'.')
src=open('earn_size.py').read().split("print('■ 本決算でTOPIX")[0].replace("earn_bt.py","earn_bt_all.py")
exec(src)
L=set(json.load(open('/home/user/kabulog/kessan_jump/cache/codes_initial.json')))
Q['inlist']=Q.code.isin(L)
print('件数：本決算',int(H.sum()),' うち元の一覧',int((H&Q.inlist).sum()),' それ以外',int((H&~Q.inlist).sum()),' 銘柄数（それ以外）',Q[~Q.inlist].code.nunique())
print('\n■ 反応を見ない本決算すべて・60営業日のTOPIXとの差（偏りの確認）')
for lo,hi,nm in MCB:
    a=Q[H&(Q.mc>=lo)&(Q.mc<hi)]
    print(f'  {nm:12s} 元の一覧 {a[a.inlist].x60.mean()*100:+5.2f}%（{int(a.inlist.sum())}件）  それ以外 {a[~a.inlist].x60.mean()*100:+5.2f}%（{int((~a.inlist).sum())}件）')
print('\n■ 本決算+5%以上の60営業日の差')
for lo,hi,nm in MCB:
    a=Q[H&(Q.mc>=lo)&(Q.mc<hi)&(Q.ex1>=0.05)]
    print(f'  {nm:12s} 元の一覧 {a[a.inlist].x60.mean()*100:+5.2f}%（{int(a.inlist.sum())}件）  それ以外 {a[~a.inlist].x60.mean()*100:+5.2f}% 中央{a[~a.inlist].x60.median()*100:+5.2f}%（{int((~a.inlist).sum())}件）')
print('\n■ 戦略の形（元の一覧に無い銘柄だけ、コスト片道0.5%）',flush=True)
for lo,hi,nm in MCB:
    ev(f'一覧外・時価総額{nm}',Q[H&~Q.inlist&(Q.ex1>=0.05)&(Q.mc>=lo)&(Q.mc<hi)],cost=0.005)
ev('一覧外・全部の大きさ',Q[H&~Q.inlist&(Q.ex1>=0.05)],cost=0.005)
json.dump(RES,open('ideas_results_earnunbiased.json','w'),ensure_ascii=False)
