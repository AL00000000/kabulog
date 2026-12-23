import re,sys,json
items=["投資売却による実現利益（△は損失）","ポートフォリオへの投資の公正価値変動","公正価値で評価している子会社の公正価値変動","投資収益総額","受取管理報酬","キャリードインタレスト","経営支援料","収益","営業費用","営業利益（△は損失）"]
kpi=["AUM（運用資産残高）","Fee-Earning AUM","プリンシパル投資のFV","プリンシパル投資の取得原価","ファンド投資のFV","UCAT","経済収益ベース純資産"]
for f in sys.argv[1:]:
    t=open(f).read().split('\n')
    out={}
    for it in items:
        for l in t:
            m=re.match(r'^\s*'+re.escape(it)+r'\s+([△\-\d,]+)\s+([△\-\d,]+)\s*$',l)
            if m: out[it]=[m.group(1),m.group(2)];break
    for k in kpi:
        for i,l in enumerate(t):
            if l.strip().startswith(k):
                s=l if re.search(r'\d+\s+\d+',l) else l+' '+t[i+1]
                out[k]=re.findall(r'(?<![\w（])[△\-]?[\d,]+(?![\w）])',s.split('）')[-1] if '（注' in s else s)[-4:];break
    print(f,json.dumps(out,ensure_ascii=False))
