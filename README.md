# 国試ドリル（Firebase版）

臨床工学技士国家試験の過去問ドリルです。学生はログインして使い、解いた記録はFirebase（Firestore）に保存されます。ログインとクラスコードの登録は、2つのドリルで共通です。

- 医学系7分野（第16〜36回・1,007問）：`index.html`
- 血液浄化（第16〜37回・325問。出題範囲を「全問／血液浄化のみ／第20回以降／計算なし」で切り替え）：`ketsueki/`
- 先生用：`admin.html`（クラスコードの作成、ドリルごとの学生の記録の一覧とCSV保存、予定表を見られる学生の設定）
- 松井の予定（ゼミ生用）：`schedule/`（下の「予定表」）

学生用のページは、スマホのホーム画面に追加するとアプリのように開けます。

## しくみ

| 置き場所 | 中身 | 見られる人 |
|---|---|---|
| このリポジトリ（GitHub Pages） | アプリ本体、暗号化した問題データ（`data/*.enc`） | だれでも（ただし問題データは鍵がないと読めない） |
| Firestore `config/content` | 問題データの鍵 | クラスコードで登録した学生と先生 |
| Firestore `classCodes/*` | クラスコード | 先生 |
| Firestore `members/*` | 学生の登録（クラスコード・学籍番号・名前・メール） | 本人と先生 |
| Firestore `progress/*` | 学習の記録（問題ごとの結果、日ごとの数、模試） | 本人（書く）・先生（読む） |
| Firestore `summaries/*` | 先生の一覧用のまとめ | 本人（書く）・先生（読む） |
| Firestore `books/ketsueki/progress/*`・`summaries/*` | 血液浄化ドリルの記録と、先生の一覧用のまとめ | 本人（書く）・先生（読む） |

血液浄化ドリルは、問題データに加えて図（`ketsueki/img/**/*.enc`）も1枚ずつ同じ鍵で暗号化しています。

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

ドリルを増やすときは、記録を `books/<ドリル名>/progress/<uid>` と `books/<ドリル名>/summaries/<uid>` に置けば、ルールの変更は要りません。

## 使っているもの

- Firebase JavaScript SDK（Apache License 2.0）と fflate（MIT License）を `js/fb.js` にまとめています。ライセンス表示は `js/fb.js.LEGAL.txt` にあります。
- 問題文と正答は臨床工学技士国家試験のものです。解説は書き下ろしです。

## 予定表（ゼミ生用、`schedule/`）

先生のカレンダーを毎朝読んで、ゼミ生に見せる予定表です。ログインは国試ドリルと同じで、先生用ページで「見られる」にした学生だけが開けます。

| 置き場所 | 中身 | 見られる人 |
|---|---|---|
| `schedule/data.json`（GitHub Pages） | 今週の月曜から5週間分の予定（伏せたあと、暗号化したもの） | だれでも（ただし鍵がないと読めない） |
| `schedule/pubkey.json` | 暗号化に使う公開鍵 | だれでも |
| Firestore `schedule/key` | 開けるための秘密鍵 | 先生と、`scheduleViewers` にいる学生 |
| Firestore `scheduleViewers/*` | 予定表を見られる学生 | 先生（本人は自分の分だけ） |

- サイト（GitHub Pages）は `gh-pages` ブランチから公開しています。`main` と `gh-pages` はいつも同じ内容にそろえ、変更は両方に送ってください（自動更新も両方に送ります）。
- 毎朝5時ごろ、GitHub Actions（`.github/workflows/schedule.yml`）が `schedule/build.py` を動かします。カレンダーは「iCal 形式の非公開URL」から読みます（リポジトリのシークレット `CAL_ICS_URL`）。Actions の画面の「Run workflow」で、すぐに更新することもできます。
- 題名を出すのは、`schedule/rules.json` の `work_words`（授業・実習・会議・学会など）が題名に入っている予定だけです。それ以外は「予定あり」と時間だけになります。題名を出すときも（ ）の中と「〜さん」「〜様」「〜先生」などの名前は消します。非公開にした予定はいつも伏せます。説明・場所・参加者は使いません。
- 仕事の言葉が入っていても必ず伏せたい言葉があれば、シークレット `HIDE_WORDS` にカンマ区切りで入れます（公開リポジトリに名前を書かないため）。
- 載せ方を試すとき：`python3 schedule/build.py --ics 予定.ics --preview`（学生に見える形を表示するだけで、書き込みません）。
- 鍵を作り直すとき（鍵をなくした、見られる人を総入れかえしたいなど）：`python3 schedule/newkey.py --link-file 保存先` で `pubkey.json` を書きかえて公開し、できた設定用リンク（`admin.html#sk=…`）を先生のGoogleアカウントで開いて「予定表の鍵を登録する」を押します。リンクには秘密鍵が入っているので、人に送ったり公開したりしないでください。
