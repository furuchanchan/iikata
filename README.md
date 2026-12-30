# kotobazukai（言葉遣い）

相手が言ってくれない失礼を、メールを送る前に教えます。AI に書かせた社外メールから、取引先に失礼な所を、少ない指摘で知らせる道具です。

> **English:** Checks AI-written Japanese business emails before you send them. It points out wording that would sound rude to a client, with a reason and a suggested fix, and tries hard not to flag correct text. Agent Skill, Claude Code plugin, CLI and MCP. Python 3.11+, standard library only.

仕事のメールを不快に感じても、79.48%の人は相手に指摘していません（出典：一般社団法人日本ビジネスメール協会「[ビジネスメール実態調査2026](https://businessmail.or.jp/research/2026-result/)」）。かといって AI に「おかしい所を挙げて」と頼むと、正しいメールにも口を出します。問題の無いビジネス文60通で、Claude Sonnet 5.6 は37通に指摘を付けました。同じモデルにこの道具で読ませると、2通でした（作り物の文での測りです。[測った結果](#測った結果)）。

## 直すとこうなる

作り物のメールを、この道具と Claude Sonnet 5.6 で点検した、実際の出力です。うまく直った例を選び、理由は短くまとめています。

| 元の文 | 直した文 | 指摘の理由 |
|---|---|---|
| 先日の打ち合わせの内容は、もうご理解いただけましたか。分からない所があれば、特別にもう一度ご説明します。 | 先日の打ち合わせの内容について、ご不明な点はございませんでしょうか。ございましたら、改めてご説明いたします。 | **見下した言い方**：相手の理解を試し、「特別に」と恩に着せている |
| 既にお手元にある資料だと思いますので、大した手間はかからないはずです。 | お手数をおかけしますが、よろしくお願いいたします。 | **負担の決めつけ**：相手が用意する手間を、こちらの見立てで「大した手間ではない」と決めつけている |

AI に全文を直させた後の、消えた名前や変わった数字も見つけます。次は、手元で動く小さいモデル（Qwen3-4B）に見積書のメールを「自然なビジネス日本語に直して」と頼んだ時の、本物の失敗です。宛名から相手の会社名が消えていました。

```console
$ kotobazukai check 直した後.txt --against 直す前.txt
直した後.txt [前後で変わった] 会社名　消えた：株式会社ミナト精工　増えた：なし
直した後.txt [前後で変わった] カタカナの語　消えた：ミナト　増えた：なし
誤り 0件　注意 0件
```

## 入れ方

```bash
npx skills add furuchanchan/kotobazukai
```

入れた後は、AI に「このメールを送る前に kotobazukai で点検して」と頼みます。Python 3.11 以上があれば動きます。

<details>
<summary>ほかの入れ方（Claude Code のプラグイン、コマンド）</summary>

```
/plugin marketplace add furuchanchan/kotobazukai
/plugin install kotobazukai@kotobazukai
```

```bash
uv tool install git+https://github.com/furuchanchan/kotobazukai@v0.1.0
kotobazukai review メール.txt --ai 'claude -p --safe-mode'
```

送信の直前に止める、MCP、GitHub Actions、AI を使わない点検などは [docs/usage.md](docs/usage.md) にあります。
</details>

## 見つける物

- **取引先に失礼な言い方**（あなたの AI が読みます）：見下した言い方、相手の負担の決めつけ、決めつけの売り込み、社内の事情の持ち出し。社外メールの25か所のうち22か所を見つけました。AI を使わない `check` だけだと3か所です。
- **AI が書いた日本語の崩れ**：敬語に混ざった簡体字、英語の直訳、感嘆符・絵文字・Markdown の記号の残り。
- **形で決まる敬語の誤り**：二重敬語、自分側への尊敬語、「貴社」と「御社」の混在など。

## 苦手な物

- **見落としを一番少なくしたい時には向きません。** 同じ AI に「おかしい所を挙げて」と頼む方が、余計な指摘と引き換えに多く見つけます（上の失礼4つなら25か所全部）。
- 日程の丸投げ（10か所中2）、お詫びのすぐ後の感謝結び（11か所中1）、文脈で決まる敬語の誤用（8か所中4）、かぎ括弧の残り（6か所中2）は、AI の読みを足しても多くを見落とします。
- 事実の誤りは分かりません。日付や金額が依頼と違っていても、文だけからは見つけられません。
- 文章を良くする道具ではありません。直した後の誤りの数を比べても、差は出ませんでした（[測り方と結果](bench/README.md)）。

細かい所は [docs/usage.md](docs/usage.md#苦手な事の細かい所) にあります。

## 測った結果

作り物のビジネス文120通（誤りを入れた60通に203か所、正しい60通）で測りました。社外メールのほか、チャットや提案書の一節も入っています。

| | 入れた誤りを見つけた割合 | 指摘が正しい割合 | 正しい60通のうち、指摘が付いた数 |
|---|---|---|---|
| この道具と Claude Sonnet 5.6 | 76% | 99% | 2通 |
| この道具と Claude Haiku 5.5 | 69% | 98% | 3通 |
| 道具だけ（AI を使わない） | 49% | 91% | 6通 |
| Claude Sonnet 5.6 に頼むだけ | **87%** | 54% | 37通 |
| Claude Haiku 5.5 に頼むだけ | **77%** | 24% | 60通 |

- 文も審査も Claude です。実際のメールで見つけた割合は、まだ測っていません。
- 道具の数は、同じ文での2回目の測りです。1回目の結果を見てルールを直したので、少し良く出ている恐れがあります。1回目は Sonnet 5.6 で77%と99%、指摘が付いたのは2通でした。
- Sonnet 5.6 に頼むだけの37通のうち12通は、「誤りではありませんが」「任意です」のように断った指摘だけでした。断りの無い指摘が付いたのは25通です。
- 測る前に決めた線は「見つけた割合70%以上、正しい割合90%以上」です。Haiku 5.5 と道具だけは、見つけた割合の線に届いていません。

版ごとの数と、線に届かなかった前の版の事は [bench/detection.md](bench/detection.md) にあります。

## 本文がどこへ送られるか

- 道具の処理はすべて手元で終わり、道具が本文を外へ送ることはありません。
- Skill・プラグイン・MCP では、呼び出した AI（Claude Code など）が本文を読みます。`review --ai` では、書いたコマンドへ本文を渡します。その先での保存や学習への利用は、お使いの AI の契約に従います。
- 本文を AI に渡せない時は、`check` か `gate` を端末から使ってください。AI を呼ばずに動きますが、文脈で決まる失礼はほとんど見つけられません。

## ほかの公開物との違い

この道具が見るのは、社外メールの、相手に失礼な所です。ほかの目的には、次の公開物があります。

- 文章の読みやすさや AI らしい書き癖：[yomiyasu](https://github.com/nanaism/yomiyasu)、[natural-japanese](https://github.com/coji/natural-japanese)、[humanizer-ja](https://github.com/gonta223/humanizer-ja)、[textlint-rule-preset-ai-writing](https://github.com/textlint-ja/textlint-rule-preset-ai-writing)
- 過剰な敬語や直訳を減らし、自分の書き方も残す：[nihongo](https://github.com/AnIT012/nihongo)。直す前後の数字のズレも見ます
- 二重敬語など、「敬語の指針」に沿った敬語の形：[jp-keigo-guard](https://github.com/japan-ai-tools/jp-keigo-guard)
- 表記の揺れや技術文書の校正：[textlint](https://github.com/textlint/textlint)

範囲を分けるために参考にしただけで、コードもルールも写していません。

## 作った会社

[TechWorker](https://techworker.co.jp/) が、自社の送信前の点検のために作った道具です。余計な指摘や見落としは [Issues](https://github.com/furuchanchan/kotobazukai/issues) で教えてください。変更は [CHANGELOG.md](CHANGELOG.md)、ライセンスは [MIT](LICENSE) です。
