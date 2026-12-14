"""手元のページを暗号化して docs/data_{名前}/page.bin に置く(例: python locked_publish.py consensus)。
鍵とパスワードは手元の site_key.json だけにあり、ここには書かない。"""
import gzip
import json
import os
import secrets
import sys
from pathlib import Path

import segno
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

LOCAL = Path.home() / "OneDrive/ドキュメント/VSCodeFolder/Ichioshi-kessan/local/study"
PAGES = {"kensho_pts": LOCAL / "pts_rizaya.html", "consensus": LOCAL.parent / "consensus/page.html"}
name = sys.argv[1]
OUT = Path(__file__).resolve().parent / f"docs/data_{name}/page.bin"
OUT.parent.mkdir(exist_ok=True)
URL = "https://al00000000.github.io/kabulog/kensho_pts.html"

kf = LOCAL / "site_key.json"
if not kf.exists():
    kf.write_text(json.dumps({"key": secrets.token_hex(32), "pw": os.environ["SITE_PW"]}))
conf = json.loads(kf.read_text())
aes = HKDF(hashes.SHA256(), 32, b"kensho_pts", conf["pw"].encode()).derive(bytes.fromhex(conf["key"]))
iv = os.urandom(12)
OUT.write_bytes(iv + AESGCM(aes).encrypt(iv, gzip.compress(PAGES[name].read_bytes(), 9), None))

link = f"{URL}#k={conf['key']}"
(LOCAL / "aikagi.html").write_text(
    "<!DOCTYPE html><html lang=ja><meta charset=utf-8><title>端末の登録</title><body style=\"font:16px/1.8 'Yu Gothic',sans-serif;padding:24px\">"
    "<h2>株ログの🔒タブ：端末の登録(1台につき1回)</h2><p>このPCのブラウザー：<a href=\"" + link + "\">ここを押して登録</a><br>"
    "スマホ：下のQRコードをカメラで読む</p>" + segno.make(link).svg_inline(scale=5) +
    "<p>ホーム画面のアプリなどで登録が引き継がれないときは、タブの入力欄に次の鍵を貼る</p><textarea readonly rows=2 cols=70>" + conf["key"] + "</textarea>"
    "<p>このページとリンクは人に渡さない。</p></body></html>", encoding="utf-8")
print(OUT.stat().st_size, "bytes")
