# 運用ルール

- このリポジトリで何かファイルを変更したら、ユーザーから明示的な指示がなくても、その都度 `git add -A && git commit && git push` まで自動で行うこと(確認を挟まなくてよい)。
- コミットメッセージは変更内容が分かる簡潔な英語1行でよい。
- `docs/index.html` にタブ（`class="tab"` の `data-tab`）を新しく足したら、同じコミットで `python3 tab_created.py` を実行し、`docs/data_tabcreated/created.json` に作成日時を記録すること（タブ一覧の「新しい順 → 作成順」が使う）。

# 表・一覧の見せ方（本人の指示・2026-12-24）

本人の言葉（原文ママ）：「右から左まで一覧で見れるっていうのは常に意識してほしくて」「長いけど、確かに説明は必要だろうから、カーソルを当てるとより詳細な説明がつくとか、そういうような UI にしてほしい」
以下はAIが具体化した手順（原文ではない）：
- 表は横スクロールなしで右端の列まで見えるようにする。長い名前は短くし、詳しい説明はカーソルを当てたとき（スマホは押したとき）に出す。
- 公開前に、株ログのタブの中で開いた状態で、右端の列が切れていないかを確かめる。

# 銘柄には時価総額と売買代金を必ず入れる（本人の指示・2026-12-24）

本人の言葉（原文ママ）：「ある銘柄について記載するときは、何も指定しない限りすべて時価総額と売買代金は入れて」
以下はAIが具体化した手順（原文ではない）：
- チャットの返事・メモ・サイトの表やカード・通知文・定時タスクの報告のどれでも、銘柄を挙げるときは時価総額と売買代金を添える。
- 売買代金は、特に理由がなければ直近の1日平均（10日か20日）を使い、何日平均かを書く。数字は取得して入れ、記憶や推測で書かない。取れないときは「不明」と書く。

# 決算資料のアーカイブ（PCのローカル・2026-12-24）
- TDnetの開示（全件のPDF・XBRL）とEDINETの有報などは `C:\Users\yt\kabulog\data_archive\` にある。このリポジトリの外で、中身はここに入れない（公開リポジトリのため）。
- 探すときは `_tools\kessan_index.py` の `find(code=, kind=, date_from=)`。新しい順の dict のリストで、`ファイル` がPDFの絶対パス。
  ```python
  import sys; sys.path.insert(0, r"C:\Users\yt\kabulog\data_archive\_tools")
  import kessan_index as ki
  ki.find(code="7203", kind="決算短信", date_from="2026-11-01")
  ```
- 毎日 6:12 と 23:12 にタスク `\StockAutomation\kessan-archive`（-night）が更新する。ログは `data_archive\更新ログ.txt`。

# アーカイブのタブ（本人の指示・2026-12-30）
本人の言葉（原文ママ）：「一応データとしてクロードには参照してほしいけれども、自分でそのタブを見ることは当分あんまりなさそうなもの」「アーカイブカテゴリーとして、そっちにまとめていって、で、それらの中でまたクロードが勝手に分析して、カテゴライズして、いい感じに整理をしておいてほしい」
以下はAIが決めた整理（原文ではない）：
- 株ログのタブ一覧の「アーカイブ」段（`docs/index.html` の `#archiveTabs`）。NEW は出さない。自動更新のタスクは止めていない（データは増え続ける）。
- 調べ物・分析で関係しそうなら、本人が言わなくても下のデータを読む。

| 小分類 | タブ（data-tab） | データ・ページ |
|---|---|---|
| 需給・注目度の記録 | 信用需給分析（jukyu） | `docs/data_jukyu/analysis.json` |
| | 空売り5日集計（karauri5） | `docs/data_karauri5/analysis.json`・`karauri5.html` |
| | 出来高52週最低（lowvolume） | `docs/data_lowvolume/` |
| | コールセンター混雑（congestion） | `docs/data_congestion/data.json` |
| TOPIX入替 | TOPIX入替（min5） | 別リポジトリ jpx-5min-archive |
| | TOPIX入替確定(推定)（topix） | `docs/data_topix/summary.json`・`topix.html` |
| 銘柄リスト・動向 | 不誠実株（fusei） | `docs/fusei.html`・銘柄メモ `docs/data_memo/` |
| | 宇宙銘柄（uchu） | `docs/data_uchu/analysis.json` |
| | アクティビスト動向（activist） | `docs/data_activist/data.json`（EDINETキー待ちで更新停止中） |
| 過去の統計・まとめ | 上場廃止の理由の内訳（delisted） | `docs/delisted_reasons.html` |
| | 分割後1ヶ月騰落（split） | `docs/data_split/analysis.json` |
| | 投資信託の年率リターン（fundret） | `docs/data_fund/returns.json` |

- GMO板寄せ売買代金（itayose）は 2026-12-30 に本人の指示「もういらない」で記録を止めタブも外した（タスク `\StockAutomation\gmo-itayose` は無効化）。これまでの記録 `docs/data_itayose/` と `itayose.html` は残してある。
