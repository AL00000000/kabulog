# -*- coding: utf-8 -*-
"""半導体が強い日の強さ（仮説検証タブ）。
定義（本人と確定・2026-12-18）:
  半導体＝下の18銘柄（AI案を本人了承）。該当日＝日経平均の前日比+2%以上 かつ 18銘柄の前日比の単純平均+3%以上。
  期間 2026-01-01〜2026-12-17。母集団は「日ごとの騰落率ランキング(500億以上)」データ（その日の終値で時価総額500億円以上）。
  プラス割合＝該当日のうち前日比>0%で引けた日の割合（0%ちょうどは含めない）。普段の上がりやすさは差し引かない。
  日経超え割合＝該当日のうち前日比が日経平均の前日比を上回った日の割合。
使い方: python kensho_semiday/build.py  → docs/kensho_semiday.html と docs/tool_semiday.html
      python kensho_semiday/build.py --tool-only → result.json から docs/tool_semiday.html だけ作り直す
"""
import json, glob, os, datetime, html
import requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
B = os.path.join(ROOT, 'docs', 'data_ret500')
OUT = os.path.join(ROOT, 'docs', 'kensho_semiday.html')
TOOL_OUT = os.path.join(ROOT, 'docs', 'tool_semiday.html')
START, END = '2026-01-01', '2026-12-17'
NK_MIN, SEMI_MIN = 2.0, 3.0
SEMI = ['8035', '6857', '6920', '6146', '7735', '6526', '6723', '285A', '4062', '6963',
        '3436', '6323', '7729', '6890', '4063', '6315', '6525', '4186']
# 本人が名前を挙げた銘柄（音声入力の読み替え: 記憶子=キオクシア、変化=デンカ、古川電工=古河電工、藤倉=フジクラ）
ASKED = ['6532', '4588', '278A', '7867', '446A', '285A', '4061', '4004', '6976', '5801', '5803']


def load_panel():
    P, names, sectors = {}, {}, {}
    m = json.load(open(os.path.join(B, 'master.json'), encoding='utf-8'))
    for c, v in m.items():
        names[c], sectors[c] = v[0], v[1]
    for f in sorted(glob.glob(os.path.join(B, 'h', '*.json'))):
        d = os.path.basename(f)[:10]
        if not (START <= d <= END):
            continue
        h = json.load(open(f, encoding='utf-8'))
        P[d] = {r[0]: r[1] for r in h['rows']}
    for f in sorted(glob.glob(os.path.join(B, '20*.json'))):
        d = os.path.basename(f)[:10]
        if not (START <= d <= END):
            continue
        j = json.load(open(f, encoding='utf-8'))
        P[d] = {r['c']: r['chg'] for r in j['rows']}
        for r in j['rows']:
            names.setdefault(r['c'], r['n'])
            sectors.setdefault(r['c'], r.get('s', ''))
    return P, names, sectors


def load_nikkei():
    u = 'https://query1.finance.yahoo.com/v8/finance/chart/%5EN225?period1=1780000000&period2=1797600000&interval=1d'
    j = requests.get(u, headers={'User-Agent': 'Mozilla/5.0'}, timeout=30).json()['chart']['result'][0]
    # Yahooは直近の終値を一時的に null で返すことがある（2026-12-18に12/17がnullになった）→手元に終値を貯めて補う
    cache_f = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'n225_close.json')
    cache = json.load(open(cache_f)) if os.path.exists(cache_f) else {}
    for t, x in zip(j['timestamp'], j['indicators']['quote'][0]['close']):
        d = datetime.datetime.fromtimestamp(t + 9 * 3600, datetime.UTC).strftime('%Y-%m-%d')
        if x:
            cache[d] = x
    json.dump(dict(sorted(cache.items())), open(cache_f, 'w'), indent=0)
    rows = sorted(cache.items())
    return {rows[i][0]: (rows[i][1] / rows[i - 1][1] - 1) * 100 for i in range(1, len(rows))}


def main():
    P, names, sectors = load_panel()
    nk = load_nikkei()
    days = sorted(P)
    miss = [d for d in days if d not in nk]
    assert not miss, miss
    info = []
    for d in days:
        v = [P[d][c] for c in SEMI if P[d].get(c) is not None]
        avg = sum(v) / len(v)
        info.append({'d': d, 'nk': round(nk[d], 2), 'semi': round(avg, 2),
                     'semi_up': sum(x > 0 for x in v), 'semi_n': len(v),
                     'hit': nk[d] >= NK_MIN and avg >= SEMI_MIN})
    S = [x['d'] for x in info if x['hit']]
    codes = set()
    for d in S:
        codes |= {c for c, v in P[d].items() if v is not None}
    rows = []
    for c in codes:
        ch = [(P[d][c], nk[d]) for d in S if P[d].get(c) is not None]
        if not ch:
            continue
        n = len(ch)
        up = sum(x > 0 for x, _ in ch)
        beat = sum(x > k for x, k in ch)
        avg = sum(x for x, _ in ch) / n
        rows.append({'c': c, 'n': names.get(c, c), 's': sectors.get(c, ''), 'k': n,
                     'up': up, 'beat': beat, 'avg': round(avg, 2),
                     'semi': c in SEMI, 'by': {d: P[d].get(c) for d in S}})
    rows.sort(key=lambda r: (-r['up'] / r['k'], -r['beat'] / r['k'], -r['k'], r['c']))
    full = [r for r in rows if r['k'] == len(S)]
    for i, r in enumerate(full):
        r['rank'] = i + 1
    bp = json.load(open(os.path.join(ROOT, 'docs', 'data_personal', 'bottom-up.json'), encoding='utf-8'))
    attn = [(it['code'], it['name']) for it in bp['items'] if it.get('code')]
    data = {'days': S, 'info': info, 'rows': rows, 'nfull': len(full),
            'asked': ASKED, 'attn': attn, 'semi': SEMI,
            'start': START, 'end': END, 'nk_min': NK_MIN, 'semi_min': SEMI_MIN,
            'ndays': len(days)}
    json.dump(data, open(os.path.join(os.path.dirname(__file__), 'result.json'), 'w', encoding='utf-8'),
              ensure_ascii=False)
    tpl = open(os.path.join(os.path.dirname(__file__), 'template.html'), encoding='utf-8').read()
    style = open(os.path.join(os.path.dirname(__file__), 'head_style.txt'), encoding='utf-8').read()
    out = tpl.replace('/*STYLE*/', style).replace('/*DATA*/', json.dumps(data, ensure_ascii=False))
    open(OUT, 'w', encoding='utf-8').write(out)
    write_tool(data)
    print('days', len(S), S)
    print('stocks', len(rows), 'full', len(full))

def write_tool(data):
    """株ログ「ツール」の段の「半導体強気日ランキング・検索」ページ（本人の依頼・2026-12-18）。"""
    here = os.path.dirname(os.path.abspath(__file__))
    tpl = open(os.path.join(here, 'tool_template.html'), encoding='utf-8').read()
    style = open(os.path.join(here, 'head_style.txt'), encoding='utf-8').read()
    keep = {k: data[k] for k in ('days', 'rows', 'nfull', 'start', 'end', 'nk_min', 'semi_min')}
    keep['info'] = [x for x in data['info'] if x['hit']]
    # 数えない日(None)は by から落として軽くする
    keep['rows'] = [dict(r, by={d: v for d, v in r['by'].items() if v is not None}) for r in data['rows']]
    out = tpl.replace('/*STYLE*/', style).replace('/*DATA*/', json.dumps(keep, ensure_ascii=False, separators=(',', ':')))
    open(TOOL_OUT, 'w', encoding='utf-8').write(out)


if __name__ == '__main__':
    import sys
    if '--tool-only' in sys.argv:
        write_tool(json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'result.json'), encoding='utf-8')))
    else:
        main()
