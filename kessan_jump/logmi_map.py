"""ログミーFinanceの企業一覧(/companies?page=N)から 銘柄コード→企業ID の対応を作る(local/logmi/companies.json)。3秒間隔。"""
import json, re, time
from pathlib import Path
import requests
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
OUT = Path(__file__).parent / "local" / "logmi" / "companies.json"
m = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
n, empty = 1, 0
while empty < 2:
    t = requests.get(f"https://finance.logmi.jp/companies?page={n}", headers=H, timeout=30).text
    got = re.findall(r'data-testid="company-link-(\d+)".*?SortTable_company_name__\w+">(.*?)</span><span class="SortTable_security_code__\w+">\(<!-- -->(\w+)<!-- -->\)', t, re.S)
    for cid, name, code in got:
        m[code] = [cid, name]
    empty = 0 if got else empty + 1
    print(n, len(got), len(m), flush=True)
    OUT.write_text(json.dumps(m, ensure_ascii=False), encoding="utf-8")
    n += 1
    time.sleep(3)
