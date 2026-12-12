"""Stop-takayasu(株探のストップ安一覧の日次保存)と判定結果を突き合わせる"""
import json, glob, pathlib, os

here = pathlib.Path(__file__).parent
det = json.loads((here / "detected.json").read_text())
have = {p.stem for p in (here / "cache").glob("*.json")}
src = r"C:\Users\yt\OneDrive\ドキュメント\VSCodeFolder\Stop-takayasu\docs\data"
tp = fn = fp = 0
miss, extra = [], []
for f in sorted(glob.glob(os.path.join(src, "2026-*.json"))):
    x = json.load(open(f, encoding="utf-8"))
    d = x["date"]
    truth = {s["code"] for s in x["stocks"] if s["group"] == "stop_low" and s["status"] in ("S", "ｹ")}
    truth &= have
    mine = {c for c, s in det.get(d, [])} & have
    if d not in det:
        continue
    tp += len(truth & mine)
    for c in truth - mine:
        miss.append((d, c))
    for c in mine - truth:
        extra.append((d, c))
print("一致", tp, "見逃し", len(miss), "余計", len(extra))
print("見逃し例", miss[:15])
print("余計例", extra[:15])
