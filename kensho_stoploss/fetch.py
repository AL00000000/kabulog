"""Yahoo Finance の日足を cache/ に保存する（再取得用。cache/ はgit管理外）。
使い方: python kensho_stoploss/fetch.py
"""
import json, os, subprocess, time
HERE = os.path.dirname(os.path.abspath(__file__))
C = os.path.join(HERE, 'cache'); os.makedirs(C, exist_ok=True)
U = json.load(open(os.path.join(HERE, 'universe.json'), encoding='utf-8'))
LONG = ['2413', '9101', '9104', '9107', '7011', '5803', '2700', '3778', '278A', '186A', '3103', '3350', '8058', '8031', '8001', '8002', '8053']
def get(url, f):
    subprocess.run(['curl', '-s', '--retry', '3', '-A', 'Mozilla/5.0', url, '-o', f]); time.sleep(0.3)
for c in U:
    rng = 'period1=1733900000&period2=1797600000' if c == '285A' else 'range=5y'
    get(f'https://query1.finance.yahoo.com/v8/finance/chart/{c}.T?{rng}&interval=1d&events=div%2Csplit', os.path.join(C, f'{c}.json'))
for c in LONG:
    get(f'https://query1.finance.yahoo.com/v8/finance/chart/{c}.T?period1=1262304000&period2=1797600000&interval=1d', os.path.join(C, f'long_{c}.json'))
