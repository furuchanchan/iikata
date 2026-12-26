# kotobazukai

> **English**: kotobazukai checks Japanese business messages before you send them. It points out misused keigo, wording that sounds rude to a client, and artifacts that language models leave behind (Simplified Chinese characters, literal translations, leftover Markdown), with a reason and a suggested fix. A small rule-based checker runs offline. An Agent Skill lets your own AI read for context-dependent errors. Each suggested fix is checked, and fixes detected as changing numbers, dates, names or negations are not applied. Python 3.11+, standard library only, MIT.

AI が書いた日本語のビジネス文を、送る前に点検する道具です。敬語の誤り、相手に失礼な言い方、簡体字や直訳調などの崩れを、理由と直し例つきで挙げます。

```console
$ kotobazukai check 文.txt
文.txt:5:5 [誤り] A001 敬語の形に混ざった簡体字「确认」
    理由：「ご〜ください」「ご〜いたします」のような日本語の敬語の中に、日本で使わない漢字が入っています。
    直し例：「確認」
文.txt:5:15 [誤り] B001 自分側の動作に尊敬語「弊社の三浦がご覧になりました」
    理由：「ご覧になる」「おっしゃる」などは相手を高める言葉で、自分側の動作には使いません。
    直し例：「拝見しました」「申しました」「おります」のような、へりくだる形か普通の形にする
文.txt:6:4 [注意] C102 許しを出す言い方（ご自由に）「ご自由にお使いください」
    理由：「ご自由に」は、こちらが許しを出す側に立つ言い方で、相手によっては突き放して聞こえます。
    問題ない時：店頭の試供品や配布物など、だれでも取ってよいと知らせる掲示
    直し例：「お役立ていただけますと幸いです」のように、お願いの形にする
誤り 2件　注意 1件
```

- **向いている使い方**：メールやチャットを送る前に、間違いの少ない指摘で点検する。Claude Sonnet 5.6 の読みを足す `review` では、指摘の99%が正しい物でした。同じ AI に「おかしい所を挙げて」と頼むだけだと54%です。
- **向いていない使い方**：見落としを一番少なくしたい時。`review` が見つけた割合は76%で、頼むだけの87%に負けます。AI を使わない `check` と `gate` は49%です。
- **文章を良くする道具ではありません。** 直した後の誤りの数を比べても、差は出ませんでした。崩れの大きい下書きでは、Claude Sonnet 5.6 に「直して」と頼む方が良い結果でした（8問中7問）。

数はどれも、作り物の文で測った物です。実際のメールで見つけた割合は、まだ測っていません（[測った結果](#測った結果)）。

## 何を見つけるか

| 見つけ方 | 対象 |
|---|---|
| 道具（字の形で決まる物、50のルール） | 敬語に混ざった簡体字、定型句の脱字、閉じていないかぎ括弧、二重敬語、「ご〜してください」、自社の人への敬称、貴社と御社の混在、Markdown の記号・感嘆符・絵文字の残り など |
| あなたの AI の読み（文脈で決まる物、10の型） | 尊敬と謙譲の取り違え、上から目線、相手の負担の決めつけ、社内の事情の持ち出し、お詫びの後の感謝結び、1文に複数の頼み事、日程の丸投げ、決めつけの売り込み、英語の直訳、意味の通らない日本語 |

髙・﨑・濵のような人名の字、「」の中の引用、URL、コードは指摘しません。中国の会社名・地名・人名も、それと分かる物は指摘しません。見分けられない時は「注意」にとどめ、自動では直しません。

## 本文がどこへ送られるか

- `check`・`gate`・`rules`・`apply` は手元だけで動き、本文を外へ送りません。本文を外へ出せない時は、`check` か `gate` を端末から直接使ってください。
- Agent Skill と `mcp` でも、道具の処理は手元で終わります。ただし、呼び出した AI（Claude Code など）は本文を読みます。
- `review` は、`--ai` に書いたコマンドへ、指示文と本文を渡します。その先での保存や学習への利用は、お使いの AI の契約に従います。

| 1通（平均256字）あたり | 時間 |
|---|---|
| `check` | 0.1秒 |
| `review`（Claude Sonnet 5.6） | 2.7〜3.7秒 |
| `review`（Claude Haiku 5.5） | 4.5〜6.0秒 |

`review` が AI に渡す文は、本文を入れて約3,300字です。

## 入れ方

```bash
# Agent Skill として（Claude Code など）。道具の本体も一緒に入る
npx skills add furuchanchan/kotobazukai

# コマンドとして
uv tool install git+https://github.com/furuchanchan/kotobazukai@v0.1.0
```

Skill を入れた後は、「このメールを送る前に kotobazukai で点検して」のように頼みます。

Python 3.11 以上があれば動き、ほかの部品は要りません。

## 使い方

### 送る前に止める

メールの送信や下書きの登録の直前に、`gate` を挟みます。標準入力の JSON を、止める物（stops）と知らせる物（notes）に分けて返します。止めるのは「誤り」だけです。

`gate` は AI を使いません。見つけた割合は49%なので、通っても誤りが無いとは言えません。文脈で決まる誤りまで見る時は、送る前に `review` をかけ、人が確かめてください。

```console
$ echo '{"text": "弊社が資料をご覧になりました。", "kind": "mail"}' | kotobazukai gate
{"stops": [{"rule": "B001 自分側の動作に尊敬語", "text": "弊社が資料をご覧になりました", "why": "…"}], "notes": []}
```

`kind` は `mail`（メール）、`form`（問い合わせフォーム）、`dm`（チャット）です。`dm` では、感嘆符と絵文字1つを見逃します。署名と引用は除いて渡してください。

### 直した後に、数字や名前が変わっていないかを見る

```bash
kotobazukai check 直した後.txt --against 直す前.txt
```

AI に書き直させた時に、数字・日時・固有名詞・否定が変わっていないかを比べます。

### ファイルを調べる

```bash
kotobazukai check 文.txt                       # 人が読む形
kotobazukai check --json --fail-on error < 文  # 標準入力から。「誤り」がある時だけ失敗にする
kotobazukai rules                              # ルールの一覧
```

終了コードは、0＝指摘なし、1＝指摘あり、2＝道具の失敗です。読み手が社外か社内かは本文から決めます。違う時は `--audience external` か `--audience internal` を付けてください。

### AI の読みも合わせる

```bash
kotobazukai review 文.txt --ai 'claude -p' --json > findings.json
kotobazukai apply 文.txt --findings findings.json --write
```

`apply --write` は元のファイルを書き換えます。付けなければ、直す所を表示するだけです。

`--ai` には、指示文を標準入力で受け、答えを標準出力に出すコマンドを渡します。ほかのチャット型の AI を使う時は、`kotobazukai prompt 文.txt` の出力を貼り、答えを `review --answer 答え.json` で渡します。

AI には直した全文ではなく、指摘の一覧を出させます。道具は1件ずつ、元の字が本文にあるか、直しで数字・日時・固有名詞・否定が変わらないかを確かめます。変わると分かった直しは使わず、指摘だけを一覧に残します。

### そのほか

- Claude Code の hook：[examples/claude_code_hook.py](examples/claude_code_hook.py)
- GitHub Actions：[examples/github-actions/kotobazukai.yml](examples/github-actions/kotobazukai.yml)
- MCP：`kotobazukai mcp`（標準入出力）。例：`claude mcp add kotobazukai -- kotobazukai mcp`

## 測った結果

v0.1.0 の数です。文はすべて作り物で、合格の線は測る前に決めました。

### 見つける力と、間違った指摘

ビジネス文120通（誤りを入れた60通に203か所、正しい60通）で測りました。誤りは17の型を11〜12か所ずつ、この道具を知らない Claude Opus に入れさせました。どれもこの道具が対象にしている型なので、対象の外の誤りを見つける力は分かりません。

| | 入れた誤りを見つけた割合 | 指摘が正しい割合 | 正しい60通のうち「誤り」と断定 | 正しい60通のうち「注意」だけ |
|---|---|---|---|---|
| 合格の線 | 70%以上 | 90%以上 | 1通まで | なし |
| 道具と Claude Sonnet 5.6 の読み | 76% | 99% | 0通 | 2通 |
| 道具と Claude Haiku 5.5 の読み | **69%（届かず）** | 98% | 0通 | 3通 |
| 道具だけ | **49%（届かず）** | 91% | 0通 | 6通 |

比べる相手は、同じ AI に「おかしい所を挙げて」と頼むだけの形です。強さの区別は無いので、正しい文に指摘が付いた通数だけを数えました。

| | 入れた誤りを見つけた割合 | 指摘が正しい割合 | 正しい60通のうち、指摘が付いた数 |
|---|---|---|---|
| Claude Sonnet 5.6 に頼むだけ | **87%** | 54% | 37通 |
| Claude Haiku 5.5 に頼むだけ | **77%** | 24% | 60通 |

- 見つける割合だけなら、頼むだけの方が上です。そのかわり、Sonnet 5.6 で指摘の半分ほど、Haiku 5.5 で4つに3つが間違いでした。
- 道具だけでは、誤りの半分ほどを見落とします。指摘が0件でも、誤りが無いとは言えません。
- 上の表は、同じ120通での2回目の測りです。1回目の結果を見て、間違った指摘を出したルールを直しました。1回目（作る人に見せていない文での測り）は、Sonnet 5.6 で77%と99%、Haiku 5.5 で72%と97%でした。頼むだけの数は1回目の物です。

直した後の版は、作る人に見せていない別の30通でも確かめました。外国の会社名・人名・地名などを含む、正しい文だけの組です。道具だけ、Sonnet 5.6、Haiku 5.5 のどれも、「誤り」と断定した文は0通、自動の直しで変わった文も0通でした。30通で0通でも、95%の幅では10通に1通ほどまでありえます。

線に届かなかった前の版の数と、版ごとの直しは [bench/detection.md](bench/detection.md) にあります。

### 直す力

**この道具で直すと良くなる、とは言えませんでした。** 24の依頼で誤りの数を比べると、素の出力が54、同じモデルに「自然なビジネス日本語に直して」と頼んだ物が58、この道具の手順で直した物が55でした（p=0.29）。手元で動く小さい Qwen の文では、Claude Sonnet 5.6 に「直して」と頼む方が、この道具の手順より誤りが少なくなりました（8問中7問）。

崩れの大きい下書きは、力のあるモデルに全体を書き直させてください。この道具は、その後に誤りが残っていないか、数字や名前が変わっていないかを確かめるために使えます。

測り方と全部の出力は [bench/README.md](bench/README.md) にあります。

## 苦手な事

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

ルールは [rules/](skills/kotobazukai/scripts/kotobazukai/rules) の TOML です。当たる例（bad）と、当ててはいけない例（good）を必ず書きます。例がそのまま試験になります。

```bash
python3 -m unittest discover -s tests -t .
```

間違った指摘を減らすことを、見つける数より優先しています。文脈で決まる物は正規表現に足さず、[reading/types.toml](skills/kotobazukai/scripts/kotobazukai/reading/types.toml) に「どんな時に誤りか」と「どんな時は問題ないか」を書いてください。

## ほかの公開物との違い

文章の「AIっぽさ」を取る道具ではありません。それには次の公開物があります：[yomiyasu](https://github.com/nanaism/yomiyasu)、[natural-japanese](https://github.com/coji/natural-japanese)、[nihongo](https://github.com/AnIT012/nihongo)、[humanizer-ja](https://github.com/gonta223/humanizer-ja)、[textlint-rule-preset-ai-writing](https://github.com/textlint-ja/textlint-rule-preset-ai-writing)。表記の揺れや技術文書の校正には、[textlint](https://github.com/textlint/textlint) のルールが豊富です。この道具が見るのは、取引先に送る文の敬語と失礼な言い方です。

保護する所を隠す仕組み、前後を比べる仕組み、敬語のルールの一部は、同じ作者の別の道具（公開していません）から写しました。上に挙げた5つの公開物は、範囲を分けるための参考にしただけで、コードもルールも写していません。

## ライセンス

[MIT](LICENSE)
