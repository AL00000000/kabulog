# docs/kensho_yearly.html を作る。先に fetch_long.py → analyze.py。固定レポート(自動更新なし)。
import json
from pathlib import Path

HERE = Path(__file__).parent
DOCS = HERE.parent / "docs"
R = json.loads((HERE / "data/result.json").read_text(encoding="utf8"))
css = (DOCS / "kensho_size.html").read_text(encoding="utf8")
css = css[css.index("<style>"):css.index("</style>") + 8]
TOP, BOT = 50, 10

years = []
for y in R["years"]:
    rs = y["rows"]
    st_ = [r for r in rs if r["mode"] == "start"]
    keep = {r["c"] for r in rs[:TOP] + rs[-BOT:] + st_[:TOP] + st_[-BOT:]}
    years.append(dict(year=y["year"], d0=y["d0"], d1=y["d1"], all=y["all"], start=y["start"],
                      rows=[[r["c"], r["name"], r["mkt"].replace("（内国株式）", ""), r["mode"] == "start", r["how"], r["sd"],
                             r["ret"], r["cap0"], r["cap1"], r.get("now"), r.get("y0")] for r in rs if r["c"] in keep],
                      rank_all={r["c"]: i + 1 for i, r in enumerate(rs) if r["c"] in keep},
                      rank_st={r["c"]: i + 1 for i, r in enumerate(st_) if r["c"] in keep},
                      raw=[[r["c"], r["name"], r["ret"], r["cap0"], r["capmax"], r["in"]] for r in y["raw30"]], nraw=y["nraw"]))
last = R["last"]
cur = years[-1]


def pct(x):
    return f'<span class="{"pos" if x > 0 else "neg" if x < 0 else ""}">{x:+.1f}%</span>'


summ = []
for y in reversed(years):
    a = y["rows"][0]
    s = next(r for r in y["rows"] if r[3])
    lab = f'{y["year"]}年' + (f'<br><span class="small">{y["d1"][5:].replace("-", "/")}まで</span>' if y is cur else "")
    summ.append(f'<tr><td>{lab}</td><td class="nm">{s[1]} <span class="small">{s[0]}</span></td><td class="n">{pct(s[6])}</td>'
                f'<td class="nm">{a[1]} <span class="small">{a[0]}・{a[4]}</span></td><td class="n">{pct(a[6])}</td>'
                f'<td class="n">{y["start"]["n"]:,}</td><td class="n">{pct(y["start"]["med"])}</td>'
                f'<td class="n">{y["all"]["n"]:,}</td><td class="n">{pct(y["all"]["med"])}</td></tr>')

JS = """
let Y=D.length-1,M="all",N=30;
const fmt=x=>x>=10000?(x/10000).toFixed(1)+"兆円":x.toLocaleString()+"億円";
const pc=x=>`<span class="${x>0?"pos":x<0?"neg":""}">${x>0?"+":""}${x.toFixed(1)}%</span>`;
function draw(){
  const y=D[Y], st=M==="st", rk=st?y.rank_st:y.rank_all;
  const tot=st?y.start.n:y.all.n;
  let rows=y.rows.filter(r=>rk[r[0]]!==undefined&&(!st||r[3])).sort((a,b)=>rk[a[0]]-rk[b[0]]);
  rows=N>0?rows.filter(r=>rk[r[0]]<=N):rows.filter(r=>rk[r[0]]>tot+N);
  document.querySelector("#tbl tbody").innerHTML=rows.map(r=>`<tr><td class="r">${rk[r[0]]}</td><td class="nm">${r[1]} <span class="small">${r[0]}・${r[2]}</span></td><td class="n">${pc(r[6])}</td><td class="n"><span class="how${r[3]?"":" x"}">${r[4]}</span> ${r[5].slice(5).replace("-","/")}</td><td class="n">${fmt(r[7])}</td><td class="n">${r[10]?fmt(r[10][1])+(r[10][0]>y.d0?`<br><span class="small">${r[10][0].slice(5).replace("-","/")}上場</span>`:""):"—"}</td><td class="n">${r[10]?pc(r[10][2]):"—"}</td><td class="n">${fmt(r[8])}</td><td class="n">${r[9]==null?"—":pc(r[9])}</td></tr>`).join("");
  document.getElementById("nowd").textContent=y.d1===LAST?"（今年は同じ）":"（"+LAST.slice(0,4)+"/"+LAST.slice(5).replace("-","/")+"終値）";
  const s=st?y.start:y.all;
  document.getElementById("meta").textContent=`${y.year}年：${y.d0.replaceAll("-","/")}終値 → ${y.d1.replaceAll("-","/")}終値。対象${s.n.toLocaleString()}銘柄、中央値${s.med>0?"+":""}${s.med.toFixed(1)}%、上昇した割合${s.up}%。`;
  document.querySelectorAll("#yrs button").forEach((b,i)=>b.setAttribute("aria-pressed",i===Y));
  const ex=document.getElementById("excl");
  if(N<0){ex.hidden=true;return}
  ex.hidden=false;
  const top=y.raw.slice(0,N), out=top.filter(r=>st?r[5]!=="start":r[5]===null);
  const li=out.map(r=>`<li>${top.indexOf(r)+1}位 ${r[1]} <span class="small">${r[0]}</span> ${pc(r[2])} <span class="small">起点${fmt(r[3])}・年内最大${fmt(r[4])}${r[5]==="cross"?"・途中到達として上の表の対象":""}</span></li>`).join("");
  ex.innerHTML=`<strong>時価総額のせいで省かれた銘柄：上位${N}位のうち ${out.length}銘柄。</strong>時価総額で絞らずに${y.nraw.toLocaleString()}銘柄で順位をつけた場合の上位${N}位のうち、${st?"年初の時価総額が500億円未満だった":"年内に一度も500億円に届かなかった"}ため、この表に入っていない銘柄の数です（騰落率は前年末の終値から、年内上場は上場初日の終値から）。`+`<br><span class="small">参考：${LAST.slice(5).replace("-","/")}終値で売買のある上場${CUR.n.toLocaleString()}銘柄のうち、時価総額500億円以上は<strong>${CUR.ge.toLocaleString()} / ${CUR.n.toLocaleString()}銘柄（${(CUR.ge/CUR.n*100).toFixed(1)}%）</strong>、500億円未満は<strong>${CUR.lt.toLocaleString()} / ${CUR.n.toLocaleString()}銘柄（${(CUR.lt/CUR.n*100).toFixed(1)}%）</strong>です（現時点の値で、その年の割合ではありません。株価が取れない${CUR.nodata}銘柄は含まず）。</span>`+(out.length?`<details><summary>${out.length}銘柄を見る</summary><ul class="xl">${li}</ul></details>`:"");
}
const yb=document.getElementById("yrs");
D.forEach((y,i)=>{const b=document.createElement("button");b.textContent=y.year;b.onclick=()=>{Y=i;draw()};yb.appendChild(b)});
document.querySelectorAll("#mode button").forEach(b=>b.onclick=()=>{M=b.dataset.m;document.querySelectorAll("#mode button").forEach(x=>x.setAttribute("aria-pressed",x===b));draw()});
document.querySelectorAll("#topn button").forEach(b=>b.onclick=()=>{N=+b.dataset.n;document.querySelectorAll("#topn button").forEach(x=>x.setAttribute("aria-pressed",x===b));draw()});
draw();
"""

STYLE = """<style>
.ctl{display:flex;flex-wrap:wrap;gap:6px;margin:12px 0 6px}
.ctl button{font:inherit;font-size:13px;font-family:"IBM Plex Mono",monospace;padding:5px 10px;border:1px solid var(--line);background:var(--surface);color:var(--ink-2);border-radius:2px;cursor:pointer}
.ctl button[aria-pressed="true"]{background:var(--ink);color:var(--bg);border-color:var(--ink)}
.ctl .lbl{font-size:12px;color:var(--ink-3);align-self:center;min-width:3.5em}
td.r{font-family:"IBM Plex Mono",monospace;color:var(--ink-3)}
td.nm{text-align:left;white-space:normal;min-width:170px}
.how{font-size:11px;padding:1px 6px;border-radius:2px;border:1px solid var(--line);color:var(--ink-3);font-family:"Zen Kaku Gothic New",sans-serif}
.how.x{color:var(--brass);border-color:var(--brass)}
#tbl td:first-child,#tbl th:first-child{min-width:0}
ul.xl{margin:6px 0 0;padding-left:0;list-style:none}
#excl{margin-top:0}
ul.xl li{margin:2px 0;font-size:12.5px}
details summary{cursor:pointer;color:var(--brass);font-size:12.5px}
</style>"""

html = f'''<!doctype html>
<html lang="ja"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>時価総額500億円以上の年間騰落率ランキング（2002〜2026年）</title>
{css}
{STYLE}
</head><body><div class="wrap">
<header class="top">
  <div class="eyebrow">ランキング / 時価総額500億円以上</div>
  <h1>時価総額500億円以上の年間騰落率ランキング（2002〜2026年）</h1>
  <p class="sub">内国株のうち時価総額500億円以上の銘柄だけで、暦年ごとの騰落率を順位づけしました。年の途中で500億円に届いた銘柄は<strong>届いた日の終値から</strong>年末までを測ります。2026年は{last.replace("-", "/")}までです。</p>
</header>

<div class="note"><strong>依頼（原文ママ）。</strong>「時価総額500億以上の株に限り、今年からできるだけ過去に遡って1年間の騰落率を1年ごとにランキング作ってほしい。500億未満の会社は除外してほしい。できれば500億以上になってからの騰落率っていう感じで調べられると嬉しい。」「トップ10とかは最低欲しいかな。」<br>
<strong>AIの解釈。</strong>「500億以上になってから」を、前年末に500億円未満だった銘柄は年内で初めて終値ベースの時価総額が500億円以上になった日を起点にする、と読みました。年初から500億円以上の銘柄だけに絞る表示にも切り替えられます。到達後に500億円を割っても対象から外していません。</div>

<section>
  <h2><span class="n">01</span>ランキング</h2>
  <div class="ctl" id="yrs"><span class="lbl">年</span></div>
  <div class="ctl" id="mode"><span class="lbl">対象</span><button data-m="all" aria-pressed="true">途中で500億到達も含む</button><button data-m="st" aria-pressed="false">年初から500億以上のみ</button></div>
  <div class="ctl" id="topn"><span class="lbl">表示</span><button data-n="10" aria-pressed="false">上位10</button><button data-n="30" aria-pressed="true">上位30</button><button data-n="50" aria-pressed="false">上位50</button><button data-n="-10" aria-pressed="false">下位10</button></div>
  <p class="small" id="meta"></p>
  <div class="scroll"><table id="tbl"><thead><tr><th>順位</th><th style="text-align:left">銘柄</th><th>騰落率</th><th>起点</th><th>起点の時価総額</th><th>年初の時価総額<br><span class="small">途中から対象の銘柄</span></th><th>年初からの騰落率<br><span class="small">途中から対象の銘柄</span></th><th>年末の時価総額</th><th>年末→現在<br><span id="nowd"></span></th></tr></thead><tbody></tbody></table></div>
  <div class="note" id="excl"></div>
  <p class="small"><span class="how">年初</span> 前年最終営業日の終値から ／ <span class="how x">途中で到達</span> <span class="how x">上場後に到達</span> <span class="how x">上場日</span> その日の終値から（上場日は初値ではなく初日の終値。持株会社化などで新コードになった日も「上場日」になります）。「年初の時価総額」「年初からの騰落率」は年の途中で対象に入った銘柄だけに出し、前年最終営業日の終値（年内に上場した銘柄は上場初日の終値）を起点にします。年初から対象の銘柄は左の列と同じなので「—」です。「年末→現在」はその年の年末終値から{last.replace("-", "/")}終値までの株価の騰落率です（分割調整済み・配当含まず）。株価で測っているので、その後の増資・自社株買いによる時価総額の増減は含みません。今年の行は年末＝現在なので「—」です。銘柄名と市場区分は現在のものです。時価総額は概算です（下の「条件と限界」参照）。</p>
</section>

<section>
  <h2><span class="n">02</span>各年の1位と中央値</h2>
  <div class="scroll"><table><thead><tr><th>年</th><th style="text-align:left">1位（年初から500億以上）</th><th>騰落率</th><th style="text-align:left">1位（途中到達も含む）</th><th>騰落率</th><th>銘柄数</th><th>中央値</th><th>銘柄数<br>途中到達込み</th><th>中央値<br>途中到達込み</th></tr></thead><tbody>{"".join(summ)}</tbody></table></div>
</section>

<section>
  <h2><span class="n">03</span>条件と限界</h2>
  <ul>
    <li><strong>時価総額は概算：</strong>各日の分割調整済み終値 × その時点の発行済株式数（自己株式を含む）です。株式数はYahooの決算期末ごとの値（分割調整済み）で、<strong>取れるのは多くの銘柄で2023年3月期末以降だけ</strong>です。それより前は取れる最も古い株式数で代用しているため、その後に増資した会社は昔の時価総額が過大に、自社株買いで株数を減らした会社は過小になります。2022年以前は500億円の線の内外を取り違えている銘柄がありえます。</li>
    <li><strong>上場廃止した銘柄は入っていません（生存者バイアス）：</strong>銘柄リストは2026年の東証上場銘柄一覧です。TOBや経営破綻で廃止された会社はどの年にも出てきません。特に下位と中央値は実際より良く見え、古い年ほど抜けが多くなります。</li>
    <li><strong>騰落率：</strong>Yahoo Financeの分割調整済み終値。配当は含みません。日足に残る未調整の分割・併合は株ログ共通の補正（前日比3倍超の段差を整数比で調整）をかけています。</li>
    <li><strong>年末に売買のない銘柄は除外：</strong>年最終営業日の前5営業日以内に終値がない銘柄（売買停止など）は、その年から外しています。</li>
    <li><strong>遡れる範囲：</strong>Yahooの日足は約1,000銘柄が2001年1月始まりで、2001年はそれらの年初が取れません。ランキングは2002年（2001年末の終値起点）からです。</li>
    <li><strong>途中到達の起点：</strong>500億円を超えた日は上昇の途中であることが多く、年初から測る場合とは性質が違います。両者を同じ表で比べるときは注意してください。</li>
  </ul>
</section>
<footer>
  データ: 株価 Yahoo Finance ／ 発行済株式数 Yahoo Finance（多くは2023年3月期末〜）・株探（2026年11月） ／ 銘柄一覧 JPX東証上場銘柄一覧<br>
  {last}時点の固定レポートで、自動更新はしません。スクリプトは kabutan-ranking/kensho_yearly/ にあります。
</footer>
</div>
<script>
const LAST="{last}";
const CUR={json.dumps(R["cur"])};
const D={json.dumps(years, ensure_ascii=False, separators=(",", ":"))};
{JS}
</script></body></html>'''
(DOCS / "kensho_yearly.html").write_text(html, encoding="utf8")
print("written", len(html))
