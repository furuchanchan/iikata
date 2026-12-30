# 使い方の細かい所

入れ方と、AI への頼み方は [README](../README.md) にあります。ここでは、端末から直接使う時と、ほかの道具につなぐ時の事を書きます。

## 送る前に止める

メールの送信や下書きの登録の直前に、`gate` を挟みます。標準入力の JSON を、止める物（stops）と知らせる物（notes）に分けて返します。止めるのは「誤り」だけです。

`gate` は AI を使いません。見つけた割合は49%なので、通っても誤りが無いとは言えません。文脈で決まる誤りまで見る時は、送る前に `review` をかけ、人が確かめてください。

```console
$ echo '{"text": "弊社が資料をご覧になりました。", "kind": "mail"}' | kotobazukai gate
{"stops": [{"rule": "B001 自分側の動作に尊敬語", "text": "弊社が資料をご覧になりました", "why": "…"}], "notes": []}
```

`kind` は `mail`（メール）、`form`（問い合わせフォーム）、`dm`（チャット）です。`dm` では、感嘆符と絵文字1つを見逃します。署名と引用は除いて渡してください。

## 直した後に、数字や名前が変わっていないかを見る

```bash
kotobazukai check 直した後.txt --against 直す前.txt
```

AI に書き直させた時に、数字・日時・固有名詞・否定が変わっていないかを比べます。

## ファイルを調べる

```bash
kotobazukai check 文.txt                       # 人が読む形
kotobazukai check --json --fail-on error < 文  # 標準入力から。「誤り」がある時だけ失敗にする
kotobazukai rules                              # ルールの一覧
```

終了コードは、0＝指摘なし、1＝指摘あり、2＝道具の失敗です。読み手が社外か社内かは本文から決めます。違う時は `--audience external` か `--audience internal` を付けてください。

## AI の読みも合わせる

```bash
kotobazukai review 文.txt --ai 'claude -p --safe-mode' --json > findings.json
kotobazukai apply 文.txt --findings findings.json --write
```

`apply --write` は元のファイルを書き換えます。付けなければ、直す所を表示するだけです。

`--ai` には、指示文を標準入力で受け、答えを標準出力に出すコマンドを渡します。`--safe-mode` は、手元の Claude Code の hook や CLAUDE.md を使わずに呼ぶ指定です。付けないと、そこに書いた返信の決まりが混ざり、答えを読めずに終了コード2で終わる事があります。ほかのチャット型の AI を使う時は、`kotobazukai prompt 文.txt` の出力を貼り、答えを `review --answer 答え.json` で渡します。

AI には直した全文ではなく、指摘の一覧を出させます。道具は1件ずつ、元の字が本文にあるか、直しで数字・日時・固有名詞・否定が変わらないかを確かめます。変わると分かった直しは使わず、指摘だけを一覧に残します。

## そのほか

- Claude Code の hook：[examples/claude_code_hook.py](../examples/claude_code_hook.py)
- GitHub Actions：[examples/github-actions/kotobazukai.yml](../examples/github-actions/kotobazukai.yml)
- MCP：`kotobazukai mcp`（標準入出力）。例：`claude mcp add kotobazukai -- kotobazukai mcp`

## 苦手な事の細かい所

- 主語の無い文の、尊敬と謙譲の取り違え。道具だけではほとんど見つけられません。
- 日程の丸投げ、お詫びのすぐ後の感謝結び、文脈で決まる敬語の誤用、強調の「」の付けすぎは、AI の読みを足しても見落とす事があります。
- 日本語に混ざった簡体字と、中国語の正しい表記の見分け。「誤り」とするのは「ご确认ください」のような敬語の形の中だけで、中国語の文や、字の話が載っている文書では、それも「注意」にします。「时间」のように2字以上続く語は、前後に「ご」や「してください」がある時だけ指摘します。
- 社内のチャットか社外への文かを、本文の手がかりだけで決めています。手がかりの無い短い文は、社外への文として見ます。
- 事実の誤りは分かりません。依頼と違う日付が書いてあっても、文だけからは見つけられません。
- 「御社」と「貴社」は、混ざっている時だけ指摘します。書面は「貴社」、会話は「御社」が一般的ですが、どちらかには決めません。
- 言葉そのものを説明する文書（この README など）では、例として挙げた語や「」の多さを指摘してしまいます。`--disable A104` や、行に `kotobazukai-ignore-line` と書く方法で外せます。
- AI の読みは、使うモデルで変わります。AI の指摘はすべて「注意」とし、送信前の点検では止める物に使いません。
- 直しで数字や名前が変わらないかの確かめは、字を比べるだけです。言い換えで意味が変わった時など、すり抜ける事があります。

## ルールを足す

ルールは [rules/](../skills/kotobazukai/scripts/kotobazukai/rules) の TOML です。当たる例（bad）と、当ててはいけない例（good）を必ず書きます。例がそのまま試験になります。

```bash
python3 -m unittest discover -s tests -t .
```

間違った指摘を減らすことを、見つける数より優先しています。文脈で決まる物は正規表現に足さず、[reading/types.toml](../skills/kotobazukai/scripts/kotobazukai/reading/types.toml) に「どんな時に誤りか」と「どんな時は問題ないか」を書いてください。
