// 指数ごとの1年の騰落率（本人の指示 2026-12-24）。データ：data_kenshokekka/indices.json（生成 kensho_kekka/indices_export.py）
(()=>{
  const PER=[['2012〜2026年',2012,2026],['2000〜2011年',2000,2011],['1986〜1999年',1986,1999]];
  const P=x=>x==null?'':(x>=0?'+':'')+Math.round(x*100)+'%', E=s=>s.replace(/"/g,'&quot;');
  // 株探のチャートページへのリンク（本人の指示 2026-12-25）。コードは kensho_kekka/indices_export.py の KB と同じ。JPXの月報から取った指数（プライム・スタンダード・グロース・プライム150・インフラ）は株探にページがないので付けない
  const KBC={N225:'0000',TOPIX:'0010',NK400:'0040',LARGE:'0018',MID:'0019',SMALL:'0020',G250:'0012',T2:'0011',JQAVG:'0100',JQ:'0102',JQS:'0106',JQG:'0107',JQ20:'0108',JSTOCK:'0101',REIT:'0105'};
  let X=null,per=0,sort=null,dir=-1;
  const band=()=>innerWidth<620?0:innerWidth<960?1:2;
  function draw(){
    const el=document.getElementById('ixtbl');if(!el||!X)return;
    const [,a,b]=PER[per],Y=[];for(let y=a;y<=b;y++)Y.push(y);
    const now=+X.updated.slice(0,4),md=X.updated.slice(5).replace(/^0/,'').replace(/-0?/,'/');
    const rows=X.rows.filter(r=>Y.some(y=>r.ret[y]!=null));
    // 期間の合計：その期間で1年通しの成績がある年（と、途中で始まった・終わった年の分）をかけ合わせる
    const tot=r=>{const ys=Y.filter(y=>r.ret[y]!=null);return{r:ys.reduce((m,y)=>m*(1+r.ret[y]),1)-1,f:ys[0],l:ys[ys.length-1]}};
    const val=(r,k)=>k==='tot'?tot(r).r:r.part[k]?null:r.ret[k];
    // その年の1〜3位。1年通しでない成績は順位に入れない
    const rk={};Y.forEach(y=>rows.filter(r=>val(r,y)!=null).sort((p,q)=>q.ret[y]-p.ret[y]).forEach((r,i)=>rk[y+r.k]=i+1));
    const n=innerWidth<620?5:innerWidth<960?8:99,parts=[];for(let i=0;i<Y.length;i+=n)parts.push(Y.slice(i,i+n));
    const ar=k=>sort===k?(dir<0?' ▾':' ▴'):'';
    const line=(r,ys,last)=>{const t=tot(r);return`<tr><td class="l">${KBC[r.k]?`<a class="nm ix kbl" href="https://kabutan.jp/stock/chart?code=${KBC[r.k]}" target="_blank" rel="noopener" data-tip="${E(`<b>${r.full}</b><br>${r.desc}<br><span class=small>押すと株探のチャートが開く</span>`)}">${r.name}</a>`:`<span class="nm ix" tabindex="0" data-tip="${E(`<b>${r.full}</b><br>${r.desc}`)}">${r.name}</span>`}</td>`+ys.map(y=>{const v=r.ret[y],k=rk[y+r.k];
      if(v==null)return`<td class="${y===now?'part':''}"><span class="small">—</span></td>`;
      return`<td class="${k<=3?'g'+k:''} ${y===now?'part':''}" title="${r.part[y]?r.part[y]+'だけの成績（順位に入れない）':k+'位（'+Object.keys(rk).filter(q=>q.startsWith(y)).length+'指数中）'}"><span class="v" style="${v<0?'color:var(--neg)':''}">${P(v)}${r.part[y]?'*':''}</span></td>`}).join('')+
      (last?`<td class="dv"><span class="v"><b>${P(t.r)}</b></span>${t.f>a||t.l<b?`<span class="c">${t.f>a?t.f+'年〜':''}${t.l<b?'〜'+(r.dead?'2022/4':t.l+'年'):''}</span>`:''}</td>`:'')+'</tr>'};
    el.innerHTML=`<div style="margin:6px 0;font-size:13px">${PER.map((p,i)=>`<button type="button" data-p="${i}" aria-pressed="${i===per}" style="margin-right:6px;${i===per?'font-weight:700;outline:2px solid var(--brass)':''}">${p[0]}</button>`).join('')}</div>`+
      parts.map((ys,i)=>{const last=i===parts.length-1;let t=`<table class="t fit"><tr><th class="l" data-s="" style="cursor:pointer">指数</th>${ys.map(y=>`<th data-s="${y}" style="cursor:pointer" class="${y===now?'part':''}">${y}${y===now?'※<wbr>途中':''}${ar(''+y)}</th>`).join('')}${last?`<th class="dv" data-s="tot" style="cursor:pointer">通算${ar('tot')}</th>`:''}</tr>`;
        if(sort)rows.slice().sort((p,q)=>{const x=val(p,sort),z=val(q,sort);return x==null?(z==null?0:1):z==null?-1:dir<0?z-x:x-z}).forEach(r=>t+=line(r,ys,last));
        else[...new Set(rows.map(r=>r.grp))].forEach(g=>{t+=`<tr class="grp"><td colspan="${ys.length+(last?2:1)}">${g}</td></tr>`;rows.filter(r=>r.grp===g).forEach(r=>t+=line(r,ys,last))});
        return t+'</table>'}).join('')+
      `<p class="small">金色＝その年の1〜3位（1年通しの成績がある指数の中で）。<b>*</b>＝1年通しではない（プライム・スタンダード・グロースは2022年4月1日に始まり、東証二部・ジャスダックは同じ日に終わった）。※${now}年は${X.updated.slice(0,4)}年${md}まで。「—」はその指数がまだ無い、または終わった年。途中から始まる指数の「通算」は期間が違うので、そのまま比べられない。年の見出しを押すと並べ替え、「指数」を押すと元の並びに戻る。<br>
      <b>配当は入っていない</b>。「バックテスト・結果論ベース」の表の日経平均・TOPIXとは少し違う年がある（あちらは2012年だけ1月4日の終値から数え、TOPIXは連動ETF・1306の株価を使い、2026年は12月22日まで）。旧東証一部だけの指数はTOPIXで見る（2022年3月まではTOPIX＝東証一部の全銘柄）。業種別の指数、大阪のヘラクレス指数は入れていない。出典：株探の指数の年足、JPXの月報と指数値。</p>`;
    el.querySelectorAll('button[data-p]').forEach(q=>q.onclick=()=>{per=+q.dataset.p;sort=null;draw()});
    el.querySelectorAll('th[data-s]').forEach(q=>q.onclick=()=>{const k=q.dataset.s||null;if(k&&sort===k)dir=-dir;else{sort=k;dir=-1}draw()});
  }
  window.drawIndices=()=>fetch('./data_kenshokekka/indices.json',{cache:'no-store'}).then(r=>r.json()).then(j=>{X=j;draw();let b0=band();addEventListener('resize',()=>{if(b0!==band()){b0=band();draw()}})}).catch(()=>{const e=document.getElementById('ixtbl');if(e)e.textContent='指数のデータを読み込めませんでした。'});
})();
