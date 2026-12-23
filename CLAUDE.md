# 運用ルール

- このリポジトリで何かファイルを変更したら、ユーザーから明示的な指示がなくても、その都度 `git add -A && git commit && git push` まで自動で行うこと(確認を挟まなくてよい)。
- コミットメッセージは変更内容が分かる簡潔な英語1行でよい。
- `docs/index.html` にタブ（`class="tab"` の `data-tab`）を新しく足したら、同じコミットで `python3 tab_created.py` を実行し、`docs/data_tabcreated/created.json` に作成日時を記録すること（タブ一覧の「新しい順 → 作成順」が使う）。
