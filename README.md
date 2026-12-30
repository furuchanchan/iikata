# kotobazukai（言葉遣い）

相手が指摘してくれない失礼を、メールを送る前に見つけるツールです。AI に書かせた社外メールを点検し、取引先に失礼な言い方を、少ない指摘で知らせます。

> **English:** Checks AI-written Japanese business emails before you send them. It points out wording that would sound rude to a client, with a reason and a suggested fix, and tries hard not to flag correct text. Agent Skill, Claude Code plugin, CLI and MCP. Python 3.11+, standard library only.

仕事のメールを不快に感じても、79.48%の人は相手に指摘していません（出典：一般社団法人日本ビジネスメール協会「[ビジネスメール実態調査2026](https://businessmail.or.jp/research/2026-result/)」）。かといって、AI に「おかしいところを挙げて」と頼むと、正しいメールにまで口を出します。問題のないビジネス文60通を読ませたところ、Claude Sonnet 5.6 は37通に指摘を付けました。同じモデルに kotobazukai を使わせると、指摘が付いたのは2通でした（テスト用に作った文での結果です。詳しくは[測定結果](#測定結果)）。

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/false-alarms-dark.svg">
  <img src="docs/images/false-alarms-light.svg" width="600" alt="正しいビジネス文60通のうち、指摘が付いた数の棒グラフ。Claude Sonnet 5.6 は、頼むだけだと37通、点検ツールを使うと2通。Claude Haiku 5.5 は、頼むだけだと60通、点検ツールを使うと3通。">
</picture>

## 直した例

架空のメールを kotobazukai と Claude Sonnet 5.6 で点検したときの、実際の出力です。うまく直った例を選び、理由は短くまとめています。

| 元の文 | 直した文 | 指摘の理由 |
|---|---|---|
| 先日の打ち合わせの内容は、もうご理解いただけましたか。分からない所があれば、特別にもう一度ご説明します。 | 先日の打ち合わせの内容について、ご不明な点はございませんでしょうか。ございましたら、改めてご説明いたします。 | **見下した言い方**：相手の理解を試し、「特別に」と恩に着せている |
| 既にお手元にある資料だと思いますので、大した手間はかからないはずです。 | お手数をおかけしますが、よろしくお願いいたします。 | **負担の決めつけ**：相手が用意する手間を、こちらの見立てで「大した手間ではない」と決めつけている |

単語だけで分かる誤りもあります。次の6つは、AI を使わない `check` で見つけられます。

| 元の言葉 | 直した言葉 | 指摘の理由 |
|---|---|---|
| ご苦労様です | お疲れ様です | 同じ立場か目下の相手に使う言葉と受け取られることがある |
| 了解しました | 承知しました | 同じ立場か目下の相手に使う言葉と受け取られることがある |
| なるほどですね | おっしゃるとおりです | 「なるほど」に「です」は付かず、相手の話を評価する響きもある |
| ご査収してください | ご査収ください | 「ご〜する」はへりくだる形なので、相手への依頼には使わない |
| 山田社長様 | 山田社長 | 役職名が敬称を兼ねるので、「様」を重ねない |
| ご确认ください | ご確認ください | 日本で使わない漢字（簡体字）が混ざっている |

AI に全文を直させたときに、名前が消えたり数字が変わったりしていないかも調べられます。次は、手元で動く小さいモデル（Qwen3-4B）に見積書のメールを渡し、「自然なビジネス日本語に直して」と頼んだときに実際に起きた失敗です。宛名から相手の会社名が消えていました。

```console
$ kotobazukai check 直した後.txt --against 直す前.txt
直した後.txt [前後で変わった] 会社名　消えた：株式会社ミナト精工　増えた：なし
直した後.txt [前後で変わった] カタカナの語　消えた：ミナト　増えた：なし
誤り 0件　注意 0件
```

## インストール

```bash
npx skills add furuchanchan/kotobazukai
```

インストールしたら、AI に「このメールを送る前に kotobazukai で点検して」と頼んでください。Python 3.11 以上があれば動きます。

<details>
<summary>ほかのインストール方法（Claude Code のプラグイン、コマンド）</summary>

```
/plugin marketplace add furuchanchan/kotobazukai
/plugin install kotobazukai@kotobazukai
```

```bash
uv tool install git+https://github.com/furuchanchan/kotobazukai@v0.1.0
kotobazukai review メール.txt --ai 'claude -p --safe-mode'
```

送信の直前に止める方法、MCP や GitHub Actions での使い方、AI を使わない点検などは、[docs/usage.md](docs/usage.md) で説明しています。
</details>

## 見つけられるもの

- 取引先に失礼な言い方：見下した言い方、相手の負担の決めつけ、根拠を示さず言い切る売り込み、社内の事情の持ち出し。お使いの AI が本文を読んで探します。テスト用の社外メールでは、25か所のうち22か所を見つけました。AI を使わない `check` だけだと3か所です。
- AI が書いた日本語の崩れ：敬語に混ざった簡体字、英語の直訳、消し忘れた感嘆符・絵文字・Markdown の記号。
- 形だけで分かる敬語の誤り：二重敬語、自分の側に使った尊敬語、「貴社」と「御社」の混在など。

## 苦手なこと

- **見落としをできるだけ減らしたいときには向きません。** 同じ AI に「おかしいところを挙げて」と頼むほうが、余計な指摘は増えますが、多く見つかります（上に挙げた4種類の失礼な言い方なら、25か所すべて）。
- 次の4つは、AI に読ませても多くを見落とします。候補を出さずに相手に日程を決めさせる文（10か所のうち、見つけたのは2か所）、お詫びのすぐ後を感謝で結ぶ文（11か所のうち1か所）、文脈で決まる敬語の誤用（8か所のうち4か所）、強調のかぎ括弧の付けすぎ（6か所のうち2か所）です。
- 事実の誤りは分かりません。日付や金額が依頼と違っていても、文面だけでは見つけられません。
- 文章を良くするためのツールではありません。AI に「直して」とだけ頼んだ場合と、直した後に残る誤りの数を比べても、差は出ませんでした（[測り方と結果](bench/README.md)）。

詳しくは [docs/usage.md](docs/usage.md#苦手なことの詳細) に書いています。

## 測定結果

テスト用に作ったビジネス文120通で測りました。60通には合わせて203か所の誤りを入れ、残りの60通は正しい文です。社外メールのほか、チャットや提案書の一節も入っています。

| | 入れた誤りを見つけた割合 | 指摘が正しかった割合 | 正しい60通のうち、指摘が付いた数 |
|---|---|---|---|
| kotobazukai と Claude Sonnet 5.6 | 76% | 99% | 2通 |
| kotobazukai と Claude Haiku 5.5 | 69% | 98% | 3通 |
| kotobazukai だけ（AI を使わない） | 49% | 91% | 6通 |
| Claude Sonnet 5.6 に頼むだけ | **87%** | 54% | 37通 |
| Claude Haiku 5.5 に頼むだけ | **77%** | 24% | 60通 |

- テスト用の文を書いたのも、指摘を審査したのも Claude です。実際のメールでどのくらい見つけられるかは、まだ測っていません。
- kotobazukai の数値は、同じ文で2回目に測ったものです。1回目の結果を見てルールを直したので、少し良く出ているおそれがあります。1回目は、Sonnet 5.6 と組み合わせたときに、見つけた割合が77%、指摘が正しかった割合が99%で、正しい文に指摘が付いたのは2通でした。
- Claude Sonnet 5.6 に頼むだけで指摘が付いた37通のうち、12通に付いたのは「誤りではありませんが」「任意です」のように断った指摘だけでした。断りのない指摘が付いたのは25通です。
- 合格の基準は、測る前に「見つけた割合が70%以上、指摘が正しかった割合が90%以上」と決めました。Haiku 5.5 と組み合わせたときと、kotobazukai だけのときは、見つけた割合がこの基準に届いていません。

バージョンごとの数値と、基準に届かなかった以前のバージョンの結果は [bench/detection.md](bench/detection.md) にあります。

## メール本文の扱い

- kotobazukai の処理はすべて手元のパソコンで終わり、kotobazukai が本文を外へ送ることはありません。
- Skill・プラグイン・MCP で使うと、呼び出した AI（Claude Code など）が本文を読みます。`review --ai` で使うと、指定したコマンドに本文を渡します。その先で本文が保存されるか、学習に使われるかは、お使いの AI の契約に従います。
- 本文を AI に渡せないときは、`check` か `gate` をターミナルから使ってください。AI を呼ばずに動きますが、文脈で決まる失礼はほとんど見つけられません。

## ほかのツールとの違い

kotobazukai が見るのは、社外メールの中の、取引先に失礼な言い方です。ほかの目的には、次のツールがあります。

- 文章の読みやすさや AI らしい書き癖：[yomiyasu](https://github.com/nanaism/yomiyasu)、[natural-japanese](https://github.com/coji/natural-japanese)、[humanizer-ja](https://github.com/gonta223/humanizer-ja)、[textlint-rule-preset-ai-writing](https://github.com/textlint-ja/textlint-rule-preset-ai-writing)
- 過剰な敬語や直訳を減らし、自分の書き方も残す：[nihongo](https://github.com/AnIT012/nihongo)。直す前後の数字のずれも見ます
- 「敬語の指針」に沿った敬語の形（二重敬語など）：[jp-keigo-guard](https://github.com/japan-ai-tools/jp-keigo-guard)
- 表記の揺れや技術文書の校正：[textlint](https://github.com/textlint/textlint)

扱う範囲を分けるために参考にしただけで、コードもルールもコピーしていません。

## 作った会社

[TechWorker](https://techworker.co.jp/) が、自社で送信前の点検に使うために作りました。余計な指摘や見落としがあれば、[Issues](https://github.com/furuchanchan/kotobazukai/issues) で教えてください。変更の記録は [CHANGELOG.md](CHANGELOG.md)、ライセンスは [MIT](LICENSE) です。
