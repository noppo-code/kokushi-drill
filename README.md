# 医学系7分野 国試ドリル（Firebase版）

臨床工学技士国家試験（第16〜36回）医学系7分野の過去問ドリルです。学生はログインして使い、解いた記録はFirebase（Firestore）に保存されます。

- 学生用：`index.html`（スマホのホーム画面に追加すると、アプリのように開けます）
- 先生用：`admin.html`（クラスコードの作成、学生ごとの記録の一覧とCSV保存）

## しくみ

| 置き場所 | 中身 | 見られる人 |
|---|---|---|
| このリポジトリ（GitHub Pages） | アプリ本体、暗号化した問題データ（`data/*.enc`） | だれでも（ただし問題データは鍵がないと読めない） |
| Firestore `config/content` | 問題データの鍵 | クラスコードで登録した学生と先生 |
| Firestore `classCodes/*` | クラスコード | 先生 |
| Firestore `members/*` | 学生の登録（クラスコード・学籍番号・名前・メール） | 本人と先生 |
| Firestore `progress/*` | 学習の記録（問題ごとの結果、日ごとの数、模試） | 本人（書く）・先生（読む） |
| Firestore `summaries/*` | 先生の一覧用のまとめ | 本人（書く）・先生（読む） |

だれが何を読めるかは `firestore.rules` で決めています。

## はじめの設定

1. Firebaseでプロジェクトを作り、Authentication（Google、メール/パスワード）と Firestore（Standard、asia-northeast1）を有効にする
2. ウェブアプリを登録して、表示された `firebaseConfig` を `js/config.js` に入れる
3. `firestore.rules` の `teacher@example.com` を先生のアドレスに書きかえ、Firestore の「ルール」に貼り付けて公開する
4. Authentication の「設定」→「承認済みドメイン」に `noppo-code.github.io` を追加する
5. 設定用リンク（`admin.html#k=…`）を先生のGoogleアカウントで開き、「鍵を登録する」を押す
6. 先生用ページでクラスコードを作り、学生に伝える

## 問題データを更新するとき

問題データは gzip してから AES-256-GCM で暗号化しています（先頭12バイトがIV、最後の16バイトが認証タグ）。`data/content.json` の `kid` は鍵のSHA-256の先頭16桁です。
新しい鍵で暗号化し直したときは、先生用ページで新しい鍵を登録します（古い鍵も残るので、登録と公開の順番はどちらが先でもかまいません）。公開し直すときは `sw.js` の `VERSION` も変えます。

## 使っているもの

- Firebase JavaScript SDK（Apache License 2.0）と fflate（MIT License）を `js/fb.js` にまとめています。ライセンス表示は `js/fb.js.LEGAL.txt` にあります。
- 問題文と正答は臨床工学技士国家試験のものです。解説は書き下ろしです。
