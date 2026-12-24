"""指数ごとの年間騰落率 docs/data_kenshokekka/indices.json を作る。
年足：株探（指数の時系列・年足）。市場別などJPX月報にしか無い指数の年末値は下に直書き。
直近値：JPXの指数値ページ（JPX月報の指数）と株探の年足の今年の行。すべて配当を含まない指数の値。"""
import json, re, time, urllib.request, pathlib
ROOT = pathlib.Path(__file__).resolve().parent.parent
def get(u):
    return urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0'}), timeout=30).read().decode('utf-8-sig', 'replace')
# key, 株探コード, 短い名前, 部門, 説明
KB = [
 ('N225','0000','日経平均','全体','東証プライムの代表的な225社。株価の高い会社の影響が大きい。'),
 ('TOPIX','0010','TOPIX','全体','2022年3月までは東証一部の全銘柄、それ以降は段階的に入れ替え。時価総額の大きい会社の影響が大きい。旧東証一部の成績はこれとほぼ同じ。'),
 ('NK400','0040','JPX日経400','全体','利益率などで選んだ400社。2013年8月末が基準で、1年通しの成績は2014年から。'),
 ('LARGE','0018','大型株','会社の大きさ','東証規模別株価指数（大型）。TOPIXの中で時価総額と売買代金が上位の100社。'),
 ('MID','0019','中型株','会社の大きさ','東証規模別株価指数（中型）。大型の次の400社。'),
 ('SMALL','0020','小型株','会社の大きさ','東証規模別株価指数（小型）。TOPIXのうち大型・中型以外。'),
 ('G250','0012','マザーズ→グロース250','新興市場','2023年11月までの名前は東証マザーズ指数。今は東証グロース市場250指数。同じ指数の続き。'),
 ('T2','0011','東証二部','なくなった市場','東証第二部株価指数。2022年4月1日で終了。'),
 ('JQAVG','0100','日経ジャスダック平均','なくなった市場','ジャスダック全体の株価平均（日経）。2022年4月1日で終了。'),
 ('JQ','0102','JASDAQ指数','なくなった市場','JASDAQ INDEX。ジャスダック全体を時価総額で加重。2022年4月1日で終了。'),
 ('JQS','0106','JASDAQスタンダード','なくなった市場','ジャスダックのうちスタンダード区分。2010年10月からの指数。2022年4月1日で終了。'),
 ('JQG','0107','JASDAQグロース','なくなった市場','ジャスダックのうちグロース区分。2010年10月からの指数。2022年4月1日で終了。'),
 ('JQ20','0108','JASDAQ-TOP20','なくなった市場','ジャスダックの代表20社。市場の廃止日2022年4月1日までで区切った。'),
 ('JSTOCK','0101','J-Stock','なくなった市場','ジャスダックの中で大きめの会社を集めた指数。2022年4月1日で終了。'),
 ('REIT','0105','東証REIT','株以外','不動産投資信託（REIT）の指数。'),
]
# JPX月報「3-1 株価指数」の年末値（03_sisu2301 / 03_sisu2512 / 03_sisu2611）
JP = [
 ('PRIME','東証プライム市場指数','プライム','今の市場',{'b2022':1000,2022:973.33,2023:1217.60,2024:1433.29,2025:1755.99},'東証プライム市場の全銘柄。2022年4月1日＝1000。'),
 ('STD','東証スタンダード市場指数','スタンダード','今の市場',{'b2022':1000,2022:995.35,2023:1169.31,2024:1272.07,2025:1538.40},'東証スタンダード市場の全銘柄。2022年4月1日＝1000。'),
 ('GRW','東証グロース市場指数','グロース','今の市場',{'b2022':1000,2022:927.87,2023:891.03,2024:824.57,2025:883.78},'東証グロース市場の全銘柄。2022年4月1日＝1000。'),
 ('P150','JPXプライム150指数','プライム150','全体',{2023:1062.31,2024:1236.57,2025:1450.41},'稼ぐ力などで選んだプライムの150社。2023年に始まった指数で、1年通しの成績は2024年から。'),
 ('INFRA','東証インフラファンド指数','インフラファンド','株以外',{2020:1138.20,2021:1117.22,2022:1159.86,2023:1077.32,2024:637.77,2025:784.56},'太陽光発電などを持つ上場ファンドの指数。2020年に始まり、1年通しの成績は2021年から。'),
]
DEAD = '2022-04-01'
rows = {}
for key, code, name, grp, desc in KB:
    c = {}
    for pg in (1, 2):
        h = get(f'https://kabutan.jp/stock/kabuka?code={code}&ashi=yar&page={pg}')
        for d, x in re.findall(r'<time datetime="([\d-]+)">[^<]*</time></th>\s*((?:<td[^>]*>.*?</td>\s*)+)', h, re.S):
            c.setdefault(int(d[:4]), float(re.sub('<.*?>', ' ', x).split()[3].replace(',', '')))
        time.sleep(1.5)
    assert c, code
    r = {y: c[y] / c[y-1] - 1 for y in sorted(c) if y-1 in c}
    dead = max(c) == 2022
    rows[key] = dict(name=name, full=name, grp=grp, desc=desc, close=c, ret=r, part={2022: '1/4〜4/1'} if dead else {}, dead=dead)
now = {}
for v in json.loads(get('https://www.jpx.co.jp/market/indices/indices_stock_price3.txt')).values():
    for x in (v.values() if isinstance(v, dict) else v): now[x['marketName']] = x['currentPrice']
stamp = get('https://www.jpx.co.jp/market/indices/indices_stock_price3.time.txt').strip()
assert int(stamp[8:]) >= 1530, '取引時間中の値'
Y = int(stamp[:4])
assert abs(float(now['TOPIX (東証株価指数)'].replace(',', '')) - rows['TOPIX']['close'][Y]) < .01, '株探とJPXの日付が違う'
for key, full, name, grp, c, desc in JP:
    b = c.pop('b2022', None); c[Y] = float(now[full].replace(',', ''))
    assert all(y in c for y in range(min(c), Y+1)), f'{full} の年末値が足りない'
    r = {y: c[y] / c[y-1] - 1 for y in sorted(c) if y-1 in c}
    if b: r[2022] = c[2022] / b - 1
    rows[key] = dict(name=name, full=full, grp=grp, desc=desc, close=c, ret=dict(sorted(r.items())), part={2022: '4/1〜12/30'} if b else {}, dead=False)
order = ['N225','TOPIX','NK400','P150','PRIME','STD','GRW','LARGE','MID','SMALL','G250','T2','JQAVG','JQ','JQS','JQG','JQ20','JSTOCK','REIT','INFRA']
for r in rows.values(): r['ret'] = {y: round(v, 5) for y, v in r['ret'].items()}
out = dict(updated=f'{stamp[:4]}-{stamp[4:6]}-{stamp[6:8]}', rows=[dict(k=k, **rows[k]) for k in order])
(ROOT/'docs/data_kenshokekka/indices.json').write_text(json.dumps(out, ensure_ascii=False, separators=(',', ':')), encoding='utf8')
print(out['updated'], len(order))
