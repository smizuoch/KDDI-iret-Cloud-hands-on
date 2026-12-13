# 商品一覧のテスト

`42tokyo-handson-team1` で実行します。商品一覧の検索に Google ログインは不要です。

## Python

Docker Desktop でローカル用イメージをビルド済みなら、次のコマンドで全テストを実行できます。アプリを起動したまま、ネットワークと認証情報を使わずに実行できます。

```sh
docker run --rm --network none -v "$PWD:/source:ro" miyage-yokocho-handson-local sh -ec '
  mkdir /tmp/catalog
  cd /tmp/catalog
  cp -R /source/app /source/tests /source/.github /source/Dockerfile /source/env.sample .
  python -m pytest -q -p no:cacheprovider
'
```

ローカルのデータベースをコピーして実行します。DB がないときは初期データから自動生成されます。期待値は配布時の15商品を基準にしています。

- 初期表示は商品登録順で3件。絞り込み後に1ページ3〜100件の上限を適用します。残りが少ない場合は実際の件数だけ表示します。
- 予算は登録価格の上限です。同額も含みます。個包装は指定なし・あり・なしを区別します。
- アレルゲンを選ぶと、選択したいずれかの品目を含む商品と、登録情報が空の商品を除外します。未指定なら空の商品も「未登録」と表示します。
- 商品検索の組み合わせは47予算 × 4ジャンル × 3包装条件 × 8アレルゲン条件 × 5件数です。失敗時は該当条件が表示されます。100件の境界はテスト専用の150商品でも確認します。

## ブラウザ

起動済みのアプリと Node.js、Chrome を使います。以下は macOS の例です。Playwright はリポジトリ外の一時フォルダにインストールします。

```sh
browser_deps=$(mktemp -d)
npm install --prefix "$browser_deps" --no-save playwright@1.52.0
NODE_PATH="$browser_deps/node_modules" \
CHROME_PATH="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" \
node --test tests/browser/catalog.test.cjs
```

接続先の初期値は `http://127.0.0.1:5001` です。`CATALOG_URL` で変更できます。
PC幅とスマホ幅でページ送り、トグル、バー、該当なし、再読み込み、リセットを操作します。初期表示はナビゲーションの開始から、絞り込みは操作開始から、表示対象の画像をデコードして描画フレームを2回待つまでを3秒以内と判定します。

## 400エラーからの復帰

- 洋菓子の2ページ目から不正なURLに移動し、「前のページに戻る」でジャンルとページ番号が復元されることを確認します。
- `/?limit=101` のようなURLを直接開いた場合も「商品一覧に戻る」から初期の3件を表示できます。JavaScriptを無効にした場合も検証します。
- 絞り込み通信が400を返した場合は「直前の一覧に戻る」で最後に成功した条件と商品を復元します。
