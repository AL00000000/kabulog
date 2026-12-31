// 急落買い系の案で、続けて持った Y年間のうち騰落率が一番高かった期間（後から見た結果）。kensho_kekka.html と kensho_plan.html で共用
// TOPIXあり版（週ごとの値）の、同じ期間の騰落率
const spanRet=(D,w,b)=>w?w[D.wd.indexOf(b.b)]/w[D.wd.indexOf(b.a)]-1:null;
const CRASH=['C2','C1','C2E','C2N','C1N'];
function bestSpan(D,k,Y){
  const a=D.wnav[k],t=D.wnav.TOPIX,wd=D.wd;let b=null,j=0;
  for(let i=0;i<wd.length;i++){if(a[i]==null)continue;
    const e=(+wd[i].slice(0,4)+Y)+wd[i].slice(4);if(e>wd[wd.length-1])break;
    while(j+1<wd.length&&wd[j+1]<=e)j++;
    const r=a[j]/a[i]-1;if(!b||r>b.r)b={r,t:t[j]/t[i]-1,a:wd[i],b:wd[j]}}
  if(!b)return null;
  // 現金は月ごとの平均から。始まりが月の後半・終わりが月の前半なら、その月は数えない
  const m0=b.a.slice(0,7),m1=b.b.slice(0,7),c=D.md.map((m,i)=>[m.slice(0,7),D.mw[k][i]]).filter(([m,w])=>w!=null&&m>=m0&&m<=m1&&!(m===m0&&+b.a.slice(8)>15)&&!(m===m1&&+b.b.slice(8)<=15)).map(q=>Math.max(0,1-q[1]));
  b.cash=c.reduce((p,q)=>p+q,0)/c.length;return b}
