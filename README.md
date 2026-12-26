# kotobazukai

> **English**: kotobazukai finds wording errors in Japanese business writing: misused keigo, phrasing that sounds rude to a client, and artifacts that language models leave behind (Simplified Chinese characters, literal translations, leftover Markdown). A small rule-based checker handles what can be decided from the characters alone. An Agent Skill lets your own AI read for context-dependent errors, and every suggested fix is verified one by one so that numbers, dates, names and negations do not change. Python 3.11+, standard library only, MIT.

日本語のビジネス文から、言葉遣いの誤りと、言語モデルが残した日本語の崩れを見つける道具です。取引先へのメール、チャット、お詫び、提案書、日程調整の文を対象にしています。

```console
$ kotobazukai check 文.txt
文.txt:5:2 [誤り] A001 簡体字・日本で使わない漢字「见積」
    理由：日本語の文書では使わない漢字、または中国語の語です。
    直し例：「見積」
文.txt:5:7 [誤り] B001 自分側の動作に尊敬語「弊社の三浦さんがご覧になりました」
    理由：「ご覧になる」「おっしゃる」などは相手を高める言葉で、自分側の動作には使いません。
    直し例：「拝見しました」「申しました」「おります」のような、へりくだる形か普通の形にする
文.txt:6:4 [注意] C102 許しを出す言い方（ご自由に）「ご自由にお使いください」
    理由：「ご自由に」は、こちらが許しを出す側に立つ言い方で、相手によっては突き放して聞こえます。
    問題ない時：店頭の試供品や配布物など、だれでも取ってよいと知らせる掲示
    直し例：「お役立ていただけますと幸いです」のように、お願いの形にする
誤り 2件　注意 1件
```

指摘の強さは2つです。「誤り」は、だれが見ても直す物です。「注意」は場面によって直す物で、どんな時なら問題ないかを必ず添えます。

## 何を見つけるか

| 見つけ方 | 対象 |
|---|---|
| 道具（字の形で決まる物、48のルール） | 日本語に混ざった簡体字、定型句の脱字、閉じていないかぎ括弧、二重敬語、「ご〜してください」、自社の人への敬称、貴社と御社の混在、Markdown の記号・感嘆符・絵文字の残り など |
| あなたの AI の読み（文脈で決まる物、10の型） | 尊敬と謙譲の取り違え、上から目線、相手の負担の決めつけ、社内の事情の持ち出し、お詫びの後の感謝結び、1文に複数の頼み事、日程の丸投げ、決めつけの売り込み、英語の直訳、意味の通らない日本語 |

髙・﨑・濵のような人名の字、中国の会社名・地名・人名、「」の中の引用、URL、コードは指摘しません。

文章の「AIっぽさ」を取る道具ではありません。それには次の公開物があります：[yomiyasu](https://github.com/nanaism/yomiyasu)、[natural-japanese](https://github.com/coji/natural-japanese)、[nihongo](https://github.com/AnIT012/nihongo)、[humanizer-ja](https://github.com/gonta223/humanizer-ja)、[textlint-rule-preset-ai-writing](https://github.com/textlint-ja/textlint-rule-preset-ai-writing)。

## 入れ方

`OWNER` は公開先の名前に替えてください。

```bash
# Agent Skill として（Claude Code など）。道具の本体も一緒に入る
npx skills add OWNER/kotobazukai

# コマンドとして
uv tool install git+https://github.com/OWNER/kotobazukai
```

Python 3.11 以上があれば動き、ほかの部品は要りません。

## 使い方

### 道具だけで調べる

```bash
kotobazukai check 文.txt                       # 人が読む形
kotobazukai check --json --fail-on error < 文  # 標準入力から。「誤り」がある時だけ失敗にする
kotobazukai check 直した後.txt --against 直す前.txt  # 数字・日時・固有名詞・否定が変わっていないかも見る
kotobazukai rules                              # ルールの一覧
```

終了コードは、0＝指摘なし、1＝指摘あり、2＝道具の失敗です。読み手が社外か社内かは本文から決めます。違う時は `--audience external` か `--audience internal` を付けてください。

### AI の読みも合わせる

```bash
kotobazukai review 文.txt --ai 'claude -p' --json > findings.json
kotobazukai apply 文.txt --findings findings.json --write
```

`--ai` には、指示文を標準入力で受け、答えを標準出力に出すコマンドを渡します。ほかのチャット型の AI を使う時は、`kotobazukai prompt 文.txt` の出力を貼り、答えを `review --answer 答え.json` で渡します。

AI には直した全文ではなく、指摘の一覧を出させます。道具は1件ずつ、元の字が本文にあるか、直しで数字・日時・固有名詞・否定が変わらないかを確かめます。変わってしまう直しは使わず、指摘だけを一覧に残します。

### 送信前の点検につなぐ

標準入力の JSON を、止める物（stops）と知らせる物（notes）に分けて返します。AI は使いません。

```console
$ echo '{"text": "弊社が資料をご覧になりました。", "kind": "mail"}' | kotobazukai gate
{"stops": [{"rule": "B001 自分側の動作に尊敬語", "text": "弊社が資料をご覧になりました", "why": "…"}], "notes": []}
```

`kind` は `mail`（メール）、`form`（問い合わせフォーム）、`dm`（チャット）です。`dm` では、感嘆符と絵文字1つを見逃します。署名と引用は除いて渡してください。

### そのほか

- Claude Code の hook：[examples/claude_code_hook.py](examples/claude_code_hook.py)
- GitHub Actions：[examples/github-actions/kotobazukai.yml](examples/github-actions/kotobazukai.yml)
- MCP：`kotobazukai mcp`（標準入出力）。例：`claude mcp add kotobazukai -- kotobazukai mcp`

## 測った結果

測る前に合格の線を決め、作る人に見せていない文で、別の担当が採点しました。文はすべて作り物です。

### 見つける力

ビジネス文120通（誤りを入れた60通に203か所、正しい60通）で、1回ずつ測りました。版は e23de4f です。

| | 入れた誤りを見つけた割合 | 指摘が正しい割合 | 正しい文60通のうち、指摘が付いた数 |
|---|---|---|---|
| 合格の線 | 70%以上 | 90%以上 | 「誤り」が1通まで |
| 道具と AI の読み（Claude Sonnet 5.6） | 77% | 99% | 2通（**届かず**） |
| 道具と AI の読み（Claude Haiku 5.5） | 72% | 97% | 5通 |
| 道具だけ | **51%（届かず）** | 90% | － |
| 比べる相手：Sonnet 5.6 に「おかしい所を挙げて」と頼むだけ | **87%** | 54% | 37通 |
| 比べる相手：Haiku 5.5 に同じ事を頼むだけ | 77% | 24% | 60通 |

- **見つける割合だけなら、AI に頼むだけの方が上です。** そのかわり、頼むだけだと指摘の半分ほど（Haiku 5.5 では4つに3つ）が間違いで、正しい文にも指摘が付きます。AI の読みを足したこの道具は、見落としは増えますが、挙げた指摘はほぼそのまま信じられます。
- 道具だけでは、入れた誤りの半分ほどを見落とします。初めの版 57c4e09 の測りでは55%（186か所のうち103）でした。指摘が0件でも、誤りが無いとは言えません。
- 95%の幅は、見つけた割合の Sonnet 5.6 が72〜82%、Haiku 5.5 が66〜78%です。
- この測りで、正しい文に「誤り」を付けたルールが見つかったので、その後の版で絞りました。簡体字は、2字以上続くと中国語の会社名や地名と見分けられないため指摘しません。その分、道具だけで見つかる割合は、上の数より下がります。

絞った後の版（bc2a2a5）に、正しい文だけの新しい60通を流して間違った指摘が付くかどうかは、測定中です。

### 直す力

**この道具で直すと良くなる、とは言えませんでした。** 24の依頼で、A 素の出力、B 同じモデルに「自然なビジネス日本語に直して」とだけ頼んだ物、C この道具と Skill の手順で直した物を比べました（2026年12月26日）。版を伏せた Claude Opus 5.6 が誤りを数えています。GPT による2つ目の審査は、まだ終わっていません。

| 書いて直したモデル | A の誤り | B の誤り | C の誤り | C が少ない問い／多い問い |
|---|---|---|---|---|
| 全部（24問） | 54 | 58 | 55 | 6／2（p=0.29、差があるとは言えない） |
| Qwen3-4B-Instruct-2507（4bit、手元、8問） | 43 | 44 | 44 | 3／2 |
| Claude Sonnet 5.6（8問） | 3 | 4 | 3 | 1／0 |
| GPT が書き、Claude Sonnet 5.6 が直す（8問） | 8 | 10 | 8 | 2／0 |

- Claude と GPT の素の文には、直す所がほとんどありませんでした。
- 小さい Qwen は、自分の文の誤りを自分では読み取れませんでした。試したのは手元で動く4Bの1つだけなので、Qwen 全体の話ではありません。
- 追加で、Qwen の8問を Claude Sonnet 5.6 に直させました。誤りは A 45、B 27、C 42 で、**ただ「直して」と頼んだ B の方が少なくなりました**（8問中7問、p=0.016）。

崩れの大きい下書きは、力のあるモデルに全体を書き直させてください。この道具は、その後に誤りが残っていないか、数字や名前が変わっていないかを確かめるために使えます。C で数字・人名・会社名が変わった問いは、どちらの比べ方でも0でした。日付の言葉では「本日より」が1か所消えていたので、いまの版は、こうした直しを当てません。

測り方と全部の出力は [bench/](bench/README.md) にあります。

## 苦手な事

- 主語の無い文の、尊敬と謙譲の取り違え。道具だけではほとんど見つけられません。
- 日程の丸投げ、お詫びのすぐ後の感謝結び、文脈で決まる敬語の誤用、強調の「」の付けすぎは、AI の読みを足しても見落とす事があります。
- 「时间」のように、簡体字が2字以上続く語。中国語の会社名や地名と見分けられないので、前後に「ご」や「してください」がある時だけ指摘します。
- 社内のチャットか社外への文かを、本文の手がかりだけで決めています。手がかりの無い短い文は、社外への文として見ます。
- 事実の誤りは分かりません。依頼と違う日付が書いてあっても、文だけからは見つけられません。
- 「御社」と「貴社」は、混ざっている時だけ指摘します。書面は「貴社」、会話は「御社」が一般的ですが、どちらかには決めません。
- 言葉そのものを説明する文書（この README など）では、例として挙げた語や「」の多さを指摘してしまいます。`--disable A104` や、行に `kotobazukai-ignore-line` と書く方法で外せます。
- AI の読みは、使うモデルで変わります。AI の指摘はすべて「注意」とし、送信前の点検では止める物に使いません。

## ルールを足す

ルールは [rules/](skills/kotobazukai/scripts/kotobazukai/rules) の TOML です。当たる例（bad）と、当ててはいけない例（good）を必ず書きます。例がそのまま試験になります。

```bash
python3 -m unittest discover -s tests -t .
```

間違った指摘を減らすことを、見つける数より優先しています。文脈で決まる物は正規表現に足さず、[reading/types.toml](skills/kotobazukai/scripts/kotobazukai/reading/types.toml) に「どんな時に誤りか」と「どんな時は問題ないか」を書いてください。

## 出どころ

保護する所を隠す仕組み、前後を比べる仕組み、敬語のルールの一部は、同じ作者の shoshukan-ja（MIT）から写しました。上に挙げた5つの公開物は、範囲を分けるための参考にしただけで、コードもルールも写していません。

## ライセンス

[MIT](LICENSE)
