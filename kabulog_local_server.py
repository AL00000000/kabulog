# -*- coding: utf-8 -*-
"""株ログの「今の値に更新」ボタンを、GitHub トークン無しでこの PC から動かす受け口(http://127.0.0.1:8853)。
本人の依頼「GitHub 連携の操作そっちでできる限りやって」(2026-12-28)で追加。

公開サイト(GitHub Pages)のページから localhost へ fetch すると Chrome が止めるが、小さな窓で開くのは止めない
(ポケツール置き場の 127.0.0.1:8852 と同じ方式)。そこでボタンはこの受け口を窓で開き、
受け口は attention_now_poll.py --local で現在値を取って push し、結果を window.opener へ postMessage して窓を閉じる。

  GET /now    現在値を取る(前の取得から90秒以内なら取らずに今の値を返す)
  GET /ping   生きているか

ログオン時にタスク \\StockAutomation\\kabulog-local-server(pythonw)で起動する。実行は専用クローン
C:\\Users\\yt\\automation\\kabulog-live の attention_now_poll.py(1分おきのタスクと鍵ファイルで取り合わない)。
"""
import json
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

PORT = 8853
LIVE = Path.home() / "automation" / "kabulog-live"
NOW = LIVE / "docs" / "data_groups" / "attention_now.json"
PY = Path(sys.executable).with_name("python.exe")
BUSY = threading.Lock()

PAGE = """<!DOCTYPE html><html lang="ja"><head><meta charset="utf-8"><title>株ログ 現在値</title>
<style>body{{margin:0;height:100vh;display:flex;align-items:center;justify-content:center;background:#14161b;color:#e8e9ec;
font-family:"Yu Gothic UI",Meiryo,sans-serif;font-size:15px;text-align:center}}small{{color:#9aa0ab}}</style></head>
<body><div>{msg}<br><small>この窓は自動で閉じます</small></div>
<script>try{{window.opener&&window.opener.postMessage({{type:'kabulog-now',ok:{ok},data:{data}}},'*')}}catch(e){{}}
setTimeout(()=>window.close(),{wait})</script></body></html>"""


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def send(self, html):
        b = html.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        path = self.path.split("?")[0].rstrip("/")
        if path == "/ping":
            return self.send(PAGE.format(msg="動いています", ok="true", data="null", wait=800))
        if path != "/now":
            self.send_response(404)
            self.end_headers()
            return
        # 先に「取得中」を出しておき、取れたら結果の script を書き足す(Content-Length を付けず閉じて終わる)
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        head, tail = PAGE.split("<body>")
        self.wfile.write((head.replace("{{", "{").replace("}}", "}") + "<body><div id=m>Yahoo!ファイナンスから現在値を取得中…（30秒〜1分半）</div>").encode("utf-8"))
        self.wfile.flush()
        with BUSY:   # 2回押されたら、前の取得が終わるのを待ってその結果を返す
            r = subprocess.run([str(PY), "attention_now_poll.py", "--local"], cwd=LIVE, capture_output=True,
                               timeout=280, creationflags=0x08000000)
        try:
            data = NOW.read_text(encoding="utf-8")
            json.loads(data)
        except Exception:                                   # noqa: BLE001
            data = "null"
        ok = r.returncode == 0 and data != "null"
        msg = "現在値を取りました" if ok else "取得に失敗しました(ログ: automation\\logs\\attention-now.log)"
        js = ("<script>document.getElementById('m').remove()</script>"
              + "<body>" + tail).format(msg=msg, ok="true" if ok else "false", data=data, wait=1200 if ok else 6000)
        self.wfile.write(js.encode("utf-8"))
        self.close_connection = True

def main():
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()


if __name__ == "__main__":
    main()
