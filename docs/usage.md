# 詳しい使い方

インストールの方法と AI への頼み方は [README](../README.md) にあります。ここでは、ターミナルから直接使う方法と、ほかのツールにつなぐ方法を説明します。

## 送る前に止める

メールの送信や下書きの登録の直前に `gate` を入れます。標準入力で受け取った JSON を点検し、送信を止めるもの（stops）と、知らせるだけのもの（notes）に分けて返します。止めるのは「誤り」だけです。

`gate` は AI を使いません。見つけた割合は49%なので、通っても誤りがないとは言えません。文脈で決まる誤りまで見るときは、送る前に `review` をかけ、人が確かめてください。

```console
$ echo '{"text": "弊社が資料をご覧になりました。", "kind": "mail"}' | kotobazukai gate
{"stops": [{"rule": "B001 自分側の動作に尊敬語", "text": "弊社が資料をご覧になりました", "why": "…"}], "notes": []}
```

`kind` には `mail`（メール）、`form`（問い合わせフォーム）、`dm`（チャット）のどれかを指定します。`dm` では、感嘆符や絵文字があっても指摘しません。ただし、「！！」のように重ねた感嘆符と、2行以上の行頭に付けた絵文字は指摘します。署名と引用は除いてから渡してください。

## 直した後に数字や名前が変わっていないかを調べる

```bash
kotobazukai check 直した後.txt --against 直す前.txt
```

AI に書き直させたときに、数字・日時・固有名詞・否定が変わっていないかを比べます。

## ファイルを点検する

```bash
kotobazukai check 文.txt                       # 人が読む形
kotobazukai check --json --fail-on error < 文  # 標準入力から。「誤り」がある時だけ失敗にする
kotobazukai rules                              # ルールの一覧
```

終了コードは、0が指摘なし、1が指摘あり、2が kotobazukai 自体の失敗です。読み手が社外か社内かは本文から判断します。判断が違うときは `--audience external` か `--audience internal` を付けてください。

## AI の指摘も合わせる

```bash
kotobazukai review 文.txt --ai 'claude -p --safe-mode' --json > findings.json
kotobazukai apply 文.txt --findings findings.json --write
```

`apply --write` は元のファイルを書き換えます。`--write` を付けなければ、直すところを表示するだけです。

`--ai` には、指示文を標準入力で受け取り、答えを標準出力に出すコマンドを指定します。`--safe-mode` は、手元の Claude Code の hook や CLAUDE.md を使わずに呼び出すための指定です。付けないと、hook や CLAUDE.md に書いた返信の決まりが答えに混ざり、答えを読み取れずに終了コード2で終わることがあります。ほかのチャット型の AI を使うときは、`kotobazukai prompt 文.txt` の出力を貼り付け、返ってきた答えを `review --answer 答え.json` で渡します。

AI には、直した全文ではなく指摘の一覧を出させます。kotobazukai は、指摘された語句が本文にあるか、直しても数字・日時・固有名詞・否定が変わらないかを1件ずつ確かめます。変わると分かった直しは使わず、指摘だけを一覧に残します。

## そのほかのつなぎ方

- Claude Code の hook：[examples/claude_code_hook.py](../examples/claude_code_hook.py)
- GitHub Actions：[examples/github-actions/kotobazukai.yml](../examples/github-actions/kotobazukai.yml)
- MCP：`kotobazukai mcp`（標準入出力）。例：`claude mcp add kotobazukai -- kotobazukai mcp`

## 苦手なことの詳細

- 主語のない文では、尊敬語と謙譲語の取り違えを、AI を使わない点検だけではほとんど見つけられません。
- 候補を出さずに相手に日程を決めさせる文、お詫びのすぐ後を感謝で結ぶ文、文脈で決まる敬語の誤用、強調のかぎ括弧の付けすぎは、AI に読ませても見落とすことがあります。
- 日本語に混ざった簡体字と、中国語の正しい表記を見分けるのも苦手です。「誤り」とするのは「ご确认ください」のような敬語の形の中だけで、中国語の文や、漢字の字体を説明している文書では、それも「注意」にします。「时间」のように2字以上続く語は、前後に「ご」や「してください」があるときだけ指摘します。
- 社内のチャットか社外への文かは、本文の手がかりだけで決めています。手がかりのない短い文は、社外への文として扱います。
- 事実の誤りは分かりません。依頼と違う日付が書いてあっても、文面だけでは見つけられません。
- 「御社」と「貴社」は、混ざっているときだけ指摘します。書面は「貴社」、会話は「御社」が一般的ですが、どちらかには決めません。
- 言葉そのものを説明する文書（この README など）では、例として挙げた語や、かぎ括弧の多さを指摘してしまいます。`--disable A104` を付けるか、行に `kotobazukai-ignore-line` と書けば外せます。
- AI の指摘は使うモデルによって変わります。どの指摘も「注意」とし、送信を止める理由には使いません。
- 直しても数字や名前が変わらないかは、文字を比べて確かめているだけです。言い換えで意味が変わったときなど、見逃すことがあります。

## ルールを追加する

ルールは [rules/](../skills/kotobazukai/scripts/kotobazukai/rules) にある TOML です。指摘すべき例（bad）と、指摘してはいけない例（good）を必ず書いてください。書いた例がそのままテストになります。

```bash
python3 -m unittest discover -s tests -t .
```

見つける数を増やすことより、間違った指摘を減らすことを優先しています。文脈で決まる誤りは正規表現のルールに足さず、[reading/types.toml](../skills/kotobazukai/scripts/kotobazukai/reading/types.toml) に「どんなときに誤りか」と「どんなときは問題ないか」を書いてください。
