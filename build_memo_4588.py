"""オンコリス(4588)の個別ページ docs/memo_4588.html を作る。2026年の日足に治験の開示日の縦線を引く。
開示は株探の開示一覧とPDFを目で読んで選んだもの(自動更新なし)。作り直し: python build_memo_4588.py"""
import datetime as D, json, sys, urllib.request
from pathlib import Path
sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parent
JST = D.timezone(D.timedelta(hours=9))
END = "2026-12-25"
CAP = "1,387億円"          # 株探 2026-12-25
P = "https://kabutan.jp/disclosures/pdf/"
# (開示日, 時刻, 種類 s=進展 r=結果, 内容, PDF)
EV = [
 ("2026-04-30","15:30","r","胃がん・胃食道接合部がんの米国第2相（免疫薬と併用）：5年生存率13%を学会で発表","20260430/140120260427511510/"),
 ("2026-06-03","15:30","s","下部直腸がん・肛門がんの第1b/2a相：治験届を提出","20260603/140120260603560933/"),
 ("2026-06-30","15:30","r","食道がんの米国第1相：結果が医学誌に掲載（評価できた13人全員でがんが見えなくなった）","20260630/140120260630584559/"),
 ("2026-08-27","15:30","r","別の薬OBP-601、進行性核上性麻痺の第2a相：結果が医学誌に掲載","20260827/140120260827526930/"),
 ("2026-10-30","15:30","s","下部直腸がん・肛門がんの第1b/2a相：1人目に投与を開始","20261030/140120261030560997/"),
 ("2026-11-10","08:00","s","喉頭がん・咽頭がんの第2相：治験届を提出","20261110/140120261109570271/"),
 ("2026-12-02","15:30","r","食道がんの米国第1相：2年生存率53%（15人中8人）","20261202/140120261201589966/"),
]
def fetch():
    u = "https://query1.finance.yahoo.com/v8/finance/chart/4588.T?period1=1764500000&period2=1798300000&interval=1d"
    r = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent":"Mozilla/5.0"}), timeout=30))["chart"]["result"][0]
    q = r["indicators"]["quote"][0]
    out = []
    for i, t in enumerate(r["timestamp"]):
        d = D.datetime.fromtimestamp(t, JST).date().isoformat()
        if q["close"][i] is not None and d <= END:
            out.append([d] + [q[k][i] for k in ("open","high","low","close","volume")])
    return out
B = fetch(); ix = {b[0]: i for i, b in enumerate(B)}
pc = lambda a, b: (a / b - 1) * 100
def f(v): return '<span class="na">まだ</span>' if v is None else f'<span class="{"pos" if v>0 else "neg"}">{v:+.1f}%</span>'
rows = ""; evjs = []
for n, (d, tm, k, txt, pdf) in enumerate(EV, 1):
    r = ix[d] + (tm >= "15:30"); c = lambda i: B[i][4]
    aft = [pc(c(r+h), c(r)) if r+h < len(B) else None for h in (5, 20)]
    v = [pc(c(r-1), c(r-6)), pc(c(r), c(r-1)), pc(B[r][1], c(r-1)), pc(c(r), B[r][1])] + aft
    print(d, B[r][0], [None if x is None else round(x, 1) for x in v])
    kind = "進展" if k == "s" else "結果"
    rows += (f'<tr><td class="n"><b class="b {k}">{n}</b></td><td class="l"><span class="num">{int(d[5:7])}/{int(d[8:])} {tm}</span> <small>{kind}</small><br>'
             f'<a href="{P+pdf}" target="_blank" rel="noopener">{txt}</a></td>' + "".join(f'<td class="num">{f(x)}</td>' for x in v[:2])
             + f'<td class="num c">{f(v[2])}</td><td class="num c">{f(v[3])}</td>' + "".join(f'<td class="num">{f(x)}</td>' for x in v[4:]) + "</tr>\n")
    evjs.append({"n": n, "d": d, "k": k, "t": txt})
Y = [b for b in B if b[0] >= "2026"]
base = B[ix[Y[0][0]]-1]; hi = max(Y, key=lambda b: b[4])
to = sum(b[4]*b[5] for b in B[-10:]) / 10 / 1e8
print("前年末", base[0], base[4], "天井", hi[0], hi[4], round(hi[4]/base[4], 2), "末", B[-1][4], round(pc(B[-1][4], hi[4]), 1), "代金10日", round(to, 1))
mv = sorted(abs(pc(B[i][4], B[i-1][4])) for i in range(1, len(B)) if B[i][0] >= "2026")
med = mv[len(mv)//2]
print("1日の値動きの中央値", round(med, 1), "12/23-25", round(pc(B[ix["2026-12-25"]][4], B[ix["2026-12-22"]][4]), 1))
T = (ROOT / "memo_4588_template.html").read_text(encoding="utf-8")
for a, b in {"@@ROWS@@": rows, "@@BARS@@": json.dumps(Y, separators=(",", ":")), "@@EV@@": json.dumps(evjs, ensure_ascii=False),
             "@@CAP@@": CAP, "@@MED@@": f"{med:.1f}", "@@TO@@": f"{to:.1f}億円"}.items(): T = T.replace(a, b)
(ROOT / "docs" / "memo_4588.html").write_text(T, encoding="utf-8", newline="\n")
